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
