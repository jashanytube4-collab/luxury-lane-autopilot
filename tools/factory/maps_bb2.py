"""Barrel Brief batch 2 full-frame kinds (oil-below-zero-v2 full plan, 2026-12-17, Opus director).
Same look as maps_bb (navy + map noise, gold / red / cyan, Barrel Brief orange, Montserrat / Anton, flat modern figures).
Every kind is lit and moving from frame one, prints no word that repeats the narration (month tabs, units and counters only)
and emits SFX events (m_draw / m_ping / m_thud / m_pan). Unknown modes raise.

  contract: {mode sign|stack|expire|roll|right, at, ...}  futures contract card on a dark desk (navy paper, gold rules, icon
            fields - barrels, price tag, date). sign {fields_at[3]}: slides in, fields fill, a pen signs, a stamp lands.
            stack {months, red, spread, start}: a row of month cards; `red` front cards turn red / spread: the coin pile on
            the front card hops out across the later cards. expire {day, pay}: a corner date page flips to the day, the card
            turns red, a tanker truck backs in and barrels thump down; pay: the card flips into a red bill, a counter runs
            to pay and coins slide to the truck. roll {from, to}: a hand lifts the coin stack off the expiring card and drops
            it on the next one; the first card turns red. right: barrel and paper on a glowing zero line - the paper sinks.
  tankfarm: {mode fill|ring|one|booked, tanks, at, dur, ...}  dusk storage tanks from above (floating roofs, berms, gold
            pipes). fill {from, to, pipes full|flow}; ring (town grid + water tower ringed by tanks, pipelines from every
            edge); one {level_from, level, count_to, unit} (one giant tank cut open from the side); booked {spare, all_locked}
            (red padlocks snap on; spare = the last stays open, lit green, a truck heading in).
  calendar: {mode wait|expiry|flip|clock|avoid, at, ...}  flat navy / gold wall calendar (April 2020, Mon-first).
  well:     {mode shut|keep, at, short}  shut: kitchen tap vs cut-away oil well (valve wheel, pump freezes, coins fly,
            reservoir pores go grey); short = the well alone. keep: pumpjacks keep nodding, demand dial falls, barrels pile.
  power:    {mode glut, at, neg_at}  bright windy day: turbines speed up, solar flashes, lines over-glow, a price meter on a
            pylon slides through zero into red.
  broker:   {mode owe|app|accounts|bank|ready, at, ...}  flat trading app in a hand / account wall / bank queue.
  crash (extra modes, maps_bb.Crash subclass): gap {hi, lo}, pair {may, june}, bounce {from, to}, test, reveal.
"""
import calendar as _cal
import math

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from .maps_bb import (COPPER, GREEN, ORANGE, RED, SKIN, WHITE, Crash, _C, _fonts, _layer, cam_of, cam_xform, coin_stack, lit_bg,
                      partial, person, ring, soft)
from .maps_ff import CYAN, GOLD, H, W, Kind, backdrop, barrel_tile, footer, stage_pool
from .maps_stage import Pen
from .tech import ease, mix, out_back, prog

B2_KINDS = ("contract", "tankfarm", "calendar", "well", "power", "broker")
MODES = {"contract": ("sign", "stack", "expire", "roll", "right"), "tankfarm": ("fill", "ring", "one", "booked"),
         "calendar": ("wait", "expiry", "flip", "clock", "avoid"), "well": ("shut", "keep"), "power": ("glut",),
         "broker": ("owe", "app", "accounts", "bank", "ready")}
DEFAULT = {"contract": "sign", "tankfarm": "fill", "calendar": "expiry", "well": "shut", "power": "glut", "broker": "app"}
CRASH_MODES = ("gap", "pair", "bounce", "test", "reveal")
MON = ("JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC")
MON_FULL = ("JANUARY", "FEBRUARY", "MARCH", "APRIL", "MAY", "JUNE", "JULY", "AUGUST", "SEPTEMBER", "OCTOBER", "NOVEMBER", "DECEMBER")
NAVY_P = (28, 42, 64)
STEEL2 = (150, 156, 166)


def supported(k, p):
    if k == "crash":
        return str(p.get("mode", "slide")) in CRASH_MODES
    return k in MODES and str(p.get("mode", DEFAULT[k])) in MODES[k]


def make(scene, k):
    p = scene.sc[k]
    if not supported(k, p):
        raise ValueError(f"maps_bb2: unsupported {k} spec {p!r}")
    if k == "crash":
        return CrashX(scene, p)
    return {"contract": Contract, "tankfarm": TankFarm, "calendar": Calendar, "well": Well, "power": Power,
            "broker": Broker}[k](scene, p)


def mon_idx(m, default=3):
    s = str(m or "").upper()[:3]
    return MON.index(s) if s in MON else default


# ----------------------------------------------------------------------------- shared pieces
def text(im, xy, s, size, col, a=255, anchor="mm", face="anton"):
    font, ANTON, MONT = _fonts()
    f = font(ANTON if face == "anton" else MONT, int(max(size, 6)))
    a = int(max(0, min(a, 255)))
    if a <= 0:
        return
    if a >= 255:
        ImageDraw.Draw(im).text(xy, s, font=f, fill=tuple(col[:3]) + (255,), anchor=anchor)
        return
    lay = _layer()
    ImageDraw.Draw(lay).text(xy, s, font=f, fill=tuple(col[:3]) + (a,), anchor=anchor)
    im.alpha_composite(lay)


def glow(im, shape, box_or_pts, col, a=160, r=18, width=10):
    lay = _layer()
    d = ImageDraw.Draw(lay)
    if shape == "ell":
        d.ellipse(box_or_pts, fill=tuple(col[:3]) + (int(a),))
    elif shape == "rect":
        d.rectangle(box_or_pts, fill=tuple(col[:3]) + (int(a),))
    else:
        d.line(box_or_pts, fill=tuple(col[:3]) + (int(a),), width=int(width), joint="curve")
    soft(im, lay, r)


def tick(pen, x, y, r, f=1.0, col=GREEN, a=255):
    """green tick in a ring, drawn to fraction f."""
    if f <= 0:
        return
    s = out_back(min(f * 1.6, 1.0))
    pen.ell(x, y, r * s, fill=mix(col, (0, 0, 0), .55), a=int(a * .85))
    pen.ell(x, y, r * s, outline=col, width=r * .12, a=a)
    partial(pen, [[(x - r * .45, y + r * .02), (x - r * .1, y + r * .36), (x + r * .5, y - r * .38)]], min(f * 1.3, 1.0), WHITE, r * .17, a)


def warn(pen, x, y, r, a=255):
    """red warning triangle with a '!'."""
    pen.poly([(x, y - r), (x + r * 1.1, y + r * .8), (x - r * 1.1, y + r * .8)], RED, a)
    pen.poly([(x, y - r * .62), (x + r * .76, y + r * .58), (x - r * .76, y + r * .58)], mix(RED, (255, 255, 255), .12), a)
    pen.line([(x, y - r * .35), (x, y + r * .2)], WHITE, r * .2, a)
    pen.ell(x, y + r * .45, r * .11, fill=WHITE, a=a)


def padlock(pen, x, y, s, col=RED, open_=0.0, a=255):
    """flat padlock (shackle opens upward by open_)."""
    lift = 18 * s * open_
    pen.arc(x, y - 22 * s - lift, 20 * s, 180, 360, (200, 206, 214), 8 * s, a)
    pen.line([(x - 20 * s, y - 22 * s - lift), (x - 20 * s, y - 6 * s - lift * .3)], (200, 206, 214), 8 * s, a)
    pen.line([(x + 20 * s, y - 22 * s - lift), (x + 20 * s, y - 6 * s)], (200, 206, 214), 8 * s, a)
    pen.rect(x - 30 * s, y - 8 * s, x + 30 * s, y + 34 * s, fill=col, a=a)
    pen.rect(x - 30 * s, y - 8 * s, x + 30 * s, y, fill=mix(col, WHITE, .25), a=a)
    pen.ell(x, y + 12 * s, 6 * s, fill=(30, 20, 20), a=a)
    pen.line([(x, y + 12 * s), (x, y + 24 * s)], (30, 20, 20), 4 * s, a)


def coin_top(pen, x, y, r=24, a=255):
    pen.ell(x + 3, y + 4, r, fill=(0, 0, 0), a=int(a * .4))
    pen.ell(x, y, r, fill=mix(GOLD, (0, 0, 0), .22), a=a)
    pen.ell(x, y, r * .8, fill=mix(GOLD, WHITE, .12), a=a)
    pen.ell(x, y, r * .8, outline=mix(GOLD, (0, 0, 0), .35), width=max(r * .08, 1.2), a=a)
    pen.ell(x - r * .3, y - r * .3, r * .22, r * .12, fill=WHITE, a=int(a * .5))


def tanker_top(pen, x, y, L=440, B=120, rev=0.0, col=ORANGE):
    """tanker truck from above, cab on the right; rev = reverse-light glow 0..1 (rear = left end)."""
    tl0, tl1 = x - L / 2, x + L / 2 - B * .95
    pen.rect(tl0 + 12, y - B / 2 + 14, x + L / 2 + 12, y + B / 2 + 16, fill=(0, 0, 0), a=110)
    pen.rect(tl0, y - B / 2, tl1, y + B / 2, fill=(184, 190, 198))
    pen.ell(tl0, y, B * .12, B / 2, fill=(166, 172, 180))
    pen.rect(tl0, y - B * .14, tl1, y + B * .12, fill=(222, 228, 234))
    pen.rect(tl0, y + B * .3, tl1, y + B / 2, fill=(150, 156, 166))
    for k in range(1, 4):
        pen.ell(tl0 + (tl1 - tl0) * k / 4, y - B * .01, B * .13, fill=(128, 134, 144))
        pen.ell(tl0 + (tl1 - tl0) * k / 4, y - B * .01, B * .07, fill=(96, 102, 112))
    pen.rect(tl1 - 6, y - B * .12, tl1 + 12, y + B * .12, fill=(60, 64, 72))
    pen.rect(tl1 + 10, y - B * .47, x + L / 2, y + B * .47, fill=col)
    pen.rect(tl1 + 10, y - B * .47, x + L / 2, y - B * .3, fill=mix(col, WHITE, .2))
    pen.rect(x + L / 2 - B * .32, y - B * .38, x + L / 2 - B * .12, y + B * .38, fill=(90, 170, 200))
    for s in (-1, 1):
        pen.ell(tl0 - 3, y + s * B * .36, 9, fill=mix((120, 34, 30), (255, 236, 220), rev))
        if rev > .05:
            pen.ell(tl0 - 3, y + s * B * .36, 26, fill=(255, 240, 220), a=int(70 * rev))


def hand_top(pen, x, y, grip=0.0, a=255):
    """flat hand seen from above, reaching down from the top edge; (x, y) = fingertips' centre."""
    sk = SKIN[1]
    pen.line([(x + 60, -60), (x + 14, y - 150)], (40, 62, 92), 96, a)
    pen.rect(x - 34, y - 168, x + 56, y - 130, fill=(30, 48, 74), a=a)
    pen.ell(x + 8, y - 82, 64, 70, fill=sk, a=a)
    L = 66 - 26 * grip
    for fo in (-44, -16, 12, 40):
        pen.line([(x + fo * .85, y - 60), (x + fo, y - 60 + L)], sk, 26, a)
        pen.ell(x + fo, y - 60 + L, 13, fill=mix(sk, (0, 0, 0), .06), a=a)
    pen.line([(x + 66, y - 96), (x + 92 - 22 * grip, y - 40)], mix(sk, (0, 0, 0), .05), 28, a)


def desk():
    """dark wooden desk from above, warm lamp pool (cached)."""
    if "b2_desk" not in _C:
        from .maps import data
        nz = data()["noise"].astype(np.float32)
        yy = np.arange(H, dtype=np.float32)[:, None]
        xx = np.arange(W, dtype=np.float32)[None, :]
        grain = np.sin(yy / 6.0 + np.sin(xx / 260.0) * 2.4) * 3.0 + np.sin(yy / 37.0 + xx / 900.0) * 4.0
        arr = np.array((46, 35, 30), np.float32)[None, None, :] + ((nz - .5) * 12 + grain)[:, :, None] * np.array((1.0, .8, .62), np.float32)
        im = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8)).convert("RGBA")
        im.alpha_composite(stage_pool(W / 2, H * .46, 980, 600, 150, (230, 170, 100)))
        _C["b2_desk"] = im
    return _C["b2_desk"].copy()


def ic_barrels(pen, x, y, r, a=255):
    for u, v in ((-.48, .34), (.48, .34), (0, -.42)):
        bx, by = x + u * r, y + v * r
        w, h = r * .4, r * .6
        pen.rect(bx - w, by - h / 2, bx + w, by + h / 2, fill=ORANGE, a=a)
        pen.ell(bx, by - h / 2, w, h * .2, fill=mix(ORANGE, WHITE, .3), a=a)
        pen.line([(bx - w, by + h * .1), (bx + w, by + h * .1)], mix(ORANGE, (0, 0, 0), .35), r * .06, a)


def ic_tag(pen, x, y, r, a=255):
    pen.poly([(x - r * .85, y - r * .5), (x + r * .35, y - r * .5), (x + r * .9, y), (x + r * .35, y + r * .5), (x - r * .85, y + r * .5)], GOLD, a)
    pen.ell(x + r * .4, y, r * .12, fill=NAVY_P, a=a)
    pen.line([(x - r * .6, y - r * .12), (x + r * .05, y - r * .12)], mix(GOLD, (0, 0, 0), .4), r * .1, a)
    pen.line([(x - r * .6, y + r * .16), (x - r * .1, y + r * .16)], mix(GOLD, (0, 0, 0), .4), r * .1, a)


def ic_date(pen, x, y, r, a=255):
    pen.rect(x - r * .8, y - r * .75, x + r * .8, y + r * .8, fill=(228, 230, 236), a=a)
    pen.rect(x - r * .8, y - r * .75, x + r * .8, y - r * .38, fill=RED, a=a)
    for i in range(4):
        for j in range(3):
            cx, cy = x - r * .54 + i * r * .36, y - r * .14 + j * r * .3
            pen.rect(cx - r * .1, cy - r * .08, cx + r * .1, cy + r * .08, fill=(150, 156, 168), a=a)
    pen.ell(x + r * .18, y + r * .16, r * .2, outline=RED, width=r * .08, a=a)


ICONS = (ic_barrels, ic_tag, ic_date)


def card(im, cx, cy, s=1.0, red=0.0, fields=(1, 1, 1), sig=1.0, tab="", fx=1.0, a=255, bill=0.0, lift=0.0):
    """futures contract card (navy paper, gold rules, three icon fields, signature). fx = horizontal flip scale (-1..1);
    bill = how much of the red bill back shows (after a flip)."""
    pen = Pen()

    def X(u):
        return cx + u * s * fx

    def Y(v):
        return cy + v * s
    x0, x1 = sorted((X(-200), X(200)))
    sh = 16 + 30 * lift
    pen.rect(x0 + sh * s, Y(-260) + (sh + 4) * s, x1 + sh * s, Y(260) + (sh + 4) * s, fill=(0, 0, 0), a=int(a * (.42 - .15 * lift)))
    paper = mix(NAVY_P, (132, 34, 30), max(red, bill))
    edge = mix(GOLD, (244, 96, 80), max(red, bill))
    pen.rect(x0, Y(-260), x1, Y(260), fill=paper, a=a)
    wide = abs(fx) > .2
    ins = 12 * s * abs(fx)
    if wide:
        pen.rect(x0 + ins, Y(-248), x1 - ins, Y(248), outline=edge, width=3 * s, a=a)
        pen.rect(x0 + ins, Y(-248), x1 - ins, Y(-180), fill=edge, a=a)
        if bill > 0:
            for i in range(5):
                ry = -110 + i * 62
                pen.rect(X(-160), Y(ry - 6), X(160 - (i * 47) % 90), Y(ry + 6), fill=mix(paper, WHITE, .22), a=a)
            pen.line([(X(-160), Y(212)), (X(160), Y(212))], mix(paper, WHITE, .5), 4 * s, a)
        else:
            for i, f in enumerate(fields):
                ry = -110 + i * 100
                pen.rect(X(-172), Y(ry - 38), X(-96), Y(ry + 38), outline=edge, width=3 * s, a=a)
                tx0, tx1 = X(-74), X(170)
                pen.rect(tx0, Y(ry - 7), tx1, Y(ry + 7), fill=mix(paper, WHITE, .14), a=a)
                if f > 0:
                    g = ease(min(f * 1.7, 1.0))
                    pen.rect(tx0, Y(ry - 7), tx0 + (tx1 - tx0) * g, Y(ry + 7), fill=mix(GOLD, WHITE, .2), a=a)
                    ICONS[i](pen, X(-134), Y(ry), 30 * s * out_back(min(f * 2.4, 1.0)) * min(1.0, abs(fx) * 1.4), a)
            pen.line([(X(-160), Y(214)), (X(160), Y(214))], mix(paper, WHITE, .3), 2 * s, a)
            if sig > 0:
                pts = [(X(-150 + k * 11.5), Y(196 - 16 * math.sin(k * .9) - 7 * math.sin(k * 2.3))) for k in range(26)]
                partial(pen, [pts], sig, mix(GOLD, WHITE, .55), 4 * s, a)
    im.alpha_composite(pen.image())
    if tab and abs(fx) > .55:
        text(im, (cx, Y(-214)), tab, 44 * s, paper, a)
    return (X(0), Y(0))


class B2(Kind):
    CAM = "push"

    def __init__(self, scene, spec):
        super().__init__(scene, spec)
        self.mode = str(self.p.get("mode", ""))
        self.t0 = float(self.p.get("at", 0.0))
        self.word = str(scene.sc.get("cam", self.CAM))

    def fin(self, im, t, dk=0.0, dx=0.0, dy=0.0):
        k, ddx = cam_of(self.word, t, self.d)
        im = cam_xform(im, k + dk, ddx + dx, dy)
        footer(im, self.src)
        return im


# ----------------------------------------------------------------------------- contract
class Contract(B2):
    CAM = "pan-r"

    def __init__(self, scene, spec):
        super().__init__(scene, spec)
        self.mode = self.mode or "sign"
        p, t0, m = self.p, self.t0, self.mode
        if m == "sign":
            fa = [float(v) for v in (p.get("fields_at") or [t0 + .9, t0 + 1.5, t0 + 2.1])][:3]
            while len(fa) < 3:
                fa.append(fa[-1] + .6 if fa else t0 + .9)
            self.fa = fa
            self.ts0, self.ts1 = t0 + .75, t0 + 1.7
            self.tst = min(max(fa) + .5, self.d - .3)
            self.ev(t0 + .02, "m_pan")
            self.ev(self.ts0, "m_draw")
            for a in fa:
                self.ev(a, "m_ping")
            self.ev(self.tst, "m_thud")
        elif m == "expire":
            self.pay = p.get("pay")
            self.day = int(p.get("day", 21))
            if self.pay:
                self.f0, self.f1 = t0 + .25, t0 + .85
                self.c0, self.c1 = t0 + .9, t0 + 2.5
                self.k0 = t0 + 1.4
                self.ev(self.f0, "m_draw")
                self.ev(self.f1, "m_thud")
                self.ev(self.c1, "m_ping")
            else:
                self.tr = t0 + .95
                self.tb0, self.tb1 = t0 + .25, t0 + 1.35
                self.drops = [t0 + 1.5, t0 + 1.78, t0 + 2.06]
                self.ev(t0 + .05, "m_draw")
                self.ev(self.tr, "m_thud")
                self.ev(self.tb0, "m_pan")
                for a in self.drops[::2]:
                    self.ev(a, "m_thud")
        elif m == "roll":
            self.a, self.b = str(p.get("from", "MAY")).upper()[:3], str(p.get("to", "JUN")).upper()[:3]
            self.h0, self.g0, self.g1, self.l1, self.rel, self.h1 = t0 + .15, t0 + .7, t0 + .95, t0 + 2.05, t0 + 2.3, t0 + 3.1
            self.tr = t0 + 1.4
            self.ev(t0 + .1, "m_pan")
            self.ev(self.g1, "m_draw")
            self.ev(self.tr, "m_thud")
            self.ev(self.rel, "m_ping")
        elif m == "stack":
            self.n = max(3, min(int(p.get("months", 8)), 12))
            self.nred = int(p.get("red", 0) or 0)
            self.spread = bool(p.get("spread", False))
            self.m0 = mon_idx(p.get("start", "MAY"), 4)
            self.tr = t0 + .95
            self.ev(t0 + .05, "m_draw")
            if self.nred:
                self.ev(self.tr, "m_thud")
            if self.spread:
                self.hops = [t0 + .55 + j * min(.32, (self.d - 1.3) / max(self.n - 1, 1)) for j in range(self.n - 1)]
                for a in self.hops[::3]:
                    self.ev(a + .3, "m_ping")
            else:
                self.ev(t0 + 1.6, "m_ping")
        elif m == "right":
            self.s0, self.s1 = t0 + .7, t0 + 2.2
            self.ev(t0 + .05, "m_draw")
            self.ev(self.s0, "m_thud")
            self.ev(t0 + .35, "m_ping")

    def frame(self, t):
        return getattr(self, "_" + self.mode)(t)

    def _sign(self, t):
        im = desk()
        e = ease((t - self.t0) / .7)
        cx = 1560 + (960 - 1560) * e
        rot_wob = (1 - e) * 30
        fields = [prog(t, a - .05, a + .45) for a in self.fa]
        sig = prog(t, self.ts0, self.ts1)
        card(im, cx, 530 + rot_wob, 1.55, 0.0, fields, sig, "", 1.0)
        pen = Pen()
        s = 1.55
        if self.ts0 - .25 < t < self.ts1 + .5:                          # the pen writes the signature
            k = min(sig, 1.0)
            px = cx + (-150 + 25 * 11.5 * k) * s
            py = 530 + (196 - 16 * math.sin(25 * k * .9) - 7 * math.sin(25 * k * 2.3)) * s
            al = int(255 * min(prog(t, self.ts0 - .25, self.ts0), 1 - prog(t, self.ts1 + .1, self.ts1 + .5)))
            pen.line([(px, py), (px + 150, py - 230)], (24, 30, 40), 22, al)
            pen.line([(px + 112, py - 172), (px + 150, py - 230)], GOLD, 24, al)
            pen.poly([(px - 4, py + 4), (px + 14, py - 30), (px + 26, py - 22)], GOLD, al)
        if t >= self.tst - .25:                                           # stamp drops and lands
            q = (t - self.tst + .25) / .25
            sc = 1 + 1.2 * max(0.0, 1 - q)
            al = int(255 * min(q * 1.5, 1.0))
            sx, sy = cx + 105 * s, 530 + 150 * s
            pen.ell(sx, sy, 62 * sc, fill=RED, a=int(al * .9))
            pen.ell(sx, sy, 50 * sc, outline=mix(RED, WHITE, .5), width=5, a=al)
            pen.ell(sx, sy, 34 * sc, outline=mix(RED, WHITE, .5), width=3, a=al)
            pen.poly([(sx + math.cos(a) * 18 * sc, sy + math.sin(a) * 18 * sc) for a in np.linspace(-math.pi / 2, math.pi * 1.5, 11)[:-1]
                      for _ in (0,)], mix(RED, WHITE, .5), al)
        im.alpha_composite(pen.image())
        if t >= self.tst:
            fa = max(0.0, 1 - (t - self.tst) / .35)
            if fa > 0:
                glow(im, "ell", (cx - 60, 530 + 120, cx + 400, 530 + 360), RED, 150 * fa, 30)
        dy = 0.0
        if self.tst <= t < self.tst + .3:
            q = t - self.tst
            dy = 10 * math.sin(q * 60) * math.exp(-9 * q)
        return self.fin(im, t, dy=dy)

    def _cal_corner(self, im, t, d0, d1, ta, tb, red_at=None):
        """small tear-off date page in the top-left corner flipping d0 -> d1 between ta and tb."""
        pen = Pen()
        x0, y0, w, h = 120, 90, 230, 260
        k = prog(t, ta, tb)
        day = int(round(d0 + (d1 - d0) * k))
        pen.rect(x0 + 12, y0 + 16, x0 + w + 12, y0 + h + 16, fill=(0, 0, 0), a=100)
        pen.rect(x0, y0, x0 + w, y0 + h, fill=(232, 228, 218))
        hot = prog(t, red_at, red_at + .2) if red_at is not None else 0.0
        pen.rect(x0, y0, x0 + w, y0 + 64, fill=mix(GOLD, RED, hot))
        if ta < t < tb + .05:                                            # page flying off
            q = ((t - ta) * (d1 - d0) / max(tb - ta, .1)) % 1
            pen.poly([(x0, y0 + 64), (x0 + w, y0 + 64), (x0 + w + 40 * q, y0 + 64 + (h - 64) * (1 - q)),
                      (x0 + 30 * q, y0 + 64 + (h - 64) * (1 - q))], (214, 210, 200), int(230 * (1 - q)))
        im.alpha_composite(pen.image())
        text(im, (x0 + w / 2, y0 + 34), "APR", 40, NAVY_P)
        text(im, (x0 + w / 2, y0 + 64 + (h - 64) / 2 + 6), str(day), 118, mix(NAVY_P, RED, hot))
        if hot > 0:
            pen = Pen()
            pen.ell(x0 + w / 2, y0 + 64 + (h - 64) / 2 + 8, 78, outline=RED, width=7, a=int(255 * hot))
            im.alpha_composite(pen.image())

    def _expire(self, t):
        im = desk()
        if self.pay:
            return self._pay(im, t)
        red = prog(t, self.tr, self.tr + .25)
        self._cal_corner(im, t, self.day - 5, self.day, self.t0 + .05, self.tr - .05, self.tr)
        card(im, 700, 560, 1.4, red, (1, 1, 1), 1.0, "")
        if red > 0:
            fa = max(0.0, 1 - (t - self.tr) / .5)
            glow(im, "rect", (700 - 300, 560 - 380, 700 + 300, 560 + 380), RED, 120 * fa + 40 * red, 40)
        pen = Pen()
        e = prog(t, self.tb0, self.tb1)
        tx = W + 360 + (1560 - W - 360) * e
        rev = (1.0 if (t * 4) % 1 < .55 else .2) if self.tb0 <= t <= self.tb1 + .4 else 0.0
        for i, ta in enumerate(self.drops):                               # drums thump down beside the paper
            if t >= ta - .22:
                q = (t - ta + .22) / .22
                sc = 1 + .9 * max(0.0, 1 - q)
                x, y = 1090, 330 + i * 230
                pen.ell(x + 16 * sc, y + 22 * sc, 58 * sc, fill=(0, 0, 0), a=int(100 * min(q, 1)))
                from .maps_bb import drum_end
                drum_end(pen, x, y, 58 * sc, 30 * i, ORANGE, int(255 * min(q * 2, 1)))
        tanker_top(pen, tx, 560, 520, 150, rev)
        im.alpha_composite(pen.image())
        dy = 0.0
        for ta in self.drops:
            if ta <= t < ta + .25:
                dy += 8 * math.sin((t - ta) * 70) * math.exp(-12 * (t - ta))
        return self.fin(im, t, dy=dy)

    def _pay(self, im, t):
        q = prog(t, self.f0, self.f1)
        fx = math.cos(math.pi * q)
        bill = 1.0 if q > .5 else 0.0
        cx, cy = 640, 540
        card(im, cx, cy, 1.4, 1.0 if q > .5 else 0.0, (1, 1, 1), 1.0, "", fx if abs(fx) > .02 else .02, 255, bill, lift=math.sin(math.pi * q))
        pen = Pen()
        tanker_top(pen, 1600, 300, 480, 140, 0.0)
        from .maps_bb import drum_end
        for i, (x, y) in enumerate(((1430, 430), (1540, 430), (1650, 430))):
            drum_end(pen, x, y, 50, 40 * i + t * 30 * (1 if t > self.c1 + .4 else 0))
        im.alpha_composite(pen.image())
        if bill:                                                          # the counter on the bill
            v = float(self.pay) * ease((t - self.c0) / max(self.c1 - self.c0, .1))
            text(im, (cx, cy - 40), f"${v:,.0f}", 96, WHITE)
        pen = Pen()
        nco = 7
        for j in range(nco):                                              # coins slide across the desk to the truck
            a = self.k0 + j * .16
            if t < a:
                continue
            k = ease((t - a) / .7)
            x = cx + 200 + (1540 - cx - 200) * k + 20 * math.sin(j * 2.1)
            y = cy + 150 - 50 * k + 30 * math.cos(j * 1.3) - 60 * math.sin(math.pi * k)
            coin_top(pen, x, y, 30)
        im.alpha_composite(pen.image())
        return self.fin(im, t)

    def _roll(self, t):
        im = desk()
        red = prog(t, self.tr, self.tr + .3)
        card(im, 600, 560, 1.12, red, (1, 1, 1), 1.0, self.a)
        card(im, 1320, 560, 1.12, 0.0, (1, 1, 1), 1.0, self.b)
        if red > 0:
            glow(im, "rect", (600 - 240, 560 - 300, 600 + 240, 560 + 300), RED, 70 * red + 90 * max(0.0, 1 - (t - self.tr) / .5), 40)
        # hand path: in -> grip -> lift + carry -> release -> out
        src, dst = (600, 640), (1320, 640)
        if t < self.g0:
            k = ease((t - self.h0) / (self.g0 - self.h0))
            hx, hy, lift, grip = src[0] + 120 * (1 - k), -200 + (src[1] - 40 + 200) * k, 0.0, 0.0
            sx, sy = src
        elif t < self.g1:
            hx, hy, lift, grip = src[0], src[1] - 40, 0.0, prog(t, self.g0, self.g1)
            sx, sy = src
        elif t < self.l1:
            k = ease((t - self.g1) / (self.l1 - self.g1))
            hx = src[0] + (dst[0] - src[0]) * k
            hy = src[1] - 40 - 120 * math.sin(math.pi * k)
            lift, grip = math.sin(math.pi * k), 1.0
            sx, sy = hx, hy + 40
        elif t < self.rel:
            hx, hy, lift, grip = dst[0], dst[1] - 40, 0.0, 1 - prog(t, self.l1, self.rel)
            sx, sy = dst
        else:
            k = ease((t - self.rel) / (self.h1 - self.rel))
            hx, hy, lift, grip = dst[0] + 140 * k, dst[1] - 40 - (dst[1] + 260) * k, 0.0, 0.0
            sx, sy = dst
        pen = Pen()
        pen.ell(sx + 18 + 40 * lift, sy + 20 + 30 * lift, 60 + 10 * lift, 24, fill=(0, 0, 0), a=int(120 * (1 - .4 * lift)))
        coin_stack(pen, sx, sy - 20 * lift, 7, w=92 * (1 + .12 * lift))
        im.alpha_composite(pen.image())
        pen = Pen()
        if t >= self.h0:
            hand_top(pen, hx, hy - 30 * lift, grip)
        im.alpha_composite(pen.image())
        return self.fin(im, t)

    def _stack(self, t):
        im = desk()
        n = self.n
        gap = 14
        w = min(230.0, (1760 - (n - 1) * gap) / n)
        h = w * 1.5
        x0 = (W - (n * w + (n - 1) * gap)) / 2 + w / 2
        cy = 600
        pen = Pen()
        labs = []
        for i in range(n):
            ti = self.t0 - .25 + i * min(.07, .6 / n)
            e = ease((t - ti) / .35)
            if e <= 0:
                continue
            x = x0 + i * (w + gap)
            y = cy - 50 * (1 - e)
            red = prog(t, self.tr, self.tr + .25) if i < self.nred else 0.0
            paper = mix(NAVY_P, (132, 34, 30), red)
            edge = mix(GOLD, (244, 96, 80), red)
            shim = .5 + .5 * math.sin(t * 3 - i * .6)
            pen.rect(x - w / 2 + 8, y - h / 2 + 10, x + w / 2 + 8, y + h / 2 + 10, fill=(0, 0, 0), a=int(110 * e))
            pen.rect(x - w / 2, y - h / 2, x + w / 2, y + h / 2, fill=paper, a=int(255 * e))
            pen.rect(x - w / 2 + 6, y - h / 2 + 6, x + w / 2 - 6, y + h / 2 - 6, outline=mix(edge, WHITE, .25 * shim * (1 - red)), width=3, a=int(255 * e))
            pen.rect(x - w / 2 + 6, y - h / 2 + 6, x + w / 2 - 6, y - h / 2 + h * .2, fill=edge, a=int(255 * e))
            for r_ in range(3):
                yy = y - h * .12 + r_ * h * .17
                pen.rect(x - w * .36, yy - 4, x + w * (.36 - .1 * (r_ % 2)), yy + 4, fill=mix(paper, WHITE, .18), a=int(255 * e))
            labs.append((x, y - h / 2 + 6 + h * .1, MON[(self.m0 + i) % 12], paper, e))
        im.alpha_composite(pen.image())
        for x, y, s, c, e in labs:
            text(im, (x, y), s, min(w * .2, 40), c, int(255 * e))
        if self.nred:
            fa = max(0.0, 1 - (t - self.tr) / .5) if t >= self.tr else 0.0
            if fa > 0:
                glow(im, "rect", (x0 - w, cy - h, x0 + w * (self.nred - .2) + gap * (self.nred - 1), cy + h), RED, 160 * fa, 34)
        if self.spread:
            pen = Pen()
            front_n = (n - 1) * 2
            for j, a in enumerate(self.hops):
                left = 2 if t < a else 0
                tx = x0 + (j + 1) * (w + gap)
                if t >= a:
                    k = ease((t - a) / .45)
                    x = x0 + (tx - x0) * k
                    y = cy + h * .3 - 220 * math.sin(math.pi * k)
                    coin_stack(pen, x, y, 2, w=min(w * .5, 80))
                front_n -= 2 - left
            if t >= self.t0 - .25 + .12:
                coin_stack(pen, x0, cy + h * .3, max(front_n, 0), w=min(w * .5, 80))
            im.alpha_composite(pen.image())
        return self.fin(im, t)

    def _right(self, t):
        im = lit_bg((60, 90, 110), 150, cy=420)
        im.alpha_composite(stage_pool(W / 2, 940, 1100, 260, int(90 + 90 * prog(t, self.s0, self.s1)), (150, 36, 32)))
        ZY = 720
        bt = barrel_tile(220, 300, (196, 150, 30), (120, 86, 10), 1.0)
        glow(im, "ell", (640 - 200, ZY - 380, 640 + 200, ZY + 30), GOLD, 70 + 30 * math.sin(t * 4), 40)
        im.alpha_composite(bt, (640 - 110, ZY - 300))
        k = prog(t, self.s0, self.s1)
        red = prog(t, self.s0 + .3, self.s1)
        card(im, 1290, ZY - 165 + 420 * k, .62, red, (1, 1, 1), 1.0, "")
        pen = Pen()                                                       # the glowing zero line in front
        pen.rect(0, ZY, W, H, fill=(40, 10, 12), a=int(120 * k))
        im.alpha_composite(pen.image())
        glow(im, "line", [(60, ZY), (W - 60, ZY)], CYAN, 230, 12, 14)
        pen = Pen()
        x = 60
        while x < W - 60:
            pen.line([(x, ZY), (min(x + 30, W - 60), ZY)], mix(CYAN, WHITE, .4), 4)
            x += 44
        im.alpha_composite(pen.image())
        return self.fin(im, t)


# ----------------------------------------------------------------------------- tank farm
def ground_dusk():
    if "b2_ground" not in _C:
        from .maps import data
        nz = data()["noise"].astype(np.float32)
        arr = np.array((40, 42, 38), np.float32)[None, None, :] + ((nz - .5) * 18)[:, :, None]
        im = Image.fromarray(np.clip(np.broadcast_to(arr, (H, W, 3)), 0, 255).astype(np.uint8)).convert("RGBA")
        im.alpha_composite(stage_pool(W / 2, H * .5, 1150, 640, 120, (200, 140, 80)))
        _C["b2_ground"] = im
    return _C["b2_ground"].copy()


def tank_top(pen, x, y, r, level, a=255, glow_=0.0):
    """storage tank from above: berm, shell, floating roof (dark crescent grows as the level drops), gold level arc."""
    pen.rect(x - r * 1.32, y - r * 1.32, x + r * 1.32, y + r * 1.32, outline=(78, 72, 60), width=max(r * .07, 2), a=int(a * .8))
    pen.ell(x + r * .14, y + r * .18, r * 1.03, fill=(0, 0, 0), a=int(a * .45))
    pen.ell(x, y, r, fill=STEEL2, a=a)
    pen.ell(x, y, r * .9, fill=(34, 38, 46), a=a)
    sh = (1 - level) * r * .3
    roof = mix((112, 118, 128), (214, 196, 150), level)
    pen.ell(x + sh * .5, y + sh * .65, r * .86 - sh * .35, fill=roof, a=a)
    pen.ell(x + sh * .5, y + sh * .65, r * .55 - sh * .2, outline=mix(roof, (0, 0, 0), .2), width=max(r * .04, 1), a=a)
    pen.ell(x + sh * .5, y + sh * .65, r * .1, fill=mix(roof, (0, 0, 0), .3), a=a)
    pen.ell(x, y, r * .95, outline=STEEL2, width=max(r * .1, 2), a=a)
    if level > 0:
        pen.arc(x, y, r * 1.14, -90, -90 + 360 * min(level, 1.0), mix(GOLD, WHITE, .2 * glow_), max(r * .1, 3), a)


def farm_grid(n, rows, box=(140, 130, 1780, 950), rf=.33):
    cols = math.ceil(n / rows)
    x0, y0, x1, y1 = box
    cw, ch = (x1 - x0) / cols, (y1 - y0) / rows
    r = min(cw, ch) * rf
    pts = [(x0 + cw * (i % cols + .5), y0 + ch * (i // cols + .5)) for i in range(n)]
    return pts, r, cols, cw, ch


class TankFarm(B2):
    CAM = "pull"

    def __init__(self, scene, spec):
        super().__init__(scene, spec)
        self.mode = self.mode or "fill"
        p, t0, m = self.p, self.t0, self.mode
        self.n = max(1, min(int(p.get("tanks", 12)), 60))
        self.dur = float(p.get("dur", self.d * .85))
        rng = np.random.default_rng(23)
        self.jit = rng.random(80).astype(np.float32)
        if m == "fill":
            self.a, self.b = float(p.get("from", .4)), float(p.get("to", .9))
            self.pipes = str(p.get("pipes", "flow"))
            rows = 3 if self.n >= 12 else 2
            self.pts, self.r, self.cols, self.cw, self.ch = farm_grid(self.n, rows)
            self.tfull = t0 + self.dur
            self.ev(t0 + .05, "m_draw")
            self.ev(t0 + self.dur * .5, "m_ping")
            if self.pipes == "full":
                self.ev(self.tfull, "m_thud")
            else:
                self.ev(t0 + self.dur * .95, "m_ping")
        elif m == "booked":
            self.spare = int(p.get("spare", 0) or 0)
            self.all = bool(p.get("all_locked", False)) or not self.spare
            rows = 1 if self.n <= 8 else 2
            box = (80, 260, 1840, 860) if rows == 1 else (140, 170, 1780, 920)
            self.pts, self.r, self.cols, self.cw, self.ch = farm_grid(self.n, rows, box, .4 if rows == 1 else .33)
            nl = self.n - self.spare
            self.lt = [t0 + .15 + i * self.dur * .85 / max(nl, 1) for i in range(nl)]
            self.ev(t0 + .03, "m_draw")
            for a in self.lt[:3]:
                self.ev(a, "m_ping")
            self.ev(self.lt[-1] if self.lt else t0, "m_thud")
            if self.spare:
                self.ev(t0 + .3, "m_pan")
        elif m == "ring":
            self.ring_pts = []
            n1 = max(6, int(self.n * .36))
            for i in range(n1):
                a = math.tau * i / n1 + .2
                self.ring_pts.append((960 + 440 * math.cos(a), 540 + 300 * math.sin(a), 46, 0))
            for i in range(self.n - n1):
                a = math.tau * i / (self.n - n1)
                self.ring_pts.append((960 + 780 * math.cos(a), 540 + 440 * math.sin(a), 52, 1))
            self.ev(t0 + .05, "m_draw")
            self.ev(t0 + self.dur * .45, "m_ping")
            self.ev(t0 + self.dur * .9, "m_ping")
        elif m == "one":
            self.l0, self.l1 = float(p.get("level_from", .5)), float(p.get("level", .8))
            self.count = p.get("count_to")
            self.unit = str(p.get("unit", "") or "")
            self.ev(t0 + .05, "m_draw")
            self.ev(t0 + self.dur, "m_ping")

    def frame(self, t):
        return getattr(self, "_" + self.mode)(t)

    def _pipes(self, pen, t, solid=0.0, flow=1.0):
        """gold pipes along the grid gaps + moving pulses (stop as solid -> 1)."""
        x0, y0 = 140, 130
        rows = math.ceil(self.n / self.cols)
        lines = []
        for rr in range(rows + 1):
            y = y0 + rr * self.ch
            lines.append([(80, y), (1840, y)])
        for i, l in enumerate(lines):
            pen.line(l, mix(mix(GOLD, (0, 0, 0), .35), mix(GOLD, WHITE, .25), solid), 7 + 5 * solid)
            if solid < 1 and flow > 0:
                for k in range(10):
                    f = ((t * .16 * flow + k / 10 + i * .13) % 1)
                    x = 80 + 1760 * f
                    pen.ell(x, l[0][1], 7, fill=mix(GOLD, WHITE, .4), a=int(255 * (1 - solid)))
        for i, (x, y) in enumerate(self.pts):                            # feeder stubs
            pen.line([(x, y + self.r * 1.05), (x, y + self.ch / 2)], mix(GOLD, (0, 0, 0), .35), 5)

    def _fill(self, t):
        im = ground_dusk()
        solid = prog(t, self.tfull, self.tfull + .35) if self.pipes == "full" else 0.0
        pen = Pen()
        if self.pipes == "flow":
            pen.rect(0, 990, W, 1060, fill=(30, 30, 34))
            for x in range(0, W, 140):
                pen.line([(x, 1025), (x + 60, 1025)], (200, 200, 190), 4)
        self._pipes(pen, t, solid, 1.0 if self.pipes == "full" else .5)
        im.alpha_composite(pen.image())
        if solid > 0:
            lay = _layer()
            d = ImageDraw.Draw(lay)
            rows = math.ceil(self.n / self.cols)
            for rr in range(rows + 1):
                y = 130 + rr * self.ch
                d.line((80, y, 1840, y), fill=GOLD + (int(200 * solid),), width=26)
            soft(im, lay, 16)
        pen = Pen()
        for i, (x, y) in enumerate(self.pts):
            a = self.t0 + i * self.dur * .6 / self.n
            lv = self.a + (self.b - self.a) * ease((t - a) / (self.dur * .4))
            lv += .015 * math.sin(t * 2 + i) * (self.pipes == "flow")
            tank_top(pen, x, y, self.r, lv, glow_=solid)
        if self.pipes == "flow":
            for j in range(3):
                f = ((t * .09 + j / 3) % 1)
                dirn = 1 if j % 2 == 0 else -1
                xx = -260 + (W + 520) * (f if dirn > 0 else 1 - f)
                yy = 1006 if dirn > 0 else 1044
                tanker_top(pen, xx, yy, 230, 52, col=(ORANGE, (60, 130, 170), (190, 70, 54))[j]) if dirn > 0 else \
                    _tanker_left(pen, xx, yy, 230, 52)
        im.alpha_composite(pen.image())
        return self.fin(im, t)

    def _booked(self, t):
        im = ground_dusk()
        pen = Pen()
        for i, (x, y) in enumerate(self.pts):                              # pipes between neighbours
            if i % self.cols:
                pen.line([(self.pts[i - 1][0] + self.r * 1.3, y), (x - self.r * 1.3, y)], mix(GOLD, (0, 0, 0), .35), 6)
        for i, (x, y) in enumerate(self.pts):
            tank_top(pen, x, y, self.r, .12 + .05 * self.jit[i])
        im.alpha_composite(pen.image())
        pen = Pen()
        s = self.r / 62
        for i, a in enumerate(self.lt):
            x, y = self.pts[i]
            if t < a - .05:
                continue
            q = (t - a + .05) / .3
            sc = out_back(min(q, 1.0))
            padlock(pen, x, y - self.r * .1, s * 1.15 * max(sc, .01), RED, max(0.0, 1 - q * 1.5))
        im.alpha_composite(pen.image())
        for i, a in enumerate(self.lt):
            fa = max(0.0, 1 - (t - a) / .3) if t >= a else 0.0
            if fa > 0:
                x, y = self.pts[i]
                glow(im, "ell", (x - self.r * 1.3, y - self.r * 1.3, x + self.r * 1.3, y + self.r * 1.3), RED, 150 * fa, 18)
        if self.spare:
            x, y = self.pts[-1]
            pul = .6 + .4 * math.sin(t * 6)
            glow(im, "ell", (x - self.r * 1.5, y - self.r * 1.5, x + self.r * 1.5, y + self.r * 1.5), GREEN, 120 * pul, 22)
            pen = Pen()
            pen.ell(x, y, self.r * 1.22, outline=GREEN, width=6, a=int(255 * pul))
            padlock(pen, x, y - self.r * .1, s * 1.15, GREEN, 1.0)
            k = ease((t - self.t0) / max(min(1.2, self.d * .5), .4))
            tx = W + 200 - (W + 200 - min(x, W - 330)) * k
            ty = y + self.r * 1.7
            pen.rect(0, ty - 50, W, ty + 50, fill=(30, 30, 34), a=200)
            _tanker_left(pen, tx, ty, 300, 70)
            im.alpha_composite(pen.image())
        if self.all and self.lt and t >= self.lt[-1]:
            fa = .5 + .5 * math.sin((t - self.lt[-1]) * 7)
            lay = Image.new("RGBA", (W, H), RED + (int(26 * fa),))
            im.alpha_composite(lay)
        return self.fin(im, t)

    def _ring(self, t):
        im = ground_dusk()
        pen = Pen()
        # town grid in the middle
        rng = np.random.default_rng(4)
        pen.rect(780, 430, 1140, 650, fill=(56, 58, 56))
        for x in range(780, 1141, 60):
            pen.line([(x, 430), (x, 650)], (84, 86, 84), 5)
        for y in range(430, 651, 55):
            pen.line([(780, y), (1140, y)], (84, 86, 84), 5)
        for bx in range(780, 1140, 60):
            for by in range(430, 650, 55):
                for k in range(2):
                    c = ((196, 186, 168), (170, 120, 96), (150, 160, 170))[int(rng.random() * 3)]
                    hx, hy = bx + 12 + k * 24 + rng.random() * 4, by + 14 + rng.random() * 16
                    pen.rect(hx, hy, hx + 16, hy + 14, fill=c)
                    lit = (t * .7 + rng.random()) % 1 < .8
                    if lit:
                        pen.rect(hx + 5, hy + 5, hx + 9, hy + 9, fill=(255, 220, 140))
        # pipelines from every edge
        ends = [(0, 120), (0, 900), (W, 200), (W, 860), (520, 0), (1500, H)]
        lines = [[e, (960 + (e[0] - 960) * .55, 540 + (e[1] - 540) * .55)] for e in ends]
        f = prog(t, self.t0, self.t0 + self.dur * .6)
        partial(pen, lines, f, mix(GOLD, (0, 0, 0), .2), 8)
        if f >= 1:
            for i, l in enumerate(lines):
                for k in range(4):
                    q = (t * .5 + k / 4 + i * .17) % 1
                    pen.ell(l[0][0] + (l[1][0] - l[0][0]) * q, l[0][1] + (l[1][1] - l[0][1]) * q, 7, fill=mix(GOLD, WHITE, .45))
        im.alpha_composite(pen.image())
        pen = Pen()
        for j, ring_id in enumerate((0, 1)):                              # ring pipes
            pts = [(x, y) for x, y, r, rid in self.ring_pts if rid == ring_id]
            if pts:
                pen.line(pts + [pts[0]], mix(GOLD, (0, 0, 0), .4), 4)
        for i, (x, y, r, rid) in enumerate(self.ring_pts):
            ang = math.atan2((y - 540) / (300 if rid == 0 else 440), (x - 960) / (440 if rid == 0 else 780)) % math.tau
            a = self.t0 - .25 + (0.0 if rid == 0 else .25) * self.dur + ang / math.tau * self.dur * .4
            sc = out_back(min(max((t - a) / .3, 0.0), 1.0))
            if sc > .02:
                tank_top(pen, x, y, r * sc, .45 + .45 * self.jit[i])
        # water tower in the middle of the town
        wx, wy = 960, 520
        pen.ell(wx + 18, wy + 24, 44, fill=(0, 0, 0), a=120)
        for s1 in (-1, 1):
            for s2 in (-1, 1):
                pen.ell(wx + s1 * 26, wy + s2 * 26, 6, fill=(150, 156, 166))
        pen.ell(wx, wy, 40, fill=(210, 214, 220))
        pen.ell(wx, wy, 40, outline=(170, 176, 186), width=4)
        pen.ell(wx - 10, wy - 10, 14, fill=(240, 242, 246))
        im.alpha_composite(pen.image())
        glow(im, "ell", (wx - 70, wy - 70, wx + 70, wy + 70), (255, 220, 160), 60 + 25 * math.sin(t * 3), 20)
        return self.fin(im, t)

    def _one(self, t):
        im = lit_bg((54, 86, 110), 150, cy=520)
        x0, x1, top, base = 600, 1320, 250, 900
        k = ease((t - self.t0) / max(self.dur, .3))
        lv = self.l0 + (self.l1 - self.l0) * k
        pen = Pen()
        pen.rect(0, base, W, H, fill=(26, 26, 30))
        pen.line([(0, base), (W, base)], mix(ORANGE, (0, 0, 0), .3), 3)
        pen.ell((x0 + x1) / 2 + 30, base + 6, (x1 - x0) / 2 + 80, 26, fill=(0, 0, 0), a=140)
        pen.rect(x0 - 16, top, x1 + 16, base, fill=STEEL2)                 # shell
        pen.rect(x0 - 16, top, x0 + 40, base, fill=(176, 182, 192))
        pen.rect(x1 - 40, top, x1 + 16, base, fill=(118, 124, 134))
        pen.ell((x0 + x1) / 2, top, (x1 - x0) / 2 + 16, 30, fill=(136, 142, 152))
        pen.rect(x0 + 30, top + 26, x1 - 30, base - 18, fill=(16, 20, 26))  # cut-away interior
        iy0, iy1 = top + 30, base - 20
        ly = iy1 - (iy1 - iy0) * lv
        wave = [(x, ly + 6 * math.sin(x / 40 + t * 5)) for x in np.linspace(x0 + 30, x1 - 30, 40)]
        pen.poly(wave + [(x1 - 30, iy1), (x0 + 30, iy1)], GOLD, 235)
        pen.poly(wave + [(x1 - 30, ly + 40), (x0 + 30, ly + 40)], mix(GOLD, WHITE, .3), 160)
        pen.rect(x0 + 40, ly - 20, x1 - 40, ly - 6, fill=(170, 176, 186))  # the floating roof riding the oil
        ry = iy1 - (iy1 - iy0) * .95                                       # dashed red top line
        x = x0 - 60
        while x < x1 + 60:
            pen.line([(x, ry), (min(x + 34, x1 + 60), ry)], RED, 6)
            x += 54
        for y in np.arange(top + 40, base, 40):                            # ladder outside
            pen.line([(x1 + 22, y), (x1 + 56, y)], (90, 96, 104), 4)
        pen.line([(x1 + 22, top + 20), (x1 + 22, base)], (90, 96, 104), 5)
        pen.line([(x1 + 56, top + 20), (x1 + 56, base)], (90, 96, 104), 5)
        im.alpha_composite(pen.image())
        glow(im, "rect", (x0 + 30, ly - 30, x1 - 30, ly + 30), GOLD, 120, 24)
        if self.count:
            v = float(self.count) * lv / max(self.l1, 1e-6)
            from .maps import pill
            pill(im, (int(x1 + 90), int(ly)), f"{v:,.0f} {self.unit}".strip(), 44, anchor="lm")
        return self.fin(im, t)


def _tanker_left(pen, x, y, L, B):
    """tanker from above heading left (cab on the left)."""
    tl0, tl1 = x - L / 2 + B * .95, x + L / 2
    pen.rect(tl0 + 8, y - B / 2 + 10, tl1 + 8, y + B / 2 + 10, fill=(0, 0, 0), a=110)
    pen.rect(tl0, y - B / 2, tl1, y + B / 2, fill=(184, 190, 198))
    pen.rect(tl0, y - B * .14, tl1, y + B * .12, fill=(222, 228, 234))
    pen.rect(x - L / 2, y - B * .47, tl0 - 10, y + B * .47, fill=(60, 130, 170))
    pen.rect(x - L / 2 + B * .1, y - B * .38, x - L / 2 + B * .3, y + B * .38, fill=(150, 210, 230))
    for s in (-1, 1):
        pen.ell(x - L / 2, y + s * B * .3, 5, fill=(255, 240, 200))
        pen.ell(x - L / 2 - 30, y + s * B * .3, 22, fill=(255, 240, 200), a=50)


# ----------------------------------------------------------------------------- calendar
def cal_page(im, x0, y0, w, h, mon, year=2020, struck=0.0, ring_day=None, ring_f=0.0, lit_day=None, lit_f=0.0, box_day=None,
             box_f=0.0, gold_ring=None, a=255, red=0.0):
    """flat navy / gold wall-calendar page; returns cell(day) -> (cx, cy, cw, ch)."""
    fw, nd = _cal.monthrange(year, mon)
    rows = math.ceil((fw + nd) / 7)
    gx0, gx1 = x0 + w * .05, x0 + w * .95
    gy0, gy1 = y0 + h * .29, y0 + h * .96
    cw, ch = (gx1 - gx0) / 7, (gy1 - gy0) / rows

    def cell(dd):
        i = fw + dd - 1
        return gx0 + cw * (i % 7 + .5), gy0 + ch * (i // 7 + .5), cw, ch
    pen = Pen()
    pen.rect(x0 + 18, y0 + 24, x0 + w + 18, y0 + h + 24, fill=(0, 0, 0), a=int(a * .4))
    page = mix((26, 38, 58), (90, 30, 30), red)
    pen.rect(x0, y0, x0 + w, y0 + h, fill=page, a=a)
    pen.rect(x0, y0, x0 + w, y0 + h * .17, fill=mix(GOLD, RED, red), a=a)
    for k in range(9):                                                   # binding rings
        bx = x0 + w * (.1 + .8 * k / 8)
        pen.ell(bx, y0 + 6, 9, fill=(20, 24, 30), a=a)
        pen.arc(bx, y0 - 6, 14, 200, 340, (190, 196, 206), 5, a)
    for j in range(7):
        pen.rect(gx0 + cw * j + 3, gy0 + 3, gx0 + cw * (j + 1) - 3, gy1 - 3, fill=mix(page, WHITE, .03 if j < 5 else .07), a=a)
    for r_ in range(rows + 1):
        pen.line([(gx0, gy0 + ch * r_), (gx1, gy0 + ch * r_)], mix(page, WHITE, .14), 2, a)
    if lit_day and lit_f > 0:
        cx, cy, _, _ = cell(lit_day)
        pen.rect(cx - cw / 2 + 4, cy - ch / 2 + 4, cx + cw / 2 - 4, cy + ch / 2 - 4, fill=GOLD, a=int(a * lit_f))
    im.alpha_composite(pen.image())
    text(im, (x0 + w / 2, y0 + h * .09), MON_FULL[mon - 1], h * .1, page, a)
    for j, dl in enumerate("MTWTFSS"):
        text(im, (gx0 + cw * (j + .5), y0 + h * .235), dl, h * .04, mix(GOLD, WHITE, .3), a)
    for dd in range(1, nd + 1):
        cx, cy, _, _ = cell(dd)
        on_lit = lit_day == dd and lit_f > .5
        text(im, (cx, cy), str(dd), min(ch * .42, cw * .5), NAVY_P if on_lit else (226, 230, 236), a, face="mont")
    pen = Pen()
    if struck > 0:
        for dd in range(1, min(int(struck) + 1, nd) + 1):
            f = min(struck - dd + 1, 1.0)
            if f <= 0:
                break
            cx, cy, _, _ = cell(dd)
            partial(pen, [[(cx - cw * .34, cy + ch * .32), (cx + cw * .34, cy - ch * .32)]], f, mix(GOLD, (255, 255, 255), .1), 6, a)
            partial(pen, [[(cx - cw * .34, cy - ch * .32), (cx + cw * .34, cy + ch * .32)]], max(f * 2 - 1, 0), mix(GOLD, (255, 255, 255), .1), 6, a)
    if ring_day and ring_f > 0:
        cx, cy, _, _ = cell(ring_day)
        partial(pen, [ring(cx, cy, cw * .44, ch * .44, 60, -100, 270)], ring_f, RED, 8, a)
    if gold_ring:
        cx, cy, _, _ = cell(gold_ring)
        pen.ell(cx, cy, cw * .42, ch * .42, outline=GOLD, width=7, a=a)
    if box_day and box_f > 0:
        cx, cy, _, _ = cell(box_day)
        partial(pen, [[(cx - cw / 2 + 2, cy - ch / 2 + 2), (cx + cw / 2 - 2, cy - ch / 2 + 2), (cx + cw / 2 - 2, cy + ch / 2 - 2),
                       (cx - cw / 2 + 2, cy + ch / 2 - 2), (cx - cw / 2 + 2, cy - ch / 2 + 2)]], box_f, RED, 9, a)
    im.alpha_composite(pen.image())
    return cell


def clock_face(pen, x, y, r, hour, minute, sec_ang=None, a=255):
    pen.ell(x + 14, y + 18, r, fill=(0, 0, 0), a=int(a * .4))
    pen.ell(x, y, r, fill=mix(GOLD, (0, 0, 0), .2), a=a)
    pen.ell(x, y, r * .92, fill=(232, 230, 222), a=a)
    for k in range(60):
        q = math.radians(k * 6 - 90)
        big = k % 5 == 0
        r0 = r * (.78 if big else .85)
        pen.line([(x + math.cos(q) * r0, y + math.sin(q) * r0), (x + math.cos(q) * r * .88, y + math.sin(q) * r * .88)],
                 NAVY_P, r * (.03 if big else .012), a)
    hq = math.radians((hour % 12 + minute / 60) * 30 - 90)
    mq = math.radians(minute * 6 - 90)
    pen.line([(x, y), (x + math.cos(hq) * r * .48, y + math.sin(hq) * r * .48)], NAVY_P, r * .06, a)
    pen.line([(x, y), (x + math.cos(mq) * r * .74, y + math.sin(mq) * r * .74)], NAVY_P, r * .04, a)
    if sec_ang is not None:
        sq = math.radians(sec_ang - 90)
        pen.line([(x - math.cos(sq) * r * .15, y - math.sin(sq) * r * .15), (x + math.cos(sq) * r * .8, y + math.sin(sq) * r * .8)], RED, r * .015, a)
    pen.ell(x, y, r * .05, fill=RED, a=a)


class Calendar(B2):
    CAM = "push"
    PX, PY, PW, PH = 420, 120, 1080, 860

    def __init__(self, scene, spec):
        super().__init__(scene, spec)
        self.mode = self.mode or "expiry"
        p, t0, m = self.p, self.t0, self.mode
        self.day = int(p.get("day", 21))
        if m == "wait":
            self.mon = mon_idx(p.get("month", "APR")) + 1
            self.nxt = mon_idx(p.get("next", "MAY"), 4) + 1
            self.upto = int(p.get("upto", 20))
            self.ev(t0 + .05, "m_draw")
            self.ev(t0 + self.d * .5, "m_ping")
            self.ev(self.d - .4, "m_ping")
        elif m == "expiry":
            self.eve = p.get("eve")
            self.count = bool(p.get("countdown", False))
            if self.count:
                self.fl0, self.fl1 = t0, t0 + min(1.1, self.d * .4)
                self.tr = self.fl1 + .1
                self.ev(t0 + .02, "m_pan")
                self.ev(self.tr, "m_thud")
            else:
                self.tr = t0 + .2
                self.ts0, self.ts1 = t0 + max(1.1, self.d * .38), t0 + max(1.7, self.d * .6)
                self.ev(self.tr, "m_draw")
                self.ev(self.ts0, "m_pan")
                self.ev(self.ts1, "m_ping")
        elif m == "flip":
            self.f0, self.f1 = t0 + .45, t0 + 1.15
            self.bell = t0 + 1.25
            self.ev(self.f0, "m_draw")
            self.ev(self.bell, "m_ping")
        elif m == "clock":
            self.close = float(p.get("close_at", self.d * .9))
            self.pf = float(p.get("price_from", 1.0))
            self.steps = [self.pf, self.pf * .5, .01, 0.0]
            self.tz = t0 + min(self.close, self.d) * .74
            self.ev(t0 + .02, "m_draw")
            for j in range(1, 4):
                self.ev(t0 + (self.tz - t0) * j / 3, "m_ping")
            self.ev(self.tz + .05, "m_thud")
        elif m == "avoid":
            self.ev(t0 + .05, "m_draw")
            self.hops = [t0 + .7 + j * .45 for j in range(4)]
            for a in self.hops[::2]:
                self.ev(a + .3, "m_ping")

    def frame(self, t):
        return getattr(self, "_" + self.mode)(t)

    def _wall(self):
        im = lit_bg((60, 92, 118), 160, cy=500)
        return im

    def _wait(self, t):
        im = self._wall()
        x0, y0, w, h = [float(v) for v in (self.p.get("box") or (140, 150, 900, 820))]   # box keeps a presenter corner free
        x0, y0, w, h = int(x0), int(y0), int(w), int(h)
        cal_page(im, x0 + round(560 * w / 900), y0 - round(50 * h / 820), w, h, self.nxt, gold_ring=1, a=255)
        k = ease((t - self.t0 - .1) / max(self.d - .5, .5))
        cal_page(im, x0, y0, w, h, self.mon, struck=self.upto * k)
        bx0, bx1, top, base = 1640, 1840, 420, 940                         # small tank filling red
        pen = Pen()
        pen.ell((bx0 + bx1) / 2 + 20, base + 8, (bx1 - bx0) / 2 + 40, 16, fill=(0, 0, 0), a=120)
        pen.rect(bx0 - 10, top, bx1 + 10, base, fill=STEEL2)
        pen.ell((bx0 + bx1) / 2, top, (bx1 - bx0) / 2 + 10, 18, fill=(136, 142, 152))
        pen.rect(bx0 + 18, top + 22, bx1 - 18, base - 14, fill=(16, 20, 26))
        lv = .2 + .72 * k
        ly = base - 14 - (base - top - 36) * lv
        wave = [(x, ly + 4 * math.sin(x / 26 + t * 5)) for x in np.linspace(bx0 + 18, bx1 - 18, 20)]
        pen.poly(wave + [(bx1 - 18, base - 14), (bx0 + 18, base - 14)], (196, 54, 44), 240)
        im.alpha_composite(pen.image())
        glow(im, "rect", (bx0 + 18, ly - 20, bx1 - 18, ly + 20), RED, 110, 18)
        return self.fin(im, t)

    def _expiry(self, t):
        im = self._wall()
        x0, y0, w, h = self.PX, self.PY, self.PW, self.PH
        if self.count:
            nflip = 3
            k = prog(t, self.fl0, self.fl1) if t < self.fl1 else 1.0
            ph = k * nflip
            i = min(int(ph), nflip - 1) if k < 1 else nflip
            under = 4 - nflip + min(i + 1, nflip)
            cur = 4 - nflip + i
            ring_f = prog(t, self.tr, self.tr + .45)
            cal_page(im, x0, y0, w, h, under if k < 1 else 4, ring_day=self.day if k >= 1 else None, ring_f=ring_f)
            if k < 1:                                                    # the old page lifts up and away
                q = ph - int(ph)
                pg = _layer()
                cal_page(pg, x0, y0, w, h, max(cur, 1))
                e = ease(q)
                part = pg.crop((x0, y0, x0 + w + 20, y0 + h + 30)).rotate(8 * e, resample=Image.BILINEAR, expand=True)
                part.putalpha(part.getchannel("A").point(lambda v, f=min(1.0, max(0.0, 2 - e * 2.2)): int(v * f)))
                ox, oy = int(x0 + 160 * e - (part.width - w - 20) / 2), int(y0 - 900 * e - (part.height - h - 30) / 2)
                if oy + part.height > 0:
                    im.alpha_composite(part, (max(ox, 0), max(oy, 0)), (max(-ox, 0), max(-oy, 0)))
            pen = Pen()                                                  # clock spinning beside, slowing
            sp = 1400 * (1 - ease((t - self.t0) / max(self.d, .5))) + 60
            ang = (self.t0 + t) * sp
            clock_face(pen, 1690, 250, 150, 2, (ang / 6) % 60, ang * 12)
            im.alpha_composite(pen.image())
            return self.fin(im, t)
        box_f = prog(t, self.tr, self.tr + .5)
        lit_f = prog(t, self.ts1 - .2, self.ts1 + .2)
        cell = cal_page(im, x0, y0, w, h, 4, box_day=self.day, box_f=box_f, lit_day=int(self.eve) if self.eve else None, lit_f=lit_f)
        c1 = cell(self.day)
        c0 = cell(int(self.eve)) if self.eve else c1
        zk = 1.0 + .75 * prog(t, self.t0 + .3, self.ts0) + .1 * prog(t, self.ts1, max(self.d, self.ts1 + .5))   # slow creep after the slide: no frozen hold
        sl = prog(t, self.ts0, self.ts1)
        fx_ = c1[0] + (c0[0] - c1[0]) * sl
        fy_ = c1[1]
        mixk = prog(t, self.t0 + .3, self.ts0)
        cxp = W / 2 + (fx_ - W / 2) * mixk
        cyp = H / 2 + (fy_ - H / 2) * mixk
        if lit_f > 0:
            glow(im, "rect", (c0[0] - c0[2] / 2, c0[1] - c0[3] / 2, c0[0] + c0[2] / 2, c0[1] + c0[3] / 2), GOLD, 150 * lit_f, 18)
        im = cam_xform(im, zk, (W / 2 - cxp) * zk, (H / 2 - cyp) * zk)
        footer(im, self.src)
        return im

    def _flip(self, t):
        im = self._wall()
        bx, by, bw, bh = 520, 180, 620, 700
        pen = Pen()
        pen.rect(bx + 20, by + 26, bx + bw + 20, by + bh + 26, fill=(0, 0, 0), a=110)
        for k in range(6, 0, -1):                                       # the pad's page edges
            pen.rect(bx + k * 3, by + 150 + k * 4, bx + bw + k * 3, by + bh + k * 4, fill=(200, 196, 186))
        pen.rect(bx, by, bx + bw, by + 150, fill=GOLD)
        pen.rect(bx, by + 150, bx + bw, by + bh, fill=(236, 232, 222))
        im.alpha_composite(pen.image())
        text(im, (bx + bw / 2, by + 78), "APR", 92, NAVY_P)
        d0 = self.day - 1
        wd = ("MON", "TUE", "WED", "THU", "FRI", "SAT", "SUN")
        fwd = _cal.weekday(2020, 4, self.day)
        text(im, (bx + bw / 2, by + 420), str(self.day), 330, RED)
        text(im, (bx + bw / 2, by + 640), wd[fwd], 60, mix(NAVY_P, RED, .4))
        q = prog(t, self.f0, self.f1)
        if q < 1:                                                       # the old sheet curls up and away
            pg = _layer()
            pp = Pen()
            pp.rect(bx, by + 150, bx + bw, by + bh, fill=(236, 232, 222))
            pg.alpha_composite(pp.image())
            text(pg, (bx + bw / 2, by + 420), str(d0), 330, NAVY_P)
            text(pg, (bx + bw / 2, by + 640), wd[(fwd - 1) % 7], 60, mix(NAVY_P, GOLD, .3))
            e = ease(q)
            part = pg.crop((bx, by + 150, bx + bw, by + bh))
            part = part.rotate(-14 * e, resample=Image.BILINEAR, expand=True)
            part.putalpha(part.getchannel("A").point(lambda v, f=min(1.0, max(0.0, 2 - e * 2.2)): int(v * f)))
            ox, oy = int(bx + 140 * e - (part.width - bw) / 2), int(by + 150 - 900 * e - (part.height - bh + 150) / 2)
            if oy + part.height > 0:
                im.alpha_composite(part, (max(ox, 0), max(oy, 0)), (max(-ox, 0), max(-oy, 0)))
        # closing bell on the right, swinging
        sw = 0.0
        if t >= self.bell - .6:
            q2 = t - self.bell + .6
            sw = .5 * math.sin(q2 * 9) * math.exp(-1.1 * max(q2 - .6, 0))
        pen = Pen()
        hx, hy = 1500, 230
        pen.rect(hx - 160, hy - 30, hx + 160, hy - 6, fill=(90, 70, 40))
        L = 300
        bx2, by2 = hx + math.sin(sw) * L, hy + math.cos(sw) * L
        pen.line([(hx, hy), (bx2 - math.sin(sw) * 140, by2 - math.cos(sw) * 140)], (120, 96, 60), 10)
        ang = math.degrees(sw)
        bell = [(-60, -150), (60, -150), (90, -30), (150, 30), (-150, 30), (-90, -30)]
        rot = [(bx2 + u * math.cos(-sw) - v * math.sin(-sw), by2 + u * math.sin(-sw) + v * math.cos(-sw)) for u, v in bell]
        pen.poly(rot, (200, 160, 50))
        pen.ell(bx2 - math.sin(sw) * 40, by2 + 40, 26, fill=(150, 110, 30))
        if abs(sw) > .25 and t >= self.bell - .1:
            for k in (1, 2, 3):
                side = 1 if sw > 0 else -1
                pen.arc(bx2, by2 - 40, 150 + k * 45, (-40 if side > 0 else 140), (40 if side > 0 else 220), GOLD, 6, int(200 - 50 * k))
        im.alpha_composite(pen.image())
        glow(im, "ell", (bx2 - 160, by2 - 160, bx2 + 160, by2 + 60), GOLD, 50 + 30 * abs(sw), 30)
        _ = ang
        return self.fin(im, t)

    def _clock(self, t):
        im = self._wall()
        k = min(max((t - self.t0) / max(self.close, .3), 0.0), 1.0)
        minute = 24 + 6 * k
        pen = Pen()
        clock_face(pen, 960, 400, 310, 2, minute, (t * 360) % 360)
        im.alpha_composite(pen.image())
        glow(im, "ell", (650, 90, 1270, 710), GOLD, 40, 40)
        # price board under the clock
        bx0, by0, bx1, by1 = 560, 770, 1360, 1000
        crack = prog(t, self.tz, self.tz + .2)
        pen = Pen()
        pen.rect(bx0 + 14, by0 + 18, bx1 + 14, by1 + 18, fill=(0, 0, 0), a=120)
        pen.rect(bx0, by0, bx1, by1, fill=mix((12, 14, 18), (70, 12, 12), crack))
        pen.rect(bx0, by0, bx1, by1, outline=mix(GOLD, RED, crack), width=6)
        im.alpha_composite(pen.image())
        j = min(int((t - self.t0) / max(self.tz - self.t0, .1) * 3), 3) if t >= self.t0 else 0
        v = self.steps[j]
        col = mix(ORANGE, RED, crack)
        text(im, (960, (by0 + by1) / 2 + 6), f"${v:.2f}", 150, col)
        if crack > 0:
            pen = Pen()
            q = t - self.tz
            g = ease(min(q / .25, 1.0))
            cx, cy = 1050, 880
            for i in range(9):
                a = i / 9 * math.tau + .3
                pts = [(cx, cy)]
                rr = 0
                for s in range(4):
                    rr += 60 * g
                    pts.append((cx + math.cos(a + .2 * math.sin(i * 3 + s)) * rr * 1.6, cy + math.sin(a + .25 * math.cos(i + s)) * rr * .55))
                pen.line(pts, (240, 240, 245), 4)
            im.alpha_composite(pen.image())
            fa = max(0.0, 1 - q / .4)
            if fa > 0:
                glow(im, "rect", (bx0, by0, bx1, by1), RED, 200 * fa, 30)
        dy = 0.0
        if self.tz <= t < self.tz + .3:
            dy = 10 * math.sin((t - self.tz) * 60) * math.exp(-9 * (t - self.tz))
        return self.fin(im, t, dy=dy)

    def _avoid(self, t):
        im = self._wall()
        n = 5
        w, h, gap = 334, 334, 30
        x0 = (W - (n * w + (n - 1) * gap)) / 2
        y0 = 330
        hot = .5 + .5 * math.sin(t * 6)
        for i in range(n):
            x = x0 + i * (w + gap)
            cal_page(im, x, y0, w, h, 4 + i, red=.85 * prog(t, self.t0 + .2, self.t0 + .5) if i == 0 else 0.0)
        glow(im, "rect", (x0 - 10, y0 - 10, x0 + w + 10, y0 + h + 10), RED, 80 + 70 * hot, 26)
        pen = Pen()
        for j, a in enumerate(self.hops):
            tx = x0 + (j + 1) * (w + gap) + w / 2
            sx = x0 + w / 2
            yb = y0 + h * .78
            if t < a:
                coin_stack(pen, sx - 60 + j * 40, yb, 3, w=70)
                continue
            k = ease((t - a) / .5)
            x = sx - 60 + j * 40 + (tx - sx + 60 - j * 40) * k
            y = yb - 260 * math.sin(math.pi * k)
            coin_stack(pen, x, y, 3, w=70)
        im.alpha_composite(pen.image())
        return self.fin(im, t)


# ----------------------------------------------------------------------------- well
def pumpjack(pen, wx, gy, s, ang, col=(30, 32, 40), rim=None, a=255):
    """side-view pumpjack whose horsehead hangs over (wx, gy); ang = beam tilt (radians, + = head down)."""
    px, py = wx - 250 * s, gy - 230 * s
    pen.rect(px - 230 * s, gy - 14 * s, wx - 20 * s, gy, fill=mix(col, (0, 0, 0), .2), a=a)        # skid
    pen.line([(px - 70 * s, gy - 10 * s), (px, py)], col, 18 * s, a)                                # samson post
    pen.line([(px + 60 * s, gy - 10 * s), (px, py)], col, 18 * s, a)
    fx_, fy_ = px + math.cos(ang) * 210 * s, py + math.sin(ang) * 210 * s
    rx_, ry_ = px - math.cos(ang) * 190 * s, py - math.sin(ang) * 190 * s
    pen.line([(rx_, ry_), (fx_, fy_)], col, 22 * s, a)                                               # walking beam
    head = ring(fx_ + math.cos(ang) * 6 * s, fy_ + math.sin(ang) * 6 * s, 50 * s, 64 * s, 16, math.degrees(ang) - 80,
                math.degrees(ang) + 80)
    pen.poly([(fx_, fy_)] + head, col, a)                                                            # horsehead
    cx, cy = px - 175 * s, gy - 80 * s                                                               # crank + counterweight
    ca = -ang * 4.2
    pen.ell(cx, cy, 26 * s, fill=col, a=a)
    pin = (cx + math.cos(ca) * 60 * s, cy + math.sin(ca) * 60 * s)
    pen.line([(cx, cy), pin], col, 30 * s, a)
    pen.ell(pin[0], pin[1], 34 * s, fill=col, a=a)
    pen.line([pin, (rx_, ry_)], col, 10 * s, a)                                                      # pitman arm
    pen.rect(px - 290 * s, gy - 70 * s, px - 220 * s, gy - 14 * s, fill=col, a=a)                     # motor
    hx = fx_ + math.cos(ang) * 6 * s + 50 * s
    pen.line([(wx, fy_ + 20 * s), (wx, gy - 30 * s)], (150, 156, 166), 4 * s, a)                     # polished rod
    if rim:
        pen.line([(rx_, ry_ - 12 * s), (fx_, fy_ - 12 * s)], rim, 4 * s, int(a * .8))
    _ = hx
    return fx_, fy_


class Well(B2):
    CAM = "pull"

    def __init__(self, scene, spec):
        super().__init__(scene, spec)
        self.mode = self.mode or "shut"
        p, t0 = self.p, self.t0
        if self.mode == "shut":
            self.short = bool(p.get("short", False))
            self.tap = t0 + .7
            self.v0, self.v1 = t0 + (.35 if self.short else 1.25), t0 + (1.05 if self.short else 1.95)
            if not self.short:
                self.ev(self.tap, "m_ping")
            self.ev(self.v0, "m_draw")
            self.ev(self.v1, "m_thud")
        else:
            self.ev(t0 + .05, "m_draw")
            self.ev(t0 + 1.0, "m_ping")
            self.ev(t0 + 2.1, "m_ping")
        rng = np.random.default_rng(31)
        self.pores = rng.random((90, 3)).astype(np.float32)
        self.coins = rng.random((10, 3)).astype(np.float32)

    def frame(self, t):
        return getattr(self, "_" + self.mode)(t)

    def _phase(self, t):
        """pump phase: runs, decelerates after the valve shuts and freezes mid-nod."""
        if self.mode != "shut" or t <= self.v0:
            return t * 2.4
        q = t - self.v0
        T = self.v1 - self.v0
        return self.v0 * 2.4 + 2.4 * (q - q * q / (2 * T)) if q < T else self.v0 * 2.4 + 2.4 * T / 2

    def _well_panel(self, t, w, h):
        """cut-away oil well canvas (w x h)."""
        gy = int(h * .42)
        im = Image.new("RGBA", (w, h), (0, 0, 0, 255))
        sky = np.linspace(0, 1, gy, dtype=np.float32)[:, None, None]
        top_c, bot_c = np.array((16, 26, 44), np.float32), np.array((120, 70, 50), np.float32)
        im.paste(Image.fromarray((top_c + (bot_c - top_c) * sky ** 1.6).repeat(w, 1).astype(np.uint8)).convert("RGBA"), (0, 0))
        pen = Pen(w, h)
        layers = ((86, 66, 48), (110, 84, 58), (74, 70, 66), (98, 78, 52), (60, 54, 50))
        ys = [gy, h * .48, h * .6, h * .7, h * .8, h]
        for i, c in enumerate(layers):
            y0_, y1_ = ys[i], ys[i + 1]
            top = [(x, y0_ + 8 * math.sin(x / 90 + i * 1.3)) for x in np.linspace(0, w, 30)]
            pen.poly(top + [(w, y1_ + 10), (0, y1_ + 10)], c)
        ry0, ry1 = h * .8, h * .97                                          # porous reservoir
        grey = prog(t, self.v1, self.v1 + 1.3) if self.mode == "shut" else 0.0
        for x_, y_, s_ in self.pores:
            px, py = x_ * w, ry0 + 14 + y_ * (ry1 - ry0 - 28)
            pen.ell(px, py, 10 + 8 * s_, 7 + 5 * s_, fill=(40, 34, 30))
            pen.ell(px, py, 7 + 6 * s_, 5 + 4 * s_, fill=mix(GOLD, (110, 112, 116), grey))
        wx = w * .62
        cas = [(wx - 16, gy), (wx + 16, gy)]
        pen.rect(wx - 18, gy, wx + 18, ry0 + 20, fill=(130, 136, 146))
        pen.rect(wx - 9, gy, wx + 9, ry0 + 20, fill=(20, 18, 16))
        flow = 1.0 - (prog(t, self.v0, self.v1) if self.mode == "shut" else 0.0)
        for k in range(8):                                                 # oil rising up the casing
            f = (t * 1.3 * flow + k / 8) % 1 if flow > 0 else (k / 8)
            yy = ry0 + 10 - (ry0 + 10 - gy) * f
            pen.rect(wx - 6, yy - 14, wx + 6, yy + 14, fill=mix(GOLD, (90, 90, 96), 1 - flow), a=int(220 * max(flow, .25)))
        pen.rect(0, gy - 4, w, gy + 4, fill=(60, 48, 40))
        _ = cas
        im.alpha_composite(pen.image())
        pen = Pen(w, h)
        s = h / 1080 * 1.0
        ang = .26 * math.sin(self._phase(t))
        pumpjack(pen, wx, gy, s * 1.05, ang, rim=GOLD)
        vx, vy = wx + 70 * s, gy - 60 * s                                  # valve wheel at the wellhead
        pen.rect(wx - 26 * s, gy - 60 * s, wx + 26 * s, gy, fill=(110, 116, 126))
        pen.line([(wx + 26 * s, vy), (vx, vy)], (110, 116, 126), 10 * s)
        spin = prog(t, self.v0, self.v1) * 540 if self.mode == "shut" else 0.0
        pen.ell(vx, vy, 40 * s, outline=RED, width=9 * s)
        for k in range(4):
            q = math.radians(spin + k * 45)
            pen.line([(vx - math.cos(q) * 36 * s, vy - math.sin(q) * 36 * s), (vx + math.cos(q) * 36 * s, vy + math.sin(q) * 36 * s)], RED, 6 * s)
        pen.ell(vx, vy, 9 * s, fill=(120, 30, 26))
        if self.mode == "shut" and t > self.v0:                            # coins fly off the wellhead
            for j, (a1, a2, a3) in enumerate(self.coins):
                q = t - self.v0 - j * .09
                if q <= 0 or q > 1.4:
                    continue
                x = wx + (a1 - .3) * 520 * q
                y = gy - 80 * s - (420 + 200 * a2) * q + 520 * q * q
                pen.ell(x, y, 16 * s, 16 * s * abs(math.cos(q * 9 + a3 * 6)) + 2, fill=GOLD, a=int(255 * max(0.0, 1 - q / 1.4)))
        im.alpha_composite(pen.image())
        lay = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        ImageDraw.Draw(lay).ellipse((wx - 180, ry0 - 40, wx + 180, ry1 + 40), fill=GOLD + (int(70 * (1 - grey)),))
        im.alpha_composite(lay.filter(ImageFilter.GaussianBlur(40)))
        return im

    def _tap_panel(self, t, w, h):
        im = Image.new("RGBA", (w, h), (0, 0, 0, 255))
        g = np.linspace(0, 1, h, dtype=np.float32)[:, None, None]
        top_c, bot_c = np.array((40, 70, 90), np.float32), np.array((22, 36, 50), np.float32)
        im.paste(Image.fromarray((top_c + (bot_c - top_c) * g).repeat(w, 1).astype(np.uint8)).convert("RGBA"), (0, 0))
        pen = Pen(w, h)
        for y in range(0, int(h * .62), 70):                               # tiles
            for x in range(-35 * ((y // 70) % 2), w, 70):
                pen.rect(x + 3, y + 3, x + 67, y + 67, outline=(70, 104, 124), width=2)
        pen.rect(0, h * .62, w, h * .68, fill=(190, 196, 204))             # counter + basin
        pen.rect(0, h * .68, w, h, fill=(46, 54, 66))
        bx, by = w * .52, h * .66
        pen.ell(bx, by, w * .3, h * .05, fill=(120, 130, 142))
        pen.ell(bx, by + 6, w * .27, h * .04, fill=(70, 80, 92))
        tx, ty = w * .52, h * .3                                             # chrome gooseneck tap
        pen.rect(tx + 90, ty + 20, tx + 130, h * .62, fill=(196, 202, 212))
        pen.arc(tx + 40, ty + 40, 70, 180, 360, (210, 216, 226), 34)
        pen.rect(tx - 48, ty + 40, tx - 12, ty + 80, fill=(196, 202, 212))
        lev = prog(t, self.tap - .25, self.tap)
        la = math.radians(-60 + 60 * lev)
        pen.line([(tx + 110, ty + 40), (tx + 110 + math.cos(la) * 110, ty + 40 + math.sin(la) * 110)], (226, 230, 238), 20)
        sx, s_top, s_bot = tx - 30, ty + 80, by - 4
        if t < self.tap:                                                    # running water
            pen.rect(sx - 13, s_top, sx + 13, s_bot, fill=(120, 200, 235), a=220)
            for k in range(6):
                f = (t * 2.2 + k / 6) % 1
                pen.rect(sx - 5, s_top + (s_bot - s_top) * f, sx + 2, s_top + (s_bot - s_top) * f + 30, fill=(230, 248, 255), a=200)
            for k in range(3):
                rr = ((t * 1.5 + k / 3) % 1)
                pen.ell(sx, s_bot, 30 + 120 * rr, 6 + 18 * rr, outline=(190, 230, 250), width=3, a=int(200 * (1 - rr)))
        else:                                                               # stops at once: the last slug falls away
            q = t - self.tap
            top = s_top + 2400 * q * q + 900 * q
            if top < s_bot:
                pen.rect(sx - 13, top, sx + 13, s_bot, fill=(120, 200, 235), a=220)
            dq = (q * 1.2) % 1
            pen.ell(sx, s_top + 6 + dq * (s_bot - s_top), 6, 9, fill=(170, 225, 250), a=int(220 * (dq < .95)))
        im.alpha_composite(pen.image())
        return im

    def _shut(self, t):
        if self.short:
            im = self._well_panel(t, W, H).copy()
            return self.fin(im, t)
        im = backdrop().copy()
        L = self._tap_panel(t, 940, H)
        R = self._well_panel(t, 940, H)
        im.alpha_composite(L, (0, 0))
        im.alpha_composite(R, (980, 0))
        pen = Pen()
        f = prog(t, self.t0, self.t0 + .5)
        pen.line([(960, -10), (960, -10 + (H + 20) * f)], GOLD, 8)
        im.alpha_composite(pen.image())
        return self.fin(im, t)

    def _keep(self, t):
        im = backdrop().copy()
        hor = 660
        sky = _layer()
        ImageDraw.Draw(sky).rectangle((0, 380, W, hor), fill=(170, 90, 50, 120))
        im.alpha_composite(sky.filter(ImageFilter.GaussianBlur(60)))
        pen = Pen()
        pen.rect(0, hor, W, H, fill=(46, 38, 34))
        pen.line([(0, hor), (W, hor)], mix(ORANGE, (0, 0, 0), .3), 3)
        for i, (x, s) in enumerate(((440, .66), (920, .8), (1390, .72))):
            pumpjack(pen, x, hor + 70 + i * 34, s, .26 * math.sin(t * 2.4 + i * 1.3), col=(58, 62, 74), rim=GOLD)
        py = 1000                                                          # collection pipe -> barrel pile
        pen.rect(0, py - 14, 1560, py + 14, fill=(110, 116, 126))
        for k in range(10):
            f = (t * .5 + k / 10) % 1
            pen.ell(1560 * f, py, 8, fill=mix(GOLD, WHITE, .3))
        im.alpha_composite(pen.image())
        nb = 1 + int(ease((t - self.t0) / max(self.d - .3, .5)) * 9)
        slots = [(0, 0), (1, 0), (2, 0), (3, 0), (.5, 1), (1.5, 1), (2.5, 1), (1, 2), (2, 2), (1.5, 3)]
        tile = barrel_tile(70, 92, (196, 150, 30), (120, 86, 10), .8)
        for j in range(min(nb, len(slots))):
            u, v = slots[j]
            im.alpha_composite(tile, (int(1580 + u * 74), int(py - 60 - v * 84)))
        # demand dial (no words): needle falls from green into red
        cx, cy, r = 1690, 330, 170
        pen = Pen()
        pen.ell(cx + 10, cy + 14, r + 14, fill=(0, 0, 0), a=110)
        pen.ell(cx, cy, r + 14, fill=(20, 26, 36))
        for a0, a1, c in ((180, 240, RED), (240, 300, GOLD), (300, 360, GREEN)):
            pen.arc(cx, cy, r - 10, a0, a1, c, 22)
        k = ease((t - self.t0 - .2) / max(self.d * .75, .5))
        na = math.radians(330 - 135 * k)
        pen.line([(cx, cy), (cx + math.cos(na) * (r - 30), cy - math.sin(na) * (r - 30) * -1)], WHITE, 8)
        pen.ell(cx, cy, 16, fill=WHITE)
        im.alpha_composite(pen.image())
        if k > .7:
            glow(im, "ell", (cx - r, cy - r, cx + r, cy + r), RED, 70 * (k - .7) / .3, 30)
        return self.fin(im, t)


# ----------------------------------------------------------------------------- power glut
class Power(B2):
    CAM = "push"

    def __init__(self, scene, spec):
        super().__init__(scene, spec)
        self.mode = self.mode or "glut"
        self.neg = float(self.p.get("neg_at", self.d * .7))
        self.ev(self.t0 + .05, "m_draw")
        self.ev(self.t0 + .9, "m_ping")
        self.ev(self.neg, "m_thud")

    def _base(self):
        if "b2_power" in _C:
            return _C["b2_power"]
        g = np.linspace(0, 1, H, dtype=np.float32)[:, None, None]
        top_c, bot_c = np.array((70, 130, 196), np.float32), np.array((190, 214, 232), np.float32)
        im = Image.fromarray(np.broadcast_to(top_c + (bot_c - top_c) * g, (H, W, 3)).astype(np.uint8)).convert("RGBA")
        pen = Pen()
        for base, amp, c, sd in ((600, 60, (96, 150, 104), 1.0), (700, 50, (70, 128, 82), 2.3)):
            pts = [(x, base - amp * math.sin(x / 300 + sd) - amp * .5 * math.sin(x / 130 + sd * 2)) for x in np.linspace(0, W, 60)]
            pen.poly(pts + [(W, H), (0, H)], c)
        im.alpha_composite(pen.image())
        _C["b2_power"] = im
        return im

    def frame(self, t):
        im = self._base().copy()
        pen = Pen()
        sx, sy = 1680, 150                                                 # sun
        for k in range(12):
            q = math.radians(k * 30 + t * 20)
            pen.line([(sx + math.cos(q) * 90, sy + math.sin(q) * 90), (sx + math.cos(q) * (130 + 12 * math.sin(t * 6 + k)), sy + math.sin(q) * (130 + 12 * math.sin(t * 6 + k)))],
                     (255, 236, 160), 8)
        pen.ell(sx, sy, 76, fill=(255, 226, 120))
        im.alpha_composite(pen.image())
        glow(im, "ell", (sx - 200, sy - 200, sx + 200, sy + 200), (255, 230, 150), 120, 50)
        pen = Pen()
        spin = (t - self.t0) * 4 + 2.2 * max(t - self.t0, 0) ** 2           # turbines speed up
        for i, (x, y, s) in enumerate(((180, 520, .7), (420, 500, .8), (700, 540, .65), (1000, 560, .75), (1300, 520, .85))):
            pen.line([(x, y), (x, y - 260 * s)], (240, 242, 246), 9 * s)
            hx, hy = x, y - 260 * s
            pen.ell(hx, hy, 12 * s, fill=(230, 232, 238))
            for b in range(3):
                q = spin * (1 + .1 * i) + b * math.tau / 3 + i
                pen.line([(hx, hy), (hx + math.cos(q) * 150 * s, hy + math.sin(q) * 150 * s)], (248, 250, 252), 10 * s)
        # solar field (front) with a glint sweeping across
        for r_ in range(4):
            y = 770 + r_ * 70
            for c in range(14):
                x = 40 + c * 110 + r_ * 18
                pts = [(x, y), (x + 96, y), (x + 80, y + 46), (x - 16, y + 46)]
                gl = math.exp(-(((x / W) - ((t * .5) % 1.3)) * 7) ** 2)
                pen.poly(pts, mix((30, 60, 120), (220, 236, 255), gl * .8))
                pen.line([(x + 48, y), (x + 32, y + 46)], (90, 120, 170), 2)
        im.alpha_composite(pen.image())
        # pylons + over-glowing lines
        pyl = [(1450, 900, 1.0), (1150, 640, .55), (900, 560, .38)]
        pen = Pen()
        for x, base, s in pyl:
            top = base - 520 * s
            pen.line([(x - 70 * s, base), (x, top), (x + 70 * s, base)], (70, 76, 88), 8 * s)
            pen.line([(x - 110 * s, top + 60 * s), (x + 110 * s, top + 60 * s)], (70, 76, 88), 8 * s)
            pen.line([(x - 40 * s, base - 200 * s), (x + 40 * s, base - 200 * s)], (70, 76, 88), 6 * s)
        im.alpha_composite(pen.image())
        over = prog(t, self.t0 + .3, self.neg)
        lay = _layer()
        d = ImageDraw.Draw(lay)
        for side in (-1, 1):
            pts = []
            for (x0, b0, s0), (x1, b1, s1) in zip(pyl[:-1], pyl[1:]):
                p0 = (x0 + side * 110 * s0, b0 - 520 * s0 + 60 * s0)
                p1 = (x1 + side * 110 * s1, b1 - 520 * s1 + 60 * s1)
                for k in np.linspace(0, 1, 16):
                    pts.append((p0[0] + (p1[0] - p0[0]) * k, p0[1] + (p1[1] - p0[1]) * k + 40 * math.sin(math.pi * k)))
            d.line(pts, fill=mix((40, 44, 50), (200, 250, 255), over) + (255,), width=4)
            gl = _layer()
            ImageDraw.Draw(gl).line(pts, fill=(170, 240, 255, int(220 * over)), width=22)
            soft(im, gl, 12)
        im.alpha_composite(lay)
        # price meter on the front pylon (vertical, zero line, marker slides into red)
        mx, my0, my1 = 1640, 380, 900
        zy = my0 + (my1 - my0) * .55
        k = ease((t - self.t0) / max(self.neg - self.t0 + .5, .5))
        vy = my0 + 60 + (my1 - 60 - my0 - 60) * k
        neg = vy > zy
        pen = Pen()
        pen.rect(mx - 70 + 10, my0 + 14, mx + 70 + 10, my1 + 14, fill=(0, 0, 0), a=110)
        pen.rect(mx - 70, my0, mx + 70, my1, fill=(16, 22, 32))
        pen.rect(mx - 70, zy, mx + 70, my1, fill=(90, 24, 22))
        pen.rect(mx - 70, my0, mx + 70, my1, outline=GOLD if not neg else RED, width=6)
        pen.line([(mx - 90, zy), (mx + 90, zy)], CYAN, 6)
        pen.rect(mx - 40, min(vy, zy), mx + 40, max(vy, zy), fill=RED if neg else GREEN)
        pen.poly([(mx - 96, vy), (mx - 70, vy - 18), (mx - 70, vy + 18)], WHITE)
        pen.line([(mx, my1), (mx, H)], (70, 76, 88), 14)
        im.alpha_composite(pen.image())
        if neg:
            fa = max(0.0, 1 - (t - self.neg) / .5)
            glow(im, "rect", (mx - 90, zy, mx + 90, my1), RED, 90 + 120 * fa, 24)
        return self.fin(im, t)


# ----------------------------------------------------------------------------- broker (trading app / accounts / bank)
PH_X0, PH_Y0, PH_X1, PH_Y1 = 690, 70, 1230, 1180


def phone(im, t, draw_screen):
    """flat phone held in a hand; draw_screen(im, (x0, y0, x1, y1)) paints the app."""
    lay = _layer()
    d = ImageDraw.Draw(lay)
    d.rounded_rectangle((PH_X0 + 18, PH_Y0 + 24, PH_X1 + 18, PH_Y1 + 24), 64, fill=(0, 0, 0, 120))
    soft(im, lay, 14)
    lay = _layer()
    d = ImageDraw.Draw(lay)
    d.rounded_rectangle((PH_X0, PH_Y0, PH_X1, PH_Y1), 64, fill=(20, 22, 28, 255))
    d.rounded_rectangle((PH_X0 + 4, PH_Y0 + 4, PH_X1 - 4, PH_Y1 - 4), 60, outline=(90, 96, 108, 255), width=3)
    im.alpha_composite(lay)
    box = (PH_X0 + 26, PH_Y0 + 30, PH_X1 - 26, PH_Y1 - 30)
    scr = Image.new("RGBA", (box[2] - box[0], box[3] - box[1]), (10, 18, 28, 255))
    scr.alpha_composite(stage_pool(scr.width / 2, scr.height * .4, scr.width * .9, scr.height * .6, 120, (40, 80, 104), size=scr.size))
    draw_screen(scr, t)
    m = Image.new("L", scr.size, 0)
    ImageDraw.Draw(m).rounded_rectangle((0, 0, scr.width - 1, scr.height - 1), 42, fill=255)
    scr.putalpha(m)
    im.alpha_composite(scr, (box[0], box[1]))
    pen = Pen()                                                            # the hand
    sk = SKIN[1]
    pen.ell(960, 1150, 330, 170, fill=sk)
    for k, y in enumerate((720, 820, 920)):
        pen.ell(PH_X0 - 6, y + 6 * math.sin(t * 1.3 + k), 40, 32, fill=mix(sk, (0, 0, 0), .04 * k))
    pen.line([(PH_X1 + 40, 1060), (PH_X1 - 10, 860)], mix(sk, (0, 0, 0), .05), 64)
    pen.ell(PH_X1 - 10, 860, 34, fill=mix(sk, (0, 0, 0), .05))
    pen.line([(560, H + 40), (760, 1040)], (40, 62, 92), 190)
    im.alpha_composite(pen.image())


class Broker(B2):
    CAM = "push"

    def __init__(self, scene, spec):
        super().__init__(scene, spec)
        self.mode = self.mode or "app"
        p, t0, m = self.p, self.t0, self.mode
        rng = np.random.default_rng(17)
        self.noise = np.cumsum(rng.normal(0, 1, 200)).astype(np.float32)
        if m == "owe":
            self.tz = float(p.get("zero_at", self.d * .55))
            self.v0, self.v1 = float(p.get("from", 2480)), float(p.get("to", -1960))
            self.ev(t0 + .05, "m_draw")
            self.ev(self.tz, "m_thud")
            self.ev(min(self.tz + .6, self.d - .2), "m_ping")
        elif m == "app":
            self.tf = float(p.get("floor_at", self.d * .5))
            self.ev(t0 + .05, "m_draw")
            self.ev(self.tf, "m_thud")
            self.ev(min(self.tf + .5, self.d - .2), "m_ping")
        elif m == "ready":
            self.tk, self.ty0, self.ty1, self.tt = t0 + .7, t0 + .9, t0 + 1.8, t0 + 2.05
            self.ev(t0 + .2, "m_pan")
            self.ev(self.tk, "m_draw")
            self.ev(self.tt, "m_ping")
        elif m == "accounts":
            self.n = max(6, min(int(p.get("n", 24)), 40))
            order = rng.permutation(self.n)
            span = max(self.d - 1.2, .8)
            self.ta = np.empty(self.n, np.float32)
            self.ta[order] = t0 + .2 + np.arange(self.n) * span / self.n
            self.bal = .4 + .6 * rng.random(self.n).astype(np.float32)
            self.ev(t0 + .05, "m_draw")
            self.ev(t0 + .2 + span * .4, "m_ping")
            self.ev(t0 + .2 + span, "m_thud")
        elif m == "bank":
            self.to = float(p.get("owe_at", self.d * .5))
            self.ts = min(self.d - .7, self.to + 1.3)
            self.ev(t0 + .05, "m_draw")
            self.ev(self.to, "m_ping")
            self.ev(self.ts, "m_thud")

    def frame(self, t):
        return getattr(self, "_" + self.mode)(t)

    def _bg(self):
        im = lit_bg((46, 80, 108), 150, cy=520)
        return im

    def _app_frame(self, scr, t, warn_a=0.0):
        """common app chrome: orange top bar with a logo dot, wallet icon, nav dots."""
        w, h = scr.size
        pen = Pen(w, h)
        pen.rect(0, 0, w, 110, fill=ORANGE)
        pen.ell(60, 58, 26, fill=WHITE)
        pen.ell(60, 58, 14, fill=ORANGE)
        for k in range(3):
            pen.rect(w - 70, 36 + k * 16, w - 34, 44 + k * 16, fill=WHITE)
        pen.rect(40, 150, 110, 200, fill=(70, 90, 110))                      # wallet icon
        pen.rect(40, 150, 110, 166, fill=(100, 124, 146))
        pen.ell(96, 180, 8, fill=GOLD)
        for k in range(4):
            pen.ell(w / 2 - 75 + k * 50, h - 40, 9, fill=(90, 110, 130) if k else ORANGE)
        scr.alpha_composite(pen.image())
        if warn_a > 0:
            lay = Image.new("RGBA", (w, h), (0, 0, 0, 0))
            ImageDraw.Draw(lay).rectangle((0, 0, w - 1, h - 1), outline=RED + (int(255 * warn_a),), width=22)
            scr.alpha_composite(lay.filter(ImageFilter.GaussianBlur(6)))

    def _chart(self, scr, t, u, lo, hi, end, zero=True, faint=False, keep_fall=0.0):
        w, h = scr.size
        x0, x1, y0, y1 = 40, w - 40, 470, 820
        d = ImageDraw.Draw(scr)

        def Y(v):
            return y1 - (v - lo) / (hi - lo) * (y1 - y0)
        for k in range(5):
            yy = y0 + (y1 - y0) * k / 4
            d.line((x0, yy, x1, yy), fill=(30, 46, 60, 255), width=1)
        if zero and lo < 0 < hi:
            d.line((x0, Y(0), x1, Y(0)), fill=CYAN + (255,), width=3)
        n = max(int(160 * u), 2)
        pts = []
        for i in range(n):
            k = i / 159
            v = hi * .82 + (end - hi * .82) * ease(k) + self.noise[i] * (hi - lo) * .012
            pts.append((x0 + (x1 - x0) * k, Y(v)))
        if keep_fall > 0:
            pts.append((x1, Y(end - (hi - lo) * .25 * keep_fall)))
        col = (RED if pts[-1][1] > Y(0) else GOLD) + ((110,) if faint else (255,))
        d.line(pts, fill=col, width=5, joint="curve")

    def _owe(self, t):
        im = self._bg()
        k = ease((t - self.t0) / max(self.d - .3, .5))
        tz = self.tz

        def scr_draw(scr, tt):
            if tt <= tz:
                v = self.v0 * (1 - ease((tt - self.t0) / max(tz - self.t0, .2)) ** .9)
            else:
                v = self.v1 * ease((tt - tz) / max(self.d - tz - .2, .3))
            neg = v < -0.005
            wa = (.5 + .5 * math.sin(tt * 9)) * prog(tt, tz, tz + .2)
            self._app_frame(scr, tt, wa)
            s = ("-" if neg else "") + f"${abs(v):,.2f}"
            text(scr, (scr.width - 40, 260), s, 100, RED if neg else WHITE, anchor="rm")
            bw = scr.width - 80
            pen = Pen(scr.width, scr.height)                               # balance bar around a zero tick
            zx = 40 + bw * .45
            pen.rect(40, 360, 40 + bw, 400, fill=(30, 40, 54))
            frac = v / max(self.v0, 1)
            if frac >= 0:
                pen.rect(zx, 360, zx + bw * .55 * frac, 400, fill=GREEN)
            else:
                pen.rect(zx + bw * .45 * max(frac * (self.v0 / max(abs(self.v1), 1)), -1), 360, zx, 400, fill=RED)
            pen.line([(zx, 344), (zx, 416)], WHITE, 4)
            if wa > 0:
                warn(pen, scr.width / 2, 950, 70, int(255 * max(wa, .4)))
            scr.alpha_composite(pen.image())
            self._chart(scr, tt, 1.0, -40, 60, -25 * max(0.0, k - .5) * 2 + 20 * (1 - k))
        phone(im, t, scr_draw)
        return self.fin(im, t)

    def _app(self, t):
        im = self._bg()
        tf = self.tf

        def scr_draw(scr, tt):
            q = (tt - self.t0) / max(tf - self.t0, .2)
            seq = (5.0, 1.0, .01, 0.0)
            v = seq[min(int(max(q, 0) * 4), 3)] if q < 1 else 0.0
            frozen = tt >= tf
            wa = (1.0 if (tt * 3) % 1 < .6 else .25) if frozen else 0.0
            self._app_frame(scr, tt, wa * .6)
            text(scr, (scr.width - 40, 260), f"${v:.2f}", 120, (200, 206, 214) if frozen else WHITE, anchor="rm")
            if frozen:
                pen = Pen(scr.width, scr.height)
                warn(pen, 110, 380, 56, int(255 * wa))
                pen.rect(200, 360, scr.width - 40, 400, fill=(60, 30, 30))
                scr.alpha_composite(pen.image())
            self._chart(scr, tt, 1.0, -40, 30, -5, faint=True, keep_fall=prog(tt, tf, self.d))
        phone(im, t, scr_draw)
        return self.fin(im, t)

    def _ready(self, t):
        im = self._bg()
        im.alpha_composite(stage_pool(960, 520, 900, 600, int(60 * prog(t, self.tt, self.tt + .3)), (60, 160, 100)))
        seq = "-5.00"

        def scr_draw(scr, tt):
            self._app_frame(scr, tt)
            nch = 0 if tt < self.ty0 else 1 + int((len(seq) - 1) * min((tt - self.ty0) / (self.ty1 - self.ty0), 1))
            s = seq[:nch] if nch else "0.00"
            cur = "|" if (tt * 2) % 1 < .5 and tt < self.ty1 else ""
            col = GREEN if tt >= self.tt else WHITE
            shown = ("-$" + s[1:] if s.startswith("-") else "$" + s) + cur if nch else "$0.00"
            text(scr, (scr.width - 40, 260), shown, 120, col, anchor="rm")
            pen = Pen(scr.width, scr.height)
            up = ease((tt - self.t0 - .1) / .5)
            ky0 = scr.height - (scr.height - 400) * up
            for r_ in range(4):
                for c in range(3):
                    x = 30 + c * (scr.width - 60) / 3
                    y = ky0 + r_ * 112
                    key_minus = (r_ == 3 and c == 0)
                    hot = key_minus and self.tk - .05 <= tt < self.tk + .25
                    pen.rect(x + 8, y, x + (scr.width - 60) / 3 - 8, y + 100, fill=GOLD if hot else ((60, 46, 30) if key_minus else (34, 46, 60)))
                    if key_minus:
                        pen.line([(x + 60, y + 50), (x + (scr.width - 60) / 3 - 68, y + 50)], WHITE if not hot else NAVY_P, 10)
                    else:
                        for k in range(min(r_ * 3 + c + 1, 3)):
                            pen.ell(x + (scr.width - 60) / 6 - 14 + k * 14, y + 50, 5, fill=(170, 186, 200))
            if tt >= self.tt:
                tick(pen, 78, 262, 50, (tt - self.tt) / .4)
            scr.alpha_composite(pen.image())
        phone(im, t, scr_draw)
        return self.fin(im, t)

    def _accounts(self, t):
        im = self._bg()
        cols = 6
        rows = math.ceil(self.n / cols)
        tw, th, g = 270, 200, 22
        x0 = (W - (cols * tw + (cols - 1) * g)) / 2
        y0 = (H - (rows * th + (rows - 1) * g)) / 2 - 10
        pen = Pen()
        for i in range(self.n):
            x = x0 + (i % cols) * (tw + g)
            y = y0 + (i // cols) * (th + g)
            k = ease((t - self.ta[i]) / .55)
            v = self.bal[i] * (1 - k) - .7 * k * (.5 + .5 * self.bal[i])
            red = v < 0
            pen.rect(x + 8, y + 10, x + tw + 8, y + th + 10, fill=(0, 0, 0), a=100)
            pen.rect(x, y, x + tw, y + th, fill=mix((26, 38, 56), (70, 20, 20), .7 * red))
            pen.rect(x, y, x + tw, y + th, outline=RED if red else mix(GOLD, (0, 0, 0), .3), width=4)
            sk = SKIN[i % 3]
            pen.ell(x + 56, y + 70, 34, fill=(60, 80, 104))
            pen.ell(x + 56, y + 60, 15, fill=sk)
            pen.ell(x + 56, y + 92, 24, 14, fill=sk)
            zy = y + 118
            bx0, bx1 = x + 110, x + tw - 24
            pen.line([(bx0 - 6, zy), (bx1 + 6, zy)], CYAN, 3)
            hh = 80 * v
            for j in range(4):
                xx = bx0 + j * (bx1 - bx0) / 4 + 6
                f = (.6 + .4 * math.sin(j * 1.7 + i)) * hh
                pen.rect(xx, min(zy, zy - f), xx + (bx1 - bx0) / 4 - 10, max(zy, zy - f), fill=RED if f < 0 else GREEN)
        im.alpha_composite(pen.image())
        return self.fin(im, t)

    def _bank(self, t):
        im = self._bg()
        pen = Pen()
        bx0, bx1, base = 1080, 1800, 880                                   # flat bank front
        pen.rect(bx0 - 30, base, bx1 + 30, base + 40, fill=(150, 154, 164))
        pen.rect(bx0 - 50, base + 40, bx1 + 50, base + 70, fill=(130, 134, 144))
        pen.rect(bx0, 360, bx1, base, fill=(196, 198, 204))
        pen.poly([(bx0 - 40, 360), ((bx0 + bx1) / 2, 210), (bx1 + 40, 360)], (176, 180, 188))
        pen.rect(bx0 - 40, 350, bx1 + 40, 380, fill=(160, 164, 172))
        for k in range(5):
            x = bx0 + 60 + k * (bx1 - bx0 - 120) / 4
            pen.rect(x - 26, 390, x + 26, base, fill=(226, 228, 232))
            pen.rect(x - 34, 380, x + 34, 400, fill=(206, 208, 214))
        dx0, dx1 = (bx0 + bx1) / 2 - 90, (bx0 + bx1) / 2 + 90
        pen.rect(dx0, 560, dx1, base, fill=(40, 34, 30))
        pen.ell((bx0 + bx1) / 2, 300, 34, fill=GOLD)
        pen.rect(0, base + 70, W, H, fill=(40, 42, 48))
        im.alpha_composite(pen.image())
        pen = Pen()
        for i in range(6):                                                 # the queue
            x = dx0 - 90 - i * 150
            fy = base + 66
            person(pen, x, fy, 330, t, ((52, 120, 150), ORANGE, (120, 80, 150), (70, 140, 90), (190, 70, 54), (60, 90, 140))[i],
                   (40, 44, 56), SKIN[i % 3], None if i % 2 else "cap", ((190, 50, 44), (60, 60, 70))[i % 2],
                   "grim" if t > self.to + .2 else "neutral", gaze=.6, k=i * .9, stripes=False)
            zy = fy - 420
            k = ease((t - self.t0 - i * .06) / max(self.to - self.t0, .3))
            v = (1 - k) * (.6 + .3 * math.sin(i * 2.1)) - .55 * ease((t - self.to - i * .06) / .8)
            pen.rect(x - 36, zy - 70, x + 36, zy + 70, fill=(16, 22, 32), a=220)
            pen.line([(x - 44, zy), (x + 44, zy)], CYAN, 3)
            hh = 66 * v
            pen.rect(x - 22, min(zy, zy - hh), x + 22, max(zy, zy - hh), fill=RED if hh < 0 else GREEN)
        if t >= self.ts - .2:                                              # red stamp lands on the door
            q = (t - self.ts + .2) / .2
            sc = 1 + 1.4 * max(0.0, 1 - q)
            cx, cy = (bx0 + bx1) / 2, 700
            al = int(255 * min(q, 1))
            pen.rect(cx - 120 * sc, cy - 70 * sc, cx + 120 * sc, cy + 70 * sc, outline=RED, width=12 * sc, a=al)
            pen.line([(cx - 70 * sc, cy), (cx + 70 * sc, cy)], RED, 24 * sc, al)
        im.alpha_composite(pen.image())
        dy = 0.0
        if self.ts <= t < self.ts + .3:
            dy = 9 * math.sin((t - self.ts) * 60) * math.exp(-9 * (t - self.ts))
        return self.fin(im, t, dy=dy)


# ----------------------------------------------------------------------------- crash: extra modes
class CrashX(Crash):
    """gap / pair / bounce / test / reveal on the same night trading desk."""

    def __init__(self, scene, spec):
        n0 = len(scene.events)
        spec = dict(spec)
        self.xmode = str(spec.get("mode"))
        if self.xmode == "reveal":
            spec.setdefault("from", 18.27)
            spec.setdefault("to", -37.63)
            spec["mode"] = "break"
        elif self.xmode == "bounce":
            spec.setdefault("from", -37.63)
            spec.setdefault("to", 10.01)
            spec["mode"] = "slide"
        else:
            spec["mode"] = "slide"
        super().__init__(scene, spec)
        del scene.events[n0:]
        p = self.p
        m = self.xmode
        self.ev(self.t0 + .02, "m_draw")
        if m == "reveal":
            self.tc = 1e9
            self.ev(self.t0 + self.dur * .7, "m_ping")
        elif m == "gap":
            self.hi_, self.lo_ = float(p.get("hi", 18.27)), float(p.get("lo", -37.63))
            self.lo, self.hi = self.lo_ - 8, self.hi_ + 8
            self.ev(self.t0 + self.dur * .25, "m_ping")
            self.ev(self.t0 + self.dur, "m_ping")
        elif m == "pair":
            self.may, self.june = float(p.get("may", -37.63)), float(p.get("june", 20.43))
            self.lo, self.hi = min(self.may, 0) - 8, max(self.june, 25) + 8
            self.tc2 = self.t0 + self.dur * .55
            self.ev(self.tc2, "m_thud")
            self.ev(self.t0 + self.dur, "m_ping")
        elif m == "bounce":
            self.lo, self.hi = min(self.p0, 0) - 6, max(self.p1, 0) + 8
            ux = self._ucross()
            self.ev(self.t0 + ux * self.dur, "m_ping")
            self.ev(self.t0 + self.dur, "m_ping")
        elif m == "test":
            self.lo, self.hi = -10, 10
            self.ev(self.t0 + self.dur * .9, "m_ping")

    def _ucross(self):
        for i in range(201):
            if self.bprice(i / 200) >= 0:
                return i / 200
        return 1.0

    def bprice(self, u):
        u = min(max(u, 0.0), 1.0)
        return self.p0 + (self.p1 - self.p0) * (1 - (1 - u) ** 2.2) + 1.2 * float(self.jit[int(u * 399)]) * u * (1 - u) * .3

    def price(self, u):
        if self.xmode == "bounce":
            return self.bprice(u)
        return super().price(u)

    def _scr(self, w, h, hot=0.0):
        s = Image.new("RGBA", (w, h), (8, 16, 24, 255))
        s.alpha_composite(stage_pool(w / 2, h * .5, w * .9, h * .9, 140, mix((40, 80, 104), (110, 30, 30), hot), size=(w, h)))
        return s

    def _grid(self, d, px0, px1, py0, py1, Y, step=10):
        font, ANTON, MONT = _fonts()
        fsm = font(MONT, 22)
        v = math.ceil(self.lo / step) * step
        while v <= self.hi:
            d.line((px0, Y(v), px1, Y(v)), fill=(30, 48, 62, 255), width=1)
            d.text((px0 - 16, Y(v)), f"{v:.0f}", font=fsm, fill=(120, 140, 156, 255), anchor="rm")
            v += step
        for x in range(int(px0), int(px1), 90):
            d.line((x, py0, x, py1), fill=(24, 40, 52, 255), width=1)

    def _zero(self, s, d, px0, px1, zy, w, h, dashed_f=1.0):
        gl = _layer(w, h)
        ImageDraw.Draw(gl).line((px0, zy, px0 + (px1 - px0) * dashed_f, zy), fill=CYAN + (255,), width=12)
        s.alpha_composite(gl.filter(ImageFilter.GaussianBlur(9)))
        d = ImageDraw.Draw(s)
        x = px0
        while x < px0 + (px1 - px0) * dashed_f:
            d.line((x, zy, min(x + 26, px1), zy), fill=CYAN + (255,), width=4)
            x += 40
        return d

    def _polyline(self, s, w, h, pts, Y):
        gl = _layer(w, h)
        gd = ImageDraw.Draw(gl)
        d = ImageDraw.Draw(s)
        segs, cur, col = [], [pts[0]], None
        for a, b in zip(pts[:-1], pts[1:]):
            c = RED if b[1] > Y(0) else GOLD
            if col is None:
                col = c
            if c != col:
                segs.append((cur, col))
                cur, col = [a], c
            cur.append(b)
        segs.append((cur, col or GOLD))
        for dd, wd in ((gd, 18), (d, 6)):
            for seg, c in segs:
                if len(seg) > 1:
                    dd.line(seg, fill=c + (255,), width=wd, joint="curve")
        s.alpha_composite(gl.filter(ImageFilter.GaussianBlur(11)))

    def _readout(self, s, txt, col, name, x, size=128):
        font, ANTON, MONT = _fonts()
        d = ImageDraw.Draw(s)
        d.text((x, 36), name, font=font(MONT, 30), fill=(170, 186, 200, 255), anchor="ra")
        d.text((x, 66), txt, font=font(ANTON, size), fill=col + (255,), anchor="ra")

    def _main(self, t, u, box, hot, after):
        m = self.xmode
        if m == "reveal":
            s = super()._main(t, 1.0, box, 0.0, False)
            w, h = s.size
            lay = _layer(w, h)
            d = ImageDraw.Draw(lay)
            dr = (t - self.t0) * 14
            for i in range(10):                                           # reflected tank farm
                cx, cy = w * .58 + (i % 5) * 70 + dr, h * .62 + (i // 5) * 64
                d.ellipse((cx - 28, cy - 18, cx + 28, cy + 18), outline=(220, 236, 255, 46), width=3)
            gx, gy = w * .08 - dr * .6, h * .3                             # reflected calendar page
            d.rectangle((gx, gy, gx + 230, gy + 210), outline=(220, 236, 255, 46), width=3)
            d.rectangle((gx, gy, gx + 230, gy + 40), fill=(220, 236, 255, 26))
            for r_ in range(5):
                for c in range(7):
                    d.rectangle((gx + 10 + c * 31, gy + 52 + r_ * 31, gx + 34 + c * 31, gy + 76 + r_ * 31), outline=(220, 236, 255, 30))
            sh = int((t * 60) % (w + 400)) - 200
            d.polygon([(sh, 0), (sh + 120, 0), (sh - 80, h), (sh - 200, h)], fill=(255, 255, 255, 14))
            s.alpha_composite(lay)
            return s
        w, h = box[2] - box[0], box[3] - box[1]
        s = self._scr(w, h)
        d = ImageDraw.Draw(s)
        px0, px1, py0, py1 = 110, w - 60, 150, h - 70

        def Y(v):
            return py1 - (v - self.lo) / (self.hi - self.lo) * (py1 - py0)
        if m == "pair":
            return self._pair(t, u, w, h)
        self._grid(d, px0, px1, py0, py1, Y, 10)
        frame_c = mix((40, 60, 76), GOLD, .3)
        if m == "gap":
            d = self._zero(s, d, px0, px1, Y(0), w, h)
            xa, xb = px0 + (px1 - px0) * .42, px0 + (px1 - px0) * .74
            pts = []
            for i in range(80):
                k = i / 79
                pts.append((px0 + (xa - px0) * k, Y(self.hi_ + 3 * math.sin(k * 7) * (1 - k) + .6 * float(self.hist[i % 120]) * (1 - k))))
            for i in range(1, 41):
                k = i / 40
                pts.append((xa + (xb - xa) * k, Y(self.hi_ + (self.lo_ - self.hi_) * (k ** 1.6))))
            self._polyline(s, w, h, pts, Y)
            d = ImageDraw.Draw(s)
            for (x, v, c) in ((xa, self.hi_, GOLD), (xb, self.lo_, RED)):
                pr = 18 + 5 * math.sin(t * 8)
                d.ellipse((x - pr, Y(v) - pr, x + pr, Y(v) + pr), outline=WHITE + (220,), width=4)
                d.ellipse((x - 13, Y(v) - 13, x + 13, Y(v) + 13), fill=c + (255,))
            f = ease((t - self.t0 - .2) / max(self.dur - .2, .3))
            rx = px1 - 90
            ya, yb = Y(self.hi_), Y(self.lo_)
            for (x, v) in ((xa, self.hi_), (xb, self.lo_)):
                xx = x + 20
                while xx < rx:
                    d.line((xx, Y(v), min(xx + 14, rx), Y(v)), fill=(200, 210, 220, 160), width=2)
                    xx += 26
            if f > 0:
                yc = ya + (yb - ya) * f
                d.line((rx, ya, rx, yc), fill=WHITE + (255,), width=6)
                for k in range(int((yc - ya) / 24) + 1):
                    yy = ya + k * 24
                    d.line((rx - (16 if k % 5 == 0 else 8), yy, rx + (16 if k % 5 == 0 else 8), yy), fill=WHITE + (255,), width=3)
                d.polygon([(rx - 16, ya + 22), (rx + 16, ya + 22), (rx, ya)], fill=WHITE + (255,))
                if f >= .98:
                    d.polygon([(rx - 16, yb - 22), (rx + 16, yb - 22), (rx, yb)], fill=WHITE + (255,))
            v = (self.hi_ - self.lo_) * f
            self._readout(s, f"{v:.2f}", GOLD, self.name, px1 - 6, 104)
        elif m == "bounce":
            d = self._zero(s, d, px0, px1, Y(0), w, h)
            hx1 = px0 + (px1 - px0) * .22
            pts = [(px0 + (hx1 - px0) * k / 39, Y(self.p0 + 1.4 * math.sin(k * .7))) for k in range(40)]
            n = max(int(u * 160), 1)
            for i in range(n + 1):
                uu = i / 160
                pts.append((hx1 + (px1 - 30 - hx1) * uu, Y(self.bprice(uu))))
            self._polyline(s, w, h, pts, Y)
            d = ImageDraw.Draw(s)
            hx, hy = pts[-1]
            d.ellipse((hx - 9, hy - 9, hx + 9, hy + 9), fill=WHITE + (255,))
            cur = self.bprice(u) if t >= self.t0 else self.p0
            neg = cur < 0
            sgn = "-" if neg else "+"
            self._readout(s, f"{sgn}{abs(cur):.2f}", RED if neg else GOLD, self.name, px1 - 6)
            if not neg:
                frame_c = GOLD
        elif m == "test":
            f = .3 + .7 * ease((t - self.t0) / (self.dur * .35))
            d = self._zero(s, d, px0, px1, Y(0), w, h, f)
            k = ease((t - self.t0 - self.dur * .15) / (self.dur * .5))
            if k > 0:
                pts = []
                for i in range(max(int(k * 80), 2)):
                    q = i / 79
                    pts.append((px0 + (px1 - 40 - px0) * q, Y(5 - 11 * math.sin(math.pi * min(q * 1.25, 1.0)) * (1 if q < .8 else 1) + (2 if q > .8 else 0) * 0)))
                d.line(pts, fill=(170, 240, 255, 255), width=5, joint="curve")
                for (x, y) in pts[::12]:
                    d.ellipse((x - 4, y - 4, x + 4, y + 4), fill=WHITE + (255,))
            tk = (t - self.t0 - self.dur * .85) / .4
            if tk > 0:
                pen = Pen(w, h)
                tick(pen, px1 - 120, py0 + 120, 80, tk)
                s.alpha_composite(pen.image())
            self._readout(s, "", GOLD, self.name, px1 - 6, 60)
        d = ImageDraw.Draw(s)
        d.rectangle((0, 0, w - 1, h - 1), outline=frame_c + (255,), width=6)
        return s

    def _pair(self, t, u, w, h):
        s = Image.new("RGBA", (w, h), (6, 10, 14, 255))
        names = [n.strip() for n in self.name.split("/")] + ["", ""]
        pw = (w - 30) // 2
        for j, (val, nm) in enumerate(((self.may, names[0]), (self.june, names[1]))):
            hot = prog(self.t0 + u * self.dur, self.tc2, self.tc2 + .3) if j == 0 else 0.0
            p = self._scr(pw, h, hot)
            d = ImageDraw.Draw(p)
            px0, px1, py0, py1 = 90, pw - 40, 170, h - 60

            def Y(v):
                return py1 - (v - self.lo) / (self.hi - self.lo) * (py1 - py0)
            self._grid(d, px0, px1, py0, py1, Y, 20)
            d = self._zero(p, d, px0, px1, Y(0), pw, h)
            start = 18.3 if j == 0 else 26.0
            pts = []
            uu = .2 + .8 * u
            n = max(int(uu * 100), 2)
            for i in range(n):
                k = i / 99
                if j == 0:
                    v = start + (val - start) * (k ** 2.4)
                else:
                    v = start + (val - start) * ease(min(k * 1.6, 1)) - 4 * math.sin(math.pi * min(k * 1.6, 1)) + .6 * float(self.hist[i])
                pts.append((px0 + (px1 - px0) * k, Y(v)))
            self._polyline(p, pw, h, pts, Y)
            d = ImageDraw.Draw(p)
            cur = (start + (val - start) * (uu ** 2.4)) if j == 0 else (start + (val - start) * ease(min(uu * 1.6, 1)))
            neg = cur < 0
            self._readout(p, ("-" if neg else "") + f"{abs(cur):.2f}", RED if neg else GOLD, nm, px1, 96)
            d.rectangle((0, 0, pw - 1, h - 1), outline=(mix(GOLD, RED, hot) if j == 0 else GOLD) + (255,), width=6)
            if j == 0 and hot > 0:
                q = self.t0 + u * self.dur - self.tc2
                fa = max(0.0, 1 - q / .6)
                if fa > 0:                                                # sparks on their own layer (no alpha punch)
                    cx, cy = px0 + (px1 - px0) * ((-start / (val - start)) ** (1 / 2.4)), Y(0)
                    sl = _layer(pw, h)
                    sd = ImageDraw.Draw(sl)
                    for i2, (a1, a2, a3, a4) in enumerate(self.shards):
                        ang = a1 * math.tau
                        r0 = 20 + 160 * ease(min(q / .3, 1)) * (.4 + .6 * a2)
                        sd.line((cx, cy, cx + math.cos(ang) * r0, cy + math.sin(ang) * r0 * .55), fill=WHITE + (int(220 * fa),), width=3)
                    p.alpha_composite(sl)
            s.alpha_composite(p, (j * (pw + 30), 0))
        return s
