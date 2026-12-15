"""engine batch 4 (tools/factory/flat_info.py): split / icon / timeline. Every such giant-squid shot is built (no fallback),
frames are lit and move, sounds exist in the flat sfx bank, unknown variants still fall back, and the frame renders onto the
RGB backdrop render_scene passes in."""
from pathlib import Path

import yaml
from PIL import ImageChops, ImageStat

from tools.factory import flat as F
from tools.factory import flat_info as INFO
from tools.factory.flat_kinds import supported
from tools.factory.plan_apply import flat_scene

PROF = {"accent": "#e8b04a"}
PLAN = Path(__file__).resolve().parents[1] / "factory" / "plans" / "abyssarchive" / "giant-squid.yaml"


def _frame(sc, t, d=3.4):
    ctx = F.Ctx(PROF, 3, 0, d)
    depth, seed, fr = F.SCENES[sc["kind"]](sc, ctx)
    im = F.backdrop(t, depth, seed)                    # RGB, exactly like render_scene
    fr(t, im)
    return im.convert("RGB"), ctx


def _info_shots():
    plan = yaml.safe_load(PLAN.read_text(encoding="utf-8"))
    out = []
    for b in plan["beats"]:
        for s in b["shots"]:
            sc = dict(s["scene"])
            sc.setdefault("kind", s.get("kind"))
            if sc["kind"] in ("split", "icon", "timeline"):
                out.append((s, sc))
    return out


def test_plan_info_shots_are_built():
    shots = _info_shots()
    assert len(shots) >= 13
    for s, sc in shots:
        assert supported(sc), s["id"]
        _, fell = flat_scene(s, supported=supported)
        assert not fell, s["id"]


def test_each_shot_lit_moving_and_sounds_known():
    bank = set(F.SFX_MAP.values()) | {"impact"}
    for s, sc in _info_shots():
        a, ctx = _frame(sc, .1)
        b, _ = _frame(sc, 2.2)
        for im in (a, b):
            lum = ImageStat.Stat(im.convert("L")).mean[0]
            assert lum > 24, (s["id"], lum)
        diff = ImageStat.Stat(ImageChops.difference(a, b).convert("L")).mean[0]
        assert diff > 1.0, (s["id"], diff)
        assert {n for _, n in ctx.events} <= bank, (s["id"], ctx.events)


def test_unknown_variants_fall_back():
    assert not supported({"kind": "split", "mode": "nope"})
    assert not supported({"kind": "icon", "icon": "nope"})
    assert not supported({"kind": "timeline"})
    assert INFO.supported({"kind": "timeline", "marks": [{"y": 1900}]})
