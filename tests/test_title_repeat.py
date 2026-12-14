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
