"""Stage kind for the maps engine (Boardroom Wars, 2026-12-16, Opus director): flat period sets in the channel palette with
silhouette men in frock coats and hats, props that act, layered background motion and a camera move with parallax.

  stage: {bg, light: lamp|night|day|dawn, figures: [{pose, x, flip, name}], props: [{name, x, y, anim, at}],
          motion: [...], label, at}
  scene key `cam` (plan_apply copies the shot's cam word): push | pull | pan-l | pan-r | fly.

Sets built (pilot beats 0-8): library_hall, study, door, capitol, office, curb. An unknown bg raises, so a set is never
silently swapped (render the pack with plan_apply --without stage until it is built).
Poses: stand pace walk argue lean point cards sit read shout hands_up hand_key (one limb or the torso always moves).
Props: clock painting door key lock gavel ticker certificates arrow_up cards.
Motion: lamp_flicker smoke dawn crowd fly (walk / pace / ticker / cards / lock are carried by poses and props).
Every frame is lit from frame one (warm lamp pools / day sky) so the channel grade never drops it under shot_ok's floor;
text = the plan's label pill (top-left, unspoken info only) and name chips under named figures - nothing that repeats the voice.
"""
import math

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from .maps_ff import H, W, Kind, stage_pool
from .tech import ease, mix, out_back, prog

UMB0, UMB1 = (28, 22, 16), (46, 36, 24)
GOLD, GOLD_D = (201, 162, 39), (138, 106, 34)
CRIM = (139, 26, 26)
IVORY = (236, 228, 210)
MUTED = (150, 138, 120)
SIL = (17, 12, 9)
RIM = (176, 128, 58)
WARM = (255, 196, 120)
BGS = ("library_hall", "study", "door", "capitol", "office", "curb")
POSES = ("stand", "pace", "walk", "argue", "lean", "point", "cards", "sit", "read", "shout", "hands_up", "hand_key")
PROPS = ("clock", "painting", "door", "key", "lock", "gavel", "ticker", "certificates", "arrow_up", "cards")
BACK = ("clock", "painting", "door")
OUTDOOR = ("capitol", "curb", "door")
# floor line (fraction of H) and figure height (fraction of H) per set
GEOM = {"library_hall": (.9, .31), "study": (.9, .5), "door": (1.06, .84), "capitol": (.88, .27), "office": (.92, .44),
        "curb": (.92, .36)}
_C = {}


def supported(sc):
    st = sc.get("stage") or {}
    return st.get("bg") in BGS and all(p.get("name") in PROPS for p in st.get("props", [])) and \
        all(f.get("pose", "stand") in POSES for f in st.get("figures", []))


def make(scene, k):
    return Stage(scene, scene.sc[k])


# ----------------------------------------------------------------------------- drawing helpers
class Pen:
    """2x supersampled RGBA layer (anti-aliased shapes), blended onto the target with alpha (never overwrites pixels)."""

    def __init__(self, w=W, h=H):
        self.w, self.h = w, h
        self.lay = Image.new("RGBA", (w * 2, h * 2), (0, 0, 0, 0))
        self.d = ImageDraw.Draw(self.lay)

    @staticmethod
    def _c(col, a=255):
        return tuple(int(v) for v in col[:3]) + ((int(col[3]),) if len(col) > 3 else (int(a),))

    def poly(self, pts, fill, a=255):
        if len(pts) >= 3:
            self.d.polygon([(x * 2, y * 2) for x, y in pts], fill=self._c(fill, a))

    def line(self, pts, fill, width, a=255):
        if len(pts) >= 2:
            self.d.line([(x * 2, y * 2) for x, y in pts], fill=self._c(fill, a), width=max(int(width * 2), 1), joint="curve")

    def ell(self, cx, cy, rx, ry=None, fill=None, outline=None, width=1, a=255):
        ry = rx if ry is None else ry
        if rx <= 0 or ry <= 0:
            return
        self.d.ellipse((2 * (cx - rx), 2 * (cy - ry), 2 * (cx + rx), 2 * (cy + ry)), fill=self._c(fill, a) if fill else None,
                       outline=self._c(outline, a) if outline else None, width=max(int(width * 2), 1))

    def rect(self, x0, y0, x1, y1, fill=None, outline=None, width=1, a=255):
        x0, x1 = min(x0, x1), max(x0, x1)
        y0, y1 = min(y0, y1), max(y0, y1)
        self.d.rectangle((2 * x0, 2 * y0, 2 * x1, 2 * y1), fill=self._c(fill, a) if fill else None,
                         outline=self._c(outline, a) if outline else None, width=max(int(width * 2), 1))

    def arc(self, cx, cy, r, a0, a1, fill, width, a=255):
        self.d.arc((2 * (cx - r), 2 * (cy - r), 2 * (cx + r), 2 * (cy + r)), a0, a1, fill=self._c(fill, a), width=max(int(width * 2), 1))

    def image(self):
        return self.lay.convert("RGBa").reduce(2).convert("RGBA")


def vgrad(top, bot, w=W, h=H):
    yy = np.linspace(0, 1, h, dtype=np.float32)[:, None, None]
    a = np.array(top, np.float32) * (1 - yy) + np.array(bot, np.float32) * yy
    return np.broadcast_to(a, (h, w, 3)).copy()


def finish(arr, seed=3, vig=.34):
    """paper grain + soft vignette on a float RGB array -> RGBA image."""
    rng = np.random.default_rng(seed)
    g = rng.normal(0, 1, (H // 2, W // 2)).astype(np.float32)
    g = np.asarray(Image.fromarray(((g + 4) * 30).clip(0, 255).astype(np.uint8)).resize((W, H), Image.BILINEAR), np.float32) / 30 - 4
    arr = arr + g[:, :, None] * 3.2
    xx = np.linspace(-1, 1, W, dtype=np.float32)[None, :]
    yv = np.linspace(-1, 1, H, dtype=np.float32)[:, None]
    arr = arr * np.clip(1 - vig * (xx ** 2 + yv ** 2), .5, 1)[:, :, None]
    return Image.fromarray(arr.clip(0, 255).astype(np.uint8)).convert("RGBA")


def dirv(theta, s):
    r = math.radians(theta)
    return s * math.sin(r), math.cos(r)


def glow(im, cx, cy, rx, ry, col=WARM, a=80):
    im.alpha_composite(stage_pool(cx, cy, rx, ry, int(max(0, min(a, 255))), col))


# ----------------------------------------------------------------------------- figures
def figure(pen, x, fy, h, pose, t, flip=False, k=0.0, hat="top", broad=1.0, col=SIL, target=None, seated=False, stride=0.0,
           cigar=False, paper=True):
    """one period silhouette (frock coat with tails, white shirt front, hat). Returns key points (head, hand, mouth)."""
    s = -1 if flip else 1
    w8 = math.sin(t * 2.6 + k)
    bob = math.sin(t * 2.1 + k) * h * .006
    lean = {"lean": -.05, "shout": -.02}.get(pose, 0.0) * h * s
    if pose in ("walk", "pace"):
        bob -= abs(math.sin(stride)) * h * .012
    if seated:
        hip = (x, fy - .3 * h + bob)
        sh = (x + s * .02 * h + lean, hip[1] - .32 * h)
    else:
        hip = (x, fy - .46 * h + bob)
        sh = (x + s * .012 * h + lean, fy - .775 * h + bob)
    tilt = -.02 * h if pose == "shout" else 0.0
    nod = .008 * h * math.sin(t * 6 + k) if pose == "argue" else 0.0
    head = (sh[0] + s * .018 * h + lean * .3, sh[1] - .11 * h + tilt * .3 + nod)
    lw = .072 * h
    # legs
    if seated:
        kn = (x + s * .2 * h, hip[1] + .01 * h)
        for o in (-.012, .014):
            pen.line([(hip[0], hip[1] + o * h), (kn[0], kn[1] + o * h), (kn[0] + s * .02 * h, fy)], col, lw)
        pen.ell(kn[0] + s * .06 * h, fy - .012 * h, .05 * h, .022 * h, fill=col)
    else:
        if pose in ("walk", "pace"):
            a = math.sin(stride) * .11 * h
            feet = [(x + a, fy), (x - a, fy)]
        else:
            st = math.sin(t * 1.3 + k) * .005 * h
            feet = [(x - .05 * h + st, fy), (x + .055 * h - st, fy)]
        for fx, fyy in feet:
            kn = ((hip[0] + fx) / 2 + s * .015 * h, (hip[1] + fyy) / 2)
            pen.line([hip, kn, (fx, fyy - .01 * h)], col, lw)
            pen.ell(fx + s * .022 * h, fyy - .012 * h, .048 * h, .021 * h, fill=col)
    # frock coat: shoulders -> waist -> tails (longer at the back)
    bw = .085 * h * broad
    belly = .02 * h * (broad - 1) * 3
    coat = [(sh[0] - bw, sh[1] - .005 * h), (sh[0] + bw, sh[1] - .005 * h),
            (hip[0] + s * (.08 * h * broad + belly), hip[1] - .02 * h),
            (hip[0] + s * .075 * h, hip[1] + (.06 if seated else .12) * h),
            (hip[0] - s * .1 * h, hip[1] + (.1 if seated else .23) * h + .01 * h * math.sin(stride if stride else t + k)),
            (hip[0] - s * .085 * h * broad, hip[1] - .02 * h)]
    if s < 0:
        coat = [coat[0], coat[1], coat[5], coat[4], coat[3], coat[2]]
    pen.poly(coat, col)
    # shirt front + collar (the one light detail that makes them people, not blobs)
    nx = sh[0] + s * .045 * h
    pen.poly([(nx - .018 * h, sh[1] - .004 * h), (nx + .018 * h, sh[1] - .004 * h), (nx + s * .006 * h, sh[1] + .1 * h)], (206, 196, 176))
    pen.line([(nx + s * .006 * h, sh[1] + .005 * h), (nx + s * .006 * h, sh[1] + .07 * h)], (40, 24, 20), .012 * h)
    # head + neck + nose
    pen.line([(sh[0] + s * .01 * h, sh[1]), (head[0], head[1] + .04 * h)], col, .05 * h)
    pen.ell(head[0], head[1], .066 * h, .072 * h, fill=col)
    nb = .018 * h * (1.5 if broad > 1.1 else 1.0)
    pen.poly([(head[0] + s * .055 * h, head[1] - .02 * h), (head[0] + s * (.066 * h + nb), head[1] + .012 * h),
              (head[0] + s * .056 * h, head[1] + .022 * h)], col)
    if broad > 1.1:                                                         # Morgan's moustache
        pen.poly([(head[0] + s * .03 * h, head[1] + .03 * h), (head[0] + s * .078 * h, head[1] + .028 * h),
                  (head[0] + s * .07 * h, head[1] + .046 * h), (head[0] + s * .03 * h, head[1] + .045 * h)], col)
    mouth = (head[0] + s * .07 * h, head[1] + .04 * h)
    if hat == "top":
        pen.poly([(head[0] - .056 * h, head[1] - .045 * h), (head[0] + .056 * h, head[1] - .045 * h),
                  (head[0] + .052 * h, head[1] - .175 * h), (head[0] - .052 * h, head[1] - .175 * h)], col)
        pen.poly([(head[0] - .095 * h, head[1] - .04 * h), (head[0] + .095 * h, head[1] - .04 * h),
                  (head[0] + .09 * h, head[1] - .062 * h), (head[0] - .09 * h, head[1] - .062 * h)], col)
        pen.line([(head[0] - .053 * h, head[1] - .075 * h), (head[0] + .053 * h, head[1] - .075 * h)], (70, 50, 30), .012 * h)
    elif hat == "hair":
        pen.ell(head[0] - s * .012 * h, head[1] - .03 * h, .064 * h, .05 * h, fill=col)
    elif hat == "beard":
        pen.ell(head[0] - s * .012 * h, head[1] - .03 * h, .062 * h, .048 * h, fill=col)
        pen.poly([(head[0] - s * .02 * h, head[1] + .03 * h), (head[0] + s * .07 * h, head[1] + .045 * h),
                  (head[0] + s * .04 * h, head[1] + .11 * h), (head[0] - s * .01 * h, head[1] + .08 * h)], col)
    elif hat == "bowler":
        pen.ell(head[0], head[1] - .06 * h, .066 * h, .06 * h, fill=col)
        pen.ell(head[0], head[1] - .04 * h, .095 * h, .016 * h, fill=col)
    # arms (upper angle from straight down toward the facing side, forearm bend)
    if pose in ("walk", "pace"):
        sw = math.sin(stride) * 26
        front, back = (18 + sw, 10), (18 - sw, 10)
    elif pose == "argue":
        front, back = (72 + 34 * max(0.0, w8), -24 + 40 * max(0.0, math.sin(t * 2.6 + k + .7))), (14, 30)
    elif pose == "point":
        front, back = (92 + 5 * math.sin(t * 2 + k), -2), (-4, 6)
    elif pose == "lean":
        front, back = (26, 92), (20, 100)
    elif pose == "shout":
        front, back = (128 + 18 * math.sin(t * 7 + k), 30), (30, 64)
    elif pose == "hands_up":
        front, back = (132 + 10 * math.sin(t * 5 + k), 26), (118 + 10 * math.sin(t * 5 + k + 1.3), 34)
    elif pose == "read":
        front, back = (20 + 3 * w8, 110), (14, 118)                             # paper held at chest height
    elif pose == "cards":
        c = .5 + .5 * math.sin(t * 2.4 + k)
        front, back = (50 + 22 * c, 34 - 14 * c), (30, 62)                     # one hand deals, the other rests on the table
    elif pose == "sit":
        front, back = (40, 42), (34, 46)
    elif pose == "hand_key" and target is not None:
        vx, vy = target[0] - sh[0], target[1] - sh[1]
        ang = math.degrees(math.atan2(s * vx, vy))
        front, back = (ang, 0.0), (-4 + 2 * w8, 8)
    else:                                                                   # stand
        front, back = (10 + 3 * w8, 6), (-6, 4)
    hand = sh
    for (a, b), wd, c2 in ((back, .05, mix(col, (0, 0, 0), .2)), (front, .055, col)):
        ux, uy = dirv(a, s)
        el = (sh[0] + ux * .26 * h, sh[1] + uy * .26 * h)
        fx, fy_ = dirv(a + b, s)
        hd = (el[0] + fx * .24 * h, el[1] + fy_ * .24 * h)
        if pose == "hand_key" and (a, b) == front and target is not None:
            hd = target if math.hypot(target[0] - sh[0], target[1] - sh[1]) < .5 * h else hd
            el = ((sh[0] + hd[0]) / 2, (sh[1] + hd[1]) / 2 + .02 * h)
        pen.line([sh, el, hd], c2, wd * h)
        pen.ell(hd[0], hd[1], .028 * h, fill=c2)
        if (a, b) == front:
            hand = hd
    if pose == "read" and paper:
        px, py = hand
        pen.poly([(px - s * .02 * h, py - .14 * h), (px + s * .13 * h, py - .12 * h), (px + s * .12 * h, py + .04 * h),
                  (px - s * .025 * h, py + .02 * h)], (214, 202, 170))
        for i in range(5):
            yy = py - .11 * h + i * .028 * h
            pen.line([(px + s * .005 * h, yy), (px + s * .1 * h, yy + .004 * h)], (120, 104, 80), .006 * h)
    if cigar:
        tip = (mouth[0] + s * .07 * h, mouth[1] + .006 * h)
        pen.line([mouth, tip], (90, 64, 40), .016 * h)
        pen.ell(tip[0], tip[1], .01 * h, fill=(255, 120, 40))
        mouth = tip
    return {"head": head, "hand": hand, "mouth": mouth, "hip": hip}


# ----------------------------------------------------------------------------- sets (static, cached)
def _books(pen, x0, x1, y0, y1, seed):
    rng = np.random.default_rng(seed)
    cols = [(112, 40, 30), (74, 52, 30), (126, 94, 44), (62, 72, 52), (96, 34, 28), (88, 70, 46), (140, 110, 60)]
    x = x0
    while x < x1:
        bw = float(rng.uniform(9, 20))
        top = y0 + float(rng.uniform(0, (y1 - y0) * .16))
        c = cols[int(rng.integers(len(cols)))]
        pen.rect(x, top, min(x + bw - 2, x1), y1, fill=c)
        pen.rect(x + 2, top + (y1 - top) * .18, min(x + bw - 4, x1), top + (y1 - top) * .2, fill=GOLD_D)
        pen.rect(x + 2, top + (y1 - top) * .78, min(x + bw - 4, x1), top + (y1 - top) * .8, fill=GOLD_D)
        x += bw


def set_library_hall():
    arr = vgrad((52, 38, 24), (96, 72, 44))
    im = finish(arr, 11)
    p = Pen()
    tiers = ((.06, .27), (.33, .55), (.61, .79))
    for ti, (a, b) in enumerate(tiers):
        p.rect(0, a * H - 10, W, b * H + 8, fill=(46, 32, 20))
        for sx in range(0, W, 240):
            _books(p, sx + 14, sx + 226, a * H, b * H, 100 + ti * 17 + sx)
            p.rect(sx, a * H - 10, sx + 12, b * H + 8, fill=(64, 46, 28))
        if ti < 2:                                                          # gallery balcony: gold rail + balusters
            ry = b * H + 14
            p.rect(0, ry, W, ry + 10, fill=(70, 50, 28))
            p.line([(0, ry), (W, ry)], GOLD, 4)
            for bx in range(8, W, 26):
                p.line([(bx, ry + 10), (bx, ry + 38)], GOLD_D, 4)
            p.line([(0, ry + 40), (W, ry + 40)], GOLD_D, 5)
    for cx in (.08, .92):                                                   # marble pilasters
        x0, x1 = cx * W - 46, cx * W + 46
        p.rect(x0, 0, x1, .84 * H, fill=(150, 132, 104))
        p.rect(x0 + 10, 0, x0 + 18, .84 * H, fill=(176, 160, 130))
        p.rect(x1 - 18, 0, x1 - 8, .84 * H, fill=(118, 102, 78))
        p.rect(x0 - 12, .8 * H, x1 + 12, .85 * H, fill=(128, 110, 84))
        p.rect(x0 - 10, .02 * H, x1 + 10, .06 * H, fill=GOLD_D)
    p.rect(0, .84 * H, W, H, fill=(58, 22, 18))                            # rug with a gold border
    p.rect(0, .855 * H, W, .862 * H, fill=GOLD_D)
    for i in range(14):
        p.ell(i * 150 + 40, .93 * H, 34, 9, fill=(80, 30, 22))
    im.alpha_composite(p.image())
    return im


def set_study():
    arr = vgrad((70, 18, 16), (110, 30, 24))
    rng = np.random.default_rng(5)
    yy, xx = np.mgrid[0:H, 0:W]
    dam = ((np.sin(xx / 22.0) * np.sin(yy / 22.0)) > .55).astype(np.float32)          # red silk damask pattern
    arr = arr + dam[:, :, None] * np.array((14, 5, 4), np.float32)
    im = finish(arr + rng.normal(0, 1.2, (1, 1, 3)), 12)
    p = Pen()
    p.rect(0, 0, W, .07 * H, fill=(46, 30, 18))                            # carved ceiling beam
    for bx in range(0, W, 120):
        p.rect(bx + 10, .015 * H, bx + 110, .055 * H, fill=(70, 48, 26), outline=GOLD_D, width=2)
    p.rect(0, .64 * H, W, .86 * H, fill=(54, 34, 20))                     # wainscot
    for bx in range(30, W, 210):
        p.rect(bx, .67 * H, bx + 180, .83 * H, outline=(86, 60, 34), width=4)
    p.line([(0, .64 * H), (W, .64 * H)], GOLD_D, 6)
    p.rect(.8 * W, .3 * H, .97 * W, .86 * H, fill=(96, 84, 66))           # fireplace + fire glow
    p.rect(.83 * W, .5 * H, .94 * W, .86 * H, fill=(26, 16, 10))
    p.rect(.79 * W, .28 * H, .98 * W, .31 * H, fill=(120, 106, 82))
    p.rect(0, .86 * H, W, H, fill=(40, 24, 16))
    im.alpha_composite(p.image())
    return im


def set_door():
    arr = vgrad((22, 24, 30), (44, 40, 38))
    im = finish(arr, 13, .4)
    p = Pen()
    p.rect(.18 * W, 0, .82 * W, H, fill=(84, 78, 68))                      # stone surround
    for yy in range(0, H, 90):
        p.line([(.18 * W, yy), (.82 * W, yy)], (66, 60, 52), 3)
    p.ell(.5 * W, .12 * H, .26 * W, .2 * H, fill=(62, 58, 52))             # arch
    p.rect(.27 * W, .12 * H, .73 * W, H, fill=(62, 58, 52))
    for i, (x0, x1) in enumerate(((.285 * W, .497 * W), (.503 * W, .715 * W))):     # two bronze leaves
        p.rect(x0, .14 * H, x1, H, fill=(104, 74, 38))
        p.rect(x0 + 6, .14 * H, x0 + 16, H, fill=(146, 108, 56))
        for r, (a, b) in enumerate(((.2, .42), (.46, .7), (.74, .97))):
            p.rect(x0 + 30, a * H, x1 - 30, b * H, outline=(150, 112, 58), width=6, fill=(92, 64, 32))
            p.ell((x0 + x1) / 2, (a + b) / 2 * H, 34, 34, outline=(150, 112, 58), width=5)
            p.ell((x0 + x1) / 2, (a + b) / 2 * H, 12, 12, fill=(160, 120, 62))
    p.line([(.5 * W, .14 * H), (.5 * W, H)], (40, 28, 14), 8)
    im.alpha_composite(p.image())
    return im


def set_capitol(light="day"):
    arr = vgrad((124, 100, 68), (196, 168, 118))
    im = finish(arr, 14, .3)
    p = Pen()
    dome = (96, 78, 56)
    cx = .5 * W
    p.rect(.12 * W, .44 * H, .88 * W, .62 * H, fill=dome)                  # wings
    for i in range(30):
        x = .14 * W + i * (.72 * W / 29)
        p.rect(x - 5, .46 * H, x + 5, .6 * H, fill=(118, 98, 72))
    p.rect(.38 * W, .36 * H, .62 * W, .45 * H, fill=dome)                   # drum + colonnade
    for i in range(13):
        x = .39 * W + i * (.22 * W / 12)
        p.rect(x - 5, .3 * H, x + 5, .37 * H, fill=(118, 98, 72))
    p.rect(.4 * W, .28 * H, .6 * W, .31 * H, fill=dome)
    p.ell(cx, .29 * H, .1 * W, .17 * H, fill=dome)
    p.rect(.4 * W, .29 * H, .6 * W, .32 * H, fill=dome)
    p.rect(cx - 14, .06 * H, cx + 14, .13 * H, fill=dome)                   # lantern + statue
    p.ell(cx, .05 * H, 10, 16, fill=dome)
    p.poly([(.36 * W, .44 * H), (.64 * W, .44 * H), (cx, .38 * H)], (104, 86, 62))
    for i in range(9):                                                      # steps
        y = .62 * H + i * .04 * H
        p.rect(0, y, W, y + .04 * H, fill=mix((150, 128, 96), (112, 92, 66), i / 8))
        p.line([(0, y), (W, y)], (176, 156, 120), 3)
    im.alpha_composite(p.image())
    return im


def set_office():
    arr = vgrad((58, 42, 28), (88, 66, 42))
    im = finish(arr, 15)
    p = Pen()
    for bx in range(0, W, 160):                                            # panelling
        p.rect(bx + 12, .08 * H, bx + 148, .6 * H, outline=(104, 78, 48), width=4)
    p.rect(.06 * W, .12 * H, .3 * W, .5 * H, fill=(150, 136, 106))         # window, day sky + skyline
    p.rect(.06 * W, .38 * H, .3 * W, .5 * H, fill=(108, 96, 76))
    rng = np.random.default_rng(8)
    x = .06 * W
    while x < .3 * W - 10:
        bw = float(rng.uniform(26, 60))
        top = float(rng.uniform(.2, .36)) * H
        p.rect(x, top, min(x + bw, .3 * W), .5 * H, fill=(92, 80, 62))
        x += bw + 4
    p.rect(.06 * W, .12 * H, .3 * W, .5 * H, outline=(40, 28, 16), width=12)
    p.line([(.18 * W, .12 * H), (.18 * W, .5 * H)], (40, 28, 16), 8)
    p.rect(.66 * W, .12 * H, .94 * W, .46 * H, fill=(176, 158, 120), outline=GOLD_D, width=8)     # wall map of the US
    for poly in us_outline((.68 * W, .15 * H, .92 * W, .43 * H)):
        p.poly(poly, (128, 110, 78))
    for lat, lon in ((40.71, -74.0), (40.0, -110.5), (46.0, -112.5)):   # New York + the western copper country (Utah, Butte)
        x_, y_ = us_xy(lat, lon, (.68 * W, .15 * H, .92 * W, .43 * H))
        p.ell(x_, y_, 7, 7, fill=CRIM)
    p.rect(0, .6 * H, W, H, fill=(46, 32, 20))
    im.alpha_composite(p.image())
    return im


def set_curb():
    arr = vgrad((150, 128, 92), (122, 100, 70))
    im = finish(arr, 16, .3)
    p = Pen()
    rng = np.random.default_rng(9)
    x = -20
    while x < W:                                                            # Broad Street facades, two depths
        bw = float(rng.uniform(170, 300))
        top = float(rng.uniform(.04, .2)) * H
        c = mix((96, 78, 54), (76, 60, 42), float(rng.uniform(0, 1)))
        p.rect(x, top, x + bw - 6, .78 * H, fill=c)
        for wy in np.arange(top + 30, .7 * H, 58):
            for wx in np.arange(x + 18, x + bw - 40, 44):
                p.rect(wx, wy, wx + 22, wy + 34, fill=(58, 46, 32))
        p.rect(x - 6, top - 12, x + bw, top, fill=mix(c, (180, 160, 120), .3))
        x += bw
    for px in (.12, .52, .9):                                               # telegraph poles + wires
        p.line([(px * W, .02 * H), (px * W, .8 * H)], (54, 40, 26), 9)
        p.line([(px * W - 50, .07 * H), (px * W + 50, .07 * H)], (54, 40, 26), 7)
    for o in (-.012, .0, .012):
        p.line([(0, (.09 + o) * H), (W, (.1 + o) * H)], (54, 40, 26), 2)
    p.rect(0, .78 * H, W, H, fill=(104, 88, 64))                            # cobbles
    for yy in range(int(.8 * H), H, 26):
        p.line([(0, yy), (W, yy)], (90, 74, 52), 2)
    im.alpha_composite(p.image())
    return im


US_BOX = (-125.0, 24.0, -66.5, 49.5)                                    # lower-48 lon/lat box


def us_xy(lat, lon, box):
    from .maps import merc
    x0, y0 = merc(US_BOX[3], US_BOX[0])
    x1, y1 = merc(US_BOX[1], US_BOX[2])
    mx, my = merc(lat, lon)
    return box[0] + (mx - x0) / (x1 - x0) * (box[2] - box[0]), box[1] + (my - y0) / (y1 - y0) * (box[3] - box[1])


def us_outline(box):
    """the lower 48 from the map data (Natural Earth), fitted into box - a real outline, not a blob."""
    from .maps import data, merc
    x0, y0 = merc(US_BOX[3], US_BOX[0])
    x1, y1 = merc(US_BOX[1], US_BOX[2])
    out = []
    for c in data()["c"]:
        if c.get("label") != "UNITED STATES OF AMERICA":
            continue
        for poly in c["polys"]:
            px, py = poly[:, 0], poly[:, 1]
            if px.mean() < x0 or px.mean() > x1 or py.mean() < y0 or py.mean() > y1 or len(poly) < 8:
                continue
            out.append([(box[0] + (a - x0) / (x1 - x0) * (box[2] - box[0]), box[1] + (b - y0) / (y1 - y0) * (box[3] - box[1]))
                        for a, b in poly[::2]])
    return out


SETS = {"library_hall": set_library_hall, "study": set_study, "door": set_door, "capitol": set_capitol, "office": set_office,
        "curb": set_curb}


def set_image(bg):
    if ("set", bg) not in _C:
        _C[("set", bg)] = SETS[bg]()
    return _C[("set", bg)]


def front_layer(bg):
    """static pieces in front of the figures (desk) - RGBA, cached; None when the set has none."""
    if bg != "office":
        return None
    if ("front", bg) not in _C:
        p = Pen()
        p.rect(.18 * W, .7 * H, .86 * W, .76 * H, fill=(70, 44, 24))
        p.rect(.2 * W, .76 * H, .84 * W, H, fill=(52, 32, 18))
        p.line([(.18 * W, .7 * H), (.86 * W, .7 * H)], (120, 84, 44), 5)
        for bx in (.24, .5, .72):
            p.rect(bx * W, .8 * H, bx * W + 170, .95 * H, outline=(86, 58, 32), width=5)
        p.rect(.75 * W, .63 * H, .755 * W, .7 * H, fill=(30, 22, 14))      # candlestick telephone
        p.ell(.7525 * W, .62 * H, 16, 10, fill=(30, 22, 14))
        p.ell(.7525 * W, .7 * H, 30, 8, fill=(30, 22, 14))
        _C[("front", bg)] = p.image()
    return _C[("front", bg)]


# ----------------------------------------------------------------------------- props
def certificate(pen, cx, cy, w, ang, a=255):
    h = w * .64
    c, s_ = math.cos(math.radians(ang)), math.sin(math.radians(ang))

    def R(px, py):
        return cx + px * c - py * s_, cy + px * s_ + py * c
    pen.poly([R(-w / 2, -h / 2), R(w / 2, -h / 2), R(w / 2, h / 2), R(-w / 2, h / 2)], (226, 214, 180), a)
    m = w * .07
    pen.line([R(-w / 2 + m, -h / 2 + m), R(w / 2 - m, -h / 2 + m), R(w / 2 - m, h / 2 - m), R(-w / 2 + m, h / 2 - m),
              R(-w / 2 + m, -h / 2 + m)], (60, 98, 70), max(w * .025, 1.5), a)
    for i in range(3):
        yy = -h * .12 + i * h * .14
        pen.line([R(-w * .3, yy), R(w * .22, yy)], (120, 106, 80), max(w * .012, 1), a)
    sx, sy = R(w * .3, h * .22)
    pen.ell(sx, sy, w * .08, fill=(176, 40, 34), a=a)


def key_shape(pen, x, y, size, rot, squash=1.0, a=255):
    """old iron/gold key: bow ring at (x, y), shaft along rot degrees; squash < 1 = turned edge-on."""
    c, s_ = math.cos(math.radians(rot)), math.sin(math.radians(rot))
    bx, by = x - c * size * .55, y - s_ * size * .55
    pen.ell(bx, by, size * .22 * max(squash, .18), size * .22, outline=GOLD, width=size * .07, a=a)
    pen.line([(bx + c * size * .2, by + s_ * size * .2), (x + c * size * .5, y + s_ * size * .5)], GOLD, size * .07, a)
    for o in (.36, .48):
        px, py = x + c * size * o, y + s_ * size * o
        pen.line([(px, py), (px - s_ * size * .14 * squash, py + c * size * .14 * squash)], GOLD, size * .06, a)


class Stage(Kind):
    def __init__(self, scene, spec):
        super().__init__(scene, spec)
        p = self.p
        self.bg = str(p.get("bg", ""))
        if self.bg not in SETS:
            raise ValueError(f"stage set not built: {self.bg!r} (render with plan_apply --without stage)")
        self.light = str(p.get("light", "lamp"))
        self.t0 = float(p.get("at", 0.0))
        self.cam = str(scene.sc.get("cam", "push"))
        self.motion = [str(m) for m in (p.get("motion") or [])]
        self.label = str(p.get("label", "") or "").strip()
        self.fy, self.fh = GEOM[self.bg]
        self.figs = []
        for i, f in enumerate(p.get("figures") or []):
            pose = str(f.get("pose", "stand"))
            if pose not in POSES:
                raise ValueError(f"stage pose not built: {pose!r}")
            name = str(f.get("name", "") or "").upper()
            morgan = "MORGAN" in name
            if f.get("hat"):
                hat = str(f["hat"])
            elif self.bg in OUTDOOR or pose == "walk":                      # hats outside and for men leaving; bare heads indoors
                hat = "top" if (morgan or i % 3 != 1) else "bowler"
            else:
                hat = "hair" if (morgan or i % 3 != 1) else "beard"
            self.figs.append(dict(pose=pose, x=float(f.get("x", .5)) * W, flip=bool(f.get("flip", False)), name=name, k=i * 1.7,
                                  hat=hat, broad=1.22 if morgan else 1.0 + .04 * (i % 2),
                                  hk=.96 + .06 * ((i * 37) % 5) / 4, cigar=morgan and pose in ("cards", "sit", "stand", "read")))
        self.props = []
        for q in p.get("props") or []:
            if q.get("name") not in PROPS:
                raise ValueError(f"stage prop not built: {q.get('name')!r}")
            self.props.append(dict(q, x=float(q.get("x", .5)) * W, y=float(q.get("y", .5)) * H, at=float(q.get("at", 0.0)) + self.t0))
        self.door_x = next((q["x"] for q in self.props if q["name"] == "door"), None)
        if self.door_x is not None:                                         # walkers all head for the door and queue up there
            walkers = sorted((f for f in self.figs if f["pose"] == "walk"), key=lambda f: -f["x"])
            for r, f in enumerate(walkers):
                f.update(flip=f["x"] > self.door_x, rank=r, stop=self.door_x - .075 * W - r * .062 * W)
        cards = next((q for q in self.props if q["name"] == "cards"), None)
        if cards is not None:                                               # the card table stands in front of the seated man
            cards["ty"] = (self.fy - .36 * self.fh) * H
            for f in self.figs:
                if f["pose"] in ("cards", "sit"):
                    f.update(x=cards["x"] - 280, flip=False)
        self.ticker = any(q["name"] == "ticker" for q in self.props)
        self.ev(0.02, "m_thud")
        self.ev(0.1, "m_pan")
        for q in self.props:
            n, an, at = q["name"], str(q.get("anim", "")), q["at"]
            if n in ("lock", "gavel") or an in ("stamp", "click"):
                self.ev(at + (.35 if n == "gavel" else 0.0), "m_thud")
            elif n in ("certificates", "ticker", "cards"):
                self.ev(at, "m_draw")
            elif n in ("arrow_up", "key", "clock"):
                self.ev(at + .2, "m_ping")
        rng = np.random.default_rng(len(self.figs) * 7 + len(self.bg))
        self.crowd = [(float(rng.uniform(0, W)), float(rng.uniform(.6, .9)), float(rng.uniform(0, 6))) for _ in range(26)]
        self.flakes = rng.uniform(0, 1, (60, 3)).astype(np.float32)

    # --- camera ---------------------------------------------------------------
    def camera(self, t):
        e = ease(t / max(self.d, .1))
        c = self.cam
        if c == "pull":
            return 1.11 - .08 * e, 0.0
        if c == "pan-l":
            return 1.08, -52 + 104 * e
        if c == "pan-r":
            return 1.08, 52 - 104 * e
        if c == "fly":
            return 1.03 + .14 * e, 0.0
        return 1.03 + .08 * e, 0.0

    @staticmethod
    def warp(im, k, dx):
        a = 1.0 / k
        c = W / 2 - (W / 2 + dx) / k
        f = H / 2 - (H / 2) / k
        return im.transform((W, H), Image.AFFINE, (a, 0, c, 0, a, f), resample=Image.BILINEAR)

    def to_screen(self, x, y, k, dx):
        return (x - W / 2) * k + W / 2 + dx, (y - H / 2) * k + H / 2

    # --- frame ----------------------------------------------------------------
    def frame(self, t):
        k, dx = self.camera(t)
        kb = 1 + (k - 1) * .65
        base = self.set_frame(t)
        im = self.warp(base, kb, dx * .55).convert("RGBA")
        lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        self.lights(lay, t)
        pen = Pen()
        for q in self.props:
            if q["name"] in BACK:
                self.prop(pen, q, t)
        if "crowd" in self.motion:
            self.crowd_layer(pen, t)
        pts = self.draw_figures(pen, t)
        lay.alpha_composite(pen.image())
        fl = front_layer(self.bg)
        if fl is not None:
            lay.alpha_composite(fl)
        pen = Pen()
        for q in self.props:
            if q["name"] not in BACK:
                self.prop(pen, q, t, pts)
        self.overlays(pen, t, pts)
        lay.alpha_composite(pen.image())
        im.alpha_composite(self.warp(lay, k, dx))
        self.text(im, t, pts, k, dx)
        return im

    def set_frame(self, t):
        im = set_image(self.bg).copy()
        if self.bg == "capitol" and ("dawn" in self.motion or self.light == "dawn"):
            g = .35 + .65 * ease(t / max(self.d, .1))
            glow(im, W * .5, H * .2, W * .7, H * .45, (255, 214, 150), int(40 + 70 * g))
        return im

    def lights(self, lay, t):
        fl = 1.0
        if "lamp_flicker" in self.motion or self.light == "lamp":
            fl = .86 + .1 * math.sin(t * 9.3) * math.sin(t * 3.1 + 1) + .04 * math.sin(t * 23)
        b = self.bg
        if b == "library_hall":
            for cx in (.3, .7):
                glow(lay, cx * W, .5 * H, W * .26, H * .42, WARM, 86 * fl)
            glow(lay, .5 * W, .9 * H, W * .5, H * .18, WARM, 50 * fl)
        elif b == "study":
            glow(lay, .5 * W, .55 * H, W * .34, H * .42, WARM, 96 * fl)
            glow(lay, .885 * W, .76 * H, W * .07, H * .12, (255, 140, 60), 150 * fl)
        elif b == "door":
            glow(lay, .5 * W, .5 * H, W * .3, H * .46, (255, 186, 110), 70 * fl)
            glow(lay, .14 * W, .42 * H, W * .1, H * .2, (255, 170, 90), 120 * fl)
        elif b == "office":
            glow(lay, .18 * W, .32 * H, W * .2, H * .3, (255, 236, 196), 60)
            glow(lay, .5 * W, .62 * H, W * .34, H * .3, WARM, 54)
        elif b == "curb":
            glow(lay, .5 * W, .5 * H, W * .5, H * .5, (255, 230, 180), 36)

    def figure_state(self, f, t):
        """x, flip, stride, stopped for a figure at t (walkers move and queue at a door; pacers turn round)."""
        x, flip, stride = f["x"], f["flip"], 0.0
        if f["pose"] == "walk":
            s = -1 if flip else 1
            v = .1 * W
            x = f["x"] + s * v * t
            if "stop" in f:
                x = min(x, f["stop"]) if s > 0 else max(x, f["stop"])
            moving = abs(x - (f["x"] + s * v * t)) < 1
            stride = (t * 7.0 + f["k"]) if moving else 0.0
            return x, flip, stride, not moving
        elif f["pose"] == "pace":
            ph = t * .7 + f["k"]
            x = f["x"] + math.sin(ph) * .05 * W
            flip = math.cos(ph) < 0
            stride = t * 6.0 + f["k"]
        return x, flip, stride, False

    def door_handle(self):
        q = next(q for q in self.props if q["name"] == "door")
        dh = .6 * H
        return q["x"] - 105 + 30, self.fy * H - dh + .52 * dh

    def draw_figures(self, pen, t):
        """rim light (offset toward the lamp) then the silhouettes, in one pen; returns key points per figure."""
        pts = []
        fy, h0 = self.fy * H, self.fh * H
        key = next((q for q in self.props if q["name"] in ("key", "lock")), None)
        jobs = []
        for f in self.figs:
            x, flip, stride, stopped = self.figure_state(f, t)
            h = h0 * f["hk"]
            pose = f["pose"]
            target = self.hand_target(key, t) if (pose == "hand_key" and key) else None
            if target:
                x = min(x, self.keyhole(key)[0] - .3 * h)
            if stopped and f.get("rank") == 0 and self.door_x is not None:   # first man at the door tries the handle: locked
                hx, hy = self.door_handle()
                pose, target = "hand_key", (hx + 6 * math.sin(t * 38), hy)
            seated = pose in ("cards", "sit")
            kw = dict(k=f["k"], hat=f["hat"], broad=f["broad"], target=target, seated=seated, stride=stride, cigar=f["cigar"],
                      paper=not self.ticker)
            jobs.append((x, h, pose, flip, kw, f))
        for x, h, pose, flip, kw, f in jobs:
            figure(pen, x + 4, fy - 1, h, pose, t, flip, col=RIM, **kw)
        for x, h, pose, flip, kw, f in jobs:
            pt = figure(pen, x, fy, h, pose, t, flip, col=SIL, **kw)
            pt.update(x=x, fy=fy, h=h, name=f["name"], pose=pose)
            pts.append(pt)
        return pts

    def crowd_layer(self, pen, t):
        for i, (x, s, ph) in enumerate(self.crowd):
            h = self.fh * H * .62 * s
            fy = self.fy * H - .2 * H * (1 - s) - 30
            figure(pen, x, fy + math.sin(t * 5 + ph) * 3, h, "hands_up" if i % 3 == 0 else "shout" if i % 3 == 1 else "stand",
                   t, flip=i % 2 == 0, k=ph, hat="bowler" if i % 2 else "top", col=(70, 56, 40))

    # --- props ----------------------------------------------------------------
    def keyhole(self, q):
        """where a key sits: the lock's keyhole when the shot has a lock, else the key's own spot."""
        lk = next((p for p in self.props if p["name"] == "lock"), None)
        return (lk["x"], lk["y"] - 22) if lk else (q["x"], q["y"])

    def hand_target(self, q, t):
        """fingers on the key's bow (it turns, the hand turns with it)."""
        kx, ky = self.keyhole(q)
        if q["name"] == "key" and str(q.get("anim", "")) != "push_away":
            th = math.radians(-90 + 90 * ease(prog(t, q["at"], q["at"] + .5)))
            return kx + math.cos(th) * 96, ky + math.sin(th) * 96
        return kx, ky

    def prop(self, pen, q, t, pts=None):
        n, x, y, at, an = q["name"], q["x"], q["y"], q["at"], str(q.get("anim", ""))
        a = int(255 * prog(t, at - .25, at + .15)) if an not in ("static",) else 255
        if n == "clock":
            r = 64
            pen.rect(x - 22, y + r * .7, x + 22, y + r * 2.9, fill=(70, 44, 24))
            sw = math.sin(t * math.pi * 1.0) * 22
            pen.line([(x, y + r * .8), (x + sw * .9, y + r * 2.5)], GOLD_D, 4)
            pen.ell(x + sw, y + r * 2.55, 13, fill=GOLD)
            pen.ell(x, y, r + 10, fill=GOLD_D)
            pen.ell(x, y, r, fill=(228, 216, 186))
            for i in range(12):
                ux, uy = math.sin(i * math.pi / 6), -math.cos(i * math.pi / 6)
                pen.line([(x + ux * r * .8, y + uy * r * .8), (x + ux * r * .93, y + uy * r * .93)], (40, 30, 20), 4 if i % 3 == 0 else 2)
            mn = 52 + int(t) if an == "tick" else 52                      # minute hand jumps once a second (tick)
            ang = math.radians(mn * 6)
            pen.line([(x, y), (x + math.sin(ang) * r * .82, y - math.cos(ang) * r * .82)], (30, 22, 14), 4)
            ha = math.radians((11 + mn / 60) * 30)
            pen.line([(x, y), (x + math.sin(ha) * r * .5, y - math.cos(ha) * r * .5)], (30, 22, 14), 6)
            pen.ell(x, y, 6, fill=GOLD)
        elif n == "painting":
            w, h = 260, 190
            pen.rect(x - w / 2 - 16, y - h / 2 - 16, x + w / 2 + 16, y + h / 2 + 16, fill=GOLD_D)
            pen.rect(x - w / 2 - 6, y - h / 2 - 6, x + w / 2 + 6, y + h / 2 + 6, fill=GOLD)
            pen.rect(x - w / 2, y - h / 2, x + w / 2, y + h / 2, fill=(70, 62, 44))
            pen.rect(x - w / 2, y - h / 2, x + w / 2, y, fill=(132, 116, 80))
            pen.poly([(x - w / 2, y + 10), (x - w / 6, y - 40), (x + w / 5, y + 4), (x + w / 2, y - 26), (x + w / 2, y + h / 2),
                      (x - w / 2, y + h / 2)], (58, 66, 42))
            pen.ell(x + w / 4, y - h / 4, 16, fill=(206, 180, 120))
        elif n == "door":
            dw, dh = 210, .6 * H
            y0 = self.fy * H - dh
            pen.rect(x - dw / 2 - 18, y0 - 18, x + dw / 2 + 18, self.fy * H, fill=(70, 56, 40))
            pen.rect(x - dw / 2, y0, x + dw / 2, self.fy * H, fill=(104, 74, 38))
            for a_, b_ in ((.08, .45), (.55, .92)):
                pen.rect(x - dw / 2 + 22, y0 + a_ * dh, x + dw / 2 - 22, y0 + b_ * dh, outline=(150, 112, 58), width=5)
            pen.ell(x - dw / 2 + 30, y0 + .52 * dh, 10, fill=GOLD)
        elif n == "cards":
            ty = q.get("ty", y + 30)
            x0 = x - 270
            pen.rect(x0, ty, x + 270, ty + 24, fill=(70, 40, 22))           # card table + green baize
            pen.poly([(x0 + 24, ty - 8), (x + 246, ty - 8), (x + 270, ty + 2), (x0, ty + 2)], (40, 82, 52))
            for lx in (x0 + 26, x + 244):
                pen.line([(lx, ty + 24), (lx, self.fy * H)], (60, 34, 18), 14)
            slots = [(x0 + 90 + c * 62, ty - 10) for c in range(7)]
            per = .6
            nshow = min(2 + int(max(t - at, 0) / per), 7) if an == "play" else 7
            for i in range(nshow):
                cx, cy = slots[i]
                for r_ in range(min(i, 3)):                                 # patience columns: face-down cards under the top one
                    pen.poly([(cx - 22, cy - 12 - r_ * 5), (cx + 22, cy - 12 - r_ * 5), (cx + 25, cy - 4 - r_ * 5),
                              (cx - 25, cy - 4 - r_ * 5)], (110, 36, 30))
                pen.poly([(cx - 22, cy - 6), (cx + 22, cy - 6), (cx + 26, cy + 4), (cx - 26, cy + 4)], (236, 230, 214))
                pen.ell(cx, cy - 1, 5, 2.4, fill=CRIM if i % 2 else (30, 30, 30))
            if an == "play" and nshow < 7 and pts:
                hp = next((p_["hand"] for p_ in pts if p_.get("pose") == "cards"), pts[0]["hand"])
                e = ease(((t - at) % per) / per) if t >= at else 0.0
                tx, ty_ = slots[nshow]
                cx = hp[0] + (tx - hp[0]) * e
                cy = hp[1] + (ty_ - 6 - hp[1]) * e - math.sin(e * math.pi) * 40
                fl = abs(math.cos(e * math.pi))                              # the card flips face-up in the air
                pen.poly([(cx - 22 * fl - 2, cy - 9), (cx + 22 * fl + 2, cy - 9), (cx + 22 * fl + 2, cy + 7), (cx - 22 * fl - 2, cy + 7)],
                         (236, 230, 214) if e > .5 else (110, 36, 30))
        elif n == "key":
            if an == "push_away":
                e = ease(prog(t, at, at + 1.6))
                key_shape(pen, x - 300 * e, y + 10 * math.sin(e * 3), 150, 180 * e * .3, a=int(255 * (1 - .85 * e)))
            else:                                                           # in the keyhole, seen from the front: bow turns 90 deg
                kx, ky = self.keyhole(q)
                th = math.radians(-90 + 90 * ease(prog(t, at, at + .5)))
                bx, by = kx + math.cos(th) * 70, ky + math.sin(th) * 70
                pen.line([(kx, ky), (bx, by)], GOLD, 16)
                pen.ell(bx + math.cos(th) * 26, by + math.sin(th) * 26, 34, 34, outline=GOLD, width=13)
                pen.ell(kx, ky, 12, fill=GOLD_D)
        elif n == "lock":
            lw, lh = 110, 170
            pen.rect(x - lw / 2, y - lh / 2, x + lw / 2, y + lh / 2, fill=(170, 130, 52))
            pen.rect(x - lw / 2 + 8, y - lh / 2 + 8, x + lw / 2 - 8, y + lh / 2 - 8, outline=(110, 80, 30), width=4)
            pen.ell(x, y - 22, 17, fill=(20, 14, 8))
            pen.poly([(x - 9, y - 18), (x + 9, y - 18), (x + 14, y + 26), (x - 14, y + 26)], (20, 14, 8))
            e = ease(prog(t, at, at + .22))
            bx0 = x + lw / 2
            pen.rect(bx0 - 6, y + 40, bx0 + 40 + 150 * e, y + 66, fill=(150, 112, 44))       # bolt shoots across
            pen.rect(bx0 + 150 + 30, y + 30, bx0 + 230, y + 76, outline=(120, 90, 36), width=6)
            if t > at:
                r = 40 + 260 * prog(t, at, at + .6)
                pen.ell(x, y, r, outline=GOLD, width=6, a=int(220 * (1 - prog(t, at, at + .6))))
        elif n == "gavel":                                                  # speaker's lectern; the gavel comes down at `at`
            top = self.fy * H - .5 * self.fh * H
            pen.poly([(x - 90, top + 14), (x + 90, top + 14), (x + 70, self.fy * H), (x - 70, self.fy * H)], (78, 50, 28))
            pen.rect(x - 110, top, x + 110, top + 16, fill=(104, 70, 38))
            pen.rect(x - 50, top + 50, x + 50, top + 90, outline=GOLD_D, width=4)
            pen.rect(x - 34, top - 16, x + 34, top, fill=(58, 36, 20))      # strike block
            if t < at + .35:
                rise = 1 - ease(prog(t, at, at + .35)) if t >= at else 1.0
            else:
                rise = .05 * math.exp(-(t - at - .35) * 8) * abs(math.sin((t - at) * 30))
            th = math.radians(180 + 68 * rise)
            px, py = x + 130, top - 30
            hx, hy = px + math.cos(th) * 120, py + math.sin(th) * 120
            pen.line([(px, py), (hx, hy)], (110, 72, 36), 10)
            nx, ny = -math.sin(th), math.cos(th)
            pen.line([(hx - nx * 34, hy - ny * 34), (hx + nx * 34, hy + ny * 34)], (70, 42, 22), 30)
            if t > at + .35:
                rr = prog(t, at + .35, at + 1.0)
                pen.ell(x, top - 16, 60 + 220 * rr, 20 + 70 * rr, outline=GOLD, width=5, a=int(220 * (1 - rr)))
        elif n == "ticker":
            pen.rect(x - 60, y - 10, x + 60, y + 50, fill=(54, 36, 20))           # base + glass dome + wheel
            pen.ell(x, y - 70, 70, 80, fill=(200, 210, 210), a=70)
            pen.ell(x, y - 70, 70, 80, outline=(220, 228, 228), width=3, a=150)
            spin = t * 400
            pen.ell(x, y - 40, 26, fill=GOLD_D)
            pen.line([(x, y - 40), (x + math.cos(math.radians(spin)) * 24, y - 40 + math.sin(math.radians(spin)) * 24)], GOLD, 4)
            reader = next((p_ for p_ in (pts or []) if p_.get("pose") == "read"), None)
            if reader is not None:                                          # the tape runs from the slot into the reader's hands
                hx, hy = reader["hand"]
                sx_ = x - 60 if hx < x else x + 60
                pts_ = [(sx_ + (hx - sx_) * u, y + 10 + (hy - y - 10) * u + math.sin(u * math.pi) * 70) for u in np.linspace(0, 1, 30)]
                pts_ += [(hx - 10 * u + 6 * math.sin(u * 5 + t * 2), hy + 190 * u) for u in np.linspace(.03, 1, 20)]
            else:
                g = prog(t, at, at + 2.2) if an in ("tape", "tape_red") else 1.0
                L = 40 + 520 * g
                pts_ = [(x + 60 + u * .55, y + 20 + (u / L) ** 1.6 * 160 + math.sin(u / 34 + t * 2) * 10 * (u / L))
                        for u in np.linspace(0, L, 60)]
            pen.line(pts_, (226, 218, 192), 16)
            off = int(t * 9) % 3                                            # print marks run along the tape: it is feeding
            for i in range(1 + off, len(pts_) - 1, 3):
                px, py = pts_[i]
                pen.line([(px - 4, py - 2), (px + 4, py - 2)], (90, 76, 56), 3)
        elif n == "certificates":
            e0 = prog(t, at, at + 1.2)
            for i in range(8):
                side = -1 if i % 2 else 1
                ph = i * .9
                sx_, sy_ = x + side * (W * .7), y - 200 + i * 40
                tx_, ty_ = x + (i - 3.5) * 120 + 30 * math.sin(t * 1.4 + ph), y + (i % 3) * 70 + 18 * math.sin(t * 2 + ph)
                e = ease(min(max(e0 * 1.4 - i * .05, 0), 1))
                cx, cy = sx_ + (tx_ - sx_) * e, sy_ + (ty_ - sy_) * e
                certificate(pen, cx, cy, 150, (1 - e) * 120 * side + 12 * math.sin(t * 2 + ph), a=int(255 * min(e * 3, 1)))
        elif n == "arrow_up":
            e = out_back(prog(t, at, at + .7))
            top = y + 160 * (1 - e)
            L = 60 + 160 * e
            pen.line([(x, top + L), (x, top + 34)], GOLD, 26, a=a)
            pen.poly([(x - 46, top + 44), (x + 46, top + 44), (x, top - 18)], GOLD, a)

    # --- overlays + text --------------------------------------------------------
    def overlays(self, pen, t, pts):
        if "smoke" in self.motion:
            src = next((p["mouth"] for p in pts if p["name"] and "MORGAN" in p["name"]), pts[0]["mouth"] if pts else (W / 2, H / 2))
            for i in range(9):
                ph = (t * .35 + i / 9) % 1.0
                r = 8 + 70 * ph
                pen.ell(src[0] + math.sin(ph * 6 + i) * 30 * ph + 20 * ph, src[1] - ph * 260, r, r * .8, fill=(214, 206, 190),
                        a=int(90 * (1 - ph) * min(ph * 6, 1)))
        if "fly" in self.motion:
            for i in range(10):
                ph = (t * .25 + i / 10) % 1.0
                xx = (i * 211 + t * 90) % W
                yy = -40 + ph * (H + 80)
                certificate(pen, xx, yy, 50, t * 90 + i * 40, a=150)
        if "snow" in self.motion:
            for fx, fy_, fs in self.flakes:
                yy = ((fy_ + t * (.05 + .05 * fs)) % 1.0) * H
                xx = fx * W + math.sin(t + fs * 9) * 20
                pen.ell(xx, yy, 2 + 3 * fs, fill=(236, 236, 240), a=200)

    def text(self, im, t, pts, k, dx):
        from .maps import pill
        if self.label:
            al = prog(t, self.t0 + .25, self.t0 + .6)
            if al > 0:
                pill(im, (64, 95), self.label, 34, alpha=al, under=GOLD)
        for p in pts:
            if p["name"]:
                al = prog(t, self.t0 + .4, self.t0 + .8)
                sx, sy = self.to_screen(p["x"], p["fy"], k, dx)
                sy = min(sy + 44, H - 40)
                if al > 0:
                    pill(im, (sx, sy), p["name"], 26, anchor="m", alpha=al, under=GOLD)
