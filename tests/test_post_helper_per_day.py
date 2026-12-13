import pytest

pytest.importorskip("playwright")  # the autopilot runner has no browser tools

from datetime import datetime
from pathlib import Path

from tools.post_helper import per_day


def test_five_posts_a_day_become_three_spread():
    posts = [(datetime(2026, 12, 14, h), Path(f"{h}.jpg")) for h in (7, 10, 13, 17, 22)]
    got = [t.hour for t, _ in per_day(posts)]
    assert got == [7, 13, 22]


def test_days_with_few_posts_are_kept():
    posts = [(datetime(2026, 12, 14, 9), Path("a.jpg")), (datetime(2026, 12, 15, 9), Path("b.jpg"))]
    assert len(per_day(posts)) == 2
