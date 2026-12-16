"""r5 abyss fixes: word-free card icons render visible ink; hold limits keep the subject on screen at the cut."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tools.factory import core, flat as F  # noqa: E402


def _frame(sc, t=3.0, d=3.6):
    prof = core.profile("abyssarchive")
    ctx = F.Ctx(prof, 7, 0, d)
    depth, seed, frame = F.SCENES[sc["kind"]](sc, ctx)
    im = F.frame_canvas(t, depth, seed)
    frame(t, im)
    return im.convert("RGB")


def test_icon_cards_draw_without_labels():
    for icons in (["hourglass", "pair", "count"], ["lamp", "ocean", "hourglass"]):
        sc = {"kind": "cards", "cards": [{"icon": i} for i in icons], "hl": 0}
        im = _frame(sc)
        base = F.frame_canvas(3.0, .3, 7).convert("RGB")
        diff = sum(1 for a, b in zip(im.resize((192, 108)).getdata(), base.resize((192, 108)).getdata())
                   if sum(abs(x - y) for x, y in zip(a, b)) > 60)
        assert diff > 300, icons


def test_hold_limits_keep_squid_bright():
    def red(im):
        return sum(1 for p in im.resize((192, 108)).getdata() if p[0] > 45 and p[0] > p[2] + 20)
    for key, val, act in (("fade_max", .55, "vanish"), ("sink_max", .55, "sink"), ("go_max", .55, "shy")):
        sc = {"kind": "encounter", "actors": ["squid"], "action": act, "depth": .8, "glow": True}
        end_old = red(_frame(sc, 3.55))
        end_new = red(_frame(dict(sc, **{key: val}), 3.55))
        assert end_new > end_old and end_new > 40, (act, end_old, end_new)
