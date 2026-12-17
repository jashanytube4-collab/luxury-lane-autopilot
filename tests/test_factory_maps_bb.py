"""maps_bb (Barrel Brief full-frame kinds, oil-below-zero-v2 pilot): every pilot shot that uses a Barrel Brief kind builds, is lit
and moves from frame one, emits sounds and gets the shot's camera word; the crash readout starts exactly at `from` and ends
exactly at `to`; road offices go dark after empty_at; unknown modes / items never silently swap."""
from pathlib import Path

import numpy as np
import pytest
import yaml

from tools.factory import maps, maps_bb as BB
from tools.factory.plan_apply import convert

PROF = {"accent": "#e08a00", "grade": ""}
PLAN = Path(__file__).resolve().parents[1] / "factory" / "plans" / "barrelbrief" / "oil-below-zero-v2.yaml"
VIEW = {"lat": 38.5, "lon": -97.0, "span": 34}


def _pilot_scenes():
    plan = yaml.safe_load(PLAN.read_text(encoding="utf-8"))
    plan["beats"] = plan["beats"][:7]
    beats, _, _ = convert(plan)
    return [sc for b in beats for sc in b["scene"] if any(sc.get(k) for k in BB.BB_KINDS)]


def test_pilot_kinds_render_lit_and_moving():
    scs = _pilot_scenes()
    assert {k for sc in scs for k in BB.BB_KINDS if sc.get(k)} == set(BB.BB_KINDS)
    for sc in scs:
        assert BB.supported(sc), sc
        assert sc["cam"] in ("push", "pull", "pan-l", "pan-r", "fly")
        S = maps.Scene(sc, PROF, 3.0, None, 1)
        a = np.asarray(S.frame(0.0).convert("L"), np.float32)
        b = np.asarray(S.frame(2.0).convert("L"), np.float32)
        assert a.mean() > 25, (sc, a.mean())
        assert np.abs(a - b).mean() > 1.0, sc
        ev = {k for _, k in S.events}
        assert ev & {"m_draw", "m_pan"} and ev & {"m_ping", "m_thud"}, sc


def test_crash_readout_starts_and_ends_on_the_quoted_prices():
    for mode, p0, p1 in (("slide", 18.27, 6.0), ("break", 6.0, -37.63)):
        sc = {"view": VIEW, "crash": {"name": "WTI MAY", "from": p0, "to": p1, "mode": mode, "at": 0.0, "dur": 2.2}}
        k = maps.Scene(sc, PROF, 3.0, None, 1).ff
        assert k.price(0.0) == pytest.approx(p0, abs=1e-6)
        assert k.price(1.0) == pytest.approx(p1, abs=1e-6)
    sc = {"view": VIEW, "crash": {"from": 6.0, "to": -37.63, "mode": "break", "at": 0.0, "dur": 2.2}}
    k = maps.Scene(sc, PROF, 3.0, None, 1).ff
    assert k.price(k.uc - 0.01) > 0 > k.price(k.uc + 0.05)                 # punches through zero at the thud


def test_road_offices_go_dark_after_empty_at():
    sc = {"view": VIEW, "road": {"at": 0.0, "morph_at": 99, "vehicles": 2, "empty_at": 0.2, "offices": True}}
    S = maps.Scene(sc, PROF, 3.0, None, 1)
    top = lambda t: np.asarray(S.frame(t).convert("RGB"), np.float32)[20:150, 100:1800]   # noqa: E731
    lit0, lit1 = top(0.0), top(2.9)
    warm = lambda a: ((a[..., 0] > 200) & (a[..., 1] > 160)).mean()      # noqa: E731
    assert warm(lit0) > 0.05 and warm(lit1) < 0.01


def test_unknown_modes_and_items_raise():
    for sc in ({"view": VIEW, "crash": {"mode": "melt"}}, {"view": VIEW, "handoff": {"mode": "steal"}},
               {"view": VIEW, "trio": {"items": ["globe_empty", "rocket"]}}):
        assert not BB.supported(sc)
        with pytest.raises(ValueError):
            maps.Scene(sc, PROF, 3.0, None, 1)


def test_queue_busy_mode_crowd_and_counter():
    """r2 (2026-12-17): queue mode busy = every lane lit + crowd in the maze + thousands counter; unknown modes raise."""
    import pytest
    from tools.factory import maps_bb
    assert maps_bb.supported({"queue": {"mode": "busy"}})
    assert not maps_bb.supported({"queue": {"mode": "party"}})
    from tools.factory import maps
    import json
    prof = json.load(open("factory/profiles/barrelbrief.json", encoding="utf-8"))
    sc = {"queue": {"mode": "busy", "count_to": 2208, "unit": "THOUSAND"}, "view": {"lat": 38.5, "lon": -97.0, "span": 34}}
    import numpy as np
    busy = np.asarray(maps.Scene(sc, prof, 3.0, None, 1).frame(2.5).convert("RGB")).astype(float)
    sc_e = {"queue": {"mode": "empty", "count_to": 88, "unit": "THOUSAND"}, "view": {"lat": 38.5, "lon": -97.0, "span": 34}}
    empty = np.asarray(maps.Scene(sc_e, prof, 3.0, None, 1).frame(2.5).convert("RGB")).astype(float)
    maze = (slice(760, 1040), slice(200, 1400))
    sat = lambda a: (a[maze].max(axis=2) - a[maze].min(axis=2)).mean()   # coloured coats fill the maze
    assert sat(busy) > sat(empty) * 1.5
    from tools.factory.plan_variety import content_types
    assert "crowd" in content_types(sc) and "checkpoint" not in content_types(sc)
    assert "checkpoint" in content_types(sc_e)
