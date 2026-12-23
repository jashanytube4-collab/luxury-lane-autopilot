import random
from datetime import datetime

from tools.time_jitter import FMT, jitter, quarter

NOW = datetime(2026, 12, 23, 1, 0)


def test_moves_and_is_not_round():
    base = datetime(2026, 12, 24, 18, 30)
    for seed in range(200):
        d = datetime.strptime(jitter("2026-12-24 18:30", random.Random(seed), NOW), FMT)
        assert 10 <= abs((d - base).total_seconds()) / 60 <= 40 and d.minute % 5


def test_quarter_steps_and_future_only():
    for seed in range(50):
        d = datetime.strptime(jitter("2026-12-23 01:30", random.Random(seed), NOW, step=15), FMT)
        assert d.minute % 15 == 0 and d > datetime(2026, 12, 23, 1, 30)
    assert quarter("2026-12-24 18:58") == "2026-12-24 18:45"
