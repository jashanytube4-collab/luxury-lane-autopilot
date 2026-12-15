"""engine batch 3 (tools/factory/flat_sea.py): encounter face/fight/shy + the glow kind. Every such giant-squid shot is built
(no fallback), frames clear the dark-frame gate before grading, they move, sounds exist in the flat sfx bank, and the old
encounter actions still render through flat_kinds unchanged."""
from pathlib import Path

import yaml
from PIL import ImageChops, ImageStat

from tools.factory import flat as F
from tools.factory import flat_sea as SEA
from tools.factory.flat_kinds import supported

PROF = {"accent": "#e8b04a"}
PLAN = Path(__file__).resolve().parents[1] / "factory" / "plans" / "abyssarchive" / "giant-squid.yaml"


def _frame(sc, t, d=3.0):
    ctx = F.Ctx(PROF, 3, 0, d)
    depth, seed, fr = F.SCENES[sc["kind"]](sc, ctx)
    im = F.backdrop(t, depth, seed).convert("RGBA")
    fr(t, im)
    return im.convert("RGB"), ctx


def _sea_shots():
    plan = yaml.safe_load(PLAN.read_text(encoding="utf-8"))
    out = []
    for b in plan["beats"]:
        for s in b["shots"]:
            sc = dict(s["scene"])
            sc.setdefault("kind", s.get("kind"))
            if sc["kind"] == "glow" or sc["kind"] == "encounter" and sc.get("action") in SEA.ACTIONS:
                out.append((s["id"], sc))
    return out


def test_plan_sea_shots_are_built():
    shots = _sea_shots()
    assert len(shots) >= 11
    assert all(supported(sc) for _, sc in shots)


def test_each_variant_lit_moving_and_sounds_known():
    variants = [
        {"kind": "encounter", "action": "face", "glow": True, "types": ["xray"]},
        {"kind": "encounter", "action": "face", "glow": True, "types": ["eye_open"]},
        {"kind": "encounter", "action": "face", "glow": True, "types": ["shimmer"]},
        {"kind": "encounter", "action": "fight", "types": ["fight"]},
        {"kind": "encounter", "action": "fight", "types": ["silhouette", "flashes"]},
        {"kind": "encounter", "action": "shy", "glow": True},
        {"kind": "encounter", "action": "shy", "light_from": "top", "glow": True},
        {"kind": "glow", "actor": "sperm_whale", "trail": True, "flashes": 60},
        {"kind": "glow", "actor": "sperm_whale", "trail": True, "pov": True},
        {"kind": "glow", "what": "alarm"},
        {"kind": "glow", "flashes": 50},
    ]
    bank = set(F.SFX_MAP.values()) | {"impact"}
    for sc in variants:
        a, ctx = _frame(sc, .2)
        b, _ = _frame(sc, 2.2)
        lum = ImageStat.Stat(b.convert("L")).mean[0]
        assert lum > 24, (sc, lum)                      # graded YAVG gate is 22; grading darkens ~2-4
        diff = ImageStat.Stat(ImageChops.difference(a, b).convert("L")).mean[0]
        assert diff > 1.0, (sc, diff)
        assert {n for _, n in ctx.events} <= bank, (sc, ctx.events)


def test_old_encounter_actions_still_route_to_flat_kinds():
    for act in ("approach", "island", "drag"):
        im, _ = _frame({"kind": "encounter", "action": act}, 1.0)
        assert ImageStat.Stat(im.convert("L")).mean[0] > 20


def test_soft_glow_has_no_square_edge():
    from PIL import Image
    im = Image.new("RGBA", (400, 400), (0, 0, 0, 255))
    SEA.soft_glow(im, 200, 200, 60, (150, 214, 236), 1.0)
    px = im.convert("L")
    assert px.getpixel((200 - 175, 200 - 175)) == 0     # corner of the 6r box stays untouched
    assert px.getpixel((200, 200)) > 80
