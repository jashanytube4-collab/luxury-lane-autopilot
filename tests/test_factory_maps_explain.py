"""maps_explain (Boardroom Wars explainers + documents): every pilot explainer/doc shot of panic-1907 builds, is lit and moves
from frame one, emits sounds and gets the shot's camera word; the stop_crash impact ring never punches a hole in the door
(an alpha-0 outline drawn on the same RGBA layer once replaced the door pixels); unknown names never silently swap."""
from pathlib import Path

import numpy as np
import pytest
import yaml

from tools.factory import maps, maps_explain as EX
from tools.factory.plan_apply import convert

PROF = {"accent": "#c9a227", "grade": ""}
PLAN = Path(__file__).resolve().parents[1] / "factory" / "plans" / "boardroomwars" / "panic-1907-morgan-library.yaml"


def _pilot_scenes():
    plan = yaml.safe_load(PLAN.read_text(encoding="utf-8"))
    plan["beats"] = plan["beats"][:9]
    beats, _, _ = convert(plan)
    return [sc for b in beats for sc in b["scene"] if sc.get("explainer") or sc.get("doc")]


def test_pilot_explainers_and_docs_render_lit_and_moving():
    scs = _pilot_scenes()
    assert len(scs) >= 4
    for sc in scs:
        assert EX.supported(sc), sc
        assert sc["cam"] in ("push", "pull", "pan-l", "pan-r", "fly")
        S = maps.Scene(sc, PROF, 3.4, None, 1)
        a = np.asarray(S.frame(0.0).convert("L"), np.float32)
        b = np.asarray(S.frame(2.0).convert("L"), np.float32)
        assert a.mean() > 30, (sc, a.mean())
        assert np.abs(a - b).mean() > 1.0, sc
        ev = {k for _, k in S.events}
        assert "m_thud" in ev and ("m_ping" in ev or "m_draw" in ev)


def test_stop_crash_door_stays_solid_after_impact():
    sc = {"view": {"lat": 40.7, "lon": -74.0, "span": 0.5}, "explainer": {"name": "stop_crash", "at": 0.0}, "cam": "push"}
    S = maps.Scene(sc, PROF, 3.4, None, 1)
    k = S.ff
    from PIL import Image
    lay = Image.new("RGBA", (EX.W, EX.H), (0, 0, 0, 0))
    k.draw_stop_crash(lay, 2.6)                     # ring alpha has reached 0 by now
    x0, y0, x1, y1 = (int(v) for v in k.door)
    alpha = np.asarray(lay.getchannel("A"))[y0 + 10:y1 - 10, x0 + 10:x1 - 10]
    assert alpha.min() > 200


def test_unknown_names_raise():
    sc = {"view": {"lat": 40.7, "lon": -74.0, "span": 0.5}, "explainer": {"name": "not_built"}}
    assert not EX.supported(sc)
    with pytest.raises(ValueError):
        maps.Scene(sc, PROF, 3.0, None, 1)
    sc = {"view": {"lat": 40.7, "lon": -74.0, "span": 0.5}, "doc": {"kind": "not_built"}}
    assert not EX.supported(sc)
    with pytest.raises(ValueError):
        maps.Scene(sc, PROF, 3.0, None, 1)
