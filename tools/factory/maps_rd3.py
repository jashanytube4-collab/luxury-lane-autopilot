"""Rate Desk batch 2b-1 (fed-hike-mortgage-down full, 2026-12-18, Opus director): the chart kinds, same house look as maps_rd
(navy + teal (18, 165, 148), Fed GOLD, RED for cost), lit + moving from frame one, bottom-right ~30% x 34% (presenter window,
x > 1344 and y > 713) kept free of key content, numbers / units / dates / sources only (no word that repeats the narration),
SFX events per reveal, unknown modes raise.

  rate_stack:    {mode beat|follow|quarters|sum|absorb|follow_up}: isometric slabs beside a % rail - a gold 10Y column (top =
                 the 10-year yield) and a thin teal mortgage slab with a little house on it; the gap between them = the lender
                 cushion. beat {ten, mortgage, rise_at}: teal slab rises from below and settles above the gold, the gap glows.
                 follow {ten [a,b], mortgage [a,b], lag}: gold sinks, teal follows after lag (ghost outlines of the old spot).
                 quarters {n, every}: n quarter slices slide into the gap until it is full. sum {ten, gap, mortgage, snap_at,
                 paper_at?}: a teal cushion block flies onto the gold column, a house lands on top, its rate tag clicks in;
                 paper_at = a newspaper (no words) slides in late. absorb {blocks, absorb_at}: dashed hike blocks slide into the
                 gold top and vanish, it barely moves. follow_up {ten [a,b], mortgage [a,b], lag}: gold nudges up, a dashed teal
                 ghost of the mortgage slab rises after it (~ value).
  yield_line:    {mode one|lag|climb}: full-frame line chart on a dark panel, dated x ticks, % y ticks, source footer.
                 one {series [[date, v]], mark, dur}: vote marker (dashed + gavel), gold line draws day by day, last point glows.
                 lag {lag_days, survey, dur}: illustrative (no % values): gold line moves first, the teal line copies its shape
                 lag_days later, lag arrow + a late weekly survey stamp. climb {series, target, dur}: dashed target line first,
                 the gold line turns up day by day toward it.
  dot_plot:      {dots, median, today, drop_every, src}: 19 gold dots drop onto a % grid, today's teal range band, the median dot
                 glows. {mode ghost, lift_at}: dots start in place, lift off as dashed ghosts and drift right.
  payment_meter: {mode dollars|bill|bill_ago}. dollars: a stack of bills riffles on a desk under a lamp, a gold $ odometer rolls
                 behind it. bill {amount, interest, principal, slide_at}: a bill slides out of a mailbox, its $ counter spins to
                 the amount (0 dec), then one bar splits into interest (red) + principal (teal) at true proportions.
                 bill_ago {amount, slide_at}: same mailbox in a lighter, warmer year-ago palette, counter stops at the amount.
  outro:         {ring_at}: a teal % mark drops onto the desk under the lamp, a bell rings, teal rings pulse. No words.
"""
import math

import numpy as np
from PIL import Image, ImageDraw

from .maps_bb import RED, WHITE, _C, _layer, arrow, soft
from .maps_bb2 import glow, text
from .maps_ff import GOLD, H, W, Kind, backdrop, stage_pool
from .maps_rd import NAVY_P, TEAL, TEAL_L, chip, drift_grid, finish_cam, house, lerp, lit_rd, motes, updown
from .maps_rd2 import counter_bg
from .maps_stage import Pen
from .tech import ease, mix, out_back, prog

RD3_KINDS = ("rate_stack", "yield_line", "dot_plot", "payment_meter", "outro")
MODES = {"rate_stack": ("beat", "follow", "quarters", "sum", "absorb", "follow_up"), "yield_line": ("one", "lag", "climb"),
         "dot_plot": ("drop", "ghost"), "payment_meter": ("dollars", "bill", "bill_ago"), "outro": ("ring",)}
DEFAULT = {"rate_stack": "beat", "yield_line": "one", "dot_plot": "drop", "payment_meter": "dollars", "outro": "ring"}
GREEN_BILL = (96, 150, 104)
INK = (200, 214, 224)


def _mode(k, p):
    return str(p.get("mode", DEFAULT[k]))


def supported(k, p):
    if k not in RD3_KINDS or _mode(k, p) not in MODES[k]:
        return False
    if k == "yield_line" and _mode(k, p) in ("one", "climb") and len(p.get("series") or []) < 2:
        return False
    if k == "dot_plot" and _mode(k, p) == "drop" and len(p.get("dots") or []) < 3:
        return False
    return True


def make(scene, k):
    p = scene.sc[k]
    if not supported(k, p):
        raise ValueError(f"maps_rd3: unsupported {k} spec {p!r}")
    return {"rate_stack": RateStack, "yield_line": YieldLine, "dot_plot": DotPlot, "payment_meter": PaymentMeter,
            "outro": Outro}[k](scene, p)


# ----------------------------------------------------------------------------- shared drawing
def dashed(pen, p0, p1, col, w, a=255, dash=18, gap=11):
    (x0, y0), (x1, y1) = p0, p1
    L = math.hypot(x1 - x0, y1 - y0)
    if L < 1:
        return
    ux, uy = (x1 - x0) / L, (y1 - y0) / L
    s = 0.0
    while s < L:
        e = min(s + dash, L)
        pen.line([(x0 + ux * s, y0 + uy * s), (x0 + ux * e, y0 + uy * e)], col, w, a)
        s += dash + gap


def dashed_ring(pen, cx, cy, r, col, w, a=255, n=12):
    for i in range(n):
        a0 = i * 360 / n
        pen.arc(cx, cy, r, a0, a0 + 360 / n * .58, col, w, a)


DEP = 110                                                               # iso depth of the slabs


def _iso(dep=DEP):
    return dep * .75, -dep * .42


def slab(pen, cx, y, w, th, col, a=255, dep=DEP):
    """isometric slab: front face top edge at y, thickness th, top face recedes up-right."""
    dx, dy = _iso(dep)
    x0, x1 = cx - w / 2, cx + w / 2
    pen.poly([(x1, y), (x1 + dx, y + dy), (x1 + dx, y + dy + th), (x1, y + th)], mix(col, (0, 0, 0), .4), a)
    pen.rect(x0, y, x1, y + th, fill=mix(col, (0, 0, 0), .12), a=a)
    pen.poly([(x0, y), (x1, y), (x1 + dx, y + dy), (x0 + dx, y + dy)], mix(col, (255, 255, 255), .2), a)
    pen.line([(x0, y), (x1, y)], mix(col, (255, 255, 255), .55), 2.5, a)
    if th > 40:                                                         # front-face sheen stripe
        pen.rect(x0 + w * .06, y + 10, x0 + w * .11, y + th - 10, fill=mix(col, (255, 255, 255), .28), a=a)


def ghost_slab(pen, cx, y, w, th, col, a=255, dep=DEP):
    dx, dy = _iso(dep)
    x0, x1 = cx - w / 2, cx + w / 2
    for p0, p1 in (((x0, y), (x1, y)), ((x1, y), (x1, y + th)), ((x1, y + th), (x0, y + th)), ((x0, y + th), (x0, y)),
                   ((x0, y), (x0 + dx, y + dy)), ((x0 + dx, y + dy), (x1 + dx, y + dy)), ((x1 + dx, y + dy), (x1, y)),
                   ((x1 + dx, y + dy), (x1 + dx, y + dy + th)), ((x1 + dx, y + dy + th), (x1, y + th))):
        dashed(pen, p0, p1, col, 3, a, 14, 9)


def rail(im, pen, x, y0, y1, lo, hi, a=255, w=70):
    """slim vertical % rail with whole-percent labels; returns value -> y."""
    def Y(v):
        return y1 - (float(v) - lo) / (hi - lo) * (y1 - y0)
    pen.rect(x - w / 2, y0 - 10, x + w / 2, y1 + 10, fill=(16, 26, 40), a=int(a * .92))
    pen.rect(x - w / 2, y0 - 10, x + w / 2, y1 + 10, outline=mix(TEAL, (0, 0, 0), .2), width=2.5, a=a)
    v = math.ceil(lo * 4) / 4
    labs = []
    while v <= hi + 1e-6:
        big = abs(v - round(v)) < 1e-6
        yy = Y(v)
        pen.line([(x - w / 2, yy), (x - w / 2 + (28 if big else 12), yy)], (170, 200, 210) if big else (90, 120, 136), 3 if big else 1.5, a)
        pen.line([(x + w / 2 - (28 if big else 12), yy), (x + w / 2, yy)], (170, 200, 210) if big else (90, 120, 136), 3 if big else 1.5, a)
        if big:
            labs.append((yy, v))
        v += .25
    return Y, labs


def rail_labels(im, x, labs, a=255, w=70):
    for yy, v in labs:
        text(im, (x - w / 2 - 18, yy), f"{v:.0f}%", 34, INK, a, anchor="rm")


def lamp(im, lx, t):
    """hanging desk lamp + warm cone (as in maps_rd2 ShortLoan)."""
    gl = _layer()
    ImageDraw.Draw(gl).polygon([(lx - 50, 0), (lx + 50, 0), (lx + 520, 980), (lx - 520, 980)], fill=(255, 220, 160, 40))
    soft(im, gl, 40)
    pen = Pen()
    pen.poly([(lx - 90, 70), (lx + 90, 70), (lx + 40, 0), (lx - 40, 0)], (36, 40, 50))
    pen.ell(lx, 74, 60, 14, fill=(255, 236, 190))
    im.alpha_composite(pen.image())


# ----------------------------------------------------------------------------- rate_stack
class RateStack(Kind):
    CX, SW = 900, 460                                                   # column centre + width

    def __init__(self, scene, spec):
        super().__init__(scene, spec)
        p = self.p
        self.mode = _mode("rate_stack", p)
        self.at = float(p.get("at", 0))
        self.word = str(scene.sc.get("cam", "push"))

        def pair(v, dflt):
            v = dflt if v is None else v
            return [float(x) for x in v] if isinstance(v, (list, tuple)) else [float(v), float(v)]
        self.ten = pair(p.get("ten"), 4.97)
        self.mort = pair(p.get("mortgage"), 7.15)
        self.gap = float(p.get("gap", self.mort[1] - self.ten[1]))
        self.lag = float(p.get("lag", .7))
        m = self.mode
        if m == "beat":
            self.rise = self.at + float(p.get("rise_at", .6))
            self.ev(self.at, "m_draw")
            self.ev(self.rise, "m_pan")
            self.ev(self.rise + .6, "m_thud")
            self.ev(self.rise + .9, "m_ping")
        elif m in ("follow", "follow_up"):
            self.go = self.at + .35
            self.ev(self.at, "m_draw")
            self.ev(self.go + .45, "m_thud")
            self.ev(self.go + self.lag + .45, "m_thud" if m == "follow" else "m_ping")
        elif m == "quarters":
            self.n = int(p.get("n", 9))
            self.every = float(p.get("every", .22))
            self.ev(self.at, "m_draw")
            for i in range(self.n):
                self.ev(self.at + .3 + i * self.every + .25, "m_ping")
            self.ev(self.at + .3 + self.n * self.every + .3, "m_thud")
        elif m == "sum":
            self.snap = self.at + float(p.get("snap_at", 1.6))
            self.paper = p.get("paper_at")
            self.paper = None if self.paper is None else self.at + float(self.paper)
            self.ev(self.at, "m_draw")
            self.ev(self.snap - .45, "m_pan")
            self.ev(self.snap, "m_thud")
            self.ev(self.snap + .55, "m_ping")
            if self.paper is not None:
                self.ev(self.paper, "m_pan")
        elif m == "absorb":
            self.blocks = int(p.get("blocks", 2))
            self.absorb = self.at + float(p.get("absorb_at", .5))
            self.ev(self.at, "m_draw")
            for i in range(self.blocks):
                self.ev(self.absorb + i * .55, "m_pan")
                self.ev(self.absorb + i * .55 + .45, "m_ping")
        self.lo, self.hi = [float(v) for v in (p.get("scale") or [3, 8])]

    # value -> y on the shared rail
    def Y(self, v):
        y0, y1 = 150, 900
        return y1 - (float(v) - self.lo) / (self.hi - self.lo) * (y1 - y0)

    def base(self, t, rail_x=430):
        im = lit_rd(cx=W * .42, cy=H * .46, a=190, col=(34, 104, 112))
        drift_grid(im, t, a=24)
        pen = Pen()
        motes(pen, t, box=(0, 0, 1340, H))
        im.alpha_composite(pen.image())
        pen = Pen()
        k = ease(prog(t, self.at - .3, self.at + .3))
        _, labs = rail(im, pen, rail_x, 150, 900, self.lo, self.hi, a=int(255 * max(k, .35)))
        im.alpha_composite(pen.image())
        rail_labels(im, rail_x, labs, int(255 * max(k, .35)))
        return im

    def level_line(self, im, y, col, a, rail_x=430):
        pen = Pen()
        dashed(pen, (rail_x + 36, y), (self.CX - self.SW / 2 - 6, y), col, 3, int(a))
        im.alpha_composite(pen.image())

    def column(self, im, top, col=GOLD, a=255, cx=None, tag=True):
        cx = self.CX if cx is None else cx
        pen = Pen()
        slab(pen, cx, top, self.SW, self.Y(self.lo) - top, col, a)
        im.alpha_composite(pen.image())
        if tag and a > 40:
            chip(im, (cx, min(top + 70, self.Y(self.lo) - 30)), "10Y", 26, mix(col, NAVY_P, .35), a=a)

    def mslab(self, im, y, a=255, cx=None, home=True, t=0.0):
        cx = self.CX if cx is None else cx
        pen = Pen()
        slab(pen, cx, y, self.SW, 26, TEAL, a)
        if home:
            dx, dy = _iso()
            house(pen, cx + dx * .5, y + dy * .5 + 2, 74, col=TEAL_L, a=a, lit=.8 + .2 * math.sin(t * 3))
        im.alpha_composite(pen.image())

    def gap_glow(self, im, y_top, y_bot, k, t):
        if k <= 0 or y_bot - y_top < 4:
            return
        dx, dy = _iso()
        gl = _layer()
        d = ImageDraw.Draw(gl)
        x0, x1 = self.CX - self.SW / 2, self.CX + self.SW / 2
        a = int(110 * k * (.7 + .3 * math.sin(t * 5)))
        d.polygon([(x0, y_top), (x1, y_top), (x1 + dx, y_top + dy), (x1 + dx, y_bot + dy), (x1, y_bot), (x0, y_bot)],
                  fill=TEAL_L + (a,))
        soft(im, gl, 10)

    def readout(self, im, y, v, col, a, nd=2, prefix=""):
        x = self.CX + self.SW / 2 + _iso()[0] + 34
        text(im, (x, y), f"{prefix}{v:.{nd}f}%", 54, mix(col, WHITE, .25), int(a), anchor="lm")

    def frame(self, t):
        m = self.mode
        if m == "sum":
            return self.frame_sum(t)
        im = self.base(t)
        k_in = ease(prog(t, self.at - .2, self.at + .5))
        if m == "beat":
            ten, mo = self.ten[1], self.mort[1]
            gt = lerp(self.Y(self.lo), self.Y(ten), k_in)
            self.level_line(im, gt, GOLD, 200 * k_in)
            f = out_back(prog(t, self.rise, self.rise + .65))
            ym = lerp(self.Y(ten) + 60, self.Y(mo), f)
            settled = prog(t, self.rise + .6, self.rise + 1.0)
            behind = ym > self.Y(ten) - 30
            if behind and t >= self.rise:
                self.mslab(im, ym, t=t)
            self.column(im, gt, a=255)
            self.gap_glow(im, self.Y(mo) + 26, self.Y(ten), settled, t)
            if t >= self.rise:
                if not behind:
                    self.mslab(im, ym, t=t)
                if 0 < f < 1:                                           # rising streaks
                    pen = Pen()
                    for j in range(5):
                        xx = self.CX - self.SW / 2 + 40 + j * (self.SW - 80) / 4
                        pen.line([(xx, ym + 40), (xx, ym + 40 + 160 * (1 - f))], TEAL_L, 3, int(160 * (1 - f)))
                    im.alpha_composite(pen.image())
                self.level_line(im, ym, TEAL, 200 * settled)
            self.readout(im, self.Y(ten) + 30, ten, GOLD, 255 * k_in)
            if settled > 0:
                self.readout(im, self.Y(mo) + 10, mo, TEAL, 255 * settled)
                if 0 < t - self.rise - .6 < .5:
                    glow(im, "rect", (self.CX - 230, self.Y(mo) - 60, self.CX + 320, self.Y(mo) + 50), TEAL_L,
                         130 * (1 - (t - self.rise - .6) / .5), 30)
        elif m in ("follow", "follow_up"):
            fg = ease(prog(t, self.go, self.go + .5))
            fm = ease(prog(t, self.go + self.lag, self.go + self.lag + .55))
            ten = lerp(self.ten[0], self.ten[1], fg)
            mo_solid = lerp(self.mort[0], self.mort[1], fm) if m == "follow" else self.mort[0]
            pen = Pen()
            ghost_a = 170 * (1 - prog(t, self.go + self.lag + 1.0, self.go + self.lag + 2.0)) if m == "follow" else 0
            if fg > 0 and ghost_a > 0:
                ghost_slab(pen, self.CX, self.Y(self.ten[0]), self.SW, 40, GOLD, int(ghost_a))
            if fm > 0 and ghost_a > 0:
                ghost_slab(pen, self.CX, self.Y(self.mort[0]), self.SW, 26, TEAL_L, int(ghost_a))
            self.column(im, self.Y(ten))
            self.gap_glow(im, self.Y(mo_solid) + 26, self.Y(ten), .55, t)
            self.mslab(im, self.Y(mo_solid), t=t)
            im.alpha_composite(pen.image())
            if m == "follow_up" and fm > 0:                             # dashed ghost of where the mortgage likely goes
                pen = Pen()
                yg = self.Y(lerp(self.mort[0], self.mort[1], fm))
                body = Pen()
                slab(body, self.CX, yg - 4, self.SW, 26, TEAL_L, int(80 * min(1, fm * 2)))
                im.alpha_composite(body.image())
                glow(im, "line", [(self.CX - self.SW / 2, yg), (self.CX + self.SW / 2, yg)], TEAL_L, 120 * min(1, fm * 2), 12, 10)
                ghost_slab(pen, self.CX, yg - 4, self.SW, 26, WHITE, int(240 * min(1, fm * 2)))
                im.alpha_composite(pen.image())
                text(im, (self.CX + self.SW / 2 + _iso()[0] + 34, yg - 46), f"~{self.mort[1]:.2f}%", 46, TEAL_L,
                     int(255 * prog(t, self.go + self.lag + .4, self.go + self.lag + .7)), anchor="lm")
            self.level_line(im, self.Y(ten), GOLD, 200)
            self.level_line(im, self.Y(mo_solid), TEAL, 200)
            self.readout(im, self.Y(ten) + 30, ten, GOLD, 255)
            self.readout(im, self.Y(mo_solid) + 12, mo_solid, TEAL, 255)
            up = self.ten[1] > self.ten[0]
            pen = Pen()
            for f_, yv, col in ((fg, self.Y(ten), GOLD), (fm, self.Y(mo_solid if m == "follow" else lerp(self.mort[0], self.mort[1], fm)), TEAL_L)):
                if 0 < f_ < 1 or (f_ >= 1 and t < self.go + self.lag + 1.4):
                    updown(pen, self.CX - self.SW / 2 - 60, yv + (-30 if up else 30), 22, col, up=up, a=int(255 * min(1, f_ * 3)))
            im.alpha_composite(pen.image())
        elif m == "quarters":
            ten, mo = self.ten[1], self.mort[1]
            self.column(im, self.Y(ten))
            self.mslab(im, self.Y(mo), t=t)
            self.level_line(im, self.Y(ten), GOLD, 200)
            self.level_line(im, self.Y(mo), TEAL, 200)
            hgap = (self.Y(ten) - self.Y(mo) - 26) / self.n
            dx, dy = _iso()
            pen = Pen()
            done = 0
            for i in range(self.n):
                st = self.at + .3 + i * self.every
                f = out_back(prog(t, st, st + .3))
                if f <= 0:
                    continue
                done += f >= 1
                yb = self.Y(ten) - (i + 1) * hgap
                off = (1 - f) * 520
                col = TEAL if i % 2 == 0 else mix(TEAL, (255, 255, 255), .18)
                slab(pen, self.CX + off, yb, self.SW - 24, hgap - 3, col, int(255 * min(f * 2, 1)), dep=DEP - 14)
            im.alpha_composite(pen.image())
            pen = Pen()                                                 # slice counter: n small pips fill
            for i in range(self.n):
                on = prog(t, self.at + .3 + i * self.every + .25, self.at + .3 + i * self.every + .35)
                yy = self.Y(ten) - (i + .5) * hgap
                pen.ell(self.CX - self.SW / 2 - 44, yy, 10, fill=TEAL_L if on > 0 else (40, 60, 74), outline=TEAL, width=2)
            im.alpha_composite(pen.image())
            full = prog(t, self.at + .3 + self.n * self.every + .3, self.at + .3 + self.n * self.every + .8)
            self.gap_glow(im, self.Y(mo) + 26, self.Y(ten), full, t)
            self.readout(im, self.Y(ten) + 30, ten, GOLD, 255)
            self.readout(im, self.Y(mo) + 12, mo, TEAL, 255)
        elif m == "absorb":
            ten = self.ten[1]
            wob = 0.0
            for i in range(self.blocks):
                st = self.absorb + i * .55
                wob += 6 * math.sin((t - st - .45) * 22) * math.exp(-(t - st - .45) * 6) if t > st + .45 else 0
            top = self.Y(ten) - wob
            self.column(im, top)
            self.level_line(im, self.Y(ten), GOLD, 200)
            pen = Pen()
            hq = self.Y(0) - self.Y(.25)
            for i in range(self.blocks):
                st = self.absorb + i * .55
                f = ease(prog(t, st - .5, st + .45))
                fade = 1 - prog(t, st + .35, st + .6)
                if f <= 0 or fade <= 0:
                    continue
                x = lerp(self.CX + 520, self.CX, f)
                y = lerp(top - 260 - i * 40, top - hq, f)
                body = Pen()
                slab(body, x, y, self.SW - 40, hq, GOLD, int(90 * fade))
                im.alpha_composite(body.image())
                ghost_slab(pen, x, y, self.SW - 40, hq, mix(GOLD, WHITE, .3), int(255 * fade))
            im.alpha_composite(pen.image())
            for i in range(self.blocks):
                st = self.absorb + i * .55 + .45
                if 0 < t - st < .55:
                    glow(im, "rect", (self.CX - 230, top - 40, self.CX + 300, top + 30), GOLD, 150 * (1 - (t - st) / .55), 24)
            self.readout(im, self.Y(ten) + 30, ten, GOLD, 255)
        return finish_cam(im, self.word, t, self.d, self.src)

    def frame_sum(self, t):
        im = lit_rd(cx=W * .4, cy=H * .46, a=190, col=(34, 104, 112))
        drift_grid(im, t, a=24)
        pen = Pen()
        motes(pen, t, box=(0, 0, 1340, H))
        im.alpha_composite(pen.image())
        lo, hi = 0.0, 8.6
        y0, y1 = 220, 920

        def Y(v):
            return y1 - (v - lo) / (hi - lo) * (y1 - y0)
        cx = 680
        k_in = ease(prog(t, self.at - .2, self.at + .5))
        ten = self.ten[1]
        gt = lerp(Y(0) + 80, Y(ten), k_in)                              # gold column drops / rises in
        pen = Pen()
        slab(pen, cx, gt, 360, Y(0) - gt, GOLD)
        im.alpha_composite(pen.image())
        chip(im, (cx, gt + 70), "10Y", 26, mix(GOLD, NAVY_P, .35), a=int(255 * k_in))
        text(im, (cx - 220, gt + 30), f"{ten:.2f}%", 50, mix(GOLD, WHITE, .25), int(255 * k_in), anchor="rm")
        # teal cushion: floats on the right, then flies onto the gold top
        hc = Y(0) - Y(self.gap)
        f = out_back(prog(t, self.snap - .45, self.snap))
        bob = 10 * math.sin(t * 3) * (1 - f)
        fx, fy = 1120, 330 + bob
        x = lerp(fx, cx, f)
        y = lerp(fy, gt - hc, f)
        pen = Pen()
        slab(pen, x, y, 360, hc, TEAL)
        im.alpha_composite(pen.image())
        lab_a = int(255 * prog(t, self.at + .2, self.at + .6))
        text(im, (x + 360 / 2 + _iso()[0] + 26, y + hc / 2), f"+{self.gap:.2f}", 46, TEAL_L, lab_a, anchor="lm")
        if 0 < t - self.snap < .45:
            glow(im, "rect", (cx - 220, gt - 40, cx + 280, gt + 40), WHITE, 170 * (1 - (t - self.snap) / .45), 26)
        # house lands on the stack, rate tag swings in and clicks
        hk = out_back(prog(t, self.snap + .15, self.snap + .55))
        if hk > 0:
            top = gt - hc
            dx, dy = _iso()
            pen = Pen()
            house(pen, cx + dx * .5, lerp(top - 260, top + dy * .5 + 2, hk), 120, col=TEAL_L, lit=1.0)
            im.alpha_composite(pen.image())
            tk = out_back(prog(t, self.snap + .45, self.snap + .85))
            if tk > 0:
                ang = 14 * math.sin(t * 5) * math.exp(-(t - self.snap - .45) * 2.5)
                tx, ty = cx + dx * .5 + 140, top + dy * .5 - 150
                lay = Image.new("RGBA", (420, 200), (0, 0, 0, 0))
                p2 = Pen(420, 200)
                p2.poly([(40, 30), (380, 30), (380, 170), (40, 170), (6, 100)], (240, 236, 224))
                p2.ell(34, 100, 9, fill=(60, 66, 80))
                p2.rect(40, 30, 380, 170, outline=TEAL, width=6)
                lay.alpha_composite(p2.image())
                text(lay, (220, 100), f"{self.mort[1]:.2f}%", 84, mix(TEAL, (0, 0, 0), .3))
                lay = lay.rotate(ang, resample=Image.BICUBIC, center=(20, 100))
                sc = .4 + .6 * tk
                lay = lay.resize((max(int(420 * sc), 1), max(int(200 * sc), 1)))
                pen = Pen()
                pen.line([(cx + dx * .5 + 40, top + dy * .5 - 70), (tx, ty + 100 * sc - 100 * sc / 2 + 50 * sc)], (200, 200, 210), 3)
                im.alpha_composite(pen.image())
                im.alpha_composite(lay, (int(tx), int(ty)))
                if 0 < t - self.snap - .7 < .4:
                    glow(im, "rect", (tx, ty, tx + 420 * sc, ty + 200 * sc), TEAL_L, 150 * (1 - (t - self.snap - .7) / .4), 24)
        if self.paper is not None:                                      # newspaper slides in late (no words)
            pk = ease(prog(t, self.paper, self.paper + .5))
            if pk > 0:
                px, py = lerp(W + 40, 1190, pk), 190
                lay = Image.new("RGBA", (360, 470), (0, 0, 0, 0))
                p2 = Pen(360, 470)
                p2.rect(0, 0, 360, 470, fill=(226, 222, 208))
                p2.rect(20, 18, 340, 62, fill=(40, 40, 46))
                p2.rect(20, 76, 340, 84, fill=(120, 120, 126))
                p2.rect(20, 100, 210, 250, fill=(150, 160, 170))
                updown(p2, 115, 175, 38, RED, up=True)
                for i in range(7):
                    p2.rect(226, 104 + i * 22, 340, 112 + i * 22, fill=(140, 140, 146))
                for c in range(3):
                    for i in range(8):
                        p2.rect(20 + c * 110, 272 + i * 22, 120 + c * 110, 280 + i * 22, fill=(150, 150, 156))
                lay.alpha_composite(p2.image())
                lay = lay.rotate(-6 + 2 * math.sin(t * 1.5), resample=Image.BICUBIC, expand=True)
                sh = Image.new("RGBA", lay.size, (0, 0, 0, 0))
                sh.putalpha(lay.getchannel("A").point(lambda v: v // 3))
                im.alpha_composite(sh, (int(px) + 14, py + 18))
                im.alpha_composite(lay, (int(px), py))
        return finish_cam(im, self.word, t, self.d, self.src)


# ----------------------------------------------------------------------------- yield_line
class YieldLine(Kind):
    X0, X1, Y0, Y1 = 250, 1270, 170, 730

    def __init__(self, scene, spec):
        super().__init__(scene, spec)
        p = self.p
        self.mode = _mode("yield_line", p)
        self.at = float(p.get("at", 0))
        self.dur = min(float(p.get("dur", 2.6)), max(self.d - self.at - .55, .8))
        self.word = str(scene.sc.get("cam", "push"))
        self.src = str(p.get("src", self.src) or "")
        if self.mode == "lag":
            self.src = ""                                               # illustrative shape, not data
            self.lag_days = int(p.get("lag_days", 3))
            self.survey = str(p.get("survey", "THU"))
            self.ev(self.at, "m_draw")
            self.ev(self.at + .2 + self.dur * .45, "m_draw")
            self.ev(self.t_stamp(), "m_thud")
            self.ev(self.t_stamp() + .15, "m_ping")
            return
        self.series = [(str(d), float(v)) for d, v in p["series"]]
        self.mark = p.get("mark")
        self.target = p.get("target")
        vals = [v for _, v in self.series] + ([float(self.target)] if self.target is not None else [])
        self.lo = math.floor((min(vals) - .04) * 20) / 20
        self.hi = math.ceil((max(vals) + .04) * 20) / 20
        self.ev(self.at, "m_draw")
        for i in range(1, len(self.series)):
            self.ev(self.t_pt(i), "m_ping" if i == len(self.series) - 1 else "m_pan")

    def t_pt(self, i):
        return self.at + .25 + self.dur * i / max(len(self.series) - 1, 1)

    def t_stamp(self):
        return self.at + .2 + self.dur * .9

    def X(self, i, n):
        return self.X0 + 60 + (self.X1 - self.X0 - 120) * i / max(n - 1, 1)

    def Yv(self, v):
        return self.Y1 - (v - self.lo) / (self.hi - self.lo) * (self.Y1 - self.Y0)

    def panel(self, t):
        im = lit_rd(cx=W * .38, cy=H * .42, a=170, col=(30, 92, 104))
        drift_grid(im, t, a=18)
        pen = Pen()
        pen.rect(self.X0 - 120, self.Y0 - 70, self.X1 + 50, self.Y1 + 90, fill=(10, 18, 30), a=225)
        pen.rect(self.X0 - 120, self.Y0 - 70, self.X1 + 50, self.Y1 + 90, outline=mix(TEAL, (0, 0, 0), .35), width=2.5)
        im.alpha_composite(pen.image())
        return im

    def frame(self, t):
        if self.mode == "lag":
            return self.frame_lag(t)
        im = self.panel(t)
        n = len(self.series)
        k_in = ease(prog(t, self.at - .2, self.at + .3))
        pen = Pen()
        v = self.lo
        ticks = []
        while v <= self.hi + 1e-6:
            yy = self.Yv(v)
            pen.line([(self.X0, yy), (self.X1, yy)], (40, 60, 78), 1.5, int(255 * k_in))
            ticks.append((yy, v))
            v = round(v + .05, 4)
        for i, (d, _) in enumerate(self.series):
            pen.line([(self.X(i, n), self.Y1), (self.X(i, n), self.Y1 + 12)], (120, 140, 156), 2.5, int(255 * k_in))
        im.alpha_composite(pen.image())
        for yy, v in ticks:
            text(im, (self.X0 - 22, yy), f"{v:.2f}%", 30, INK, int(230 * k_in), anchor="rm")
        for i, (d, _) in enumerate(self.series):
            text(im, (self.X(i, n), self.Y1 + 44), d, 28, INK, int(230 * k_in))
        if self.mark is not None:                                       # vote marker: dashed gold + a little gavel
            mi = next((i for i, (d, _) in enumerate(self.series) if d == str(self.mark)), 0)
            mx = self.X(mi, n)
            mk = prog(t, self.at, self.at + .35)
            pen = Pen()
            dashed(pen, (mx, self.Y1), (mx, lerp(self.Y1, self.Y0 - 30, mk)), GOLD, 3, 220)
            if mk >= 1:
                sw = 35 * math.sin(min(t - self.at - .35, .8) * 9) * math.exp(-(t - self.at - .35) * 3)
                ang = math.radians(-40 + sw)
                hx, hy = mx + 70, self.Y0 - 40                          # handle end; head at the far end
                ex, ey = hx - 110 * math.cos(ang), hy - 110 * math.sin(ang)
                pen.line([(hx, hy), (ex, ey)], (150, 100, 60), 10)
                nx, ny = -math.sin(ang), math.cos(ang)
                ux, uy = math.cos(ang), math.sin(ang)
                pen.poly([(ex + nx * 34 + ux * 18, ey + ny * 34 + uy * 18), (ex - nx * 34 + ux * 18, ey - ny * 34 + uy * 18),
                          (ex - nx * 34 - ux * 18, ey - ny * 34 - uy * 18), (ex + nx * 34 - ux * 18, ey + ny * 34 - uy * 18)], GOLD)
            im.alpha_composite(pen.image())
        if self.target is not None:                                     # dashed target line first
            tk = prog(t, self.at, self.at + .5)
            yt = self.Yv(float(self.target))
            pen = Pen()
            dashed(pen, (self.X0, yt), (lerp(self.X0, self.X1, tk), yt), mix(GOLD, WHITE, .3), 3, 230)
            im.alpha_composite(pen.image())
            if tk >= 1:
                chip(im, (self.X0 + 80, yt - 30), f"{float(self.target):.2f}%", 26, mix(GOLD, NAVY_P, .4))
        # the line, day by day
        pts = [(self.X(i, n), self.Yv(v)) for i, (_, v) in enumerate(self.series)]
        f = prog(t, self.at + .25, self.at + .25 + self.dur)
        seg = f * (n - 1)
        upto = int(seg)
        draw = pts[:upto + 1]
        if upto < n - 1:
            u = ease(seg - upto)
            a_, b_ = pts[upto], pts[upto + 1]
            draw = draw + [(lerp(a_[0], b_[0], u), lerp(a_[1], b_[1], u))]
        if len(draw) >= 2:
            gl = _layer()                                               # soft gold area under the line
            ImageDraw.Draw(gl).polygon(draw + [(draw[-1][0], self.Y1), (draw[0][0], self.Y1)], fill=GOLD + (46,))
            im.alpha_composite(gl)
            glow(im, "line", draw, GOLD, 120, 12, 14)
            pen = Pen()
            pen.line(draw, GOLD, 6)
            for i, q in enumerate(pts[:upto + 1]):
                pen.ell(q[0], q[1], 9, fill=GOLD, outline=(255, 240, 200), width=2)
            im.alpha_composite(pen.image())
            head = draw[-1]
            pul = 1 + .25 * math.sin(t * 8)
            glow(im, "ell", (head[0] - 26 * pul, head[1] - 26 * pul, head[0] + 26 * pul, head[1] + 26 * pul), GOLD, 170, 10)
            lastv = self.series[min(upto + (1 if upto < n - 1 and seg - upto > .5 else 0), n - 1)][1]
            text(im, (head[0] + 4, head[1] - 52), f"{lastv:.2f}%", 44, mix(GOLD, WHITE, .3), 255)
            if f >= 1:
                up = self.series[-1][1] > self.series[-2][1]
                pen = Pen()
                updown(pen, head[0] + 80, head[1] + (-10 if up else 10), 22, GOLD if up else TEAL_L, up=up)
                im.alpha_composite(pen.image())
        return finish_cam(im, self.word, t, self.d, self.src)

    def frame_lag(self, t):
        im = self.panel(t)
        n = 10
        days = "MTWTFMTWTF"
        k_in = ease(prog(t, self.at - .2, self.at + .3))
        pen = Pen()
        for i in range(n):
            x = self.X(i, n)
            pen.line([(x, self.Y1), (x, self.Y1 + 12)], (120, 140, 156), 2.5, int(255 * k_in))
            pen.line([(x, self.Y0), (x, self.Y1)], (30, 46, 62), 1.2, int(255 * k_in))
        im.alpha_composite(pen.image())
        for i in range(n):
            text(im, (self.X(i, n), self.Y1 + 44), days[i], 30, INK, int(230 * k_in))

        def shape(u):                                                   # a dip then a climb (illustrative)
            return .5 + .32 * math.sin(u * 2.4 + .6) - .18 * math.exp(-((u - .35) / .1) ** 2)
        L = self.lag_days
        steps = 120
        g_pts = [(self.X(0, n) + (self.X(n - 1 - L, n) - self.X(0, n)) * s / steps,
                  lerp(self.Y1 - 40, self.Y0 + 20, shape(s / steps)) + 70) for s in range(steps + 1)]
        dx = self.X(L, n) - self.X(0, n)
        m_pts = [(x + dx, y - 150) for x, y in g_pts]
        fg = prog(t, self.at + .2, self.at + .2 + self.dur * .55)
        fm = prog(t, self.at + .2 + self.dur * .45, self.at + .2 + self.dur)
        for pts, f, col in ((g_pts, fg, GOLD), (m_pts, fm, TEAL_L)):
            k = int(f * steps)
            if k >= 1:
                seg = pts[:k + 1]
                glow(im, "line", seg, col, 110, 12, 14)
                pen = Pen()
                pen.line(seg, col, 6)
                pen.ell(seg[-1][0], seg[-1][1], 10, fill=col)
                im.alpha_composite(pen.image())
        # legend chips (who is who)
        chip(im, (self.X0 + 10, self.Y0 - 30), "10Y", 24, mix(GOLD, NAVY_P, .35), a=int(255 * k_in), anchor="lm")
        if fm > 0:
            pen = Pen()
            house(pen, self.X0 + 130, self.Y0 - 18, 40, col=TEAL_L, a=int(255 * min(1, fm * 4)))
            im.alpha_composite(pen.image())
        # lag arrow between the two dips
        lk = prog(t, self.at + .2 + self.dur * .7, self.at + .2 + self.dur * .85)
        if lk > 0:
            i_dip = min(range(int(steps * .2), int(steps * .5)), key=lambda s: shape(s / steps))
            xa = g_pts[i_dip][0]
            ya = self.Y0 + 40
            pen = Pen()
            arrow(pen, [(xa, ya), (xa + dx, ya)], WHITE, 4, ease(lk), 230)
            dashed(pen, (xa, ya), (xa, g_pts[i_dip][1]), GOLD, 2, int(180 * lk))
            dashed(pen, (xa + dx, ya), (xa + dx, m_pts[i_dip][1]), TEAL_L, 2, int(180 * lk))
            im.alpha_composite(pen.image())
            text(im, (xa + dx / 2, ya - 30), f"+{L}D", 32, WHITE, int(255 * lk))
        # weekly survey stamp lands late on the teal line (Thursday of week 2)
        sk = prog(t, self.t_stamp() - .15, self.t_stamp())
        if sk > 0:
            sx = self.X(8, n)
            sy = self.Y1 - 110
            sc = lerp(2.2, 1.0, ease(sk))
            lay = Image.new("RGBA", (260, 130), (0, 0, 0, 0))
            p2 = Pen(260, 130)
            p2.rect(8, 8, 252, 122, outline=RED, width=8)
            lay.alpha_composite(p2.image())
            text(lay, (130, 66), self.survey, 70, RED)
            lay = lay.rotate(-12, resample=Image.BICUBIC, expand=True)
            lay = lay.resize((max(int(lay.width * sc * .8), 1), max(int(lay.height * sc * .8), 1)))
            lay.putalpha(lay.getchannel("A").point(lambda v: int(v * min(1, sk * 1.5))))
            im.alpha_composite(lay, (int(sx - lay.width / 2), int(sy - lay.height / 2)))
        shake = max(0.0, 1 - (t - self.t_stamp()) / .3) if t >= self.t_stamp() else 0.0
        return finish_cam(im, self.word, t, self.d, self.src, shake * .6)


# ----------------------------------------------------------------------------- dot_plot
class DotPlot(Kind):
    X0, X1, Y0, Y1 = 290, 1270, 140, 740

    def __init__(self, scene, spec):
        super().__init__(scene, spec)
        p = self.p
        self.mode = _mode("dot_plot", p)
        self.at = float(p.get("at", 0))
        self.word = str(scene.sc.get("cam", "drift"))
        self.src = str(p.get("src", self.src) or "")
        dots = p.get("dots") or [4.1, 4.4, 4.4, 4.6, 4.6, 4.6, 4.6, 4.6, 4.6, 4.6, 4.9, 4.9, 4.9, 4.9, 5.1, 5.1, 4.1, 4.4, 4.6]
        self.dots = [float(v) for v in dots]
        self.median = float(p.get("median", sorted(self.dots)[len(self.dots) // 2]))
        self.today = float(p.get("today", 4.125))
        self.every = float(p.get("drop_every", .12))
        self.lo, self.hi = 3.75, 5.5
        # x slot per dot: centred row per value level, in arrival order
        rows, self.pos = {}, []
        for v in self.dots:
            rows.setdefault(v, 0)
            self.pos.append(rows[v])
            rows[v] += 1
        self.rows = rows
        self.med_i = None
        mi = [i for i, v in enumerate(self.dots) if abs(v - self.median) < 1e-6]
        if mi:                                                          # the middle dot of the median row glows
            want = self.rows[self.dots[mi[0]]] // 2
            self.med_i = next(i for i in mi if self.pos[i] == want)
        if self.mode == "drop":
            self.ev(self.at, "m_draw")
            for i in range(0, len(self.dots), 4):
                self.ev(self.at + .2 + i * self.every + .3, "m_ping")
            self.ev(self.t_med(), "m_thud")
        else:
            self.lift = max(self.at, 0.0) + float(p.get("lift_at", .3))     # at < 0 = the dots are already in place
            self.ev(0.0, "m_draw")
            self.ev(self.lift, "m_pan")
            self.ev(self.lift + 1.2, "m_ping")

    def t_med(self):
        return self.at + .2 + len(self.dots) * self.every + .35

    def Yv(self, v):
        return self.Y1 - (v - self.lo) / (self.hi - self.lo) * (self.Y1 - self.Y0)

    def XY(self, i):
        v = self.dots[i]
        n = self.rows[v]
        cx = (self.X0 + self.X1) / 2 + 40
        return cx + (self.pos[i] - (n - 1) / 2) * 56, self.Yv(v)

    def frame(self, t):
        im = lit_rd(cx=W * .4, cy=H * .42, a=170, col=(30, 92, 104))
        drift_grid(im, t, a=18)
        pen = Pen()
        pen.rect(self.X0 - 110, self.Y0 - 60, self.X1 + 30, self.Y1 + 50, fill=(10, 18, 30), a=225)
        pen.rect(self.X0 - 110, self.Y0 - 60, self.X1 + 30, self.Y1 + 50, outline=mix(TEAL, (0, 0, 0), .35), width=2.5)
        im.alpha_composite(pen.image())
        pen = Pen()
        labs = []
        v = self.lo
        while v <= self.hi + 1e-6:
            yy = self.Yv(v)
            big = abs(v * 2 - round(v * 2)) < 1e-6
            pen.line([(self.X0, yy), (self.X1, yy)], (52, 74, 92) if big else (32, 48, 64), 2 if big else 1.2)
            if big:
                labs.append((yy, v))
            v = round(v + .125, 4)
        # today's range band (4.00-4.25 after the hike)
        ya, yb = self.Yv(self.today + .125), self.Yv(self.today - .125)
        im.alpha_composite(pen.image())
        gl = _layer()
        ImageDraw.Draw(gl).rectangle((self.X0, ya, self.X1, yb), fill=TEAL + (int(70 + 20 * math.sin(t * 3)),))
        im.alpha_composite(gl)
        pen = Pen()
        dashed(pen, (self.X0, self.Yv(self.today)), (self.X1, self.Yv(self.today)), TEAL_L, 3, 230)
        im.alpha_composite(pen.image())
        text(im, (self.X1 - 10, yb + 26), f"{self.today - .125:.2f}-{self.today + .125:.2f}%", 30, TEAL_L, 240, anchor="rm")
        for yy, v in labs:
            text(im, (self.X0 - 22, yy), f"{v:.1f}%", 30, INK, 230, anchor="rm")
        if self.mode == "drop":
            pen = Pen()
            for i in range(len(self.dots)):
                st = self.at + .2 + i * self.every
                f = out_back(prog(t, st, st + .35))
                if f <= 0:
                    continue
                x, y = self.XY(i)
                yy = lerp(-30, y, min(f, 1.15))
                pen.ell(x + 3, yy + 4, 21, fill=(0, 0, 0), a=90)
                pen.ell(x, yy, 21, fill=GOLD)
                pen.ell(x - 6, yy - 6, 7, fill=(255, 236, 170))
            im.alpha_composite(pen.image())
            mk = prog(t, self.t_med(), self.t_med() + .35)
            if mk > 0 and self.med_i is not None:
                x, y = self.XY(self.med_i)
                pul = 1 + .2 * math.sin(t * 7)
                glow(im, "ell", (x - 46 * pul, y - 46 * pul, x + 46 * pul, y + 46 * pul), (255, 226, 120), 200 * mk, 14)
                pen = Pen()
                pen.ell(x, y, 23, fill=(255, 226, 120))
                pen.ell(x, y, 34 + 14 * ((t * 1.4) % 1), outline=(255, 226, 120), width=3, a=int(200 * mk * (1 - (t * 1.4) % 1)))
                dashed(pen, (self.X0, y), (x - 40, y), (255, 226, 120), 3, int(220 * mk))
                im.alpha_composite(pen.image())
                text(im, (self.X0 + 70, y - 34), f"{self.median:.1f}%", 40, (255, 226, 120), int(255 * mk))
        else:
            mk = 1 - prog(t, self.lift - .1, self.lift + .3)
            if mk > 0 and self.med_i is not None:
                x, y = self.XY(self.med_i)
                glow(im, "ell", (x - 46, y - 46, x + 46, y + 46), (255, 226, 120), 190 * mk, 14)
                text(im, (self.X0 + 70, y - 34), f"{self.median:.1f}%", 40, (255, 226, 120), int(255 * mk))
            pen = Pen()
            for i in range(len(self.dots)):
                x, y = self.XY(i)
                st = self.lift + (i % 7) * .08 + (i // 7) * .05
                f = ease(prog(t, st, st + 1.4))
                solid = 1 - prog(t, st - .05, st + .25)
                if solid > 0:
                    pen.ell(x, y, 21, fill=GOLD, a=int(255 * solid))
                gx, gy = x + 340 * f, y - 120 * f - 10 * math.sin(t * 2 + i)
                ga = int(255 * (1 - .55 * f))
                if f > 0:
                    dashed_ring(pen, gx, gy, 21, GOLD, 3, ga)
                    if i % 3 == 0:
                        dashed(pen, (x, y), (gx, gy), mix(GOLD, (0, 0, 0), .3), 1.5, int(120 * (1 - f)), 8, 8)
            im.alpha_composite(pen.image())
        return finish_cam(im, self.word, t, self.d, self.src)


# ----------------------------------------------------------------------------- payment_meter
def mailbox(pen, x, base, t, open_k, col=(52, 70, 104), a=255):
    """US kerbside mailbox on a post; returns the mouth point (x, y)."""
    pen.rect(x - 14, base - 260, x + 14, base, fill=(90, 70, 52), a=a)
    bx0, bx1, by0, by1 = x - 150, x + 150, base - 400, base - 260
    pen.rect(bx0, by0 + 50, bx1, by1, fill=col, a=a)
    pen.ell(x, by0 + 50, 150, 50, fill=mix(col, (255, 255, 255), .12), a=a)
    pen.rect(bx0, by0 + 50, bx1, by0 + 62, fill=mix(col, (255, 255, 255), .2), a=a)
    if open_k < .5:
        pen.ell(bx1, (by0 + 50 + by1) / 2 - 10, 16, 80, fill=mix(col, (0, 0, 0), .3), a=a)
    fa = math.radians(95 * open_k)                                      # front door hinges at the bottom and folds out
    pen.line([(bx1 + 6, by1), (bx1 + 6 + 120 * math.sin(fa), by1 - 120 * math.cos(fa))], mix(col, (0, 0, 0), .3), 16, a)
    fx, fy = bx0 + 70, by0 + 120                                        # red flag up
    pen.line([(fx, fy), (fx, fy - 120)], RED, 8, a)
    pen.rect(fx, fy - 120, fx + 52, fy - 88, fill=RED, a=a)
    return bx1, by0 + 110


def bill_paper(w=520, h=330, warm=False):
    lay = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    p = Pen(w, h)
    p.rect(0, 0, w, h, fill=(246, 240, 226) if warm else (232, 234, 238))
    p.rect(0, 0, w, 54, fill=(214, 170, 90) if warm else mix(TEAL, (0, 0, 0), .2))
    house(p, 50, 46, 44, col=(250, 250, 250))
    for i in range(3):
        p.rect(30, 80 + i * 24, 230, 90 + i * 24, fill=(170, 172, 180))
    p.rect(30, h - 40, w - 30, h - 36, fill=(190, 190, 196))
    lay.alpha_composite(p.image())
    return lay


class PaymentMeter(Kind):
    def __init__(self, scene, spec):
        super().__init__(scene, spec)
        p = self.p
        self.mode = _mode("payment_meter", p)
        self.at = float(p.get("at", 0))
        self.word = str(scene.sc.get("cam", "push"))
        self.target = round(float(p.get("amount", 2701.63)))
        if self.mode == "dollars":
            self.ev(self.at, "m_pan")
            for i in range(4):
                self.ev(self.at + .4 + i * .6, "m_draw")
            self.ev(self.at + 1.2, "m_ping")
            return
        self.amount = float(p.get("amount", 2701.63))
        self.slide = self.at + float(p.get("slide_at", .3))
        self.interest = p.get("interest")
        self.principal = p.get("principal")
        self.ev(self.slide, "m_pan")
        self.ev(self.slide + 1.45, "m_ping")
        if self.mode == "bill" and self.interest is not None:
            self.split = self.slide + 1.9
            self.ev(self.split, "m_draw")
            self.ev(self.split + .7, "m_thud")

    def frame(self, t):
        return self.frame_dollars(t) if self.mode == "dollars" else self.frame_bill(t)

    def frame_dollars(self, t):
        im = counter_bg()
        lamp(im, 700 + 8 * math.sin(t * 1.4), t)
        # gold $ odometer on the wall counts up to this month's bill (rounded), drums roll
        k_in = ease(prog(t, self.at - .2, self.at + .4))
        ox, oy = 980, 170
        pen = Pen()
        pen.rect(ox, oy, ox + 640, oy + 230, fill=(14, 18, 26), a=int(240 * k_in))
        pen.rect(ox, oy, ox + 640, oy + 230, outline=GOLD, width=4, a=int(255 * k_in))
        im.alpha_composite(pen.image())
        text(im, (ox + 70, oy + 115), "$", 150, GOLD, int(255 * k_in))
        val = self.target * ease(prog(t, self.at + .2, max(self.d - .5, self.at + 1.0)))
        for j in range(4):
            x = ox + 150 + j * 118
            place = 10 ** (3 - j)                                       # odometer: a drum only rolls while the lower ones wrap
            dg = int(val // place) % 10
            fr = val - math.floor(val) if j == 3 else min(max((val % place) - (place - 1), 0.0), 1.0)
            if val >= self.target - 1e-6:
                dg, fr = int(self.target // place) % 10, 0.0
            lay = Image.new("RGBA", (104, 210), (0, 0, 0, 0))
            p2 = Pen(104, 210)
            p2.rect(0, 0, 104, 210, fill=(30, 34, 44))
            lay.alpha_composite(p2.image())
            text(lay, (52, 105 - fr * 160), str(dg), 140, mix(GOLD, WHITE, .2))
            text(lay, (52, 105 + 160 - fr * 160), str((dg + 1) % 10), 140, mix(GOLD, WHITE, .2))
            sh = np.zeros((210, 104), np.float32)                           # drum curvature: darken top + bottom
            yy = np.abs(np.linspace(-1, 1, 210))[:, None]
            sh[:] = np.clip((yy - .45) / .55, 0, 1) * 235
            dark = Image.new("RGBA", (104, 210), (8, 10, 14, 0))
            dark.putalpha(Image.fromarray(sh.astype(np.uint8)))
            lay.alpha_composite(dark)
            lay.putalpha(lay.getchannel("A").point(lambda v: int(v * k_in)))
            im.alpha_composite(lay, (x, oy + 10))
        text(im, (ox + 150 + 111, oy + 196), ",", 80, mix(GOLD, WHITE, .2), int(255 * k_in))
        gl = _layer()
        ImageDraw.Draw(gl).rectangle((ox, oy, ox + 640, oy + 230), outline=GOLD + (int(90 + 50 * math.sin(t * 6)),), width=14)
        soft(im, gl, 14)
        # bill stack riffling on the desk
        cx, base = 690, 830
        pen = Pen()
        pen.ell(cx + 20, base + 40, 300, 40, fill=(0, 0, 0), a=110)
        im.alpha_composite(pen.image())
        pen = Pen()
        for i in range(14):
            y = base - i * 7
            pen.poly([(cx - 260, y), (cx + 230, y), (cx + 290, y - 46), (cx - 200, y - 46)], mix(GREEN_BILL, (0, 0, 0), .25 - i * .012))
            pen.line([(cx - 260, y), (cx + 230, y)], (200, 220, 190), 1.5)
        top = base - 14 * 7
        pen.poly([(cx - 260, top), (cx + 230, top), (cx + 290, top - 46), (cx - 200, top - 46)], GREEN_BILL)
        pen.ell(cx + 15, top - 23, 60, 18, outline=(200, 224, 190), width=3)
        im.alpha_composite(pen.image())
        for j in range(5):                                              # sheets flick up from the back edge and fall
            ph = (t * 2.6 + j / 5) % 1
            ang = math.sin(ph * math.pi) * 1.45
            pen = Pen()
            hb = 46 * math.cos(ang)
            lift = 230 * math.sin(ang)
            y0 = top - 3
            pen.poly([(cx - 260, y0), (cx + 230, y0), (cx + 290 - 30 * math.sin(ang), y0 - hb - lift),
                      (cx - 200 - 30 * math.sin(ang), y0 - hb - lift)], mix(GREEN_BILL, WHITE, .15 + .2 * math.sin(ang)))
            pen.line([(cx + 290 - 30 * math.sin(ang), y0 - hb - lift), (cx - 200 - 30 * math.sin(ang), y0 - hb - lift)],
                     (230, 244, 220), 3)
            pen.line([(cx - 260, y0), (cx - 200 - 30 * math.sin(ang), y0 - hb - lift)], (50, 80, 56), 3)
            pen.ell(cx + 15 - 15 * math.sin(ang), y0 - (hb + lift) / 2, 50, 12 + 10 * math.cos(ang), outline=(200, 224, 190), width=2)
            im.alpha_composite(pen.image())
        return finish_cam(im, self.word, t, self.d, self.src)

    def frame_bill(self, t):
        warm = self.mode == "bill_ago"
        if warm:                                                        # lighter, warmer year-ago daylight
            key = "rd3_warm"
            if key not in _C:
                yy = np.linspace(0, 1, H, dtype=np.float32)[:, None, None]
                arr = np.array((150, 124, 96), np.float32) * (1 - yy) + np.array((84, 70, 62), np.float32) * yy
                b = Image.fromarray(np.broadcast_to(arr, (H, W, 3)).astype(np.uint8)).convert("RGBA")
                b = Image.blend(b, backdrop(), .18)
                b.alpha_composite(stage_pool(W * .4, H * .4, 1100, 600, 120, (255, 214, 150)))
                _C[key] = b
            im = _C[key].copy()
        else:
            im = lit_rd(cx=W * .4, cy=H * .44, a=180, col=(34, 98, 112))
            drift_grid(im, t, a=18)
        pen = Pen()                                                     # a home behind the fence
        hc = (196, 170, 140) if warm else (44, 56, 74)
        pen.rect(1380, 430, 1860, 760, fill=hc)
        pen.poly([(1340, 440), (1620, 250), (1900, 440)], mix(hc, (0, 0, 0), .35))
        for wx in (1440, 1560, 1700):
            lit = .85 + .15 * math.sin(t * 2 + wx)
            pen.rect(wx, 500, wx + 80, 590, fill=mix((255, 214, 120), (170, 200, 220) if warm else hc, .3 if not warm else .6) if lit else hc)
        pen.rect(1780, 560, 1840, 760, fill=mix(hc, (0, 0, 0), .45))
        im.alpha_composite(pen.image())
        pen = Pen()                                                     # ground strip + soft fence line
        pen.rect(0, 860, W, H, fill=(64, 80, 58) if warm else (22, 32, 40))
        for i in range(0, W, 70):
            pen.rect(i, 700, i + 14, 860, fill=(200, 190, 170) if warm else (40, 54, 66), a=150)
        pen.rect(0, 720, W, 734, fill=(200, 190, 170) if warm else (40, 54, 66), a=150)
        im.alpha_composite(pen.image())
        ok = ease(prog(t, self.slide - .35, self.slide))
        pen = Pen()
        mx, my = mailbox(pen, 300, 900, t, ok, col=(150, 96, 70) if warm else (52, 70, 104))
        im.alpha_composite(pen.image())
        f = ease(prog(t, self.slide, self.slide + .6))
        if f > 0:
            sc = lerp(.35, 1.0, f)
            lay = bill_paper(warm=warm)
            ang = lerp(-25, -3, f) + 1.5 * math.sin(t * 1.3)
            lay = lay.rotate(ang, resample=Image.BICUBIC, expand=True)
            lay = lay.resize((max(int(lay.width * sc), 1), max(int(lay.height * sc), 1)))
            bx, by = lerp(mx - 60, 790, f), lerp(my - 40, 330, f)
            if 0 < t - self.slide - 1.45 < .6:
                glow(im, "rect", (bx - 300, by - 200, bx + 300, by + 200), (255, 220, 140) if warm else TEAL_L,
                     150 * (1 - (t - self.slide - 1.45) / .6), 34)
            sh = Image.new("RGBA", lay.size, (0, 0, 0, 0))
            sh.putalpha(lay.getchannel("A").point(lambda v: v // 3))
            im.alpha_composite(sh, (int(bx - lay.width / 2) + 16, int(by - lay.height / 2) + 20))
            im.alpha_composite(lay, (int(bx - lay.width / 2), int(by - lay.height / 2)))
            ck = prog(t, self.slide + .45, self.slide + 1.45)
            if ck > 0:
                val = self.amount * ease(ck)
                s = f"${round(val):,}"
                if 0 < ck < 1:
                    s = f"${int(val):,}"
                text(im, (bx + 120 * sc, by + 60 * sc), s, int(96 * sc), (30, 34, 44) if warm else mix(TEAL, (0, 0, 0), .45), 255)
        if self.mode == "bill" and self.interest is not None:
            sk = ease(prog(t, self.split, self.split + .7))
            if sk > 0:
                x0, x1, y0, y1 = 520, 1290, 590, 666
                tot = float(self.interest) + float(self.principal)
                xi = x0 + (x1 - x0) * float(self.interest) / tot
                gap = 18 * sk
                pen = Pen()
                pen.rect(x0, y0, lerp(x0, xi, min(1, sk * 1.2)), y1, fill=RED)
                pen.rect(x0, y0, lerp(x0, xi, min(1, sk * 1.2)), y0 + 12, fill=mix(RED, WHITE, .3))
                if sk > .4:
                    pk = prog(sk, .4, 1)
                    pen.rect(xi + gap, y0, xi + gap + (x1 - xi) * pk, y1, fill=TEAL)
                    pen.rect(xi + gap, y0, xi + gap + (x1 - xi) * pk, y0 + 12, fill=TEAL_L)
                im.alpha_composite(pen.image())
                la = int(255 * prog(t, self.split + .5, self.split + .8))
                text(im, ((x0 + xi) / 2, (y0 + y1) / 2 + 2), f"% ${round(float(self.interest)):,}", 44, WHITE, la)
                pen = Pen()
                house(pen, xi + gap + (x1 - xi) / 2, y0 - 16, 46, col=TEAL_L, a=la)
                im.alpha_composite(pen.image())
                text(im, (xi + gap + (x1 - xi) / 2, y1 + 34), f"${round(float(self.principal)):,}", 34, TEAL_L, la)
        return finish_cam(im, self.word, t, self.d, self.src)


# ----------------------------------------------------------------------------- outro
def bell(pen, x, y, s, ang, col=GOLD, a=255):
    """bell hanging from (x, y), swung by ang radians; clapper lags."""
    def R(u, v):
        return (x + u * math.cos(ang) - v * math.sin(ang), y + u * math.sin(ang) + v * math.cos(ang))
    pts = [R(-.12 * s, .05 * s), R(.12 * s, .05 * s), R(.3 * s, .55 * s), R(.42 * s, .8 * s), R(-.42 * s, .8 * s),
           R(-.3 * s, .55 * s)]
    pen.ell(x, y - .02 * s, .08 * s, fill=mix(col, (0, 0, 0), .2), a=a)
    pen.poly(pts, col, a)
    pen.poly([R(-.12 * s, .1 * s), R(-.04 * s, .1 * s), R(-.2 * s, .72 * s), R(-.3 * s, .72 * s)], mix(col, WHITE, .4), a)
    pen.poly([R(-.46 * s, .78 * s), R(.46 * s, .78 * s), R(.46 * s, .86 * s), R(-.46 * s, .86 * s)], mix(col, (0, 0, 0), .25), a)
    cx, cy = R(-math.sin(ang * .6) * .1 * s, .92 * s)
    pen.ell(cx, cy, .09 * s, fill=mix(col, (0, 0, 0), .35), a=a)


class Outro(Kind):
    def __init__(self, scene, spec):
        super().__init__(scene, spec)
        p = self.p
        self.at = float(p.get("at", 0))
        self.ring = self.at + float(p.get("ring_at", .4))
        self.word = str(scene.sc.get("cam", "pull"))
        self.ev(self.at, "m_pan")
        self.ev(self.at + .45, "m_thud")
        self.ev(self.ring + .3, "m_ping")
        self.ev(self.ring + 1.1, "m_ping")

    def frame(self, t):
        im = counter_bg()
        lx = 700 + 8 * math.sin(t * 1.4)
        lamp(im, lx, t)
        cx, cy = 680, 600
        # teal rings pulse out from the mark
        for j in range(3):
            ph = ((t - self.ring) * .9 - j / 3) % 1 if t > self.ring else -1
            if ph >= 0:
                pen = Pen()
                pen.ell(cx, cy, 120 + 420 * ph, 40 + 140 * ph, outline=TEAL_L, width=6, a=int(200 * (1 - ph)))
                im.alpha_composite(pen.image())
        f = prog(t, self.at, self.at + .45)
        y = lerp(-200, cy, ease(f) if f < 1 else 1)
        sq = math.exp(-(t - self.at - .45) * 6) * math.sin((t - self.at - .45) * 20) * .12 if t > self.at + .45 else 0
        lay = Image.new("RGBA", (440, 440), (0, 0, 0, 0))
        text(lay, (232, 232), "%", 360, (6, 20, 22))
        text(lay, (220, 220), "%", 360, TEAL)
        lay = lay.resize((max(int(440 * (1 + sq)), 1), max(int(440 * (1 - sq)), 1)))
        pen = Pen()
        pen.ell(cx + 20, cy + 175, 210 * (.4 + .6 * ease(f)), 34, fill=(0, 0, 0), a=120)
        im.alpha_composite(pen.image())
        glow(im, "ell", (cx - 260, y - 260, cx + 260, y + 220), TEAL, (70 + 40 * math.sin(t * 4)) * ease(f), 40)
        im.alpha_composite(lay, (int(cx - lay.width / 2), int(y - lay.height / 2 - 20)))
        # bell rings
        bk = ease(prog(t, self.at + .1, self.at + .4))
        sw = 0.0
        if t > self.ring:
            sw = .3 * math.sin((t - self.ring) * 12) * math.exp(-(t - self.ring) * 1.1)
        pen = Pen()
        bx, by = 1080, 230
        pen.line([(bx, 150), (bx, by)], (120, 130, 140), 4, int(255 * bk))
        bell(pen, bx, by, 240, sw, a=int(255 * bk))
        im.alpha_composite(pen.image())
        if t > self.ring:
            for s in (-1, 1):                                           # ring lines
                k = (t - self.ring) * 2 % 1
                pen = Pen()
                for j in range(3):
                    r = 150 + j * 34 + 30 * k
                    pen.arc(bx, by + 110, r, 270 + s * 40 - 18, 270 + s * 40 + 18, GOLD, 5, int(220 * (1 - k)))
                im.alpha_composite(pen.image())
            if t - self.ring < .5:
                glow(im, "ell", (bx - 160, by + 20, bx + 160, by + 260), GOLD, 60 * (1 - (t - self.ring) / .5), 30)
        return finish_cam(im, self.word, t, self.d, self.src)
