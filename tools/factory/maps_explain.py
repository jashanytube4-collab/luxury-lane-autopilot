"""Explainer + doc kinds for the maps engine (Boardroom Wars, 2026-12-16, Opus director): full-frame motion graphics in the
channel palette (umber paper, gold, crimson, ivory) that SHOW what the voice says - never a word card.

  explainer: {name, chips, at}    built: money_web, stop_crash, squeeze
  doc:       {kind, lines, sign, stamp, at}    built: certificate

  money_web  a silhouette hand (frock-coat sleeve, white cuff) rises; gold threads shoot from its fingertips to nine buildings
             (3 banks, 3 trust companies with vault doors, 3 exchange houses with a flag); gold pulses run down the threads into
             the hand, then the fingers close and the buildings are tugged in. chips = one small pill per group (unspoken names).
  stop_crash a red price line falls step by step across a ledger chart while the bank row under it shakes; a bronze door slams
             in, the line hits it (sparks + ring), the key turns, the line comes out the other side gold and level, the banks
             light up gold.
  squeeze    grey traders stand in a row; two gold brackets close on them (chevrons pressing), they bunch up, turn red and throw
             their hands up, while a gold price line climbs the back wall to an arrow. chips[0] = pill under the group.
  certificate a share certificate slides in on a leather blotter; the guilloche border draws round it, a copper-mine engraving
             draws itself, the title (lines[0]) engraves letter by letter, ink lines + signatures, seal, then the stamp slams and
             more certificates slide under it (a stack being bought up).

Unknown names / doc kinds raise (never a silent swap). Every frame is lit from frame one; camera push (or the shot's cam word).
"""
import math

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from .maps_ff import H, W, Kind, stage_pool
from .maps_stage import CRIM, GOLD, GOLD_D, IVORY, MUTED, RIM, SIL, Pen, figure, finish, key_shape, vgrad
from .tech import ease, font, mix, out_back, prog

EXPLAINERS = ("money_web", "stop_crash", "squeeze")
DOCS = ("certificate",)
PAPER = (226, 214, 180)
INKC = (52, 40, 28)
GREEN = (58, 96, 70)
BRONZE, BRONZE_D = (128, 88, 46), (78, 52, 28)
GREYF = (98, 92, 84)
_C = {}


def supported(sc):
    ex, doc = sc.get("explainer"), sc.get("doc")
    if ex:
        return str(ex.get("name")) in EXPLAINERS
    if doc:
        return str(doc.get("kind")) in DOCS
    return False


def make(scene, k):
    return {"explainer": Explainer, "doc": Doc}[k](scene, scene.sc[k])


# ----------------------------------------------------------------------------- shared pieces
def paper_bg(kind="ledger"):
    """umber paper with faint ledger lines (cached RGBA)."""
    if ("bg", kind) not in _C:
        arr = vgrad((40, 31, 21), (24, 18, 12))
        im = finish(arr, seed=11, vig=.3)
        p = Pen()
        if kind == "ledger":
            for i in range(1, 18):
                p.line([(0, i * H / 18), (W, i * H / 18)], GOLD_D, 1.2, a=34)
            for x in (.08, .085):
                p.line([(x * W, 0), (x * W, H)], CRIM, 1.5, a=50)
        else:                                                               # desk: dark wood + green leather blotter
            for i in range(14):
                y = i * H / 14 + 20
                p.line([(0, y), (W, y + 30 * math.sin(i))], (64, 44, 26), 3, a=60)
            p.rect(.1 * W, .08 * H, .9 * W, .94 * H, fill=(30, 56, 42), a=255)
            p.rect(.1 * W, .08 * H, .9 * W, .94 * H, outline=(96, 72, 40), width=10)
            for cx in (.1, .9):
                for cy in (.08, .94):
                    p.poly([(cx * W - 60 * (1 if cx < .5 else -1) * 0, cy * H), (cx * W + (90 if cx < .5 else -90), cy * H),
                            (cx * W, cy * H + (90 if cy < .5 else -90))], (86, 60, 34))
        im.alpha_composite(p.image())
        _C[("bg", kind)] = im
    return _C[("bg", kind)]


def warp(im, k, dx=0.0, dy=0.0, rot=0.0):
    if abs(rot) > 1e-4:
        im = im.rotate(rot, resample=Image.BILINEAR, center=(W / 2, H / 2))
    a = 1.0 / k
    c = W / 2 - (W / 2 + dx) / k
    f = H / 2 - (H / 2 + dy) / k
    return im.transform((W, H), Image.AFFINE, (a, 0, c, 0, a, f), resample=Image.BILINEAR)


def cam(word, t, d):
    e = ease(t / max(d, .1))
    if word == "pull":
        return 1.1 - .08 * e, 0.0
    if word == "pan-l":
        return 1.07, -46 + 92 * e
    if word == "pan-r":
        return 1.07, 46 - 92 * e
    return 1.02 + .07 * e, 0.0


def building(pen, cx, by, w, kind="bank", col=IVORY, a=255, lit=0.0):
    """small flat building icon standing on (cx, by): bank = temple front, trust = block with a round vault door,
    exchange = wide front with a flag on the roof. lit 0..1 fills the windows gold."""
    h = w * .9
    x0, x1 = cx - w / 2, cx + w / 2
    pen.rect(x0 - w * .06, by - h * .08, x1 + w * .06, by, fill=col, a=a)                 # steps
    if kind == "bank":
        pen.poly([(x0 - w * .06, by - h * .78), (cx, by - h * 1.05), (x1 + w * .06, by - h * .78)], col, a)
        pen.rect(x0, by - h * .8, x1, by - h * .72, fill=col, a=a)
        for i in range(4):
            xx = x0 + w * (.1 + i * .27)
            pen.rect(xx, by - h * .72, xx + w * .1, by - h * .08, fill=col, a=a)
        if lit > 0:
            pen.rect(x0 + w * .22, by - h * .66, x1 - w * .22, by - h * .1, fill=GOLD, a=int(a * lit * .8))
    elif kind == "trust":
        pen.rect(x0, by - h * 1.0, x1, by - h * .08, fill=col, a=a)
        pen.rect(x0 - w * .04, by - h * 1.06, x1 + w * .04, by - h * .98, fill=col, a=a)
        pen.ell(cx, by - h * .5, w * .24, fill=GOLD if lit > .5 else (70, 56, 40), a=a)
        pen.ell(cx, by - h * .5, w * .24, outline=(40, 30, 20), width=w * .035, a=a)
        for ang in range(0, 360, 60):
            r = math.radians(ang)
            pen.line([(cx, by - h * .5), (cx + math.cos(r) * w * .18, by - h * .5 + math.sin(r) * w * .18)], (40, 30, 20),
                     w * .025, a)
    else:                                                                   # exchange
        ww = w * 1.15
        pen.rect(cx - ww / 2, by - h * .86, cx + ww / 2, by - h * .08, fill=col, a=a)
        pen.poly([(cx - ww / 2, by - h * .86), (cx, by - h * 1.02), (cx + ww / 2, by - h * .86)], col, a)
        for i in range(3):
            xx = cx - ww * .36 + i * ww * .32
            pen.rect(xx, by - h * .62, xx + ww * .14, by - h * .2, fill=GOLD if lit > .5 else (70, 56, 40), a=a)
        pen.line([(cx, by - h * 1.02), (cx, by - h * 1.42)], col, w * .03, a)
        pen.poly([(cx, by - h * 1.42), (cx + w * .32, by - h * 1.34), (cx, by - h * 1.26)], CRIM, a)


def chip(im, xy, text, alpha):
    from .maps import pill
    if text and alpha > 0:
        pill(im, xy, text, 28, anchor="m", alpha=min(alpha, 1.0), under=GOLD)


# ----------------------------------------------------------------------------- explainers
class Explainer(Kind):
    def __init__(self, scene, spec):
        super().__init__(scene, spec)
        self.name = str(self.p.get("name", ""))
        if self.name not in EXPLAINERS:
            raise ValueError(f"explainer not built: {self.name!r} (render with plan_apply --without explainer)")
        self.t0 = float(self.p.get("at", 0.0))
        self.chips = [str(c).upper() for c in (self.p.get("chips") or []) if str(c).strip()]
        self.cam = str(scene.sc.get("cam", "push"))
        self.ev(0.02, "m_thud")
        getattr(self, "init_" + self.name)()

    def frame(self, t):
        tt = t - self.t0
        k, dx = cam(self.cam, t, self.d)
        bg = paper_bg("ledger")
        im = warp(bg, 1 + (k - 1) * .5, dx * .5 + math.sin(t * .4) * 6).copy()
        lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        txt = getattr(self, "draw_" + self.name)(lay, tt)
        im.alpha_composite(warp(lay, k, dx, getattr(self, "shake", 0.0)))
        for (x, y), s, a in txt:                                            # chips follow the camera
            chip(im, ((x - W / 2) * k + W / 2 + dx, (y - H / 2) * k + H / 2), s, a)
        return im

    # --- money_web --------------------------------------------------------------
    def init_money_web(self):
        self.palm = (W / 2, H * .82)
        self.banks = []
        for j, a in enumerate(np.linspace(-62, 62, 9)):
            r = math.radians(a)
            self.banks.append(dict(x=W / 2 + .4 * W * math.sin(r), y=H * .82 - .56 * H * math.cos(r) + 40,
                                   kind=("bank", "trust", "exchange")[j // 3], at=.5 + j * .13, finger=int(round(j * 4 / 8))))
        self.ev(self.t0 + .15, "m_pan")
        self.ev(self.t0 + .45, "m_draw")
        for g in range(3):
            self.ev(self.t0 + .62 + g * .39, "m_ping")
        self.ev(self.t0 + 2.7, "m_thud")

    def hand(self, pen, t, curl, rise):
        cx, cy = self.palm[0], self.palm[1] + (1 - rise) * 380 - 40 * curl / .3
        pen.poly([(cx - 150, H + 20), (cx - 120, cy + 150), (cx + 120, cy + 150), (cx + 150, H + 20)], (24, 17, 12))   # sleeve
        pen.rect(cx - 124, cy + 112, cx + 124, cy + 158, fill=IVORY)                                                     # cuff
        pen.ell(cx, cy + 135, 8, fill=GOLD)                                                                              # cufflink
        palm = [(cx - 104, cy - 70), (cx + 104, cy - 74), (cx + 112, cy + 40), (cx + 86, cy + 116), (cx - 86, cy + 116),
                (cx - 112, cy + 40)]
        pen.line(palm + palm[:1], RIM, 7, a=120)
        pen.poly(palm, SIL)
        tips = []
        for i, (ang, ln) in enumerate(((-34, 175), (-12, 205), (8, 200), (27, 170), (-78, 140))):
            base = (cx + 80 * math.sin(math.radians(ang * 1.4)), cy - 70) if i < 4 else (cx - 88, cy + 26)
            a = math.radians(ang * (1 - .45 * curl) if i < 4 else ang + 40 * curl)
            L = ln * (1 - .42 * curl)
            mid = (base[0] + math.sin(a) * L * .5, base[1] - math.cos(a) * L * .5)
            tip = (base[0] + math.sin(a + .25 * curl * (1 if i < 2 else -1)) * L, base[1] - math.cos(a) * L)
            for w_, col, al in ((40, RIM, 120), (34, SIL, 255)):
                pen.line([base, mid, tip], col, w_, al)
                pen.ell(tip[0], tip[1], w_ / 2, fill=col, a=al)
            tips.append(tip)
        return tips

    def draw_money_web(self, lay, t):
        rise = .6 + .4 * out_back(prog(t, -.05, .5))
        curl = .3 * prog(t, 2.6, 3.3)
        tug = .25 * curl
        glow_ = stage_pool(W / 2, H * .55, 820, 520, int(90 + 40 * curl), (255, 200, 120))
        lay.alpha_composite(glow_)
        hp = Pen()
        tips = self.hand(hp, t, curl, rise)
        pen = Pen()
        txt = []
        for j, b in enumerate(self.banks):
            p = prog(t, b["at"], b["at"] + .45)
            bx = b["x"] + (self.palm[0] - b["x"]) * tug
            by = b["y"] + (self.palm[1] - b["y"]) * tug
            tip = tips[b["finger"]]
            if p > 0:
                ex, ey = tip[0] + (bx - tip[0]) * p, tip[1] + (by - tip[1]) * p
                pen.line([tip, (ex, ey)], GOLD, 10, a=50)
                pen.line([tip, (ex, ey)], GOLD, 3.2, a=235)
            pop = prog(t, b["at"] + .3, b["at"] + .65)
            sz = 96 * (1 + .18 * math.sin(math.pi * pop))
            building(pen, bx, by, sz, b["kind"], mix(MUTED, IVORY, pop), a=int(120 + 135 * pop),
                     lit=prog(t, b["at"] + .9, b["at"] + 1.3))
            if p >= 1:                                                      # money pulses run down into the hand
                for q in range(2):
                    ph = ((t - b["at"] - .45) * .9 + q * .5 + j * .07) % 1.0
                    px, py = bx + (tip[0] - bx) * ph, by + (tip[1] - by) * ph
                    pen.ell(px, py, 9, fill=GOLD, a=int(255 * math.sin(math.pi * ph)))
                    pen.ell(px, py, 20, fill=GOLD, a=int(70 * math.sin(math.pi * ph)))
            if j % 3 == 1 and self.chips[j // 3:j // 3 + 1]:
                txt.append(((bx, by - 150), self.chips[j // 3], prog(t, b["at"] + .5, b["at"] + .8)))
        lay.alpha_composite(pen.image())
        lay.alpha_composite(hp.image())
        return txt

    # --- stop_crash -------------------------------------------------------------
    def init_stop_crash(self):
        xs = np.linspace(.1, .56, 9)
        ys = [.22, .27, .25, .36, .33, .45, .43, .56, .62]
        self.fall = [(x * W, y * H) for x, y in zip(xs, ys)]
        self.door = (.58 * W, .24 * H, .72 * W, .82 * H)
        self.after = [(.72 * W, .62 * H), (.78 * W, .6 * H), (.84 * W, .56 * H), (.92 * W, .5 * H)]
        self.row = [(.15 + i * .14) * W for i in range(6)]
        self.ev(self.t0 + .1, "m_draw")
        self.ev(self.t0 + 1.35, "m_thud")
        self.ev(self.t0 + 1.55, "m_thud")
        self.ev(self.t0 + 2.2, "m_ping")
        self.ev(self.t0 + 2.6, "m_ping")

    @staticmethod
    def partial(pts, p):
        """polyline cut at fraction p of its length -> (points, head, heading angle)."""
        seg = [math.dist(a, b) for a, b in zip(pts, pts[1:])]
        L, acc = sum(seg) * min(max(p, 0), 1), 0.0
        out = [pts[0]]
        for (a, b), s in zip(zip(pts, pts[1:]), seg):
            if acc + s >= L:
                f = (L - acc) / max(s, 1e-6)
                h = (a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f)
                return out + [h], h, math.atan2(b[1] - a[1], b[0] - a[0])
            acc += s
            out.append(b)
        a, b = pts[-2], pts[-1]
        return out, b, math.atan2(b[1] - a[1], b[0] - a[0])

    def arrow(self, pen, pts, head, ang, col):
        pen.line(pts, col, 22, a=50)
        pen.line(pts, col, 8)
        c, s = math.cos(ang), math.sin(ang)
        pen.poly([(head[0] + c * 34, head[1] + s * 34), (head[0] - c * 10 - s * 24, head[1] - s * 10 + c * 24),
                  (head[0] - c * 10 + s * 24, head[1] - s * 10 - c * 24)], col)

    def draw_stop_crash(self, lay, t):
        lay.alpha_composite(stage_pool(W * .5, H * .5, 900, 560, 120, (255, 196, 130)))
        pen = Pen()
        for i in range(6):                                                  # chart frame
            y = (.18 + i * .12) * H
            pen.line([(.09 * W, y), (.93 * W, y)], GOLD_D, 2, a=90)
        pen.line([(.09 * W, .16 * H), (.09 * W, .8 * H), (.93 * W, .8 * H)], GOLD, 4, a=200)
        p = min(max((t + .3) / 1.8, 0), 1)                                 # line already falling on frame one
        gold = prog(t, 1.6, 2.2)
        pts, head, ang = self.partial(self.fall, p)
        col = mix(CRIM, GOLD, gold)
        if t < 1.5:
            self.arrow(pen, pts, head, ang, col)
        else:
            pen.line(pts, col, 22, a=50)
            pen.line(pts, col, 8)
        hit = 1.5
        # bank row: shakes while the line falls, turns gold once the door holds
        danger = min(max((t - .3) / 1.2, 0), 1) * (1 - prog(t, 1.5, 1.8))
        for i, x in enumerate(self.row):
            jx = math.sin(t * 40 + i * 2) * 5 * danger
            lit = prog(t, 2.5 + i * .06, 2.8 + i * .06)
            building(pen, x + jx, .935 * H, 84, "bank", mix(IVORY, (200, 150, 140), danger * .8), lit=lit)
        # the door slides in and slams
        dp = out_back(prog(t, .9, 1.35))
        off = (1 - dp) * .55 * W
        x0, y0, x1, y1 = self.door
        x0, x1 = x0 + off, x1 + off
        if dp > 0:
            pen.rect(x0 - 16, y0 - 16, x1 + 16, y1, fill=BRONZE_D)
            pen.rect(x0, y0, x1, y1, fill=BRONZE)
            mx = (x0 + x1) / 2
            pen.line([(mx, y0), (mx, y1)], BRONZE_D, 5)
            for yy in (y0 + 40, (y0 + y1) / 2 + 20):
                for xa, xb in ((x0 + 20, mx - 20), (mx + 20, x1 - 20)):
                    pen.rect(xa, yy, xb, yy + (y1 - y0) * .32, outline=(170, 124, 70), width=4)
            pen.ell(mx + 34, (y0 + y1) / 2, 15, fill=GOLD)
            kx, ky = mx - 30, (y0 + y1) / 2 + 10
            pen.ell(kx, ky - 6, 9, fill=(20, 14, 10))
            pen.poly([(kx - 6, ky - 4), (kx + 6, ky - 4), (kx + 9, ky + 20), (kx - 9, ky + 20)], (20, 14, 10))
            turn = prog(t, 1.95, 2.35)
            if t > 1.8:
                key_shape(pen, kx, ky + 4, 90, 180 - 90 * turn, squash=1 - .82 * turn, a=int(255 * prog(t, 1.8, 1.95)))
        lay.alpha_composite(pen.image())
        pen = Pen()
        if t >= hit:                                                         # impact sparks + ring, then the gold line beyond
            q = t - hit
            for i in range(14):
                a = math.radians(100 + i * 160 / 13)
                r = 30 + 260 * ease(q / .6)
                al = int(255 * max(0, 1 - q / .7))
                if al > 0:
                    pen.ell(x0 - 10 + math.cos(a) * r, self.fall[-1][1] + math.sin(a) * r * .8, 7, fill=GOLD, a=al)
            rr = 40 + 300 * ease(q / .8)
            if q < .8:
                pen.ell(x0 - 10, self.fall[-1][1], rr, outline=col, width=6, a=int(200 * (1 - q / .8)))
            g = prog(t, 2.0, 3.0)
            if g > 0:
                pts2, h2, a2 = self.partial(self.after, g)
                self.arrow(pen, pts2, h2, a2, GOLD)
        self.shake = math.sin((t - 1.35) * 60) * 1.2 * max(0, 1 - (t - 1.35) / .3) if t > 1.35 else 0.0
        lay.alpha_composite(pen.image())
        return []

    # --- squeeze ----------------------------------------------------------------
    def init_squeeze(self):
        self.xs = [W / 2 + (i - 3) * .062 * W for i in range(7)]
        self.ev(self.t0 + .2, "m_pan")
        self.ev(self.t0 + .9, "m_draw")
        self.ev(self.t0 + 1.9, "m_thud")
        self.ev(self.t0 + 2.6, "m_ping")

    def draw_squeeze(self, lay, t):
        lay.alpha_composite(stage_pool(W * .5, H * .6, 860, 420, 120, (255, 200, 140)))
        pen = Pen()
        # the price climbs the back wall
        pts = [((.14 + i * .072) * W, (.3 - .016 * i - .0007 * i * i + .012 * math.sin(i * 2.3)) * H) for i in range(11)]
        g = prog(t, .7, 2.9)
        if g > 0:
            pp, hd, an = self.partial(pts, g)
            pen.line(pp, GOLD, 18, a=40)
            pen.line(pp, GOLD, 6, a=230)
            c, s = math.cos(an), math.sin(an)
            pen.poly([(hd[0] + c * 30, hd[1] + s * 30), (hd[0] - c * 8 - s * 20, hd[1] - s * 8 + c * 20),
                      (hd[0] - c * 8 + s * 20, hd[1] - s * 8 - c * 20)], GOLD)
        pen.line([(.1 * W, .8 * H), (.9 * W, .8 * H)], GOLD_D, 3, a=160)
        c = ease(prog(t, .3, 2.0))
        fig = Pen()
        for i, x0 in enumerate(self.xs):
            x = W / 2 + (x0 - W / 2) * (1 - .3 * c) + math.sin(t * 13 + i) * 4 * c
            col = mix(GREYF, (132, 62, 50), prog(t, 1.4, 2.2))
            pose = "hands_up" if c > .7 and i in (1, 5) else ("shout" if c > .7 and i in (0, 3, 6) else "stand")
            figure(fig, x, .8 * H, .3 * H, pose, t, flip=x0 > W / 2, k=i * 1.3, hat=("top", "bowler")[i % 2], col=col, paper=False)
        lay.alpha_composite(pen.image())
        lay.alpha_composite(fig.image())
        pen = Pen()
        bh = .44 * H
        for side in (-1, 1):                                                # gold brackets close in
            bx = W / 2 + side * (.42 * W - (.42 - .25) * W * c)
            top, bot = .8 * H - bh, .8 * H + 30
            inner = bx - side * 60
            pen.line([(inner, top), (bx, top), (bx, bot), (inner, bot)], GOLD, 26, a=60)
            pen.line([(inner, top), (bx, top), (bx, bot), (inner, bot)], GOLD, 14)
            for n in range(3):                                               # chevrons pressing inward
                ph = (t * 1.6 + n / 3) % 1.0
                cx = bx + side * (90 + 160 * (1 - ph))
                cy = .8 * H - bh / 2
                al = int(220 * math.sin(math.pi * ph) * min(1, c * 3 + .2))
                pen.line([(cx + side * 26, cy - 40), (cx - side * 14, cy), (cx + side * 26, cy + 40)], GOLD, 10, a=al)
        lay.alpha_composite(pen.image())
        self.shake = math.sin(t * 50) * .6 * max(0, 1 - abs(t - 2.0) / .3)
        txt = []
        if self.chips:
            txt.append(((W / 2, .9 * H), self.chips[0], prog(t, .4, .8)))
        return txt


# ----------------------------------------------------------------------------- documents
class Doc(Kind):
    def __init__(self, scene, spec):
        super().__init__(scene, spec)
        self.kind = str(self.p.get("kind", ""))
        if self.kind not in DOCS:
            raise ValueError(f"doc kind not built: {self.kind!r} (render with plan_apply --without doc)")
        self.t0 = float(self.p.get("at", 0.0))
        self.lines = [str(x).upper() for x in (self.p.get("lines") or [])]
        self.stamp = str(self.p.get("stamp", "") or "").upper()
        self.signs = [str(x) for x in (self.p.get("sign") or [])]
        self.cam = str(scene.sc.get("cam", "push"))
        self.cw, self.ch = 1150, 736
        self.ev(0.02, "m_thud")
        self.ev(self.t0 + .1, "m_draw")
        self.ev(self.t0 + .8, "m_draw")
        self.ev(self.t0 + 1.9, "m_ping")
        if self.stamp:
            self.ev(self.t0 + 2.45, "m_thud")
        self.ev(self.t0 + 2.9, "m_draw")

    def sheet(self, t, full=False):
        """the certificate at time t, unrotated RGBA (cw x ch)."""
        cw, ch = self.cw, self.ch
        if full and "blank" in _C:
            return _C["blank"]
        im = Image.new("RGBA", (cw, ch), PAPER + (255,))
        a = np.asarray(im, np.float32).copy()
        yy = np.linspace(0, 1, ch, dtype=np.float32)[:, None]
        xx = np.linspace(0, 1, cw, dtype=np.float32)[None, :]
        a[:, :, :3] *= (1 - .1 * ((xx - .5) ** 2 + (yy - .5) ** 2))[:, :, None]
        im = Image.fromarray(a.clip(0, 255).astype(np.uint8))
        p = Pen(cw, ch)
        T = (lambda a_, b_: 1.0) if full else (lambda a_, b_: prog(t, a_, b_))
        # guilloche border draws round the sheet
        b = T(.05, .9)
        per = [(30, 30), (cw - 30, 30), (cw - 30, ch - 30), (30, ch - 30), (30, 30)]
        pts, _, _ = Explainer.partial(per, b)
        p.line(pts, GREEN, 8)
        wave = []
        L = 2 * (cw + ch - 120)
        for i in range(int(900 * b)):
            s = i / 900 * L
            if s < cw - 60:
                x, y, nx, ny = 30 + s, 30, 0, 1
            elif s < cw - 60 + ch - 60:
                x, y, nx, ny = cw - 30, 30 + s - (cw - 60), -1, 0
            elif s < 2 * (cw - 60) + ch - 60:
                x, y, nx, ny = cw - 30 - (s - (cw - 60) - (ch - 60)), ch - 30, 0, -1
            else:
                x, y, nx, ny = 30, ch - 30 - (s - 2 * (cw - 60) - (ch - 60)), 1, 0
            o = 22 + 9 * math.sin(s / 9)
            wave.append((x + nx * o, y + ny * o))
        p.line(wave, GREEN, 2.4, a=220)
        if b > 0:
            p.rect(60, 60, cw - 60, ch - 60, outline=GREEN, width=2, a=int(200 * T(.7, 1.0)))
        r = out_back(T(.8, 1.1))
        for cx, cy in ((60, 60), (cw - 60, 60), (cw - 60, ch - 60), (60, ch - 60)):
            if r > 0:
                for k in range(8):
                    an = math.radians(k * 45)
                    p.ell(cx + math.cos(an) * 16 * r, cy + math.sin(an) * 16 * r, 12 * r, outline=GREEN, width=2)
                p.ell(cx, cy, 9 * r, fill=GOLD)
        # engraving: copper-mine headframe on a hill (draws itself)
        e = T(.15, 1.0)
        ex, ey = cw / 2, 250
        hill = [(ex - 210 + i * 14, ey + 10 - 26 * math.sin(i / 30 * math.pi)) for i in range(31)]
        hp, _, _ = Explainer.partial(hill, e)
        p.line(hp, INKC, 3)
        frame_ = [(ex - 60, ey - 6), (ex - 10, ey - 140), (ex + 10, ey - 140), (ex + 60, ey - 6)]
        fp, _, _ = Explainer.partial(frame_, e)
        p.line(fp, INKC, 4)
        if e > .6:
            p.ell(ex, ey - 132, 22, outline=INKC, width=3, a=int(255 * T(.7, 1.0)))
            for i in range(4):
                p.line([(ex - 40 + i * 6, ey - 40 - i * 24), (ex + 40 - i * 6, ey - 40 - i * 24)], INKC, 2.5, a=int(255 * T(.8, 1.1)))
        # title engraves letter by letter
        d = ImageDraw.Draw(im)
        if self.lines:
            title = self.lines[0]
            n = len(title) if full else int(len(title) * prog(t, .45, 1.1) + .999 * (t > .45))
            f = font("Cinzel-Bold.ttf", 66)
            tw = d.textlength(title, font=f)
            d.text((cw / 2 - tw / 2, 300), title[:n], font=f, fill=INKC)
        # ink lines + signatures
        for i in range(3):
            q = T(1.0 + i * .15, 1.4 + i * .15)
            if q > 0:
                y = 430 + i * 46
                x0, x1 = 170, cw - 170
                p.line([(x0, y), (x0 + (x1 - x0) * q, y)], (140, 124, 96), 2)
                sc = [(x0 + 10 + j * 9, y - 12 + 7 * math.sin(j * .9 + i)) for j in range(int(80 * q * (.6 + .1 * i)))]
                p.line(sc, INKC, 2.2, a=200)
        for sx in (cw * .7, cw * .86) if not self.signs else [cw * (.7 + .16 * i) for i in range(len(self.signs[:2]))]:
            q = T(1.9, 2.4)
            sig = [(sx - 70 + j * 4.2, ch - 140 - 16 * math.sin(j * .55) - 8 * math.sin(j * .17)) for j in range(int(36 * q))]
            p.line(sig, (30, 30, 70), 3)
            p.line([(sx - 80, ch - 118), (sx + 80, ch - 118)], (140, 124, 96), 2)
        s = out_back(T(1.85, 2.15))
        if s > 0:                                                            # red wax seal
            p.ell(200, ch - 150, 62 * s, fill=(166, 36, 30))
            p.ell(200, ch - 150, 46 * s, outline=(214, 90, 70), width=3)
            for k in range(12):
                an = math.radians(k * 30)
                p.ell(200 + math.cos(an) * 62 * s, ch - 150 + math.sin(an) * 62 * s, 10 * s, fill=(166, 36, 30))
        im.alpha_composite(p.image())
        if full:
            _C["blank"] = im
        return im

    def stamp_layer(self, t):
        s = prog(t, 2.3, 2.5)
        if not self.stamp or s <= 0:
            return None, 0
        f = font("Anton-Regular.ttf", 100)
        tw = int(ImageDraw.Draw(Image.new("RGBA", (1, 1))).textlength(self.stamp, font=f))
        st = Image.new("RGBA", (tw + 90, 180), (0, 0, 0, 0))
        d = ImageDraw.Draw(st)
        d.rectangle((6, 6, tw + 84, 174), outline=(178, 30, 30, 235), width=10)
        d.text((45, 14), self.stamp, font=f, fill=(178, 30, 30, 235))
        sc = 1.9 - .9 * ease(s)
        st = st.resize((max(int(st.width * sc), 2), max(int(st.height * sc), 2)), Image.BILINEAR).rotate(9, expand=True,
                                                                                                          resample=Image.BILINEAR)
        al = st.getchannel("A").point(lambda v: int(v * min(1, s * 1.4)))
        st.putalpha(al)
        return st, s

    def place(self, im, sheet, cx, cy, rot, shadow=True):
        r = sheet.rotate(rot, expand=True, resample=Image.BILINEAR)
        x, y = int(cx - r.width / 2), int(cy - r.height / 2)
        if shadow:
            sh = Image.new("RGBA", r.size, (0, 0, 0, 0))
            sh.putalpha(r.getchannel("A").point(lambda v: int(v * .55)).filter(ImageFilter.BoxBlur(14)))
            im.alpha_composite(sh, (max(x + 24, 0), max(y + 30, 0)), (max(-x - 24, 0), max(-y - 30, 0)))
        im.alpha_composite(r, (max(x, 0), max(y, 0)), (max(-x, 0), max(-y, 0)))

    def frame(self, t):
        tt = t - self.t0
        k, dx = cam(self.cam, t, self.d)
        im = Image.new("RGBA", (W, H))
        im.alpha_composite(paper_bg("desk"))
        im.alpha_composite(stage_pool(W * .5, H * .45, 820, 520, 110, (255, 214, 160)))
        for i, (bx, by, rot, at) in enumerate(((W * .4, H * .55, 7, 2.9), (W * .61, H * .52, -6, 3.15))):
            q = out_back(prog(tt, at, at + .45))
            if q > 0:                                                        # more certificates slide under (being bought up)
                cxx = bx + (1 - q) * (-W * .7 if i == 0 else W * .7)
                self.place(im, self.sheet(0, full=True).resize((int(self.cw * .86), int(self.ch * .86))), cxx, by, rot)
        q = out_back(prog(tt, -.3, .6))
        cx, cy = W * .5 + (1 - q) * W * .25, H * .5 + (1 - q) * H * .9
        rot = -2 + (1 - q) * 14
        sheet = self.sheet(tt).copy()
        st, s = self.stamp_layer(tt)
        if st is not None:
            sheet.alpha_composite(st, (int(self.cw * .73 - st.width / 2), int(self.ch * .64 - st.height / 2)))
        self.place(im, sheet, cx, cy, rot)
        shake = math.sin((tt - 2.45) * 70) * 1.5 * max(0, 1 - (tt - 2.45) / .3) if tt > 2.45 else 0.0
        return warp(im, k, dx, rot=shake)
