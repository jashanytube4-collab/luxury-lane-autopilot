"""Owner rule 98: never publish at the same or a round clock time. Moves a planned time 10-40 min earlier or later."""
import random
from datetime import datetime, timedelta

FMT = "%Y-%m-%d %H:%M"


def jitter(at: str, rng: random.Random | None = None, now: datetime | None = None, step: int = 1) -> str:
    """'2026-12-24 18:30' -> e.g. '2026-12-24 18:58'. step=15 for pickers that only offer quarter hours."""
    rng = rng or random.SystemRandom()
    base = datetime.strptime(at, FMT)
    if step == 1:
        picks = [m for m in range(-40, 41) if abs(m) >= 10 and (base + timedelta(minutes=m)).minute % 5]
    else:
        picks = [m for m in (-45, -30, -15, 15, 30, 45) if m % step == 0]
    soonest = (now or datetime.now()) + timedelta(minutes=30)
    picks = [m for m in picks if base + timedelta(minutes=m) >= soonest] or [m for m in picks if m > 0]
    return (base + timedelta(minutes=rng.choice(picks))).strftime(FMT)


def quarter(at: str) -> str:
    d = datetime.strptime(at, FMT)
    return (d - timedelta(minutes=d.minute % 15)).strftime(FMT)
