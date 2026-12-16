"""maps_stage (Boardroom Wars period sets): every pilot stage shot of panic-1907 builds, is lit and moves from frame one, emits
sounds; flipped figures are true mirrors (the coat polygon once crossed itself into an hourglass); unknown sets never silently
swap; plan_apply hands the shot's camera word to the stage."""
from pathlib import Path

import numpy as np
import pytest
import yaml

from tools.factory import maps, maps_stage as ST
from tools.factory.plan_apply import convert

PROF = {"accent": "#c9a227", "grade": ""}
PLAN = Path(__file__).resolve().parents[1] / "factory" / "plans" / "boardroomwars" / "panic-1907-morgan-library.yaml"


def _pilot_stage_scenes():
    plan = yaml.safe_load(PLAN.read_text(encoding="utf-8"))
    plan["beats"] = plan["beats"][:9]
    beats, _, _ = convert(plan)
    return [sc for b in beats for sc in b["scene"] if sc.get("stage")]


def test_pilot_stage_shots_render_lit_and_moving():
    scs = _pilot_stage_scenes()
    assert len(scs) >= 7
    for sc in scs:
        assert ST.supported(sc), sc["stage"]["bg"]
        assert sc["cam"] in ("push", "pull", "pan-l", "pan-r", "fly")
        S = maps.Scene(sc, PROF, 3.2, None, 1)
        a = np.asarray(S.frame(0.0).convert("L"), np.float32)
        b = np.asarray(S.frame(2.0).convert("L"), np.float32)
        assert a.mean() > 40, (sc["stage"]["bg"], a.mean())
        assert np.abs(a - b).mean() > 1.0, sc["stage"]["bg"]
        assert {"m_thud", "m_pan"} <= {k for _, k in S.events}


def test_flipped_figure_is_a_mirror():
    areas = []
    for flip in (False, True):
        pen = ST.Pen()
        ST.figure(pen, 960, 900, 400, "stand", 0.0, flip, hat="top")
        areas.append(np.asarray(pen.image().getchannel("A"), np.float32).sum())
    assert abs(areas[0] - areas[1]) / areas[0] < 0.02


def test_unknown_set_raises():
    sc = {"view": {"lat": 40.7, "lon": -74.0, "span": 0.5}, "stage": {"bg": "boardroom_x", "figures": []}}
    assert not ST.supported(sc)
    with pytest.raises(ValueError):
        maps.Scene(sc, PROF, 3.0, None, 1)
