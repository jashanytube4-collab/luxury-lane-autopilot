import json
from datetime import datetime, timedelta, timezone

from tools import studio_unschedule as su

NOW = datetime(2030, 1, 1, 0, 0, tzinfo=timezone.utc)


def slot(i, kind, hours, title=None, status="scheduled"):
    return {"type": "short", "status": status, "video_id": f"id{i:09d}", "kind": kind,
            "at": (NOW + timedelta(hours=hours)).isoformat(), "title": title or f"title {i}"}


def day():
    kinds = ["moment", "toon", "narrated"] * 8
    return [slot(i, k, i + 1) for i, k in enumerate(kinds)]


def test_keeps_quota_half_animated_and_no_music_only_cuts():
    slots = day()
    drop = {s["video_id"] for s in su.choose(slots, 10, NOW)}
    kept = [s for s in slots if s["video_id"] not in drop]
    assert len(kept) == 10
    assert sum(s["kind"] == "toon" for s in kept) == 5
    assert not any(s["kind"] == "moment" for s in kept)


def test_published_shorts_count_toward_quota_and_are_never_touched():
    slots = [slot(i, "narrated", -5 + i * 0.1) for i in range(8)] + [slot(100 + i, "narrated", 2 + i) for i in range(6)]
    drop = su.choose(slots, 10, NOW)
    assert len(drop) == 4
    assert all(datetime.fromisoformat(s["at"]) > NOW for s in drop)


def test_same_title_is_kept_once_and_longs_are_left_alone():
    slots = [slot(1, "narrated", 2, "same"), slot(2, "narrated", 3, "Same "),
             {**slot(3, "narrated", 4), "type": "long"}]
    assert [s["video_id"] for s in su.choose(slots, 10, NOW)] == ["id000000002"]


def test_a_partly_read_list_is_not_trusted():
    assert su.complete(116, "Rows per page: 30  91–116 of 116")
    assert not su.complete(60, "Rows per page: 30  31–60 of 116")
    assert not su.complete(0, "")


def test_mark_only_changes_verified_scheduled_slots(tmp_path, monkeypatch):
    days = tmp_path / "state" / "days"
    days.mkdir(parents=True)
    (days / "2030-01-01.json").write_text(json.dumps({"slots": [slot(1, "toon", 1), slot(2, "toon", 2)]}))
    monkeypatch.setattr(su, "load_done", lambda: ["id000000001"])
    assert su.mark(tmp_path) == 1
    out = json.loads((days / "2030-01-01.json").read_text())["slots"]
    assert [s["status"] for s in out] == ["unscheduled", "scheduled"]
