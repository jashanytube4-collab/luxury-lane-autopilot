"""Random daily posting times: every Short in its own clock hour, plus one evening slot for the long-form episode."""
from __future__ import annotations

import random
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo


def _hm(s: str) -> time:
    h, m = s.split(":")
    return time(int(h), int(m))


def _random_in(day: date, window: list[str], tz: ZoneInfo, rng: random.Random) -> datetime:
    a, b = (_hm(x) for x in window)
    start = datetime.combine(day, a, tz)
    span = int((datetime.combine(day, b, tz) - start).total_seconds() // 60)
    return start + timedelta(minutes=rng.randint(0, max(0, span)), seconds=rng.randint(0, 59))


def day_slots(day: date, cfg: dict, rng: random.Random) -> list[datetime]:
    """Short posting times (timezone-aware) for one day.

    With gaps under an hour, each gap is drawn from [max(min_gap, 60 - minute), min(max_gap, 119 - minute)], which
    forces the next Short into the very next clock hour; with gaps of an hour or more every Short lands in a new
    hour anyway. Either way no two Shorts share an hour and the minutes keep wandering.
    """
    tz = ZoneInfo(cfg["timezone"])
    n = int(cfg["shorts_per_day"])
    lo, hi = cfg["gap_minutes"]
    t = _random_in(day, cfg["first_post_between"], tz, rng)
    slots = [t]
    if not cfg.get("one_per_hour", True) and lo < 60:
        # many Shorts a day: random gaps, squeezed (never below min_gap) so the day fits inside 23.5 hours
        gaps = [rng.uniform(lo, hi) for _ in range(n - 1)]
        limit = 23.5 * 60
        if sum(gaps) > limit:
            k = (limit - lo * len(gaps)) / max(1e-9, sum(g - lo for g in gaps))
            gaps = [lo + (g - lo) * k for g in gaps]
        for g in gaps:
            t = t + timedelta(minutes=g)
            slots.append(t.replace(microsecond=0))
        return slots
    for _ in range(n - 1):
        if lo >= 60 or not cfg.get("one_per_hour", True):
            gap = rng.uniform(lo, hi)
        else:
            m = t.minute
            g_lo, g_hi = max(lo, 60 - m), min(hi, 119 - m)
            gap = rng.uniform(g_lo, g_hi) if g_hi >= g_lo else 60 - m + rng.uniform(0, 10)
        t = t + timedelta(minutes=gap)
        slots.append(t.replace(microsecond=0))
    return slots


def top_up(day: date, cfg: dict, existing: list[datetime], rng: random.Random,
           not_before: datetime, avoid: list[datetime] | None = None) -> list[datetime]:
    """Extra Short times for a day planned with fewer Shorts than `shorts_per_day` (e.g. after the setting was
    raised). New times go into hours that have no Short yet, at least min_gap minutes from every other Short."""
    tz = ZoneInfo(cfg["timezone"])
    need = int(cfg["shorts_per_day"]) - len(existing)
    if need <= 0:
        return []
    min_gap = timedelta(minutes=cfg["gap_minutes"][0])
    first = _hm(cfg["first_post_between"][0])
    start = datetime.combine(day, first, tz).replace(minute=0)
    taken = list(existing) + list(avoid or [])      # `avoid`: other uploads (the episode) to keep clear of
    used_hours = {(t.astimezone(tz).date(), t.astimezone(tz).hour) for t in existing}
    hours = [start + timedelta(hours=h) for h in range(23)]
    rng.shuffle(hours)
    one_per_hour = cfg.get("one_per_hour", True)
    added = []
    for h in hours * (1 if one_per_hour else 2):
        if len(added) >= need:
            break
        if one_per_hour and (h.date(), h.hour) in used_hours:
            continue
        for _ in range(12):
            t = (h + timedelta(minutes=rng.randint(0, 59), seconds=rng.randint(0, 59))).replace(microsecond=0)
            if t > not_before and all(abs(t - o) >= min_gap for o in taken):
                taken.append(t)
                added.append(t)
                used_hours.add((t.date(), t.hour))
                break
    return sorted(added)


def long_slot(day: date, cfg: dict, shorts: list[datetime], rng: random.Random) -> datetime:
    """Evening time for the episode, kept at least 25 minutes away from any Short."""
    tz = ZoneInfo(cfg["timezone"])
    a, b = (datetime.combine(day, _hm(x), tz) for x in cfg.get("long_between", ["18:00", "20:00"]))
    times = sorted(shorts)
    best, best_gap = None, timedelta(0)
    # the middle of the widest gap between two Shorts whose middle falls inside the evening window
    for prev, nxt in zip([a - timedelta(hours=3)] + times, times + [b + timedelta(hours=3)]):
        mid = prev + (nxt - prev) / 2
        if a <= mid <= b and nxt - prev > best_gap:
            best, best_gap = mid, nxt - prev
    if best is None:
        best = _random_in(day, cfg.get("long_between", ["18:00", "20:00"]), tz, rng)
    jitter = timedelta(minutes=rng.uniform(-3, 3)) if best_gap > timedelta(minutes=40) else timedelta(0)
    return min(max(best + jitter, a), b).replace(microsecond=0)


def target_days(now: datetime, cfg: dict) -> list[date]:
    tz = ZoneInfo(cfg["timezone"])
    today = now.astimezone(tz).date()
    return [today + timedelta(days=i) for i in range(int(cfg.get("days_ahead", 2)))]


def post_slots(day: date, cfg: dict, existing: list[datetime], rng: random.Random,
               not_before: datetime) -> list[datetime]:
    """10-15 picture-post times (random count each day) between 07:00 and 23:30, at least 12 minutes from any Short
    or episode and 35 minutes from each other."""
    tz = ZoneInfo(cfg["timezone"])
    lo_n, hi_n = cfg.get("posts_per_day", [10, 15])
    n = rng.randint(int(lo_n), int(hi_n))
    a, b = (datetime.combine(day, _hm(x), tz) for x in cfg.get("posts_between", ["07:00", "23:30"]))
    span = int((b - a).total_seconds())
    taken, out = list(existing), []
    for _ in range(n * 40):
        if len(out) >= n:
            break
        t = (a + timedelta(seconds=rng.randint(0, span))).replace(microsecond=0)
        if t <= not_before:
            continue
        if all(abs(t - o) >= timedelta(minutes=12) for o in taken) and \
                all(abs(t - o) >= timedelta(minutes=35) for o in out):
            out.append(t)
    return sorted(out)


def adopt_uploads(slots: list[dict], uploads: list[dict], per_day: int, min_gap_min: float,
                  rng: random.Random, day: date | None = None, tz=None) -> list[str]:
    """Match a day's open slots with what is already on the channel, so a lost state file can never cause a
    second upload at the same time (or more than `per_day` Shorts in a day).

    slots:   the day's plan slots ({"at", "type", "status", ...}); changed in place.
    uploads: videos already on the channel for that day ({"id", "at": aware datetime, "short": bool}).
    Returns a short note per change."""
    notes: list[str] = []
    gap = timedelta(minutes=min_gap_min)
    free = list(uploads)
    for sl in sorted(slots, key=lambda s: s["at"]):
        if sl["status"] != "open" or sl["type"] not in ("short", "long"):
            continue
        at = datetime.fromisoformat(sl["at"])
        near = [u for u in free if abs(u["at"] - at) <= timedelta(minutes=8) and u["short"] == (sl["type"] == "short")]
        if near:
            u = min(near, key=lambda u: abs(u["at"] - at))
            free.remove(u)
            sl.update(status="scheduled", video_id=u["id"], event="adopted")
            notes.append(f"{sl['at']}: already on the channel ({u['id']})")
    times = [u["at"] for u in uploads]
    for sl in slots:
        if sl["status"] == "open" and sl["type"] in ("short", "long"):
            at = datetime.fromisoformat(sl["at"])
            if any(abs(at - t) < gap for t in times):
                sl["status"] = "skipped"
                notes.append(f"{sl['at']}: skipped, an upload is already within {int(min_gap_min)} min")
    # our own scheduled Shorts are on the channel too: count each video once (a double count skipped
    # half of a full day's slots on 2026-11-01: "the day already has 31 Shorts" with only 17 made)
    # `uploads` are the channel's Shorts of ONE calendar day, but a day plan runs past midnight: its early-morning
    # slots belong to the next calendar day and are counted there (2026-12-14: counting them here too skipped
    # 3-6 real Shorts a day, Dec 16 ended at 24-25 of 28). With `day` + `tz` the cap compares like with like.
    def same_day(sl: dict) -> bool:
        return day is None or datetime.fromisoformat(sl["at"]).astimezone(tz).date() == day
    on_channel = {u["id"] for u in uploads if u["short"]}
    have = len(on_channel) + sum(1 for s in slots if s["type"] == "short" and s["status"] == "scheduled"
                                 and s.get("video_id") not in on_channel and same_day(s))
    open_shorts = [s for s in slots if s["type"] == "short" and s["status"] == "open" and same_day(s)]
    extra = len(open_shorts) + have - per_day
    if extra > 0:
        for sl in rng.sample(open_shorts, min(extra, len(open_shorts))):
            sl["status"] = "skipped"
            notes.append(f"{sl['at']}: skipped, the day already has {per_day} Shorts")
    return notes
