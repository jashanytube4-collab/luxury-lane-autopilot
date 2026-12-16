"""engine batch 5 (tools/factory/flat_anat.py): anatomy parts. Every such giant-squid shot is built (no fallback), frames are lit
and move, sounds exist in the flat sfx bank, unknown parts still fall back, and translucent overlays blend instead of
overwriting the frame (ImageDraw RGBA on an RGBA frame replaces pixels: black wet sand, solid red border)."""
from pathlib import Path

import yaml
from PIL import ImageChops, ImageStat

from tools.factory import flat as F
from tools.factory import flat_anat as ANAT
from tools.factory.flat_kinds import supported
from tools.factory.plan_apply import flat_scene

PROF = {"accent": "#e8b04a"}
PLAN = Path(__file__).resolve().parents[1] / "factory" / "plans" / "abyssarchive" / "giant-squid.yaml"
DARK_BY_DESIGN = {"eye_dark", "eye_radar"}             # "almost totally dark": still lit, lower floor


def _frame(sc, t, d=3.4):
    ctx = F.Ctx(PROF, 3, 0, d)
    depth, seed, fr = F.SCENES[sc["kind"]](sc, ctx)
    im = F.backdrop(t, depth, seed)                    # exactly what render_scene passes in
    fr(t, im)
    return im.convert("RGB"), ctx


def _anat_shots():
    plan = yaml.safe_load(PLAN.read_text(encoding="utf-8"))
    out = []
    for b in plan["beats"]:
        for s in b["shots"]:
            sc = dict(s["scene"])
            sc.setdefault("kind", s.get("kind"))
            if sc["kind"] == "anatomy" and sc.get("part") in ANAT.PARTS:
                out.append((s, sc))
    return out


def test_plan_anatomy_shots_are_built():
    shots = _anat_shots()
    assert len(shots) >= 22
    for s, sc in shots:
        assert supported(sc), s["id"]
        _, fell = flat_scene(s, supported=supported)
        assert not fell, s["id"]


def test_each_shot_lit_moving_and_sounds_known():
    bank = set(F.SFX_MAP.values()) | {"impact"}
    for s, sc in _anat_shots():
        a, ctx = _frame(sc, .05)
        b, _ = _frame(sc, 2.2)
        floor = 12 if sc["part"] in DARK_BY_DESIGN else 20
        for im in (a, b):
            lum = ImageStat.Stat(im.convert("L")).mean[0]
            assert lum > floor, (s["id"], lum)
        diff = ImageStat.Stat(ImageChops.difference(a, b).convert("L")).mean[0]
        assert diff > .3, (s["id"], diff)                 # 40a moves only inside its x-ray porthole
        assert {n for _, n in ctx.events} <= bank, (s["id"], ctx.events)


def test_overlays_blend_not_overwrite():
    im, _ = _frame({"kind": "anatomy", "part": "beak"}, 2.0, d=3.6)
    r, g, b = im.getpixel((int(F.W * .2), int(F.H * .55)))   # wet sand: still sand-brown, not near-black
    assert r > 70 and r > b, (r, g, b)
    im, _ = _frame({"kind": "anatomy", "part": "too_big"}, 2.6, d=3.6)
    r, g, b = im.getpixel((4, F.H // 2))                      # alarm pulse at the edge: tinted, not solid red
    assert r < 200, (r, g, b)


def test_unknown_part_falls_back():
    assert not supported({"kind": "anatomy", "part": "nope"})
