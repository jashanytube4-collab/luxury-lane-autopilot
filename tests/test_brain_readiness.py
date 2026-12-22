import json
from datetime import date

from tools import brain_readiness as br


def test_pct_and_check():
    assert br.pct([br.check("a", True, ""), br.check("b", False, "")]) == 50
    assert br.pct([]) == 0


def test_new_failures_alert_once_and_rearm():
    r = {"parts": {"P": {"checks": [br.check("x", False, "bad"), br.check("y", True, "")]}}}
    msgs, after = br.new_failures([], r)
    assert len(msgs) == 1 and after == ["P|x"]
    msgs2, after2 = br.new_failures(after, r)
    assert msgs2 == [] and after2 == ["P|x"]
    green = {"parts": {"P": {"checks": [br.check("x", True, "")]}}}
    assert br.new_failures(after2, green) == ([], [])


def test_topic_state():
    assert br.topic_state("ready 2026-12-19") == "ready"
    assert br.topic_state("scripting 2026-12-18") == "scripting"
    assert br.topic_state("posted 12-10") == "published"


def test_calendar_fills_and_marks_holes(tmp_path, monkeypatch):
    monkeypatch.setattr(br, "CAL", tmp_path / "cal.json")
    monkeypatch.setattr(br, "topic_queue", lambda ch: [{"id": f"{ch}-t{i}", "status": "ready", "format": "news", "proof": True} for i in range(2)])
    cal = br.build_calendar(date(2026, 12, 20))
    longs = [i for i in cal["items"] if i["kind"] == "long" and i["channel"] == "barrelbrief"]
    assert len(longs) == 4 and sum(1 for i in longs if i["topic"]) == 2
    assert [i["status"] for i in longs].count("NO TOPIC") == 2
    assert any(i["kind"] == "post" and i["channel"] == "deepspace" for i in cal["items"])
    # a saved hole is refilled once a new proven topic exists (it used to stay NO TOPIC forever)
    br.CAL.write_text(json.dumps(cal), encoding="utf-8")
    monkeypatch.setattr(br, "topic_queue", lambda ch: [{"id": f"{ch}-t{i}", "status": "ready", "format": "news", "proof": True} for i in range(4)])
    again = br.build_calendar(date(2026, 12, 20))
    topics = [i["topic"] for i in again["items"] if i["kind"] == "long" and i["channel"] == "barrelbrief"]
    assert all(topics) and len(set(topics)) == 4


def test_store_check_ignores_own_video_titles():
    from tools.channel_audit import _is_video_title
    assert _is_video_title("Prince Hamdan's Plan To Put Dubai Offices On Five Continents")   # toon/video title shown in the store video strip
    assert not _is_video_title("Hamdan Mug")


def test_shorts_needed_follows_the_quota_on_origin():
    from tools.brain_readiness import shorts_needed
    cfg = "schedule:\n  shorts_per_day: 10   # cut\nmembers:\n  shorts_per_day: 1\n"
    assert shorts_needed(cfg) == 9
    assert shorts_needed("") == 9


def test_paused_luxury_is_not_a_failure(monkeypatch):
    from tools import brain_readiness as b

    monkeypatch.setattr(b, "luxury_paused", lambda: True)
    for part in (b.part_luxury, b.part_stock):
        checks = part()
        assert len(checks) == 1 and checks[0]["ok"] and "rule 93" in checks[0]["name"]
