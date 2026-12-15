"""stage bg `lab` (tools/factory/flat_lab.py): every lab shot of the giant-squid plan is built, frames are lit, props move,
prop sounds exist in the flat sfx bank, and the balance squid lands after the three men."""
from pathlib import Path

import yaml

from tools.factory import flat as F
from tools.factory import flat_lab as LAB
from tools.factory.flat_kinds import supported

PROF = {"accent": "#e8b04a"}
PLAN = Path(__file__).resolve().parents[1] / "factory" / "plans" / "abyssarchive" / "giant-squid.yaml"


def _frame(sc, t, d=3.0):
    ctx = F.Ctx(PROF, 1, 0, d)
    depth, seed, fr = F.SCENES["stage"](sc, ctx)
    im = F.backdrop(t, depth, seed).convert("RGBA")
    fr(t, im)
    return im.convert("RGB"), ctx


def _lab_shots():
    plan = yaml.safe_load(PLAN.read_text(encoding="utf-8"))
    return [dict(s["scene"], kind="stage") for b in plan["beats"] for s in b["shots"]
            if s.get("kind") == "stage" and s["scene"].get("bg") == "lab"]


def test_plan_lab_shots_are_built():
    shots = _lab_shots()
    assert len(shots) >= 9
    assert all(supported(sc) for sc in shots)


def test_lab_frames_lit_and_moving():
    from PIL import ImageChops, ImageStat
    sc = {"kind": "stage", "bg": "lab", "light": "lamp", "figures": [{"pose": "stand_f", "x": .25}],
          "props": [{"name": "whiteboard", "x": .62, "y": .4}, {"name": "chain_drawing", "x": .62, "y": .4, "at": .3, "anim": "draw"}],
          "motion": ["lamp"]}
    a, _ = _frame(sc, .1)
    b, _ = _frame(sc, 2.6)
    assert ImageStat.Stat(a.convert("L")).mean[0] > 30                      # never a dark/black set
    assert ImageChops.difference(a, b).getbbox() is not None                # the drawing builds over time


def test_lab_prop_sounds_in_bank():
    names = {ev for p in LAB.PROPS for ev in [LAB.EV.get(p)] if ev}
    assert names <= set(F.SFX_MAP.values()) | {"impact"}


def test_balance_men_then_squid():
    sc = {"kind": "stage", "bg": "lab", "light": "lamp", "figures": [], "props": [{"name": "balance", "x": .5, "y": .6, "at": 0}]}
    _, ctx = _frame(sc, 0.0, 3.6)
    hits = sorted(t for t, e in ctx.events if e == "impact")
    assert len(hits) == 2 and hits[1] > hits[0] + 1                           # men land first, the squid slams down later
