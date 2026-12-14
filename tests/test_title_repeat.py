"""A montage Short's fan-line title must not be 'similar' to a recent title (the pipeline would drop the render)."""
import random

from lane.moments import moment_title, similar_title
from lane.quotes import fan_lines


def test_moment_title_avoids_similar_recent_titles():
    recent = [f"{x} 👑 #youtubeshorts" for x in fan_lines()[:60]]
    for seed in range(40):
        t = moment_title("", recent, random.Random(seed))
        assert not any(similar_title(t, r) for r in recent), t


def test_similar_title_matches_pipeline_guard():
    from lane.pipeline import _similar
    pairs = [("His heart belongs to Dubai. 🤍", "Fazza's heart belongs to Dubai"),
             ("Lead quietly. Achieve loudly.", "Respect cannot be bought. He earned it.")]
    for a, b in pairs:
        assert similar_title(a, b) == _similar(a, b)


def test_no_years_in_titles():
    from lane.moments import news_title, no_years
    assert no_years("FAZZA'S VISION 🤍 | Prince Hamdan Inspires Global Growth At Arab Travel Market 2024") == \
        "FAZZA'S VISION 🤍 | Prince Hamdan Inspires Global Growth At Arab Travel Market"
    assert no_years("Prince Hamdan approves Dubai Marine Transport Master Plan 2030 👑") == \
        "Prince Hamdan approves Dubai Marine Transport Master Plan 👑"
    assert no_years("Fazza at the 2023-24 season final") == "Fazza at the season final"
    assert no_years("200,000 robots for Dubai") == "200,000 robots for Dubai"
    assert "2024" not in news_title("Hamdan bin Mohammed tours Arabian Travel Market 2024")


def test_moment_repeat_title_gets_new_line():
    """A recycled moment re-cut must not go out under a title used hours earlier (Dec 16 duplicate)."""
    from lane.pipeline import _similar
    recent = ["Prince Hamdan approves Dubai Marine Transport Master Plan 2030 👑"]
    t = moment_title("", recent, random.Random(11))
    assert not _similar(t, recent[0])


def test_recent_titles_include_day_files(tmp_path):
    """A title saved only in a day file (cursor update lost when a run was killed) still blocks a repeat."""
    import json
    from datetime import datetime
    from zoneinfo import ZoneInfo
    from lane.pipeline import Runner
    from lane.state import State
    st = State(tmp_path)
    st.cursors["recent_titles"] = ["Old title one"]
    day = datetime.now(ZoneInfo("Asia/Dubai")).date().isoformat()
    (tmp_path / "days").mkdir(exist_ok=True)
    (tmp_path / "days" / f"{day}.json").write_text(json.dumps({"slots": [
        {"type": "short", "video_id": "x1", "title": "Some people light up a room. He lights up a nation."},
        {"type": "short", "title": "not uploaded yet"},
        {"type": "long", "video_id": "x2", "title": "a long"}]}))
    p = Runner.__new__(Runner)
    p.state = st
    t = p._recent_titles()
    assert t[0] == "Old title one" and "Some people light up a room. He lights up a nation." in t
    assert "not uploaded yet" not in t and "a long" not in t


def test_toon_used_healed_from_day_files(tmp_path):
    """A toon story uploaded by a run that died before saving cursors is still counted as used (Dec 13 doubles)."""
    import json
    from datetime import datetime
    from zoneinfo import ZoneInfo
    from lane.pipeline import Runner
    from lane.state import State
    st = State(tmp_path)
    st.cursors["toon_used"] = {"name": "2026-01-01"}
    day = datetime.now(ZoneInfo("Asia/Dubai")).date().isoformat()
    (tmp_path / "days").mkdir(exist_ok=True)
    (tmp_path / "days" / f"{day}.json").write_text(json.dumps({"slots": [
        {"type": "short", "kind": "toon", "video_id": "v1", "toon_id": "name"},
        {"type": "short", "kind": "toon", "video_id": "v2", "toon_id": "sandhurst"},
        {"type": "short", "kind": "toon", "toon_id": "open_slot"}]}))
    p = Runner.__new__(Runner)
    p.state = st
    p._heal_toon_used()
    used = st.cursors["toon_used"]
    assert used["name"] == day and used["sandhurst"] == day and "open_slot" not in used
