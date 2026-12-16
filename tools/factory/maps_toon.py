"""Toon kind for the maps engine (Boardroom Wars, 2026-12-16 night, Opus director; owner 20:20 'make it EXACTLY like Paper
Billions, but better'): cinematic 2D cartoon scenes - recurring period characters with faces and expressions (blink, talk,
look, brows, sweat), poses that act, lit sets with warm lamp pools, bloom and bokeh, and a CINEMA camera that frames wide,
medium, close-up or extreme close-up on a character with depth of field (background blurs as the camera closes in).

  toon: {set, chars: [{who, x, pose, expr, expr2, at2, flip, talk: [t0, t1], look, seated}], props: [...], label, cam: {...}}
     who   = morgan | heinze | otto | banker_a.. | clerk | broker | guard (presets: face, hair, beard, coat, build)
     pose  = stand | watch | worry | point | shrug | talk | cards | cigar | phone | fist | head_hands | walk | toast | read
     expr  = neutral | smug | worried | shock | angry | laugh | sly | sad   (expr2 from at2 s: the reaction beat)
     cam   = {shot: wide|medium|close|ecu, focus: <char index>, move: push|pull|pan-l|pan-r|dolly|still}
Characters are vector-drawn through the camera transform (crisp in close-ups); the set is a 2x cached bitmap cropped by the
camera and blurred with the shot size (depth of field). Historical figures only (all died a century ago); never a living face.
Our look (not a copy): umber/gold/crimson palette, egg heads with umber ink lines, period dress, warm practical lights.
"""
import math

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from .maps_ff import H, W, Kind
from .tech import ease, mix, prog

INK = (34, 22, 15)
GOLD, GOLD_D = (214, 172, 58), (140, 104, 36)
CRIM = (150, 30, 32)
IVORY = (240, 232, 214)
SKIN = (238, 196, 164)
SETS = ("east_room", "study_night")
POSES = ("stand", "watch", "worry", "point", "shrug", "talk", "cards", "cigar", "fist", "head_hands", "toast", "read")
EXPRS = ("neutral", "smug", "worried", "shock", "angry", "laugh", "sly", "sad")
_C = {}

# who -> look preset: skin, hair (style, colour), beard, brows colour, coat, waistcoat, tie, build, nose, glasses, age lines
WHO = {
    "morgan": dict(skin=(236, 186, 156), hair=("bald_sides", (198, 196, 190)), beard="walrus", bcol=(206, 204, 200),
                   coat=(28, 26, 30), vest=(70, 44, 30), tie="cravat", build=1.3, nose="big", head=1.06, lines=True),
    "heinze": dict(skin=(242, 202, 170), hair=("wave", (44, 30, 22)), beard=None, bcol=(44, 30, 22), coat=(34, 40, 62),
                   vest=(110, 30, 34), tie="bow", build=1.0, nose="small", head=1.0),
    "otto": dict(skin=(240, 198, 166), hair=("parted", (58, 40, 26)), beard="small", bcol=(58, 40, 26), coat=(66, 48, 34),
                 vest=(48, 38, 30), tie="bow", build=1.02, nose="small", head=.98),
    "banker_a": dict(skin=(236, 194, 160), hair=("parted", (150, 146, 140)), beard="chops", bcol=(150, 146, 140),
                     coat=(40, 40, 44), vest=(90, 74, 52), tie="cravat", build=1.12, nose="mid", head=1.0, glasses=True, lines=True),
    "banker_b": dict(skin=(232, 186, 150), hair=("bald", (225, 222, 214)), beard="full", bcol=(228, 224, 216),
                     coat=(30, 30, 36), vest=(52, 40, 30), tie="cravat", build=1.08, nose="mid", head=1.02, lines=True),
    "banker_c": dict(skin=(240, 200, 168), hair=("parted", (96, 62, 34)), beard="handlebar", bcol=(96, 62, 34),
                     coat=(54, 40, 32), vest=(120, 96, 56), tie="bow", build=1.0, nose="mid", head=.98),
    "banker_d": dict(skin=(226, 180, 146), hair=("wave", (70, 66, 62)), beard="goatee", bcol=(70, 66, 62),
                     coat=(46, 34, 40), vest=(82, 28, 30), tie="cravat", build=.96, nose="small", head=1.0, glasses=True),
    "clerk": dict(skin=(244, 206, 176), hair=("center", (120, 78, 40)), beard=None, bcol=(120, 78, 40), coat=(222, 216, 200),
                  vest=(70, 56, 44), tie="bow", build=.92, nose="small", head=.96, visor=True),
}
SHOT_K = {"wide": 1.0, "medium": 1.55, "close": 2.35, "ecu": 3.4}


def supported(sc):
    t = sc.get("toon") or {}
    return t.get("set") in SETS and all(c.get("who") in WHO and c.get("pose", "stand") in POSES for c in t.get("chars", []))


def make(scene, k):
    return Toon(scene, scene.sc[k])


# ----------------------------------------------------------------------------- vector drawing through a camera
class D:
    """2x supersampled RGBA layer; world coords (1920x1080) -> screen via (cx, cy, k). Never overwrites pixels."""

    def __init__(self, cx=W / 2, cy=H / 2, k=1.0, w=W, h=H, ss=2):
        self.cx, self.cy, self.k, self.w, self.h, self.ss = cx, cy, k, w, h, ss
        self.lay = Image.new("RGBA", (w * ss, h * ss), (0, 0, 0, 0))
        self.d = ImageDraw.Draw(self.lay)

    def P(self, x, y):
        return (((x - self.cx) * self.k + self.w / 2) * self.ss, ((y - self.cy) * self.k + self.h / 2) * self.ss)

    @staticmethod
    def c(col, a=255):
        return tuple(int(v) for v in col[:3]) + (int(max(0, min(255, a))),)

    def poly(self, pts, fill=None, ol=INK, w=3.0, a=255):
        if len(pts) < 3:
            return
        q = [self.P(x, y) for x, y in pts]
        if ol is not None and w > 0:
            self.d.line(q + q[:2], fill=self.c(ol, a), width=max(1, int(w * self.k * self.ss)), joint="curve")
        if fill is not None:
            self.d.polygon(q, fill=self.c(fill, a))

    def line(self, pts, col=INK, w=3.0, a=255):
        if len(pts) >= 2:
            self.d.line([self.P(x, y) for x, y in pts], fill=self.c(col, a), width=max(1, int(w * self.k * self.ss)), joint="curve")
            r = w * self.k * self.ss / 2
            if r > 1.5:
                for x, y in (pts[0], pts[-1]):
                    px, py = self.P(x, y)
                    self.d.ellipse((px - r, py - r, px + r, py + r), fill=self.c(col, a))

    def rect(self, x0, y0, x1, y1, fill=None, ol=None, w=2.0, a=255):
        self.poly([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], fill, ol, w if ol is not None else 0, a)

    def ell(self, cx, cy, rx, ry, fill=None, ol=INK, w=3.0, a=255, rot=0.0, n=44):
        self.poly(ell_pts(cx, cy, rx, ry, rot, n), fill, ol, w, a)

    def image(self, size=None):
        im = self.lay.convert("RGBa").reduce(self.ss).convert("RGBA") if self.ss > 1 else self.lay
        return im


def ell_pts(cx, cy, rx, ry, rot=0.0, n=44, a0=0.0, a1=360.0):
    cr, sr = math.cos(math.radians(rot)), math.sin(math.radians(rot))
    out = []
    for i in range(n + (0 if a1 - a0 >= 360 else 1)):
        a = math.radians(a0 + (a1 - a0) * i / n)
        x, y = rx * math.cos(a), ry * math.sin(a)
        out.append((cx + x * cr - y * sr, cy + x * sr + y * cr))
    return out


def rot_pts(pts, ox, oy, deg):
    c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    return [(ox + (x - ox) * c - (y - oy) * s, oy + (x - ox) * s + (y - oy) * c) for x, y in pts]


def shade(col, f):
    return tuple(max(0, min(255, int(v * f))) for v in col[:3])


# ----------------------------------------------------------------------------- the character
class Char:
    def __init__(self, spec, i, fy, h):
        who = str(spec.get("who", "banker_a"))
        if who not in WHO:
            raise ValueError(f"toon character not built: {who!r}")
        self.L = WHO[who]
        self.who, self.i = who, i
        self.x = float(spec.get("x", .5)) * W
        self.fy, self.h = fy, h * float(spec.get("scale", 1.0))
        self.pose = str(spec.get("pose", "stand"))
        if self.pose not in POSES:
            raise ValueError(f"toon pose not built: {self.pose!r}")
        self.expr, self.expr2 = str(spec.get("expr", "neutral")), spec.get("expr2")
        for e in (self.expr, self.expr2):
            if e is not None and e not in EXPRS:
                raise ValueError(f"toon expression not built: {e!r}")
        self.at2 = float(spec.get("at2", 1e9))
        self.s = -1 if spec.get("flip") else 1
        self.talk = spec.get("talk")
        self.look = spec.get("look")                       # world x fraction the eyes follow (None = straight ahead)
        self.seated = bool(spec.get("seated", self.pose in ("cards",)))
        self.ph = i * 1.37
        self.sweat = bool(spec.get("sweat", False))
        self.table_y = None                                # local y of the table top (set by the kind for seated poses)

    # --- geometry -----------------------------------------------------------
    def R(self):
        return .152 * self.h * self.L.get("head", 1.0)

    def lp(self, px, py):
        return self.x + self.s * px * self.h, self.fy + py * self.h

    def head_c(self, t):
        bob = math.sin(t * 2.1 + self.ph) * .004
        return self.lp(0, -.62 - .13 * self.L.get("head", 1.0) + bob)

    def expr_at(self, t):
        return self.expr2 if (self.expr2 and t >= self.at2) else self.expr

    def targets(self, t):
        """hand targets (local units: x toward the facing side, y up negative) for (back hand, front hand)."""
        p, ph = self.pose, self.ph
        sw = .01 * math.sin(t * 1.9 + ph)
        b = self.L.get("build", 1.0)
        mouth_y = (self.head_c(t)[1] - self.fy) / self.h + .55 * self.R() / self.h
        ty = self.table_y
        if p == "watch":
            return (-.2 * b, -.36 + sw), (.1, -.5 + .01 * math.sin(t * 3 + ph))
        if p == "worry":
            w = .025 * math.sin(t * 5.2 + ph)
            return (-.02 + w, -.47), (.05 - w, -.48)
        if p == "point":
            return (-.21 * b, -.36 + sw), (.5, -.7 + .015 * math.sin(t * 2 + ph))
        if p == "shrug":
            u = .5 + .5 * math.sin(t * 2.4 + ph)
            return (-.29, -.56 - .04 * u), (.29, -.56 - .04 * u)
        if p == "talk":
            g = .5 + .5 * math.sin(t * 3.3 + ph)
            return (-.2 * b, -.36 + sw), (.24 + .08 * g, -.48 - .12 * g)
        if p == "cards":
            dl = (t * .9 + ph) % 1.0
            reach = math.sin(min(dl, .6) / .6 * math.pi)
            return (-.16, ty + .01), (.06 + .2 * reach, ty - .015 * reach)
        if p == "cigar":
            u = ease(min(1, max(0, (math.sin(t * 1.3 + ph) + .2) * 1.4)))
            return (-.2 * b, -.36 + sw) if ty is None else (-.16, ty + .01), (.22 - .1 * u, -.42 + (mouth_y + .42) * u)
        if p == "fist":
            dl = (t * .8 + ph) % 1.0
            up = 1 - abs(dl - .5) * 2
            return (-.2 * b, -.36 + sw), (.26, (ty if ty is not None else -.42) - .3 * up)
        if p == "head_hands":
            hy = (self.head_c(t)[1] - self.fy) / self.h
            return (-.19, hy + .02), (.19, hy + .02)
        if p == "toast":
            return (-.2 * b, -.36 + sw), (.3, -.86)
        if p == "read":
            return (-.02, -.52), (.16, -.54)
        return (-.21 * b, -.36 + sw), (.21 * b, -.36 - sw)

    @staticmethod
    def ik(sx, sy, tx, ty, l1, l2, out):
        """2-bone IK: elbow bends toward `out` (+1 = screen right, -1 = left)."""
        dx, dy = tx - sx, ty - sy
        dist = max(1e-3, min(math.hypot(dx, dy), (l1 + l2) * .999))
        base = math.atan2(dy, dx)
        cosa = (l1 * l1 + dist * dist - l2 * l2) / (2 * l1 * dist)
        a = math.acos(max(-1, min(1, cosa)))
        e1 = (sx + l1 * math.cos(base + a), sy + l1 * math.sin(base + a))
        e2 = (sx + l1 * math.cos(base - a), sy + l1 * math.sin(base - a))
        e = e1 if (e1[0] - e2[0]) * out > 0 else e2
        hx, hy = sx + dx / math.hypot(dx, dy) * dist if math.hypot(dx, dy) > 1e-3 else tx, sy + dy / max(math.hypot(dx, dy), 1e-3) * dist
        return e, (hx, hy)

    # --- drawing ------------------------------------------------------------
    def body(self, d, t, front=False):
        L, h, s = self.L, self.h, self.s
        b = L.get("build", 1.0)
        coat, vest = L["coat"], L["vest"]
        breath = .006 * math.sin(t * 2.1 + self.ph)
        sy = -.62 + breath
        hip = -.34
        if self.pose == "shrug":
            sy -= .02 * (.5 + .5 * math.sin(t * 2.4 + self.ph))
        bt, ft = self.targets(t)
        if front:
            if self.seated:
                self.arm(d, t, bt, back=True, sy=sy)
        else:
            if not self.seated:
                self.arm(d, t, bt, back=True, sy=sy)
            if not self.seated:                                                    # legs + shoes
                for side in (-1, 1):
                    x0 = side * .065 * b
                    d.poly([self.lp(x0 - .05, hip + .02), self.lp(x0 + .05, hip + .02), self.lp(x0 + .045, -.03),
                            self.lp(x0 - .045, -.03)], shade(coat, .7), INK, 3)
                    d.ell(*self.lp(x0 + .025, -.022), .068 * h, .026 * h, fill=(22, 18, 16), ol=INK, w=2.5)
            belly = .03 * max(0, b - 1) * 3
            sh = .16 * b
            bot = hip + (.17 if not self.seated else .02)
            torso = ([self.lp(-sh + .03, sy - .015)] +
                     [self.lp(sh - .045 + .045 * math.cos(a), sy + .045 - .06 * math.sin(a)) for a in np.linspace(math.pi / 2, 0, 6)] +
                     [self.lp(sh + belly * .6, -.47), self.lp(sh * .92 + belly, hip + .03), self.lp(sh * .86, bot),
                      self.lp(-sh * .86, bot), self.lp(-sh * .92 - belly * .3, hip + .03), self.lp(-sh, -.47)] +
                     [self.lp(-sh + .045 - .045 * math.cos(a), sy + .045 - .06 * math.sin(a)) for a in np.linspace(0, math.pi / 2, 6)][1:])
            d.poly(torso, coat, INK, 3.5)
            d.poly([self.lp(-sh * .95, sy + .06), self.lp(-.06, sy + .04), self.lp(-.08, bot - .01), self.lp(-sh * .84, bot - .01)],
                   shade(coat, .78), None, 0)                                           # shadow side of the coat
            if not self.seated:
                d.line([self.lp(0, hip + .05), self.lp(0, bot)], shade(coat, .55), 2.5)  # frock coat split
            d.poly([self.lp(-.065, sy + .01), self.lp(.065, sy + .01), self.lp(.1 * b + belly * .4, -.45),
                    self.lp(.055, hip + .03), self.lp(-.055, hip + .03), self.lp(-.09 * b, -.45)], vest, INK, 2.5)
            d.poly([self.lp(-.045, sy), self.lp(.045, sy), self.lp(0, -.5)], IVORY, INK, 2)   # shirt front
            d.poly([self.lp(-.05, sy - .005), self.lp(-.01, sy + .025), self.lp(-.045, sy + .035)], IVORY, INK, 1.5)  # wing collar
            d.poly([self.lp(.05, sy - .005), self.lp(.01, sy + .025), self.lp(.045, sy + .035)], IVORY, INK, 1.5)
            if L.get("tie") == "bow":
                cx, cy = self.lp(0, sy + .025)
                d.poly([(cx, cy), (cx - .04 * h, cy - .016 * h), (cx - .04 * h, cy + .016 * h)], CRIM, INK, 2)
                d.poly([(cx, cy), (cx + .04 * h, cy - .016 * h), (cx + .04 * h, cy + .016 * h)], CRIM, INK, 2)
                d.ell(cx, cy, .01 * h, .012 * h, fill=shade(CRIM, .8), ol=INK, w=1.5)
            else:
                d.poly([self.lp(-.026, sy + .015), self.lp(.026, sy + .015), self.lp(.02, sy + .07), self.lp(0, sy + .085),
                        self.lp(-.02, sy + .07)], (36, 30, 40), INK, 2)
                d.ell(*self.lp(0, sy + .048), .007 * h, .007 * h, fill=GOLD, ol=None)
            for side in (-1, 1):                                                       # lapels
                d.line([self.lp(side * .065, sy + .01), self.lp(side * .11 * b, -.45), self.lp(side * .07, hip + .05)], shade(coat, 1.7), 2.2)
            d.line([self.lp(-.05, -.42), self.lp(.0, -.395), self.lp(.075 * b, -.42)], GOLD, 2.2)  # watch chain
            for k in range(3):
                d.ell(*self.lp(0, -.455 + k * .035), .006 * h, .006 * h, fill=GOLD_D, ol=None)
            self.head(d, t)
        if front or not self.front_arm_late():
            self.arm(d, t, ft, back=False, sy=sy)

    def front_arm_late(self):
        return self.seated

    def arm(self, d, t, tgt, back, sy=-.62):
        L, h = self.L, self.h
        b = L.get("build", 1.0)
        side = -1 if back else 1
        sx, sy_ = self.lp(side * .14 * b, sy + .03)
        tx, ty = self.lp(*tgt)
        l1, l2 = .17 * h, .16 * h
        out = side * self.s
        (ex, ey), (hx, hy) = self.ik(sx, sy_, tx, ty, l1, l2, out)
        col = shade(L["coat"], .8 if back else 1.0)
        wdt = .056 * h * (b ** .4)
        d.line([(sx, sy_), (ex, ey), (hx, hy)], INK, wdt + 6)
        d.line([(sx, sy_), (ex, ey), (hx, hy)], col, wdt)
        cx_, cy_ = ex + (hx - ex) * .86, ey + (hy - ey) * .86                        # shirt cuff
        d.line([(cx_, cy_), (ex + (hx - ex) * .93, ey + (hy - ey) * .93)], IVORY, wdt * .8)
        d.ell(hx, hy, .03 * h, .03 * h, fill=shade(L["skin"], .9 if back else 1.0), ol=INK, w=2.5)
        thumb = math.atan2(hy - ey, hx - ex) - .9 * out
        d.ell(hx + .026 * h * math.cos(thumb), hy + .026 * h * math.sin(thumb), .012 * h, .012 * h,
              fill=shade(L["skin"], .9 if back else 1.0), ol=INK, w=2)
        self.hand_prop(d, t, hx, hy, back)

    def hand_prop(self, d, t, hx, hy, back):
        h, p = self.h, self.pose
        if back:
            return
        if p == "watch":                                                                # pocket watch in the palm
            d.ell(hx + self.s * .01 * h, hy - .03 * h, .03 * h, .03 * h, fill=GOLD, ol=INK, w=2.5)
            d.ell(hx + self.s * .01 * h, hy - .03 * h, .022 * h, .022 * h, fill=IVORY, ol=GOLD_D, w=1.5)
            a = t * 2.2
            d.line([(hx + self.s * .01 * h, hy - .03 * h), (hx + self.s * .01 * h + .016 * h * math.sin(a),
                                                            hy - .03 * h - .016 * h * math.cos(a))], INK, 1.6)
        elif p == "cigar":
            d.line([(hx, hy - .01 * h), (hx + self.s * .07 * h, hy - .02 * h)], (120, 74, 40), .016 * h)
            d.ell(hx + self.s * .072 * h, hy - .02 * h, .008 * h, .008 * h, fill=(255, 140, 60), ol=None)
        elif p == "toast":
            d.poly([(hx - .02 * h, hy - .09 * h), (hx + .02 * h, hy - .09 * h), (hx + .01 * h, hy - .03 * h),
                    (hx - .01 * h, hy - .03 * h)], (214, 222, 230), INK, 2)
            d.poly([(hx - .016 * h, hy - .07 * h), (hx + .016 * h, hy - .07 * h), (hx + .01 * h, hy - .035 * h),
                    (hx - .01 * h, hy - .035 * h)], (150, 40, 40), None, 0)
        elif p == "read":
            d.poly([(hx - .05 * h, hy - .1 * h), (hx + .07 * h, hy - .11 * h), (hx + .07 * h, hy + .02 * h),
                    (hx - .05 * h, hy + .03 * h)], (230, 222, 196), INK, 2)
            for k in range(5):
                d.line([(hx - .035 * h, hy - .085 * h + k * .02 * h), (hx + .05 * h, hy - .09 * h + k * .02 * h)], (120, 110, 90), 1.5)

    def head(self, d, t):
        L, s = self.L, self.s
        R = self.R()
        cx, cy = self.head_c(t)
        e = self.expr_at(t)
        tilt = {"worried": -4, "shock": 0, "smug": 5, "sly": 6, "sad": -7, "laugh": 4}.get(e, 0) * s
        tilt += 2.0 * math.sin(t * 1.3 + self.ph) * s
        talking = self.talk and self.talk[0] <= t <= self.talk[1]
        if talking:
            tilt += 2.5 * math.sin(t * 6 + self.ph)
        ox, oy = cx, cy + R * 1.0                                                   # neck pivot
        g = []                                                                      # deferred shapes rotated by tilt

        def P(pts):
            return rot_pts(pts, ox, oy, tilt)

        f = s * .16 * R                                                             # 3/4 view: features shift to the facing side
        skin = L["skin"]
        jowl = 1.1 if self.who == "morgan" else 1.0
        head = [(cx + R * math.cos(a) * (1 + (jowl - 1) * max(0, math.sin(a))), cy + R * 1.08 * math.sin(a))
                for a in np.linspace(0, 2 * math.pi, 56, endpoint=False)]
        hair, hcol = L["hair"]
        for side in (-1, 1):                                                        # ears
            d.poly(P(ell_pts(cx + side * R * .98 + f * .3, cy + R * .1, R * .17, R * .24)), shade(skin, .92), INK, 3)
        if hair in ("wave", "parted", "center"):                                    # back hair mass
            d.poly(P(ell_pts(cx - f * .3, cy - R * .12, R * 1.07, R * 1.02, 0, 40, 180, 360) + [(cx + R * 1.05, cy + R * .2),
                                                                                                (cx - R * 1.05, cy + R * .2)]),
                   hcol, INK, 3)
        d.poly(P(head), skin, INK, 3.5)
        # shadow crescent on the side away from the key light (inside the head outline, opaque: never punches holes)
        outer = [(cx - s * R * abs(math.cos(a)) * (1 + (jowl - 1) * max(0, math.sin(a))), cy + R * 1.08 * math.sin(a))
                 for a in np.linspace(-math.pi / 2, math.pi / 2, 24)]
        inner = [(cx - s * R * .8 * abs(math.cos(a)), cy + R * 1.08 * math.sin(a)) for a in np.linspace(math.pi / 2, -math.pi / 2, 24)]
        d.poly(P(outer + inner), shade(skin, .92), None, 0)
        d.poly(P(ell_pts(cx + f + s * R * .44, cy + R * .4, R * .15, R * .09)), mix(skin, (232, 120, 110), .35), None, 0)  # blush
        d.poly(P(ell_pts(cx + f - s * R * .4, cy + R * .4, R * .13, R * .08)), mix(shade(skin, .9), (232, 120, 110), .3), None, 0)
        if L.get("lines"):
            for side in (-1, 1):
                d.line(P([(cx + f + side * R * .62, cy - R * .04), (cx + f + side * R * .74, cy + R * .02)]), shade(skin, .7), 2)
        # --- hair on top
        if hair == "bald_sides":
            for side in (-1, 1):                                                    # white tufts above the ears
                for j, (oy_, ry_) in enumerate(((-.28, .2), (-.04, .24))):
                    d.poly(P(ell_pts(cx + side * R * .9, cy + R * oy_, R * .16, R * ry_, side * 12)), hcol, INK, 2.5)
            d.poly(P(ell_pts(cx - s * R * .3, cy - R * .74, R * .26, R * .09, -12 * s)), mix(skin, (255, 246, 232), .55), None, 0)
        elif hair == "bald":
            for side in (-1, 1):
                d.poly(P(ell_pts(cx + side * R * .9, cy - R * .02, R * .2, R * .36)), hcol, INK, 2.5)
            d.poly(P(ell_pts(cx - s * R * .3, cy - R * .74, R * .26, R * .09, -12 * s)), mix(skin, (255, 246, 232), .55), None, 0)
        else:
            top = ell_pts(cx, cy - R * .1, R * 1.04, R * 1.0, 0, 30, 190, 350)
            if hair == "parted":
                fr = [(cx + R * .98, cy - R * .2), (cx + s * R * .25, cy - R * .62), (cx - R * .98, cy - R * .25)]
            elif hair == "center":
                fr = [(cx + R * .98, cy - R * .2), (cx, cy - R * .5), (cx - R * .98, cy - R * .2)]
            else:
                fr = [(cx + R * .98, cy - R * .25), (cx + R * .5, cy - R * .52), (cx, cy - R * .62), (cx - R * .5, cy - R * .5),
                      (cx - R * .98, cy - R * .25)]
            d.poly(P(top + fr), hcol, INK, 3)
            d.line(P([(cx - s * R * .1, cy - R * .95), (cx + s * R * .3, cy - R * .7)]), shade(hcol, 1.6), 2.5)
        # --- eyes, brows
        blink = ((t + self.ph * 1.7) % 3.3) < .12
        eo = {"shock": 1.35, "worried": 1.08, "smug": .55, "sly": .5, "angry": .75, "laugh": .12, "sad": .7}.get(e, 1.0)
        if blink:
            eo = .06
        lx = 0.0
        if self.look is not None:
            lx = max(-1, min(1, (float(self.look) * W - cx) / (W * .25)))
        else:
            lx = .45 * s
        if e == "worried":
            lx += .35 * math.sin(t * 2.7 + self.ph)                                 # eyes dart
        brow_col = L.get("bcol", hcol)
        for side in (-1, 1):
            ex, ey = cx + f + side * R * .36, cy - R * .02
            rx, ry = R * .17, R * .21
            if eo < .2:
                d.line(P(ell_pts(ex, ey, rx, ry * .5, 0, 8, 20, 160)), INK, 3)
            else:
                d.poly(P(ell_pts(ex, ey, rx, ry * eo)), (252, 250, 244), INK, 2.5)
                pr = R * (.06 if e == "shock" else .085)
                d.poly(P(ell_pts(ex + lx * rx * .45, ey + ry * eo * .1, pr, pr * min(1, eo * 1.2))), (26, 18, 14), None, 0)
                d.poly(P(ell_pts(ex + lx * rx * .45 - pr * .35, ey - pr * .3, pr * .3, pr * .3)), (255, 255, 255), None, 0)
                if e in ("smug", "sly", "angry", "sad"):                            # heavy upper lid
                    d.line(P([(ex - rx * 1.05, ey - ry * eo * .55), (ex + rx * 1.05, ey - ry * eo * .55)]), INK, 3)
            # brows
            raise_ = {"worried": .1, "shock": .2, "sad": .06, "angry": -.06, "smug": .02, "sly": 0}.get(e, 0)
            if e == "sly" and side == s:
                raise_ = .12
            inner = {"worried": .1, "sad": .12, "angry": -.12, "shock": .02}.get(e, 0)
            by = ey - R * .32 - raise_ * R
            if talking:
                by -= R * .04 * max(0, math.sin(t * 5 + self.ph))
            bi = (ex - side * rx * .9, by - inner * R * (1 if True else 0))
            bo = (ex + side * rx * 1.1, by + inner * R * .4)
            thick = 5.5 if self.who in ("morgan", "banker_b") else 4
            d.line(P([bi, bo]), shade(brow_col, .62) if sum(brow_col) > 420 else brow_col, thick)
        if L.get("glasses"):
            for side in (-1, 1):
                ex = cx + f + side * R * .36
                d.poly(P(ell_pts(ex, cy - R * .02, R * .23, R * .23)), None, GOLD_D, 3)
            d.line(P([(cx + f - R * .13, cy - R * .04), (cx + f + R * .13, cy - R * .04)]), GOLD_D, 2.5)
        # --- nose
        nz = L.get("nose", "mid")
        nr = {"big": .2, "mid": .13, "small": .1}[nz]
        ncol = (222, 140, 128) if nz == "big" else shade(skin, .9)
        d.poly(P(ell_pts(cx + f * 1.4 + s * R * .05, cy + R * .2, R * nr, R * nr * .85)), ncol, INK, 2.5)
        # --- mouth
        my = cy + R * .55
        mx = cx + f * 1.2
        op = 0.0
        if talking:
            op = max(0, math.sin(t * 13 + self.ph)) * .7 + .15
        w_ = R * .28
        if e == "shock":
            d.poly(P(ell_pts(mx, my + R * .05, R * .12, R * .17)), (90, 20, 24), INK, 2.5)
        elif e == "laugh" or op > .2 or e == "angry" and talking:
            oh = R * (.2 if e == "laugh" else .05 + .16 * op)
            pts = [(mx - w_, my)] + [(mx + w_ * math.cos(a), my + oh * math.sin(a)) for a in np.linspace(0, math.pi, 14)]
            d.poly(P(pts), (110, 26, 30), INK, 2.5)
            d.poly(P([(mx - w_ * .8, my + R * .005), (mx + w_ * .8, my + R * .005), (mx + w_ * .7, my + oh * .3),
                      (mx - w_ * .7, my + oh * .3)]), (250, 248, 240), None, 0)
        elif e in ("worried", "sad", "angry"):
            d.line(P([(mx - w_ * .8, my + R * .06), (mx - w_ * .3, my - R * .01), (mx + w_ * .3, my - R * .01),
                      (mx + w_ * .8, my + R * .06)]), INK, 3)
            if e == "worried":
                d.line(P([(mx - w_ * .7, my + R * .03), (mx - w_ * .25, my - R * .02), (mx + w_ * .2, my + R * .02),
                          (mx + w_ * .7, my - R * .01)]), INK, 3)
        elif e in ("smug", "sly"):
            d.line(P([(mx - s * w_ * .8, my + R * .02), (mx, my + R * .05), (mx + s * w_ * .9, my - R * .07)]), INK, 3)
        else:
            d.line(P([(mx - w_ * .8, my - R * .01), (mx, my + R * .07), (mx + w_ * .8, my - R * .01)]), INK, 3)
        # --- facial hair (over the mouth)
        bd, bc = L.get("beard"), L.get("bcol", hcol)
        if bd == "walrus":
            top = [(mx + R * .52 * math.cos(a), my - R * .08 - R * .16 * math.sin(a)) for a in np.linspace(math.pi, 0, 12)]
            bot = []
            for i_, u in enumerate(np.linspace(1, -1, 13)):                          # scalloped droop over the lip
                bot.append((mx + R * .62 * u, my + R * (.16 - .1 * abs(u)) + (R * .05 if i_ % 2 else 0)))
            d.poly(P(top + bot), bc, INK, 2.5)
            for u in (-.3, 0, .3):
                d.line(P([(mx + R * u, my - R * .12), (mx + R * u * 1.2, my + R * .06)]), shade(bc, .7), 2)
        elif bd == "handlebar":
            d.poly(P([(mx - R * .52, my - R * .14), (mx - R * .3, my - R * .14), (mx, my - R * .1), (mx + R * .3, my - R * .14),
                      (mx + R * .52, my - R * .14), (mx + R * .3, my - R * .02), (mx, my - R * .02), (mx - R * .3, my - R * .02)]),
                   bc, INK, 2.5)
        elif bd == "small":
            d.poly(P(ell_pts(mx, my - R * .1, R * .24, R * .07)), bc, INK, 2)
        elif bd == "chops":
            for side in (-1, 1):
                d.poly(P([(cx + side * R * .97, cy - R * .1), (cx + side * R * .78, cy - R * .1), (cx + side * R * .62, cy + R * .6),
                          (cx + side * R * .82, cy + R * .8), (cx + side * R * 1.0, cy + R * .4)]), bc, INK, 2.5)
        elif bd == "full":
            d.poly(P([(cx - R * .95, cy + R * .1), (cx - R * .75, cy + R * .5), (mx - R * .3, my + R * .12), (mx + R * .3, my + R * .12),
                      (cx + R * .75, cy + R * .5), (cx + R * .95, cy + R * .1), (cx + R * .9, cy + R * .9), (cx, cy + R * 1.5),
                      (cx - R * .9, cy + R * .9)]), bc, INK, 3)
            d.poly(P([(mx - R * .4, my - R * .02), (mx, my - R * .16), (mx + R * .4, my - R * .02), (mx, my + R * .04)]),
                   shade(bc, .9), INK, 2)
        elif bd == "goatee":
            d.poly(P([(mx - R * .14, my + R * .12), (mx + R * .14, my + R * .12), (mx, my + R * .42)]), bc, INK, 2)
            d.poly(P(ell_pts(mx, my - R * .1, R * .22, R * .06)), bc, INK, 2)
        if self.sweat or e == "worried" and (t + self.ph) % 2.6 < 1.6:               # sweat drop slides down the temple
            u = ((t + self.ph) % 2.6) / 1.6
            sx_, sy_ = cx - s * R * .78, cy - R * .5 + u * R * .6
            d.poly(P([(sx_, sy_ - R * .16)] + ell_pts(sx_, sy_, R * .09, R * .1, 0, 12, -20, 200)), (170, 220, 245), INK, 2)
        if self.pose == "cigar" or (self.who == "morgan" and self.pose == "cards"):
            pass


# ----------------------------------------------------------------------------- sets (2x cached bitmaps)
def _books(p, x0, x1, y0, y1, seed):
    rng = np.random.default_rng(seed)
    cols = [(122, 40, 30), (84, 56, 30), (140, 104, 48), (64, 78, 56), (104, 36, 28), (96, 74, 46), (150, 116, 62), (54, 48, 66)]
    x = x0
    while x < x1:
        bw = float(rng.uniform(8, 18))
        top = y0 + float(rng.uniform(0, (y1 - y0) * .14))
        c = cols[int(rng.integers(len(cols)))]
        lean = float(rng.uniform(-1, 1)) if rng.uniform() < .08 else 0
        p.poly([(x, y1), (x + lean * 6, top), (min(x + bw - 2, x1) + lean * 6, top), (min(x + bw - 2, x1), y1)], c, (30, 20, 12), 1)
        p.rect(x + 2, top + (y1 - top) * .16, min(x + bw - 4, x1), top + (y1 - top) * .19, fill=GOLD_D)
        p.rect(x + 2, top + (y1 - top) * .8, min(x + bw - 4, x1), top + (y1 - top) * .83, fill=GOLD_D)
        x += bw


def _damask(p, x0, y0, x1, y1, base, dark, step=64):
    p.rect(x0, y0, x1, y1, fill=base)
    for j, yy in enumerate(range(int(y0), int(y1), step)):
        for xx in range(int(x0) + (step // 2 if j % 2 else 0), int(x1), step):
            p.poly([(xx, yy - step * .32), (xx + step * .2, yy), (xx, yy + step * .32), (xx - step * .2, yy)], dark, None, 0)
            p.poly(ell_pts(xx, yy, step * .06, step * .06), shade(dark, .85), None, 0)


def _frame_painting(p, x0, y0, x1, y1, scene_col):
    p.rect(x0 - 16, y0 - 16, x1 + 16, y1 + 16, fill=GOLD_D, ol=INK, w=3)
    p.rect(x0 - 9, y0 - 9, x1 + 9, y1 + 9, fill=GOLD, ol=None)
    p.rect(x0, y0, x1, y1, fill=scene_col, ol=INK, w=2)
    w, h = x1 - x0, y1 - y0                                                            # dark old-master portrait
    p.poly(ell_pts(x0 + w * .5, y0 + h * .4, w * .17, h * .17), (170, 130, 96), None, 0)
    p.poly([(x0 + w * .2, y1), (x0 + w * .3, y0 + h * .62), (x0 + w * .7, y0 + h * .62), (x0 + w * .8, y1)], (40, 28, 22), None, 0)
    p.poly(ell_pts(x0 + w * .5, y0 + h * .3, w * .2, h * .12), (36, 26, 20), None, 0)


def set_east_room():
    p = D(W / 2, H / 2, 2.0, W * 2, H * 2, 1)
    p.rect(0, 0, W, H, fill=(64, 44, 28))
    p.rect(0, 0, W, 70, fill=(90, 66, 34))                                             # painted ceiling band
    for xx in range(0, W, 120):
        p.poly(ell_pts(xx + 60, 35, 40, 18), (120, 86, 40), GOLD_D, 2)
    p.line([(0, 70), (W, 70)], GOLD, 5)
    for ti, (a, b) in enumerate(((.1, .33), (.38, .6))):                               # two book tiers + gallery
        p.rect(0, a * H - 10, W, b * H + 8, fill=(44, 30, 18))
        for sx in range(0, W, 200):
            _books(p, sx + 12, sx + 190, a * H, b * H, 300 + ti * 31 + sx)
            p.rect(sx, a * H - 10, sx + 10, b * H + 8, fill=(70, 48, 28))
        ry = b * H + 12
        p.rect(0, ry, W, ry + 12, fill=(82, 58, 30))
        p.line([(0, ry), (W, ry)], GOLD, 4)
        for bx in range(6, W, 22):
            p.line([(bx, ry + 12), (bx, ry + 40)], GOLD_D, 3)
        p.line([(0, ry + 42), (W, ry + 42)], GOLD_D, 4)
    p.rect(0, .67 * H, W, .86 * H, fill=(78, 50, 30), ol=INK, w=2)                    # walnut panelling
    for xx in range(20, W, 160):
        p.rect(xx, .69 * H, xx + 136, .84 * H, fill=(92, 60, 34), ol=(50, 32, 18), w=3)
    # fireplace + tapestry (the East Room's real 16th-century tapestry hangs over the fireplace)
    p.rect(W * .38, .14 * H, W * .62, .5 * H, fill=(110, 84, 60), ol=GOLD_D, w=6)
    p.rect(W * .39, .155 * H, W * .61, .485 * H, fill=(132, 104, 72), ol=None)
    tx0, tx1, ty0, ty1 = W * .39, W * .61, .155 * H, .485 * H                      # woven landscape: sky, hills, trees, rider
    p.rect(tx0, ty0, tx1, ty0 + (ty1 - ty0) * .45, fill=(150, 132, 100))
    p.poly([(tx0, ty1), (tx0, ty0 + (ty1 - ty0) * .55), (tx0 + 120, ty0 + (ty1 - ty0) * .42), (tx0 + 260, ty0 + (ty1 - ty0) * .56),
            (tx1 - 150, ty0 + (ty1 - ty0) * .4), (tx1, ty0 + (ty1 - ty0) * .52), (tx1, ty1)], (96, 98, 64), None, 0)
    for k, tx in enumerate((tx0 + 50, tx0 + 140, tx1 - 90, tx1 - 40)):
        p.rect(tx - 5, ty0 + (ty1 - ty0) * .45, tx + 5, ty0 + (ty1 - ty0) * .7, fill=(70, 50, 34))
        p.poly(ell_pts(tx, ty0 + (ty1 - ty0) * .38, 36, 52), (70, 84, 52), None, 0)
    hx, hy = W * .5, ty0 + (ty1 - ty0) * .7                                             # horse + rider
    p.poly(ell_pts(hx, hy, 46, 18), (110, 76, 50), None, 0)
    for lx in (-32, -18, 22, 36):
        p.rect(hx + lx - 3, hy + 8, hx + lx + 3, hy + 40, fill=(110, 76, 50))
    p.poly([(hx + 38, hy - 6), (hx + 62, hy - 30), (hx + 70, hy - 22), (hx + 46, hy + 4)], (110, 76, 50), None, 0)
    p.poly(ell_pts(hx - 4, hy - 30, 10, 20), (130, 40, 36), None, 0)
    p.poly(ell_pts(hx - 4, hy - 56, 8, 8), (176, 140, 110), None, 0)
    for yy in range(int(ty0), int(ty1), 6):                                             # weave lines
        p.line([(tx0, yy), (tx1, yy)], (80, 64, 44), 1, a=255) if (yy // 6) % 5 == 0 else None
    p.rect(W * .41, .55 * H, W * .59, .86 * H, fill=(168, 150, 124), ol=INK, w=3)    # marble mantel
    p.rect(W * .4, .54 * H, W * .6, .575 * H, fill=(190, 172, 146), ol=INK, w=3)
    p.rect(W * .445, .62 * H, W * .555, .86 * H, fill=(24, 14, 10), ol=INK, w=3)
    for cx in (.06, .94, .3, .7):                                                     # marble pilasters
        x0, x1 = cx * W - 34, cx * W + 34
        p.rect(x0, 70, x1, .86 * H, fill=(170, 152, 124), ol=INK, w=2)
        p.rect(x0 + 8, 70, x0 + 16, .86 * H, fill=(196, 182, 156))
        p.rect(x1 - 14, 70, x1 - 6, .86 * H, fill=(132, 116, 92))
        p.rect(x0 - 10, 70, x1 + 10, 100, fill=GOLD_D, ol=INK, w=2)
    p.rect(0, .86 * H, W, H, fill=(88, 22, 24))                                        # crimson rug, gold border
    p.rect(0, .875 * H, W, .885 * H, fill=GOLD_D)
    for i in range(18):
        p.poly(ell_pts(i * 115 + 50, .94 * H, 30, 8), (120, 40, 34), None, 0)
    for cx in (.2, .8):                                                               # velvet armchairs
        x = cx * W
        p.rect(x - 70, .7 * H, x + 70, .86 * H, fill=(120, 26, 30), ol=INK, w=3)
        p.poly(ell_pts(x, .7 * H, 70, 26, 0, 20, 180, 360), (136, 32, 36), INK, 3)
        for sx in (-62, 62):
            p.rect(x + sx - 10, .76 * H, x + sx + 10, .87 * H, fill=(100, 22, 26), ol=INK, w=2)
    return p.lay.convert("RGB")


def set_study_night():
    p = D(W / 2, H / 2, 2.0, W * 2, H * 2, 1)
    _damask(p, 0, 60, W, .7 * H, (124, 26, 28), (104, 20, 24))                        # the West Room's red silk walls
    p.rect(0, 0, W, 60, fill=(70, 46, 26))
    for xx in range(0, W, 160):
        p.rect(xx, 0, xx + 150, 52, fill=(90, 62, 34), ol=GOLD_D, w=2)
    p.line([(0, 60), (W, 60)], GOLD, 5)
    _frame_painting(p, W * .14, .14 * H, W * .27, .42 * H, (60, 46, 32))
    _frame_painting(p, W * .73, .12 * H, W * .87, .38 * H, (52, 42, 34))
    p.rect(0, .7 * H, W, .86 * H, fill=(70, 44, 26), ol=INK, w=2)
    for xx in range(20, W, 180):
        p.rect(xx, .72 * H, xx + 156, .84 * H, fill=(86, 56, 32), ol=(50, 32, 18), w=3)
    p.rect(W * .82, .48 * H, W * .99, .86 * H, fill=(150, 130, 104), ol=INK, w=3)    # fireplace right
    p.rect(W * .86, .58 * H, W * .95, .86 * H, fill=(26, 14, 10), ol=INK, w=3)
    p.rect(W * .8, .46 * H, W * 1.0, .5 * H, fill=(176, 156, 128), ol=INK, w=3)
    p.rect(0, .86 * H, W, H, fill=(60, 30, 22))
    p.rect(0, .9 * H, W, .91 * H, fill=(90, 50, 30))
    return p.lay.convert("RGB")


def set_bitmap(name):
    key = ("set", name)
    if key not in _C:
        _C[key] = {"east_room": set_east_room, "study_night": set_study_night}[name]()
    return _C[key]


LIGHTS = {   # world (x, y, rx, ry, strength, colour): warm practicals that light the frame (multiply map) + bloom
    "east_room": [(.5, .74, .18, .2, 1.2, (255, 150, 70)), (.24, .56, .2, .36, 1.0, (255, 206, 140)),
                  (.76, .56, .2, .36, 1.0, (255, 206, 140)), (.5, .55, .36, .36, .75, (255, 214, 160))],
    "study_night": [(.6, .7, .24, .3, 1.35, (255, 196, 116)), (.9, .76, .12, .16, 1.0, (255, 140, 60)),
                    (.45, .45, .3, .36, .7, (255, 190, 140))],
}
BULBS = {"east_room": [(.5, .76, 1, (255, 140, 50)), (.3, .2, 0, (255, 214, 150)), (.7, .2, 0, (255, 214, 150))],
         "study_night": [(.905, .78, 1, (255, 130, 50))]}


def light_map(name, amb=.2):
    key = ("lm", name)
    if key not in _C:
        h2, w2 = H // 2, W // 2
        yy, xx = np.mgrid[0:h2, 0:w2].astype(np.float32)
        acc = np.full((h2, w2, 3), amb, np.float32)
        for x, y, rx, ry, s, col in LIGHTS[name]:
            g = np.exp(-1.3 * (((xx / w2 - x) / rx) ** 2 + ((yy / h2 - y) / ry) ** 2)) * s
            acc += g[:, :, None] * (np.array(col, np.float32) / 255.0)
        vx = np.linspace(-1, 1, w2, dtype=np.float32)[None, :]
        vy = np.linspace(-1, 1, h2, dtype=np.float32)[:, None]
        acc *= np.clip(1 - .3 * (vx ** 2 + vy ** 2), .55, 1)[:, :, None]          # cinema vignette
        _C[key] = np.clip(acc, 0, 1.6)
    return _C[key]


def crop_cam(img_np_or_im, cx, cy, k, scale):
    """crop the world rect seen by the camera out of a world-sized (x scale) image and size it to W x H."""
    im = img_np_or_im
    ww, hh = W / k, H / k
    x0, y0 = (cx - ww / 2) * scale, (cy - hh / 2) * scale
    return im.transform((W, H), Image.EXTENT, (x0, y0, x0 + ww * scale, y0 + hh * scale), resample=Image.BILINEAR)


# ----------------------------------------------------------------------------- the kind
class Toon(Kind):
    def __init__(self, scene, spec):
        super().__init__(scene, spec)
        p = self.p
        self.set = str(p.get("set", ""))
        if self.set not in SETS:
            raise ValueError(f"toon set not built: {self.set!r}")
        self.fy = float(p.get("floor", .9)) * H
        self.ch = float(p.get("height", .56)) * H
        self.chars = [Char(c, i, self.fy, self.ch) for i, c in enumerate(p.get("chars") or [])]
        cam = dict(p.get("cam") or {})
        self.shot = str(cam.get("shot", "wide"))
        self.focus = cam.get("focus")
        self.move = str(cam.get("move", scene.sc.get("cam", "push")))
        self.table = p.get("table")                              # {x, y, w, cards: true, candle: true}
        self.label = str(p.get("label", "") or "")
        if self.table:
            top = self.table_xy()[1] - .05 * H
            for c in self.chars:
                c.table_y = (top + .012 * H - c.fy) / c.h
        self.ev(.02, "m_pan")
        for c in self.chars:
            if c.expr2 and c.at2 < self.d:
                self.ev(c.at2, "m_ping" if c.expr2 in ("shock", "worried") else "m_draw")
        if any(c.pose == "cards" for c in self.chars):
            for k in range(int(self.d / 1.1)):
                self.ev(.4 + k * 1.1, "m_draw")

    def camera(self, t):
        k0 = SHOT_K.get(self.shot, 1.0)
        if self.focus is not None and 0 <= int(self.focus) < len(self.chars):
            c = self.chars[int(self.focus)]
            hx, hy = c.head_c(t)
            fx, fy = hx, hy + c.R() * (2.2 if self.shot == "medium" else .9 if self.shot == "close" else .25)
        else:
            fx, fy = W / 2, H / 2
        e = ease(t / max(self.d, .1))
        m = self.move
        k, dx, kb = k0, 0.0, None
        if m == "push":
            k = k0 * (1.0 + .1 * e)
        elif m == "pull":
            k = k0 * (1.12 - .1 * e)
        elif m == "pan-l":
            k, dx = k0 * 1.06, (60 - 120 * e) / k0
        elif m == "pan-r":
            k, dx = k0 * 1.06, (-60 + 120 * e) / k0
        elif m == "dolly":                                       # vertigo: subject holds size, background stretches
            k, kb = k0 * (1.0 + .04 * e), k0 * (1.0 + .04 * e) / (1 + .22 * e)
        cx, cy = fx + dx, fy
        hw, hh = W / (2 * k), H / (2 * k)                        # keep the frame inside the set
        cx, cy = min(max(cx, hw), W - hw), min(max(cy, hh), H - hh)
        return cx, cy, k, kb

    def frame(self, t):
        cx, cy, k, kb = self.camera(t)
        kbg = kb or (1 + (k - 1) * .93)
        bgx = W / 2 + (cx - W / 2) * .97
        hw, hh = W / (2 * kbg), H / (2 * kbg)
        bgx, bgy = min(max(bgx, hw), W - hw), min(max(cy, hh), H - hh)
        bg = crop_cam(set_bitmap(self.set), bgx, bgy, kbg, 2.0)
        blur = max(0.0, (k - 1.2) * 3.2)
        if blur > .4:
            bg = bg.filter(ImageFilter.GaussianBlur(blur))
        im = bg.convert("RGBA")
        d = D(cx, cy, k)
        for c in self.chars:
            c.body(d, t)
        if self.table:
            self.draw_table(d, t)
            for c in self.chars:
                if c.front_arm_late():
                    c.body(d, t, front=True)
        im.alpha_composite(d.image())
        # lighting: multiply by the set's light map (follows the camera), then bloom the practicals
        lm = light_map(self.set)
        fl = .94 + .05 * math.sin(t * 8.7) * math.sin(t * 3.3 + 1)
        lmi = Image.fromarray((np.clip(lm / 1.6, 0, 1) * 255).astype(np.uint8))
        lmc = np.asarray(crop_cam(lmi, cx, cy, k, .5), np.float32) / 255 * 1.6 * fl
        arr = np.asarray(im.convert("RGB"), np.float32) * lmc
        out = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8)).convert("RGBA")
        self.bloom(out, t, cx, cy, k)
        return out

    def bloom(self, im, t, cx, cy, k):
        g = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        gd = ImageDraw.Draw(g)
        for x, y, fire, col in BULBS.get(self.set, []):
            sx, sy = (x * W - cx) * k + W / 2, (y * H - cy) * k + H / 2
            fl = 1 + (.12 * math.sin(t * 11 + x * 9) if fire else .03 * math.sin(t * 7))
            for r, a in ((120, 26), (70, 40), (34, 70)):
                rr = r * k * fl
                gd.ellipse((sx - rr, sy - rr * (.8 if fire else 1), sx + rr, sy + rr * (.8 if fire else 1)), fill=col + (a,))
        if self.table and self.table.get("candle", True):
            tx, ty = self.table_xy()
            sx, sy = (tx - cx) * k + W / 2, (ty - .2 * H - cy) * k + H / 2
            for r, a in ((140, 22), (60, 40), (22, 90)):
                rr = r * k * (1 + .06 * math.sin(t * 13))
                gd.ellipse((sx - rr, sy - rr, sx + rr, sy + rr), fill=(255, 190, 110, a))
        im.alpha_composite(g.filter(ImageFilter.GaussianBlur(18)))

    def table_xy(self):
        tb = self.table
        return float(tb.get("x", .5)) * W, float(tb.get("y", .78)) * H

    def draw_table(self, d, t):
        tb = self.table
        tx, ty = self.table_xy()
        tw = float(tb.get("w", .34)) * W
        top = ty - .05 * H
        d.poly([(tx - tw / 2, top), (tx + tw / 2, top), (tx + tw / 2 + 30, ty + .02 * H), (tx - tw / 2 - 30, ty + .02 * H)],
               (40, 92, 58), INK, 3.5)                                                # green baize
        d.rect(tx - tw / 2 - 30, ty + .02 * H, tx + tw / 2 + 30, ty + .06 * H, fill=(84, 52, 28), ol=INK, w=3)
        for lx in (tx - tw / 2 - 10, tx + tw / 2 + 10):
            d.rect(lx - 12, ty + .06 * H, lx + 12, H + 40, fill=(70, 42, 22), ol=INK, w=3)
        if tb.get("cards", True):                                                   # patience tableau, a card lands each beat
            n = int(t / 1.1) + 1
            cw, chh = tw / 13, .05 * H
            for col in range(7):
                for row in range(min(col + 1, 3)):
                    idx = col * 3 + row
                    cxx = tx - tw * .4 + col * cw * 1.7
                    cyy = top + .006 * H + row * chh * .22
                    if idx > 6 + n * 2:
                        continue
                    red = (idx * 7) % 3 == 0
                    d.poly([(cxx, cyy), (cxx + cw, cyy), (cxx + cw * 1.08, cyy + chh * .5), (cxx + .08 * cw, cyy + chh * .5)],
                           IVORY, INK, 2)
                    d.ell(cxx + cw * .54, cyy + chh * .25, cw * .14, chh * .08, fill=CRIM if red else INK, ol=None)
        if tb.get("candle", True):
            cx_, cy_ = tx + tw * .36, top - .02 * H
            d.rect(cx_ - 10, cy_ - .14 * H, cx_ + 10, cy_, fill=IVORY, ol=INK, w=2)
            d.ell(cx_, cy_ - .14 * H - 16, 9, 18 + 3 * math.sin(t * 13), fill=(255, 200, 90), ol=None)
            d.ell(cx_, cy_ + 4, 34, 10, fill=GOLD_D, ol=INK, w=2)
        if tb.get("glass", True):
            gx, gy = tx - tw * .36, top - .01 * H
            d.poly([(gx - 22, gy - 70), (gx + 22, gy - 70), (gx + 14, gy - 26), (gx - 14, gy - 26)], (196, 186, 170), INK, 2)
            d.poly([(gx - 17, gy - 48), (gx + 17, gy - 48), (gx + 13, gy - 28), (gx - 13, gy - 28)], (176, 96, 34), None, 0)
            d.line([(gx, gy - 26), (gx, gy - 4)], INK, 4)
            d.ell(gx, gy - 4, 18, 5, fill=(196, 186, 170), ol=INK, w=2)
