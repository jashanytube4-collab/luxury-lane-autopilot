"""maps_bb2 (Barrel Brief batch 2 kinds for the oil-below-zero-v2 full plan): one shot of every (kind, mode) the full plan uses
builds, is lit and moves from frame one and emits a draw/pan + ping/thud; unknown modes never silently swap; a pipe with full_at
stops moving once it is full."""
from pathlib import Path

import numpy as np
import pytest
import yaml

from tools.factory import maps, maps_bb as BB, maps_bb2 as B2
from tools.factory.plan_apply import convert

PROF = {"accent": "#e08a00", "grade": ""}
PLAN = Path(__file__).resolve().parents[1] / "factory" / "plans" / "barrelbrief" / "oil-below-zero-v2.yaml"
VIEW = {"lat": 38.5, "lon": -97.0, "span": 34}
NEW_CRASH = set(B2.CRASH_MODES)


def _key(sc):
    for k in B2.B2_KINDS:
        if sc.get(k):
            return k, sc[k].get("mode")
    c = sc.get("crash")
    if c and c.get("mode") in NEW_CRASH:
        return "crash", c["mode"]
    h = sc.get("handoff")
    if h and h.get("mode") in ("stranded", "shrug"):
        return "handoff", h["mode"]
    return None


def _batch2_scenes():
    plan = yaml.safe_load(PLAN.read_text(encoding="utf-8"))
    beats, _, _ = convert(plan)
    seen = {}
    for b in beats:
        for sc in b["scene"]:
            k = _key(sc)
            if k and k not in seen:
                seen[k] = (sc, float(b.get("dur") or 3.0))
    return seen


def test_every_batch2_kind_and_mode_renders_lit_and_moving():
    seen = _batch2_scenes()
    assert {k for k, _ in seen} >= set(B2.B2_KINDS)                     # the full plan uses all six new kinds
    for key, (sc, _) in seen.items():
        assert BB.supported(sc), key
        assert sc["cam"] in ("push", "pull", "pan-l", "pan-r", "fly"), key
        S = maps.Scene(sc, PROF, 3.0, None, 1)
        a = np.asarray(S.frame(0.0).convert("L"), np.float32)
        b = np.asarray(S.frame(1.8).convert("L"), np.float32)
        assert a.mean() > 25, (key, a.mean())
        assert np.abs(a - b).mean() > 1.0, key
        ev = {k for _, k in S.events}
        assert ev & {"m_draw", "m_pan"} and ev & {"m_ping", "m_thud"}, (key, ev)


@pytest.mark.parametrize("kind", B2.B2_KINDS)
def test_unknown_batch2_mode_raises(kind):
    sc = {"view": VIEW, kind: {"mode": "nope", "at": 0.0}}
    assert not BB.supported(sc)
    with pytest.raises(ValueError):
        maps.Scene(sc, PROF, 3.0, None, 1)


def test_pipe_stops_once_full():
    sc = {"view": VIEW, "pipe": {"at": 0.0, "full_at": 1.0}}
    S = maps.Scene(sc, PROF, 4.0, None, 1)
    k = S.ff
    assert k.mt(0.5) - k.mt(0.2) == pytest.approx(0.3)                  # flows in real time before it is full
    assert k.mt(2.9) - k.mt(2.6) < 0.01                                  # the oil stands still once the line is full
    assert any(kk == "m_thud" and abs(t - 1.0) < 1e-6 for t, kk in S.events)
