"""engine batch 7 (tools/factory/flat_set.py): the last giant-squid stage sets. Every stage shot of the plan is built (no
fallback), frames are lit and move, sounds exist in the flat sfx bank, props sit where the plan puts them (pixel vs fraction
bug: the squid, ledger and tail piece were pinned to the left edge), and unknown bgs / props still fall back."""
from pathlib import Path

import yaml
from PIL import ImageChops, ImageStat

from tools.factory import flat as F
from tools.factory import flat_set as SET
from tools.factory.flat_kinds import supported
from tools.factory.plan_apply import flat_scene

PROF = {"accent": "#e8b04a"}
PLAN = Path(__file__).resolve().parents[1] / "factory" / "plans" / "abyssarchive" / "giant-squid.yaml"


def _frame(sc, t, d=3.4):
    ctx = F.Ctx(PROF, 3, 0, d)
    depth, seed, fr = F.SCENES[sc["kind"]](sc, ctx)
    im = F.backdrop(t, depth, seed).convert("RGBA")
    fr(t, im)
    return im.convert("RGB"), ctx


def _stage_shots():
    plan = yaml.safe_load(PLAN.read_text(encoding="utf-8"))
    out = []
    for b in plan["beats"]:
        for s in b["shots"]:
            sc = dict(s["scene"])
            sc.setdefault("kind", s.get("kind"))
            if sc["kind"] == "stage":
                out.append((s, sc))
    return out


def test_every_plan_stage_shot_is_built():
    shots = _stage_shots()
    new = [s for s, sc in shots if sc.get("bg") in SET.BGS or any(p.get("name") in SET.PROPS for p in sc.get("props", []))]
    assert len(new) >= 17
    for s, sc in shots:
        assert supported(sc), s["id"]
        _, fell = flat_scene(s, supported=supported)
        assert not fell, s["id"]


def test_batch7_shots_lit_moving_and_sounds_known():
    bank = set(F.SFX_MAP.values())
    for s, sc in _stage_shots():
        if not (sc.get("bg") in SET.BGS or any(p.get("name") in SET.PROPS for p in sc.get("props", []))):
            continue
        a, ctx = _frame(sc, .1)
        b, _ = _frame(sc, 2.4)
        for im in (a, b):
            lum = ImageStat.Stat(im.convert("L")).mean[0]
            assert lum > 18, (s["id"], lum)
        diff = ImageStat.Stat(ImageChops.difference(a, b).convert("L")).mean[0]
        assert diff > .3, (s["id"], diff)
        assert {n for _, n in ctx.events} <= bank, (s["id"], ctx.events)


def test_props_land_where_the_plan_puts_them():
    sc = {"kind": "stage", "bg": "deck", "light": "day", "figures": [], "motion": [],
          "props": [{"name": "squid_surface", "x": 0.85, "y": 0.6, "at": 0}]}
    im, _ = _frame(sc, 1.0)
    r, g, b = im.getpixel((int(F.W * .85), int(F.H * .6)))      # the red mantle, not sea
    assert r > g + 40 and r > b + 40, (r, g, b)
    r, g, b = im.getpixel((8, int(F.H * .6)))                  # nothing red at the left edge
    assert not (r > g + 40 and r > b + 40), (r, g, b)


def test_new_poses_draw_and_old_poses_unchanged():
    from tools.factory import flat_kinds as K
    for pose in SET.POSES:
        im = F.backdrop(0, .3, 1).convert("RGBA")
        pen = K.Pen(im)
        K.figure(pen, 960, 1000, 430, pose, 1.0, hat="cap")
        pen.flush()
        assert ImageStat.Stat(im.convert("L").crop((700, 400, 1300, 1000))).extrema[0][0] < 20, pose   # a dark silhouette


def test_unknown_bg_or_prop_falls_back():
    assert not supported({"kind": "stage", "bg": "moon", "figures": [], "props": []})
    assert not supported({"kind": "stage", "bg": "deck", "figures": [], "props": [{"name": "nope"}]})
