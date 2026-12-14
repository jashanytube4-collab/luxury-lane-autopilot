"""Regression (2026-12-13): the autopilot made almost no footage Shorts although it reported '231 events' of supply.
- photo-only events marked video_exhausted (fewer than 3 photos of him) were offered as candidates in every run and
  filled the first 12 places, so the narrated kind went 'dry' after 12 instant misses;
- the supply counted events whose footage was already used up, so the recycling of old footage never started;
- events that never gave a Short (judged under older, stricter rules) were never looked at again."""
import random
from datetime import date, datetime, timedelta, timezone
from types import SimpleNamespace

import lane.pipeline as pl
from lane.studio import Studio, recut_runs


def _studio():
    st = Studio.__new__(Studio)
    st.cfg = {"short": {"cooldown_days": 1, "recycle_after_days": 7, "deep_cut": True, "moment_min_piece": 1.6}}
    st._scenes = {}
    return st


def _ago(n):
    return (datetime.now(timezone.utc).date() - timedelta(days=n)).isoformat()


VID = {"kind": "youtube", "url": "x"}


def _events():
    return {
        "photo_dead": {"title": "photo story, he is in 1 photo", "date": _ago(1), "photos": ["a", "b", "c"]},
        "photo_ok": {"title": "photo story", "date": _ago(1), "photos": ["a", "b", "c"]},
        "vid_used": {"title": "old footage", "date": _ago(40), "video": VID, "photos": []},
        "vid_never": {"title": "footage judged under old rules", "date": _ago(40), "video": VID, "photos": []},
        "vid_fresh_recycled": {"title": "recycled yesterday", "date": _ago(40), "video": VID, "photos": []},
        "vid_photo_dead": {"title": "footage gone, photos without him", "date": _ago(40), "video": VID,
                           "photos": ["a", "b", "c"]},
    }


def _usage():
    return {
        "photo_dead": {"video_exhausted": True},
        "photo_ok": {},
        "vid_used": {"video_exhausted": True, "shorts_made": 2, "last_short": _ago(20), "shot_ranges": [[0, 5]]},
        "vid_never": {"video_exhausted": True, "shot_ranges": [[3, 6]]},
        "vid_fresh_recycled": {"video_exhausted": True, "recycled": _ago(2)},
        "vid_photo_dead": {"video_exhausted": True, "photo_exhausted": True, "shorts_made": 1, "last_short": _ago(2)},
    }


def test_dead_photo_events_are_not_candidates():
    c = _studio().short_candidates(_events(), _usage(), _ago(0))
    assert "photo_dead" not in c and "vid_photo_dead" not in c
    assert "photo_ok" in c


def _runner(events, usage):
    r = pl.Runner.__new__(pl.Runner)
    r.cfg = {"schedule": {"shorts_per_day": 28}, "short": dict(_studio().cfg["short"], min_per_day=25)}
    r.events, r.studio = events, _studio()
    r.studio.cfg = r.cfg
    r.state = SimpleNamespace(catalog=usage, cursors={"photo_block_healed": "done"}, save=lambda: None)
    notes = []
    r.report = SimpleNamespace(note=notes.append, problem=notes.append)
    r._dry, r._tried = set(), {}
    return r, notes


def test_supply_counts_only_live_footage_and_recycles():
    ev, us = _events(), _usage()
    r, notes = _runner(ev, us)
    r.ensure_short_supply()
    # used footage comes back re-cut (ranges freed, recut flag -> new cut + voice-over); never-used footage is
    # re-checked with today's rules and keeps its used ranges; recycled yesterday stays put
    assert not us["vid_used"].get("video_exhausted") and us["vid_used"]["recut"] and us["vid_used"]["shot_ranges"] == []
    assert us["vid_used"]["shorts_made"] == 0
    assert not us["vid_never"].get("video_exhausted") and us["vid_never"]["shot_ranges"] == [[3, 6]]
    assert not us["vid_never"].get("recut")
    assert us["vid_fresh_recycled"]["video_exhausted"]
    assert any("came back" in n for n in notes)
    c = r.studio.short_candidates(ev, us, _ago(0))
    assert "vid_used" in c and "vid_never" in c


def test_recut_never_repeats_the_old_cut():
    from lane.faceid import Sighting
    seen = Sighting(True, 0.2, 0.5, 0.9)
    from lane.moments import moment_runs
    runs = moment_runs([(10, 14, seen), (20, 26, seen), (30, 31.7, seen)], 1.6)
    for seed in range(20):
        out = recut_runs(runs, random.Random(seed), 1.6)
        assert len(out) == 3
        for o, r in zip(out, runs):
            assert r["a"] <= o["a"] < o["b"] <= r["b"] + 1e-6 and o["b"] - o["a"] >= 1.6 - 1e-6
        assert any((o["a"], o["b"]) != (r["a"], r["b"]) for o, r in zip(out, runs))


def test_kind_not_dry_after_12_misses_and_no_event_retried():
    ev = {f"e{i}": {"title": f"t{i}", "date": _ago(1), "photos": ["a", "b", "c"]} for i in range(20)}
    us: dict = {}
    r, _ = _runner(ev, us)
    seen = []

    def make_short(key, e, usage, recent, seed):
        seen.append(key)
        return None          # nothing usable, and (like the plan-not-suitable path) no flag that hides the event
    r.studio.make_short = make_short
    r.args = SimpleNamespace(dry_run=True)
    r.over_budget = lambda: False
    r._recent_lines = lambda: []
    day = date.today()
    slot = {"at": datetime.now(timezone.utc).isoformat()}
    assert r._fill_short(day, slot, {}, False) is None
    assert len(seen) == 12 and r._more_left(day, False)
    assert r._fill_short(day, slot, {}, False) is None
    assert len(seen) == 20 and len(set(seen)) == 20          # the next slot went on with the 8 untried events
    assert not r._more_left(day, False)


def test_toon_forced_once_normal_shorts_reach_the_cap(monkeypatch):
    """Dec 16: 25 normal + 4 animated because the toon chance stayed ~22 %; at 23 normal the next Short is a toon."""
    r, _ = _runner({}, {})
    r.cfg["short"].update(toon_enabled=True, toon_share=0.0, toon_max_per_day=7, toon_min_per_day=5)
    calls = []
    r._fill_short = lambda day, slot, plan, moment, members=False, remix=False, toon_short=False: (
        calls.append(toon_short) or (True if toon_short else None))
    slots = [{"type": "short", "status": "scheduled", "kind": "narrated"} for _ in range(23)]
    slots += [{"type": "short", "status": "scheduled", "kind": "toon"} for _ in range(4)]
    slots += [{"type": "short", "status": "open"} for _ in range(6)]   # open slots the guard may skip later
    monkeypatch.setattr(pl.random, "random", lambda: 0.99)                 # the old ramp: no toon at this roll
    assert r.fill_short(date.today(), {"at": datetime.now(timezone.utc).isoformat()}, {"slots": slots}) is True
    assert calls[0] is True
    # below the cap the old chance still decides (no forced toon)
    calls.clear()
    plan = {"slots": slots[:20] + slots[23:]}
    r.fill_short(date.today(), {"at": datetime.now(timezone.utc).isoformat()}, plan)
    assert calls and calls[0] is False
