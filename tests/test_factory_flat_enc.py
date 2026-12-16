"""engine batch 6 (tools/factory/flat_enc.py): the remaining encounter moves. Every such giant-squid shot is built (no fallback),
frames are lit and move, sounds exist in the flat sfx bank, unknown actions still fall back, and the water below the surface
is blended (K._tint's ImageDraw RGBA overwrote it: the floating squid vanished under a flat navy band)."""
from pathlib import Path

import yaml
from PIL import ImageChops, ImageStat

from tools.factory import flat as F
from tools.factory import flat_enc as ENC
from tools.factory.flat_kinds import supported
from tools.factory.plan_apply import flat_scene

PROF = {"accent": "#e8b04a"}
PLAN = Path(__file__).resolve().parents[1] / "factory" / "plans" / "abyssarchive" / "giant-squid.yaml"


def _frame(sc, t, d=3.4):
    ctx = F.Ctx(PROF, 3, 0, d)
    depth, seed, fr = F.SCENES[sc["kind"]](sc, ctx)
    im = F.backdrop(t, depth, seed).convert("RGBA")    # exactly what render_scene passes in
    fr(t, im)
    return im.convert("RGB"), ctx


def _enc_shots():
    plan = yaml.safe_load(PLAN.read_text(encoding="utf-8"))
    out = []
    for b in plan["beats"]:
        for s in b["shots"]:
            sc = dict(s["scene"])
            sc.setdefault("kind", s.get("kind"))
            if sc["kind"] == "encounter" and sc.get("action") in ENC.ACTIONS:
                out.append((s, sc))
    return out


def test_plan_encounter_shots_are_built():
    shots = _enc_shots()
    assert len(shots) >= 27
    for s, sc in shots:
        assert supported(sc), s["id"]
        _, fell = flat_scene(s, supported=supported)
        assert not fell, s["id"]


def test_each_shot_lit_moving_and_sounds_known():
    bank = set(F.SFX_MAP.values()) | {"impact"}
    for s, sc in _enc_shots():
        a, ctx = _frame(sc, .05)
        b, _ = _frame(sc, 2.2)
        for im in (a, b):
            lum = ImageStat.Stat(im.convert("L")).mean[0]
            assert lum > 18, (s["id"], lum)
        diff = ImageStat.Stat(ImageChops.difference(a, b).convert("L")).mean[0]
        assert diff > .3, (s["id"], diff)
        assert {n for _, n in ctx.events} <= bank, (s["id"], ctx.events)


def test_underwater_body_shows_through_the_surface():
    im, _ = _frame({"kind": "encounter", "action": "surface"}, 1.0, d=3.6)
    r, g, b = im.getpixel((int(F.W * .72), int(F.H * .62)))   # the squid's body just under the waterline: still red
    assert r > g + 30 and r > b + 30, (r, g, b)


def test_unknown_action_falls_back():
    assert not supported({"kind": "encounter", "action": "nope"})
