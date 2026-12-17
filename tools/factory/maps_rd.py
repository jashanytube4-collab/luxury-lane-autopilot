"""Rate Desk full-frame kinds (fed-hike-mortgage-down pilot, 2026-12-18, Opus director).
House look of maps_bb / maps_bb2 (navy gradient + map noise, Montserrat / Anton, flat modern figures) with Rate Desk TEAL
(18, 165, 148) as the highlight, Fed GOLD and RED for cost / up. Every kind is lit and moving from frame one, keeps the
bottom-right ~30% x 34% (presenter window) free of key content, prints no word that repeats the narration (units, dates,
sources only) and emits SFX events (m_draw / m_ping / m_thud / m_pan). Unknown modes raise.

  rate_rail:    {mode up|range, name, from [lo,hi], to [lo,hi], at, jump_at|band_at, scale [lo,hi], color}  tall % rail;
                up = the block jumps one notch, a gold arrow punches up through the top, flash + small shake.
                range = the whole scale, the band glides into place, both edges glow with their numbers.
  rate_split:   {left {name, from, to, color, dir, at}, right {.., icon house}, chips [{text, side}]}  two rails split by a
                glowing divider; the right block (house on top) drops a notch at right.at, readout digits flip.
  rate_board:   {rows [[date, value]], hi, at, flip_at, ghost_up_at, src}  split-flap board; ghost red up arrow is crossed
                out; row hi flaps and lands glowing teal with a down tick.
  fed_dial:     {at, turn_at, from, to}  marble facade silhouette, giant gold dial, a hand turns it one click.
  home_letter:  {mode puzzled|relief, people 2, rate_from, rate_to, at, q_at|drop_at}  couple at a kitchen table at night.
  home_tv:      {people 3, at, screen rates_up, glow red}  family on a sofa from behind, TV news graphic with a red up arrow.
  mystery:      {at, reveal_at, walkers, pulse_every, value}  sealed frosted card in a dark street, walkers on phones.
  mystery_path: {stations [bank, bond, scale, ruler], at, dot_dur, end card}  dotted path, stations light as a dot passes.
  fed_ext:      {at, walkers, time dawn}  white marble Fed at dawn, flag, trees, figures climbing the steps.
  fed_table:    {seats 12, at, seat_every, lamp}  top-down oval table, figures take their seats, folders land, slow rotate.
  fed_vote:     {n 12, yes 12, at, tick_every, tally}  twelve behind the table, gold ticks in turn, seg7 tally, gavel.
  rate_quarter: {from, to, at, lift_at}  magnifier over the rail; a whole point bar cut in four, one slice lifts onto the block.
  rate_steps:   {steps [[label, lo, hi]], at, climb_at, count}  isometric staircase, a gold cube climbs, climb counter chip.
  trio (palette ratedesk / items credit_card|car_key|house): maps_bb.Trio with teal glass and per-item marks up|down|None.
"""
import math

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from .maps_bb import (RED, SEG, SKIN, WHITE, Trio, _C, _layer, arrow, cam_of, cam_xform, partial, person, ring, seg7, soft)
from .maps_bb2 import glow, text, tick
from .maps_ff import GOLD, H, W, Kind, backdrop, footer, stage_pool
from .maps_stage import Pen
from .tech import ease, mix, out_back, prog

TEAL = (18, 165, 148)
TEAL_L = (90, 225, 205)
NAVY_P = (28, 42, 64)
STEEL2 = (150, 156, 166)
RD_KINDS = ("rate_rail", "rate_split", "rate_board", "fed_dial", "home_letter", "home_tv", "mystery", "mystery_path",
            "fed_ext", "fed_table", "fed_vote", "rate_quarter", "rate_steps")
MODES = {"rate_rail": ("up", "range"), "home_letter": ("puzzled", "relief")}
DEFAULT = {"rate_rail": "up", "home_letter": "puzzled"}
RD_TRIO_ITEMS = ("credit_card", "car_key", "house")
STATIONS = ("bank", "bond", "scale", "ruler")
COLS = {"gold": GOLD, "teal": TEAL, "red": RED}
HAIR = ((40, 28, 22), (22, 18, 16), (92, 58, 34), (150, 150, 156), (205, 205, 210))
SUITS = ((34, 40, 54), (44, 48, 60), (52, 46, 44), (30, 36, 48), (60, 64, 74))


def supported(k, p):
    if k not in RD_KINDS:
        return False
    if k in MODES and str(p.get("mode", DEFAULT[k])) not in MODES[k]:
        return False
    if k == "mystery_path":
        return all(str(s) in STATIONS for s in (p.get("stations") or STATIONS))
    return True


def make(scene, k):
    p = scene.sc[k]
    if not supported(k, p):
        raise ValueError(f"maps_rd: unsupported {k} spec {p!r}")
    return {"rate_rail": RateRail, "rate_split": RateSplit, "rate_board": RateBoard, "fed_dial": FedDial,
            "home_letter": HomeLetter, "home_tv": HomeTV, "mystery": Mystery, "mystery_path": MysteryPath, "fed_ext": FedExt,
            "fed_table": FedTable, "fed_vote": FedVote, "rate_quarter": RateQuarter, "rate_steps": RateSteps}[k](scene, p)


def lerp(a, b, k):
    return a + (b - a) * k


def col_of(name, default=GOLD):
    return COLS.get(str(name or ""), default)


def fmt(v, nd=2):
    return f"{float(v):.{nd}f}"


def lit_rd(cx=W * .45, cy=H * .42, a=150, col=(30, 96, 104)):
    """navy backdrop + a soft teal light pool (keeps YAVG above the grade floor)."""
    key = ("rd_bg", int(cx), int(cy), a, col)
    if key not in _C:
        im = backdrop().copy()
        im.alpha_composite(stage_pool(cx, cy, 1150, 650, a, col))
        _C[key] = im
    return _C[key].copy()


def drift_grid(im, t, col=TEAL, a=26, step=90):
    """faint background grid that slowly drifts (the frame is never still)."""
    pen = Pen()
    off = (t * 14) % step
    for x in np.arange(-step, W + step, step):
        pen.line([(x + off, 0), (x + off, H)], col, 1.2, a)
    for y in np.arange(-step, H + step, step):
        pen.line([(0, y + off * .5), (W, y + off * .5)], col, 1.2, a)
    im.alpha_composite(pen.image())


def motes(pen, t, n=26, seed=4, box=(0, 0, W, H), col=TEAL_L, a=70):
    rng = np.random.default_rng(seed)
    xs, ys, sp, rr = rng.uniform(0, 1, n), rng.uniform(0, 1, n), rng.uniform(8, 26, n), rng.uniform(1.5, 3.5, n)
    for x, y, s, r in zip(xs, ys, sp, rr):
        yy = (y - t * s / (box[3] - box[1])) % 1
        pen.ell(box[0] + x * (box[2] - box[0]) + 8 * math.sin(t + x * 9), box[1] + yy * (box[3] - box[1]), r, fill=col,
                a=int(a * (.5 + .5 * math.sin(t * 2 + y * 7))))


def chip(im, xy, s, size=26, col=TEAL, fg=WHITE, a=255, anchor="m"):
    """small label chip (dates / names / units only), centred on xy by default."""
    from .maps import pill
    if a < 8:
        return
    pill(im, xy, s, size, fill=tuple(int(v) for v in mix(col, (0, 0, 0), .35)) + (220,), under=tuple(int(v) for v in col), fg=fg,
         anchor=anchor, alpha=a / 255)


def updown(pen, x, y, s, col, up=True, a=255):
    """solid arrow head + stem (up or down)."""
    d = -1 if up else 1
    pen.poly([(x, y + d * s), (x - s * .8, y), (x - s * .3, y), (x - s * .3, y - d * s * .9), (x + s * .3, y - d * s * .9),
              (x + s * .3, y), (x + s * .8, y)], col, a)


def house(pen, x, y, s, col=TEAL, a=255, lit=1.0):
    """flat house standing on (x, y): walls, roof, door, one lit window."""
    w, h = 1.0 * s, .62 * s
    pen.rect(x - w / 2, y - h, x + w / 2, y, fill=mix(col, (255, 255, 255), .12), a=a)
    pen.poly([(x - w * .62, y - h + 2), (x, y - h - .52 * s), (x + w * .62, y - h + 2)], mix(col, (0, 0, 0), .38), a)
    pen.rect(x + w * .14, y - h - .4 * s, x + w * .28, y - h - .12 * s, fill=mix(col, (0, 0, 0), .5), a=a)   # chimney
    pen.rect(x - w * .1, y - h * .55, x + w * .1, y, fill=mix(col, (0, 0, 0), .45), a=a)
    pen.rect(x - w * .38, y - h * .7, x - w * .18, y - h * .42, fill=mix((255, 214, 120), col, 1 - lit), a=a)
    pen.rect(x + w * .2, y - h * .7, x + w * .4, y - h * .42, fill=mix((255, 214, 120), col, 1 - lit * .6), a=a)


def hair(pen, x, fy, h, t, style, col, k=0.0, back=False):
    """hair for maps_bb.person (same head maths). back=True draws the part behind the head (long hair)."""
    bob = math.sin(t * 2.3 + k) * h * .004
    r = .085 * h
    hy = fy - h + r + bob
    if back:
        if style == "long":
            pen.ell(x, hy + r * .5, r * 1.18, r * 1.55, fill=col)
            pen.rect(x - r * 1.18, hy + r * .5, x + r * 1.18, hy + r * 1.9, fill=col)
        elif style == "bun":
            pen.ell(x, hy - r * 1.05, r * .45, fill=col)
        return
    if style == "bald":
        pen.arc(x, hy + r * .1, r * 1.02, 160, 200, col, r * .2)
        pen.arc(x, hy + r * .1, r * 1.02, 340, 380, col, r * .2)
        return
    cap = ring(x, hy - r * .1, r * 1.04, r * 1.0, 30, 185, 355)
    pen.poly(cap + [(x + r * .9, hy - r * .25), (x + r * .3, hy - r * .55), (x - r * .4, hy - r * .5), (x - r * .95, hy - r * .2)], col)
    if style in ("long", "bun"):
        pen.poly([(x - r * 1.06, hy - r * .2), (x - r * .72, hy - r * .55), (x - r * .78, hy + r * .55), (x - r * 1.1, hy + r * .7)], col)
        pen.poly([(x + r * 1.06, hy - r * .2), (x + r * .72, hy - r * .55), (x + r * .78, hy + r * .55), (x + r * 1.1, hy + r * .7)], col)


def finish_cam(im, word, t, d, src="", shake=0.0):
    k, dx = cam_of(word, t, d)
    dy = 0.0
    if shake > 0:
        dx += 9 * shake * math.sin(t * 61)
        dy += 7 * shake * math.cos(t * 53)
    im = cam_xform(im, k + .012 * shake, dx, dy)
    footer(im, src)
    return im


# ----------------------------------------------------------------------------- rails
class _RailMixin:
    def rail(self, im, pen, x, y0, y1, lo, hi, major=1.0, minor=.25, a=255, w=86, nd=0, glow_=0.0):
        """vertical % rail between y0 (top=hi) and y1 (bottom=lo): returns value->y."""
        def Y(v):
            return y1 - (float(v) - lo) / (hi - lo) * (y1 - y0)
        pen.rect(x - w / 2, y0 - 10, x + w / 2, y1 + 10, fill=(16, 26, 40), a=int(a * .92))
        pen.rect(x - w / 2, y0 - 10, x + w / 2, y1 + 10, outline=mix(TEAL, (0, 0, 0), .2), width=2.5, a=a)
        v = math.ceil(lo / minor) * minor
        labels = []
        while v <= hi + 1e-6:
            yy = Y(v)
            big = abs(v / major - round(v / major)) < 1e-6
            pen.line([(x - w / 2, yy), (x - w / 2 + (34 if big else 16), yy)], (170, 200, 210) if big else (90, 120, 136), 3 if big else 1.6, a)
            pen.line([(x + w / 2 - (34 if big else 16), yy), (x + w / 2, yy)], (170, 200, 210) if big else (90, 120, 136), 3 if big else 1.6, a)
            if big:
                labels.append((yy, v))
            v += minor
        if glow_ > 0:
            gl = _layer()
            ImageDraw.Draw(gl).rectangle((x - w / 2 - 14, y0 - 20, x + w / 2 + 14, y1 + 20), outline=TEAL + (int(120 * glow_),), width=10)
            soft(im, gl, 14)
        return Y, labels

    def labels(self, im, x, labels, w=86, a=255, nd=0, size=40):
        for yy, v in labels:
            text(im, (x - w / 2 - 22, yy), f"{v:.{nd}f}%", size, (200, 214, 224), a, anchor="rm")

    def block(self, im, pen, x, ya, yb, col, w=86, a=255, glow_a=150):
        top, bot = min(ya, yb), max(ya, yb)
        gl = _layer()
        ImageDraw.Draw(gl).rectangle((x - w / 2 - 6, top - 6, x + w / 2 + 6, bot + 6), fill=col + (int(glow_a * a / 255),))
        soft(im, gl, 18)
        pen.rect(x - w / 2 + 6, top, x + w / 2 - 6, bot, fill=col, a=a)
        pen.rect(x - w / 2 + 6, top, x + w / 2 - 6, top + max(4, (bot - top) * .22), fill=mix(col, (255, 255, 255), .35), a=a)


class RateRail(Kind, _RailMixin):
    def __init__(self, scene, spec):
        super().__init__(scene, spec)
        p = self.p
        self.mode = str(p.get("mode", "up"))
        self.name = str(p.get("name", ""))
        self.fr = [float(v) for v in (p.get("from") or [3.75, 4.0])]
        self.to = [float(v) for v in (p.get("to") or [4.0, 4.25])]
        self.at = float(p.get("at", 0))
        self.col = col_of(p.get("color", "gold"))
        if self.mode == "up":
            self.jump = self.at + float(p.get("jump_at", .15))
            self.scale = [float(v) for v in (p.get("scale") or [math.floor(self.fr[0] - 1), math.ceil(self.to[1] + 1)])]
            self.ev(self.jump, "m_thud")
            self.ev(self.jump + .12, "m_ping")
        else:
            self.jump = self.at + float(p.get("band_at", .4))
            self.scale = [float(v) for v in (p.get("scale") or [0, 8])]
            self.ev(self.at, "m_draw")
            self.ev(self.jump, "m_pan")
            self.ev(self.jump + .9, "m_ping")
        self.word = str(scene.sc.get("cam", "push"))

    def frame(self, t):
        up = self.mode == "up"
        im = lit_rd(cx=W * .42, cy=H * .45, a=150 if up else 215, col=(30, 96, 104) if up else (40, 118, 124))
        drift_grid(im, t, a=26 if up else 34)
        lo, hi = self.scale
        x = 800 if up else 760
        y0, y1 = (230, 960) if up else (150, 960)
        k_in = ease(prog(t, self.at - .2, self.at + .35))
        pen = Pen()
        motes(pen, t)
        im.alpha_composite(pen.image())
        pen = Pen()
        major = 1.0
        minor = .25 if (hi - lo) <= 5 else .5
        Y, labs = self.rail(im, pen, x, y0 - (1 - k_in) * 60, y1, lo, hi, major, minor, w=110 if up else 96,
                            glow_=.6 + .4 * math.sin(t * 3))
        if up:
            f = out_back(prog(t, self.jump, self.jump + .45))
            lo_v = self.fr[0] + (self.to[0] - self.fr[0]) * f
            hi_v = self.fr[1] + (self.to[1] - self.fr[1]) * f
            self.block(im, pen, x, Y(lo_v), Y(hi_v), self.col, w=110)
            # ghost of the old position
            if f > 0:
                pen.rect(x - 49, Y(self.fr[1]), x + 49, Y(self.fr[0]), outline=mix(self.col, (0, 0, 0), .2), width=2,
                         a=int(160 * (1 - prog(t, self.jump + .5, self.jump + 1.6))))
            # arrow punching up through the top
            pa = prog(t, self.jump, self.jump + .5)
            if pa > 0:
                ty = Y(hi_v) - 20
                arrow(pen, [(x, ty), (x, lerp(ty, 40, ease(pa)))], self.col, 16, 1.0, int(255 * (1 - prog(t, self.jump + 1.4, self.jump + 2.2) * .6)))
        else:
            f = ease(prog(t, self.jump, self.jump + .9))
            lo_v = self.fr[0] + (self.to[0] - self.fr[0]) * f
            hi_v = self.fr[1] + (self.to[1] - self.fr[1]) * f
            yA, yB = Y(lo_v), Y(hi_v)
            yA, yB = max(yA, yB + 14), yB                                 # thin band still reads at 0-8 scale
            self.block(im, pen, x, yA, yB, self.col, w=96)
            edge = prog(t, self.jump + .7, self.jump + 1.0)
            if edge > 0:
                for yy in (yA, yB):
                    pen.line([(x - 70, yy), (x + 260, yy)], self.col, 3, int(230 * edge))
        im.alpha_composite(pen.image())
        self._beam(im, t, x, Y, up)
        self.labels(im, x, labs, w=110 if up else 96, a=int(255 * k_in), size=44 if up else 36)
        if up:
            # flash on the jump
            fl = 1 - prog(t, self.jump, self.jump + .35)
            if 0 < fl < 1:
                gl = _layer()
                ImageDraw.Draw(gl).ellipse((x - 330, Y(self.to[1]) - 280, x + 330, Y(self.to[1]) + 160), fill=self.col + (int(170 * fl),))
                soft(im, gl, 40)
            rd = prog(t, self.jump + .2, self.jump + .6)
            if rd > 0:
                val = f"{fmt(self.to[0])}-{fmt(self.to[1])}%"
                text(im, (x + 90, Y(self.to[1]) - 40), val, 46, mix(self.col, WHITE, .25), int(255 * rd), anchor="lm")
        else:
            edge = prog(t, self.jump + .7, self.jump + 1.0)
            if edge > 0:
                yA, yB = Y(self.to[0]), Y(self.to[1])
                text(im, (x + 270, yB - 22), fmt(self.to[1]), 38, mix(self.col, WHITE, .3), int(255 * edge), anchor="lm")
                text(im, (x + 270, yA + 22), fmt(self.to[0]), 38, mix(self.col, WHITE, .3), int(255 * edge), anchor="lm")
                glow(im, "line", [(x - 60, yB), (x + 250, yB)], self.col, 120 * edge * (.6 + .4 * math.sin(t * 6)), 10, 12)
                glow(im, "line", [(x - 60, yA), (x + 250, yA)], self.col, 120 * edge * (.6 + .4 * math.sin(t * 6 + 1)), 10, 12)
        if self.name:
            chip(im, (x, y0 - 80 if up else 70), self.name, 26, mix(self.col, NAVY_P, .3), a=int(255 * k_in))
        shake = (1 - prog(t, self.jump, self.jump + .3)) if up and t >= self.jump else 0.0
        word = "tilt" if up and self.word in ("push", "tilt") else self.word
        if word == "tilt":                                              # tilt up the rail: start low, rise
            e = ease(min(t / max(self.d, .1), 1))
            k, dy = 1.12 - .04 * e, 70 - 120 * e
            im = cam_xform(im, k + .015 * shake, 9 * shake * math.sin(t * 61), dy + 6 * shake * math.cos(t * 53))
            footer(im, self.src)
            return im
        return finish_cam(im, word, t, self.d, self.src, shake)


def _beam_impl(self, im, t, x, Y, up):
    """a level beam sweeps right from the new band across the frame; the old level stays as a dim dashed ghost line."""
    f = ease(prog(t, self.jump + .15, self.jump + .75))
    if f <= 0:
        return
    pen = Pen()
    y_new = (Y(self.to[0]) + Y(self.to[1])) / 2
    y_old = (Y(self.fr[0]) + Y(self.fr[1])) / 2
    x0, x1 = x + 70, x + 70 + (1700 - x) * f
    for xx in np.arange(x0, x1, 46):
        pen.line([(xx, y_old), (min(xx + 24, x1), y_old)], (150, 160, 170), 3, 150)
    pen.line([(x0, y_new), (x1, y_new)], self.col, 5, 230)
    for i in range(6):                                                  # sparks running along the beam
        u = ((t * .8 + i / 6) % 1)
        pen.ell(x0 + (x1 - x0) * u, y_new, 6, fill=mix(self.col, WHITE, .5), a=int(200 * f))
    im.alpha_composite(pen.image())
    glow(im, "line", [(x0, y_new), (x1, y_new)], self.col, 110 * f, 14, 18)
    if up:
        k = out_back(prog(t, self.jump + .3, self.jump + .7))
        if k > 0:
            text(im, (x + 520, y_new - 150), "+" + fmt(self.to[1] - self.fr[1]), int(150 * k), mix(self.col, WHITE, .2))
            pen = Pen()
            updown(pen, x + 330, y_new - 150 - 14 * math.sin(t * 5), 46 * k, self.col, up=True)
            im.alpha_composite(pen.image())


RateRail._beam = _beam_impl


class RateSplit(Kind, _RailMixin):
    def __init__(self, scene, spec):
        super().__init__(scene, spec)
        p = self.p
        self.L = dict(p.get("left") or {})
        self.R = dict(p.get("right") or {})
        self.chips = list(p.get("chips") or [])
        for s in (self.L, self.R):
            self.ev(float(s.get("at", 0)), "m_thud" if s is self.L else "m_draw")
        self.ev(float(self.R.get("at", 2)) + .1, "m_ping")
        self.word = str(scene.sc.get("cam", "pull"))

    def _side(self, im, s, x, t, house_=False):
        v0, v1 = float(s.get("from", 0)), float(s.get("to", 0))
        at = float(s.get("at", 0))
        c = col_of(s.get("color", "gold"))
        span = max(abs(v1 - v0) * 4, .4)
        mid = (v0 + v1) / 2
        lo, hi = mid - span * .75, mid + span * .75
        step = .1 if span < 1 else .25
        pen = Pen()
        Y, labs = self.rail(im, pen, x, 230, 900, lo, hi, major=step, minor=step / 2 if step < .2 else step, w=96)
        down = str(s.get("dir", "up")) == "down"
        f = out_back(prog(t, at, at + .5)) if not down else ease(prog(t, at, at + .55))
        if not down and at <= 0:                                        # left side: already moving up at frame one
            f = ease(prog(t, -.25, .45))
        v = v0 + (v1 - v0) * f
        self.block(im, pen, x, Y(lo) + 6, Y(v), c, w=96)
        if house_:
            hb = 1 + .05 * math.sin(t * 5) * (1 - prog(t, at, at + .6))
            house(pen, x, Y(v) - 4, 120 * hb, TEAL_L if c == TEAL else c)
        pa = prog(t, at, at + .45)
        if pa > 0:
            ax = x + 190
            if down:
                updown(pen, ax, Y(v) + 70 * ease(pa), 34, c, up=False, a=int(255 * pa))
            else:
                updown(pen, ax, Y(v) - 40 - 50 * ease(pa), 34, c, up=True, a=int(255 * pa))
        im.alpha_composite(pen.image())
        for yy, vv in labs[::2]:
            text(im, (x - 66, yy), fmt(vv), 28, (170, 190, 204), 220, anchor="rm")
        # readout digits flip from -> to
        flip = prog(t, at, at + .5)
        shown = v0 if flip < .5 else v1
        sq = abs(math.cos(flip * math.pi)) if 0 < flip < 1 else 1.0
        rx, ry = x + 120, 300
        pen = Pen()
        pen.rect(rx - 30, ry - 56, rx + 250, ry + 56, fill=(10, 18, 30), a=230)
        pen.rect(rx - 30, ry - 56, rx + 250, ry + 56, outline=c, width=3)
        im.alpha_composite(pen.image())
        lay = _layer()
        text(lay, (rx + 110, ry), fmt(shown) + "%", 64, mix(c, WHITE, .3), 255)
        if sq < 1:
            band = lay.crop((int(rx - 30), int(ry - 56), int(rx + 250), int(ry + 56)))
            band = band.resize((band.width, max(1, int(band.height * max(sq, .05)))))
            lay = _layer()
            lay.alpha_composite(band, (int(rx - 30), int(ry - band.height / 2)))
        im.alpha_composite(lay)
        if s.get("name"):
            chip(im, (x, 118), str(s["name"]), 24, mix(c, NAVY_P, .3))

    def frame(self, t):
        im = lit_rd(cx=W * .45, cy=H * .5, a=160)
        drift_grid(im, t, a=20)
        # glowing divider
        pen = Pen()
        pen.line([(960, 60), (960, 1020)], TEAL_L, 3, int(170 + 60 * math.sin(t * 4)))
        motes(pen, t, 18)
        im.alpha_composite(pen.image())
        glow(im, "line", [(960, 60), (960, 1020)], TEAL, 110, 14, 16)
        self._side(im, self.L, 420, t)
        self._side(im, self.R, 1240, t, house_=str(self.R.get("icon", "")) == "house")
        for c in self.chips:
            side = str(c.get("side", "left"))
            x = 420 if side == "left" else 1240
            s = self.L if side == "left" else self.R
            a = prog(t, float(s.get("at", 0)) - .3, float(s.get("at", 0)) + .1) if side == "right" else 1.0
            chip(im, (x, 166), str(c.get("text", "")), 22, (60, 70, 84), a=int(255 * max(a, .35)))
        return finish_cam(im, self.word, t, self.d, self.src)


# ----------------------------------------------------------------------------- split-flap board
FLAP = "0123456789"


class RateBoard(Kind):
    def __init__(self, scene, spec):
        super().__init__(scene, spec)
        p = self.p
        self.rows = [(str(r[0]), float(r[1])) for r in (p.get("rows") or [])]
        self.hi = int(p.get("hi", len(self.rows) - 1))
        self.at = float(p.get("at", 0))
        self.flip = float(p.get("flip_at", 1.5))
        self.ghost = p.get("ghost_up_at")
        self.src = str(p.get("src", self.src) or "")
        for i in range(len(self.rows)):
            if i != self.hi:
                self.ev(self.at + .3 * i, "m_draw")
        self.ev(self.flip, "m_draw")
        self.ev(self.flip + .55, "m_ping")
        self.word = str(scene.sc.get("cam", "drift"))

    def _cell(self, pen, im, x, y, w, h, ch, lit=False, fl=1.0):
        pen.rect(x, y, x + w, y + h, fill=(14, 20, 28))
        pen.rect(x, y, x + w, y + h, outline=(40, 58, 66), width=2)
        pen.line([(x + 2, y + h / 2), (x + w - 2, y + h / 2)], (4, 8, 12), 3)

    def frame(self, t):
        im = lit_rd(cx=W * .4, cy=H * .45, a=230, col=(40, 130, 124))
        im.alpha_composite(stage_pool(W * .78, H * .35, 700, 500, 120, (60, 110, 140)))
        drift_grid(im, t, a=22)
        bx0, by0, bx1 = 240, 190, 1360
        rh = 150
        by1 = by0 + 60 + rh * len(self.rows) + 30
        pen = Pen()
        pen.rect(bx0 - 20, by0 - 20, bx1 + 20, by1 + 20, fill=(6, 10, 16), a=250)
        pen.rect(bx0 - 20, by0 - 20, bx1 + 20, by1 + 20, outline=TEAL, width=4)
        for i in range(6):                                              # small header lamps
            pen.ell(bx0 + 40 + i * 34, by0 + 18, 9, fill=TEAL_L if (int(t * 4) + i) % 3 else (40, 70, 70))
        im.alpha_composite(pen.image())
        glow(im, "rect", (bx0 - 20, by0 - 20, bx1 + 20, by1 + 20), TEAL, 40, 30)
        cw, ch, gap = 82, 112, 8
        for i, (date, val) in enumerate(self.rows):
            y = by0 + 60 + i * rh
            ta = self.flip if i == self.hi else self.at + .3 * i
            settle = ta + .55
            dl = date.ljust(6)[:6]
            vs = fmt(val)
            chars = list(dl) + [" "] + list(vs)
            pen = Pen()
            x = bx0 + 30
            cells = []
            for j, c in enumerate(chars):
                if c == " " and j == 6:
                    x += 50
                    continue
                pen.rect(x, y, x + cw, y + ch, fill=(18, 24, 32))
                pen.rect(x, y, x + cw, y + ch, outline=(44, 62, 70), width=2)
                cells.append((x, c, j))
                x += cw + gap
            im.alpha_composite(pen.image())
            lit = i == self.hi and t >= settle
            for x, c, j in cells:
                if t < ta - .05:
                    s = " "
                elif t < settle + j * .02:
                    pool = FLAP if c.isdigit() else "ABCDEFGHJKLMNOPRSTUV"
                    s = pool[int((t * 23 + j * 7) % len(pool))] if c not in " ." else c
                else:
                    s = c
                if s.strip():
                    colr = mix(TEAL_L, WHITE, .2) if lit and j > 6 else (230, 232, 236)
                    text(im, (x + cw / 2, y + ch / 2 + 2), s, 84, colr, 255)
            pen = Pen()
            for x, c, j in cells:
                pen.line([(x + 2, y + ch / 2), (x + cw - 2, y + ch / 2)], (4, 8, 12), 3)
            im.alpha_composite(pen.image())
            if lit:
                gk = .6 + .4 * math.sin(t * 5)
                glow(im, "rect", (bx0 + 30 + 7 * (cw + gap) + 40, y - 6, x + cw + 6, y + ch + 6), TEAL, 90 * gk, 20)
                pen = Pen()
                updown(pen, bx1 - 56, y + ch / 2 + 10 * ease(prog(t, settle, settle + .4)), 30, TEAL_L, up=False)
                im.alpha_composite(pen.image())
        if self.ghost is not None:
            g0 = float(self.ghost)
            ga = prog(t, g0, g0 + .2) * (1 - prog(t, g0 + 1.2, g0 + 1.6))
            if ga > 0:
                pen = Pen()
                fl = .45 + .35 * (math.sin(t * 31) > 0)
                gx, gy = 1520, 420
                updown(pen, gx, gy, 110, RED, up=True, a=int(150 * ga * fl))
                xf = prog(t, g0 + .5, g0 + .85)
                if xf > 0:
                    partial(pen, [[(gx - 120, gy - 140), (gx + 120, gy + 140)]], xf, RED, 16, int(255 * ga))
                    partial(pen, [[(gx + 120, gy - 140), (gx - 120, gy + 140)]], prog(t, g0 + .7, g0 + 1.0), RED, 16, int(255 * ga))
                im.alpha_composite(pen.image())
        return finish_cam(im, self.word, t, self.d, self.src)


# ----------------------------------------------------------------------------- Fed facade + dial
def facade(pen, cx, base, w, h, col=(214, 216, 222), a=255, steps=True, windows=None, t=0.0):
    """Eccles-style marble front: plinth, steps, flat pilaster portico, attic with an eagle, side wings."""
    x0, x1 = cx - w / 2, cx + w / 2
    top = base - h
    pen.rect(x0, top + h * .12, x1, base, fill=col, a=a)                               # wings
    pen.rect(x0 - 8, top + h * .08, x1 + 8, top + h * .16, fill=mix(col, (255, 255, 255), .2), a=a)
    pw = w * .42
    pen.rect(cx - pw / 2, top, cx + pw / 2, base, fill=mix(col, (255, 255, 255), .1), a=a)     # portico block
    pen.rect(cx - pw / 2 - 10, top - 6, cx + pw / 2 + 10, top + h * .1, fill=mix(col, (255, 255, 255), .25), a=a)
    n = 4
    for i in range(n):
        px = cx - pw * .36 + i * pw * .72 / (n - 1)
        pen.rect(px - pw * .045, top + h * .2, px + pw * .045, base - h * .1, fill=mix(col, (0, 0, 0), .06), a=a)
        pen.rect(px - pw * .03, top + h * .2, px - pw * .01, base - h * .1, fill=mix(col, (255, 255, 255), .35), a=a)
    pen.rect(cx - pw * .07, base - h * .42, cx + pw * .07, base - h * .1, fill=(58, 52, 46), a=a)    # doors
    ey = top + h * .13
    pen.poly([(cx - 40, ey), (cx, ey - 16), (cx + 40, ey), (cx, ey + 10)], mix(col, (0, 0, 0), .35), a)  # eagle (simple)
    pen.ell(cx, ey - 12, 8, fill=mix(col, (0, 0, 0), .35), a=a)
    win = windows or []
    for (wx, wy, lit) in win:
        pen.rect(x0 + wx * w - 14, top + wy * h - 22, x0 + wx * w + 14, top + wy * h + 22,
                 fill=mix((60, 70, 86), (255, 214, 140), lit), a=a)
    if steps:
        for i in range(5):
            pen.rect(cx - pw / 2 - 30 - i * 14, base + i * 12, cx + pw / 2 + 30 + i * 14, base + (i + 1) * 12,
                     fill=mix(col, (0, 0, 0), .05 + i * .04), a=a)


def flag(pen, x, y, t, s=1.0, a=255):
    """US-style flag (stripes + blue canton) waving on a pole top at (x, y)."""
    w, h = 120 * s, 70 * s
    for i in range(7):
        c = RED if i % 2 == 0 else (240, 240, 240)
        pts = []
        for u in np.linspace(0, 1, 14):
            yy = y + i * h / 7 + math.sin(t * 5 + u * 5) * 6 * s * u
            pts.append((x + u * w, yy))
        bot = [(px, py + h / 7 + 1) for px, py in pts[::-1]]
        pen.poly(pts + bot, c, a)
    cp = []
    for u in np.linspace(0, .42, 6):
        cp.append((x + u * w, y + math.sin(t * 5 + u * 5) * 6 * s * u))
    cb = [(px, py + h * .54) for px, py in cp[::-1]]
    pen.poly(cp + cb, (40, 60, 130), a)


class FedDial(Kind):
    def __init__(self, scene, spec):
        super().__init__(scene, spec)
        p = self.p
        self.at = float(p.get("at", 0))
        self.turn = float(p.get("turn_at", .5))
        self.v0, self.v1 = float(p.get("from", 4.0)), float(p.get("to", 4.25))
        self.ev(self.at, "m_draw")
        self.ev(self.turn, "m_thud")
        self.ev(self.turn + .35, "m_ping")
        self.word = str(scene.sc.get("cam", "pull"))

    def frame(self, t):
        im = lit_rd(cx=W * .45, cy=H * .5, a=150, col=(40, 70, 96))
        pen = Pen()
        facade(pen, 840, 820, 1500, 560, col=(70, 82, 104), a=200)                     # soft silhouette behind
        flag(pen, 1480, 160, t, 1.0, 200)
        pen.line([(1478, 150), (1478, 560)], (150, 156, 166), 5, 200)
        im.alpha_composite(pen.image().filter(ImageFilter.GaussianBlur(2.2)))
        cx, cy, R = 820, 560, 270
        vals = [self.v0 - .5, self.v0 - .25, self.v0, self.v1, self.v1 + .25, self.v1 + .5]
        ang = {v: -150 + i * 60 for i, v in enumerate(vals)}
        k_in = out_back(prog(t, self.at, self.at + .4))
        pen = Pen()
        pen.ell(cx, cy + 16, R * 1.12 * k_in, fill=(8, 12, 18), a=200)
        pen.ell(cx, cy, R * 1.1 * k_in, fill=mix(GOLD, (0, 0, 0), .55))
        pen.ell(cx, cy, R * k_in, fill=mix(GOLD, (0, 0, 0), .15))
        pen.ell(cx, cy, R * .82 * k_in, fill=mix(GOLD, (255, 255, 255), .12))
        for i in range(60):
            q = math.radians(i * 6 + t * 0)
            pen.line([(cx + math.cos(q) * R * .86 * k_in, cy + math.sin(q) * R * .86 * k_in),
                      (cx + math.cos(q) * R * .93 * k_in, cy + math.sin(q) * R * .93 * k_in)], mix(GOLD, (0, 0, 0), .4), 2)
        turn = out_back(prog(t, self.turn, self.turn + .35))
        a_now = ang[self.v0] + (ang[self.v1] - ang[self.v0]) * turn
        q = math.radians(a_now - 90)
        pen.line([(cx, cy), (cx + math.cos(q) * R * .7 * k_in, cy + math.sin(q) * R * .7 * k_in)], (60, 40, 10), 22)
        pen.ell(cx + math.cos(q) * R * .62 * k_in, cy + math.sin(q) * R * .62 * k_in, 22, fill=(255, 236, 170))
        pen.ell(cx, cy, 46 * k_in, fill=mix(GOLD, (0, 0, 0), .35))
        im.alpha_composite(pen.image())
        # tick marks + values around the dial
        for v, a in ang.items():
            q = math.radians(a - 90)
            lit = (v == self.v1 and turn > .6) or (v == self.v0 and turn < .4)
            pen = Pen()
            pen.line([(cx + math.cos(q) * R * 1.13, cy + math.sin(q) * R * 1.13), (cx + math.cos(q) * R * 1.27, cy + math.sin(q) * R * 1.27)],
                     mix(GOLD, WHITE, .4) if lit else (110, 116, 126), 8 if lit else 4)
            im.alpha_composite(pen.image())
            text(im, (cx + math.cos(q) * R * 1.45, cy + math.sin(q) * R * 1.45), fmt(v), 40 if lit else 30,
                 mix(GOLD, WHITE, .3) if lit else (150, 158, 170), int(255 * min(k_in, 1)))
            if lit and v == self.v1:
                glow(im, "ell", (cx + math.cos(q) * R * 1.2 - 40, cy + math.sin(q) * R * 1.2 - 40,
                                 cx + math.cos(q) * R * 1.2 + 40, cy + math.sin(q) * R * 1.2 + 40), GOLD, 200 * (.6 + .4 * math.sin(t * 7)), 18)
        # hand gripping the knob: comes in, turns, stays
        hin = ease(prog(t, self.at + .05, self.turn))
        if hin > 0:
            hq = math.radians(a_now - 90)
            hx, hy = cx + math.cos(hq) * R * .62, cy + math.sin(hq) * R * .62
            ox = (1 - hin) * 420
            pen = Pen()
            pen.line([(hx + 360 + ox, hy + 300), (hx + 40 + ox, hy + 30)], (34, 40, 56), 70)
            pen.rect(hx + 30 + ox, hy + 4, hx + 58 + ox, hy + 60, fill=(230, 232, 236))
            pen.ell(hx + ox, hy, 52, 44, fill=SKIN[1])
            for i in range(4):
                pen.ell(hx - 40 + ox + i * 6, hy - 30 + i * 20, 20, 12, fill=mix(SKIN[1], (0, 0, 0), .08))
            im.alpha_composite(pen.image())
        if 0 <= t - self.turn < .3:
            glow(im, "ell", (cx - R, cy - R, cx + R, cy + R), GOLD, 120 * (1 - (t - self.turn) / .3), 40)
        return finish_cam(im, self.word, t, self.d, self.src, shake=.5 * (1 - prog(t, self.turn, self.turn + .2)) if t > self.turn else 0)


# ----------------------------------------------------------------------------- kitchen table couple
def kitchen_bg():
    if "rd_kitchen" in _C:
        return _C["rd_kitchen"].copy()
    yy = np.linspace(0, 1, H, dtype=np.float32)[:, None, None]
    base = np.array((26, 34, 52), np.float32) * (1 - yy) + np.array((16, 20, 30), np.float32) * yy
    arr = np.broadcast_to(base, (H, W, 3)).copy()
    im = Image.fromarray(arr.astype(np.uint8)).convert("RGBA")
    pen = Pen()
    for i in range(9):                                                  # wall panel lines
        pen.line([(i * 240, 0), (i * 240, 600)], (34, 44, 64), 3)
    wx0, wy0, wx1, wy1 = 170, 110, 610, 470                               # window with city lights
    pen.rect(wx0, wy0, wx1, wy1, fill=(12, 22, 44))
    rng = np.random.default_rng(7)
    for i in range(14):
        bx = wx0 + i * 32
        bh = rng.uniform(80, 260)
        pen.rect(bx, wy1 - bh, bx + 28, wy1, fill=(22, 30, 52))
        for j in range(int(bh // 26)):
            if rng.random() < .45:
                pen.rect(bx + 6, wy1 - bh + 10 + j * 26, bx + 14, wy1 - bh + 18 + j * 26, fill=(255, 208, 120), a=200)
    pen.rect(wx0, wy0, wx1, wy1, outline=(70, 80, 100), width=12)
    pen.line([((wx0 + wx1) / 2, wy0), ((wx0 + wx1) / 2, wy1)], (70, 80, 100), 10)
    pen.rect(1350, 150, 1720, 520, fill=(40, 50, 70))                       # cabinets
    pen.rect(1360, 160, 1530, 510, outline=(60, 72, 94), width=4)
    pen.rect(1540, 160, 1710, 510, outline=(60, 72, 94), width=4)
    pen.rect(0, 600, W, H, fill=(22, 24, 32))
    im.alpha_composite(pen.image())
    _C["rd_kitchen"] = im
    return im.copy()


def letter(im, cx, cy, val, a=255, scale=1.0, tickdir=None, tk=0.0):
    pen = Pen()
    w, h = 300 * scale, 200 * scale
    pen.poly([(cx - w / 2, cy - h / 2 + 20), (cx + w / 2, cy - h / 2), (cx + w / 2 + 10, cy + h / 2), (cx - w / 2 + 10, cy + h / 2 + 18)],
             (240, 238, 230), a)
    pen.rect(cx - w / 2 + 24, cy - h / 2 + 34, cx - w / 2 + 70, cy - h / 2 + 62, fill=TEAL, a=a)         # lender mark
    for i in range(2):
        pen.line([(cx - w / 2 + 30, cy + h * .25 + i * 18), (cx + w / 2 - 60 - i * 40, cy + h * .25 + i * 18 - 3)], (170, 170, 170), 4, a)
    im.alpha_composite(pen.image())
    text(im, (cx + 10, cy - 4), f"{val:.2f}%", int(72 * scale), (30, 40, 54), a)
    if tickdir:
        pen = Pen()
        updown(pen, cx + w / 2 + 50, cy - 10 + 24 * ease(tk), 30, TEAL if tickdir == "down" else RED, up=tickdir == "up", a=int(255 * min(tk * 2, 1)))
        im.alpha_composite(pen.image())


class HomeLetter(Kind):
    def __init__(self, scene, spec):
        super().__init__(scene, spec)
        p = self.p
        self.mode = str(p.get("mode", "puzzled"))
        self.r0, self.r1 = float(p.get("rate_from", 7.23)), float(p.get("rate_to", 7.15))
        self.at = float(p.get("at", 0))
        self.key = float(p.get("q_at" if self.mode == "puzzled" else "drop_at", 1.2 if self.mode == "puzzled" else .4))
        if self.mode == "puzzled":
            self.ev(self.at + .1, "m_draw")
            self.ev(self.key, "m_ping")
        else:
            self.ev(self.key, "m_draw")
            self.ev(self.key + .45, "m_ping")
        self.word = str(scene.sc.get("cam", "push"))

    def frame(self, t):
        im = kitchen_bg()
        sw = math.sin(t * 1.6) * 6                                       # pendant lamp sways a little
        lx, ly = 900 + sw, 250
        gl = _layer()
        ImageDraw.Draw(gl).polygon([(lx - 40, ly), (lx + 40, ly), (lx + 560, 900), (lx - 560, 900)], fill=(255, 214, 150, 52))
        soft(im, gl, 40)
        im.alpha_composite(stage_pool(lx, 640, 640, 300, 120, (255, 200, 140)))
        pen = Pen()
        pen.line([(900, 0), (lx, ly - 60)], (20, 20, 24), 3)
        pen.poly([(lx - 70, ly), (lx + 70, ly), (lx + 34, ly - 60), (lx - 34, ly - 60)], (40, 48, 60))
        pen.ell(lx, ly + 4, 30, 14, fill=(255, 236, 190))
        im.alpha_composite(pen.image())
        glow(im, "ell", (lx - 60, ly - 20, lx + 60, ly + 40), (255, 220, 160), 200, 20)
        puzzled = self.mode == "puzzled"
        q = self.key
        look = prog(t, q - .5, q - .2) if puzzled else 0.0
        relax = ease(prog(t, self.key + .3, self.key + .9)) if not puzzled else 0.0
        pen = Pen()
        people = [(640, 1110, SKIN[1], (176, 64, 82), "long", HAIR[0], 1), (1140, 1140, SKIN[2], (52, 96, 150), "short", HAIR[1], -1)]
        for i, (x, h, sk, top, hs, hc, side) in enumerate(people):
            fy = 1290 + relax * 26
            hair(pen, x, fy, h, t, hs, hc, k=i + .7, back=True)
            expr = "puzzled" if (puzzled and t > q - .6) else ("grin" if (not puzzled and t > self.key + .4) else "neutral")
            gaze = side * look * 1.0 if puzzled else (side * .4 if relax > .5 else 0.0)
            hands = [(x - 90, 760 - relax * 30), (x + 90, 760 - relax * 30)] if relax < .5 else None
            if puzzled and i == 1 and t > q - .3:
                hy_ = fy - h + .085 * h
                hands = [(x - 90, 760), (x + .1 * h, hy_ - .05 * h + 8 * math.sin(t * 9))]   # scratches his head
            person(pen, x, fy, h, t, body=top, pants=(40, 44, 56), skin=sk, hat=None, expr=expr,
                   hl=hands[0] if hands else None, hr=hands[1] if hands else None, gaze=gaze, k=i + .7, stripes=False)
            hair(pen, x, fy, h, t, hs, hc, k=i + .7)
        im.alpha_composite(pen.image())
        pen = Pen()                                                     # table in front
        pen.poly([(300, 760), (1500, 760), (1580, 860), (220, 860)], (120, 82, 52))
        pen.poly([(300, 760), (1500, 760), (1500, 776), (300, 776)], (150, 104, 66))
        pen.rect(220, 860, 1580, H, fill=(84, 56, 36))
        for i in range(5):                                              # island cabinet doors
            pen.rect(250 + i * 266, 900, 490 + i * 266, H - 20, outline=(104, 72, 48), width=4)
        pen.ell(420, 770, 40, 14, fill=(230, 230, 230))                  # mugs
        pen.rect(395, 720, 445, 772, fill=(230, 230, 230))
        pen.rect(1340, 714, 1392, 770, fill=(80, 150, 170))
        im.alpha_composite(pen.image())
        if puzzled:
            tk = prog(t, self.at + .2, q - .2)
            val = self.r0 + (self.r1 - self.r0) * tk
            letter(im, 880, 800, round(val, 2), tickdir="down" if tk > .3 else None, tk=prog(t, self.at + .5, self.at + 1.0))
            qa = prog(t, q, q + .25)
            if qa > 0:
                s = out_back(qa) * (1 + .08 * math.sin(t * 7))
                glow(im, "ell", (890 - 90 * s, 300 - 90 * s, 890 + 90 * s, 300 + 90 * s), TEAL, 150, 26)
                text(im, (890, 300), "?", int(170 * s), TEAL_L, 255)
        else:
            tk = ease(prog(t, self.key, self.key + .45))
            val = self.r0 + (self.r1 - self.r0) * tk
            letter(im, 880, 800, round(val, 2), tickdir="down" if tk > 0 else None, tk=prog(t, self.key, self.key + .5))
            if tk >= 1:
                glow(im, "ell", (760, 730, 1000, 870), TEAL, 90 * (.6 + .4 * math.sin(t * 5)), 26)
        return finish_cam(im, self.word, t, self.d, self.src)


# ----------------------------------------------------------------------------- living room TV
class HomeTV(Kind):
    def __init__(self, scene, spec):
        super().__init__(scene, spec)
        p = self.p
        self.n = int(p.get("people", 3))
        self.at = float(p.get("at", 0))
        self.ev(self.at + .1, "m_draw")
        self.ev(self.at + .8, "m_ping")
        self.ev(self.at + 1.8, "m_ping")
        self.word = str(scene.sc.get("cam", "push"))

    def frame(self, t):
        if "rd_room" not in _C:
            yy = np.linspace(0, 1, H, dtype=np.float32)[:, None, None]
            base = np.array((30, 30, 44), np.float32) * (1 - yy) + np.array((18, 16, 24), np.float32) * yy
            room = Image.fromarray(np.broadcast_to(base, (H, W, 3)).astype(np.uint8)).convert("RGBA")
            pen = Pen()
            pen.rect(0, 640, W, H, fill=(26, 22, 28))
            pen.rect(1460, 200, 1700, 640, fill=(40, 36, 48))               # shelf
            for i in range(4):
                pen.line([(1460, 300 + i * 90), (1700, 300 + i * 90)], (60, 54, 70), 6)
                for j in range(5):
                    pen.rect(1480 + j * 40, 300 + i * 90 - 60 + (j % 2) * 10, 1508 + j * 40, 300 + i * 90 - 4, fill=((90, 60, 60), (60, 80, 100), (100, 90, 60))[j % 3])
            pen.rect(200, 250, 360, 640, fill=(36, 34, 44))                  # floor lamp
            pen.line([(280, 300), (280, 640)], (70, 70, 80), 6)
            pen.poly([(230, 220), (330, 220), (350, 300), (210, 300)], (200, 170, 120))
            room.alpha_composite(pen.image())
            room.alpha_composite(stage_pool(280, 320, 260, 260, 110, (255, 200, 140)))
            _C["rd_room"] = room
        im = _C["rd_room"].copy()
        fl = .7 + .3 * math.sin(t * 13) * math.sin(t * 4.1)
        tx0, ty0, tx1, ty1 = 560, 150, 1260, 560
        im.alpha_composite(stage_pool((tx0 + tx1) / 2, 420, 900, 560, int(140 * fl), (230, 60, 50)))
        pen = Pen()
        pen.rect(tx0 - 18, ty0 - 18, tx1 + 18, ty1 + 18, fill=(10, 10, 12))
        pen.rect(tx0, ty0, tx1, ty1, fill=(24, 30, 48))
        pen.rect(tx0 + 300, ty1 + 18, tx0 + 400, ty1 + 60, fill=(14, 14, 18))
        pen.rect(tx0 - 120, ty1 + 60, tx1 + 120, ty1 + 90, fill=(50, 40, 36))
        # news desk graphic
        pen.rect(tx0, ty0, tx1, ty0 + 60, fill=(150, 30, 30))
        pen.ell(tx0 + 40, ty0 + 30, 12, fill=WHITE, a=int(255 * (math.sin(t * 8) > 0)))
        pen.poly([(tx0 + 100, ty1 - 110), (tx1 - 100, ty1 - 110), (tx1 - 60, ty1 - 60), (tx0 + 60, ty1 - 60)], (60, 70, 96))
        ua = ease(prog(t, self.at + .2, self.at + .8))
        updown(pen, tx0 + 230, ty1 - 150 - 140 * ua, 120 * max(ua, .05), RED, up=True, a=int(255 * min(ua * 2, 1)))
        im.alpha_composite(pen.image())
        # price-tag icons floating up on the screen (card, car, cart)
        for i in range(3):
            st = self.at + .7 + i * .45
            k = prog(t, st, st + 2.2)
            if k <= 0:
                continue
            x = tx0 + 420 + i * 100
            y = ty1 - 120 - 260 * k
            a = int(255 * min(k * 4, 1) * (1 - max(k - .8, 0) * 5))
            pen = Pen()
            pen.poly([(x - 34, y - 24), (x + 26, y - 24), (x + 44, y), (x + 26, y + 24), (x - 34, y + 24)], (240, 210, 90), a)
            pen.ell(x + 22, y, 6, fill=(60, 50, 20), a=a)
            if i == 0:
                pen.rect(x - 24, y - 12, x + 10, y + 10, fill=(40, 80, 160), a=a)
            elif i == 1:
                pen.rect(x - 26, y - 4, x + 14, y + 8, fill=(180, 40, 40), a=a)
                pen.ell(x - 18, y + 10, 5, fill=(20, 20, 20), a=a)
                pen.ell(x + 6, y + 10, 5, fill=(20, 20, 20), a=a)
            else:
                pen.line([(x - 26, y - 12), (x - 18, y + 8), (x + 10, y + 8), (x + 14, y - 8)], (40, 40, 40), 4, a)
            updown(pen, x + 60, y - 10, 16, RED, up=True, a=a)
            im.alpha_composite(pen.image())
        pen = Pen()                                                     # lower third: icons only, scrolling
        pen.rect(tx0, ty1 - 50, tx1, ty1, fill=(10, 14, 24))
        off = (t * 120) % 160
        for j in range(6):
            x = tx0 + 20 + j * 160 - off
            if tx0 + 10 < x < tx1 - 40:
                updown(pen, x, ty1 - 25, 12, RED, up=True)
                pen.rect(x + 20, ty1 - 32, x + 90, ty1 - 18, fill=(120, 130, 150))
        im.alpha_composite(pen.image())
        glow(im, "rect", (tx0, ty0, tx1, ty1), (255, 90, 70), 60 * fl, 30)
        # sofa + family from behind
        pen = Pen()
        heads = [(700, (40, 28, 22), "long"), (900, (22, 18, 16), "short"), (1080, (92, 58, 34), "kid")][:self.n]
        for i, (x, hc, kind) in enumerate(heads):
            bob = 4 * math.sin(t * 1.5 + i)
            r = 58 if kind != "kid" else 46
            hy = 700 + bob + (30 if kind == "kid" else 0)
            pen.ell(x, hy + r * 1.9, r * 1.55, r * 1.1, fill=((70, 60, 90), (50, 70, 100), (120, 80, 50))[i])
            pen.ell(x, hy, r, r * 1.06, fill=hc)
            if kind == "long":
                pen.rect(x - r, hy, x + r, hy + r * 1.4, fill=hc)
            rim = mix((255, 90, 70), hc, .5)
            pen.arc(x, hy, r, 200, 340, rim, 5, int(200 * fl))
        pen.rect(420, 820, 1340, 1000, fill=(70, 50, 60))
        pen.ell(420, 830, 70, 60, fill=(84, 60, 70))
        pen.ell(1340, 830, 70, 60, fill=(84, 60, 70))
        pen.rect(420, 790, 1340, 830, fill=(90, 66, 78))
        im.alpha_composite(pen.image())
        gl = _layer()
        ImageDraw.Draw(gl).rectangle((0, 0, W, H), fill=(200, 40, 40, int(22 * fl)))
        im.alpha_composite(gl)
        return finish_cam(im, self.word, t, self.d, self.src)


# ----------------------------------------------------------------------------- mystery card + walkers
def walker(pen, x, fy, h, t, dirn=1, col=(60, 70, 90), skin=SKIN[0], hc=HAIR[0], k=0.0, phone=True):
    """side-view flat walker looking down at a phone (dirn 1 = walking right)."""
    ph = t * 6.0 + k
    r = .09 * h
    hip = fy - .48 * h
    sh = fy - .8 * h
    for s in (-1, 1):
        sw = math.sin(ph) * s * .16 * h
        knee = (x + sw * .5 + dirn * .02 * h, hip + .26 * h)
        pen.line([(x, hip), knee, (x + sw, fy)], (34, 36, 46), .07 * h)
        pen.ell(x + sw + dirn * .03 * h, fy, .05 * h, .022 * h, fill=(20, 20, 24))
    pen.line([(x, hip), (x + dirn * .02 * h, sh)], col, .16 * h)
    hx, hy = x + dirn * .05 * h, sh - .14 * h + math.sin(ph * 2) * .006 * h
    if phone:
        px, py = x + dirn * .16 * h, sh + .03 * h
        pen.line([(x, sh + .02 * h), (x + dirn * .1 * h, sh + .12 * h), (px, py)], col, .055 * h)
        pen.rect(px - .025 * h, py - .045 * h, px + .025 * h, py + .045 * h, fill=(150, 230, 255))
        pen.ell(hx + dirn * r * .6, hy + r * .2, r * .9, fill=(150, 230, 255), a=40)
    else:
        pen.line([(x, sh + .02 * h), (x - math.sin(ph) * .12 * h, hip + .05 * h)], col, .055 * h)
    pen.ell(hx, hy, r, r * 1.08, fill=skin)
    pen.ell(hx - dirn * r * .2, hy - r * .4, r * 1.0, r * .7, fill=hc)


class Mystery(Kind):
    def __init__(self, scene, spec):
        super().__init__(scene, spec)
        p = self.p
        self.at = float(p.get("at", 0))
        self.reveal = p.get("reveal_at")
        self.nw = int(p.get("walkers", 5))
        self.every = float(p.get("pulse_every", 1.1))
        self.value = str(p.get("value", "4.97%"))
        self.ev(self.at, "m_draw")
        k = self.at + .5
        while k < self.d:
            self.ev(k, "m_ping")
            k += self.every * 2
        if self.reveal is not None:
            self.ev(float(self.reveal), "m_thud")
        self.word = str(scene.sc.get("cam", "drift"))

    def frame(self, t):
        if "rd_street" not in _C:
            im = lit_rd(cx=W * .45, cy=H * .45, a=110, col=(30, 60, 90))
            pen = Pen()
            rng = np.random.default_rng(11)
            x = -40
            while x < W:
                bw = rng.uniform(160, 300)
                bh = rng.uniform(380, 720)
                pen.rect(x, 820 - bh, x + bw - 14, 820, fill=(20, 28, 42))
                for wy in np.arange(820 - bh + 30, 800, 52):
                    for wx in np.arange(x + 20, x + bw - 40, 44):
                        if rng.random() < .3:
                            pen.rect(wx, wy, wx + 22, wy + 30, fill=(255, 206, 120), a=150)
                x += bw
            pen.rect(0, 820, W, H, fill=(16, 20, 28))
            pen.line([(0, 822), (W, 822)], (50, 60, 76), 4)
            for i in range(10):
                pen.line([(i * 220 - 40, 940), (i * 220 + 80, 940)], (60, 66, 76), 6)
            im.alpha_composite(pen.image())
            _C["rd_street"] = im
        im = _C["rd_street"].copy()
        drift_grid(im, t, a=10)
        # street lamp glow
        im.alpha_composite(stage_pool(300, 520, 300, 360, 90, (255, 200, 140)))
        pen = Pen()
        pen.line([(300, 280), (300, 830)], (40, 44, 54), 12)
        pen.poly([(270, 270), (340, 270), (330, 296), (280, 296)], (230, 210, 160))
        im.alpha_composite(pen.image())
        # card on a stand
        cx, cy, cw, chh = 900, 430, 470, 300
        pulse = .5 + .5 * math.sin((t - self.at) / self.every * math.pi * 2)
        k_in = out_back(prog(t, self.at, self.at + .5))
        glow(im, "rect", (cx - cw / 2 - 30, cy - chh / 2 - 30, cx + cw / 2 + 30, cy + chh / 2 + 30), TEAL, 70 + 80 * pulse, 40)
        pen = Pen()
        pen.line([(cx, cy + chh / 2), (cx, 820)], (60, 70, 84), 16)
        pen.rect(cx - 90, 806, cx + 90, 826, fill=(60, 70, 84))
        pen.rect(cx - cw / 2 * k_in, cy - chh / 2 * k_in, cx + cw / 2 * k_in, cy + chh / 2 * k_in, fill=(14, 30, 40))
        pen.rect(cx - cw / 2 * k_in, cy - chh / 2 * k_in, cx + cw / 2 * k_in, cy + chh / 2 * k_in, outline=TEAL_L, width=5)
        im.alpha_composite(pen.image())
        rv = ease(prog(t, float(self.reveal), float(self.reveal) + .8)) if self.reveal is not None else 0.0
        lay = _layer()
        text(lay, (cx, cy), self.value, 150, mix(TEAL_L, WHITE, .2), int(255 * (.55 + .45 * pulse) * min(k_in, 1)))
        blur = 26 * (1 - rv) + .1
        im.alpha_composite(lay.filter(ImageFilter.GaussianBlur(blur)))
        if rv < 1 and k_in >= .98:                                      # frosted glass + seal
            pen = Pen()
            pen.rect(cx - cw / 2 + 10, cy - chh / 2 + 10, cx + cw / 2 - 10 - (cw - 20) * rv, cy + chh / 2 - 10, fill=(200, 230, 236), a=int(40 * (1 - rv)))
            for i in range(6):
                pen.line([(cx - cw / 2 + 30 + i * 70, cy - chh / 2 + 14), (cx - cw / 2 + 10 + i * 70, cy + chh / 2 - 14)], WHITE, 3, int(40 * (1 - rv)))
            pen.ell(cx + cw / 2 - 40, cy + chh / 2 - 40, 34 * (1 - rv), fill=(180, 40, 40))
            pen.ell(cx + cw / 2 - 40, cy + chh / 2 - 40, 22 * (1 - rv), outline=(230, 120, 110), width=3)
            im.alpha_composite(pen.image())
        # walkers pass both ways, eyes on phones
        pen = Pen()
        for i in range(self.nw):
            dirn = 1 if i % 2 == 0 else -1
            sp = 210 + 40 * (i % 3)
            off = i * 460
            x = (off + t * sp) % (W + 400) - 200
            if dirn < 0:
                x = W - x
            fy = 900 + (i % 3) * 40
            walker(pen, x, fy, 330 + (i % 3) * 30, t, dirn, col=SUITS[i % 5] if i % 2 else ((96, 60, 80), (60, 96, 90), (110, 90, 60))[i % 3],
                   skin=SKIN[i % 3], hc=HAIR[i % 3], k=i * 1.3)
        im.alpha_composite(pen.image())
        return finish_cam(im, self.word, t, self.d, self.src)


# ----------------------------------------------------------------------------- dotted path through stations
def st_icon(pen, kind, x, y, s, col, w=4, a=255):
    if kind == "bank":
        pen.poly([(x - s, y - s * .45), (x, y - s), (x + s, y - s * .45)], col, int(a * .25))
        pen.line([(x - s, y - s * .45), (x, y - s), (x + s, y - s * .45), (x - s, y - s * .45)], col, w, a)
        for i in range(4):
            px = x - s * .7 + i * s * .47
            pen.line([(px, y - s * .35), (px, y + s * .6)], col, w, a)
        pen.line([(x - s * 1.05, y + s * .7), (x + s * 1.05, y + s * .7)], col, w, a)
    elif kind == "bond":
        for i in range(3):
            o = i * s * .16
            pen.rect(x - s * .8 + o, y - s * .6 - o, x + s * .7 + o, y + s * .5 - o, fill=(16, 24, 34), outline=col, width=w, a=a)
        house(pen, x + s * .2, y + s * .2 - s * .32, s * .62, col, a)
    elif kind == "scale":
        pen.line([(x, y - s * .8), (x, y + s * .7)], col, w, a)
        pen.line([(x - s * .6, y + s * .7), (x + s * .6, y + s * .7)], col, w, a)
        pen.line([(x - s, y - s * .55), (x + s, y - s * .45)], col, w, a)
        for sx, sy in ((x - s, y - s * .55), (x + s, y - s * .45)):
            pen.line([(sx, sy), (sx - s * .3, sy + s * .5)], col, w * .6, a)
            pen.line([(sx, sy), (sx + s * .3, sy + s * .5)], col, w * .6, a)
            pen.arc(sx, sy + s * .5, s * .3, 0, 180, col, w, a)
    else:                                                               # ruler
        pen.poly([(x - s, y + s * .25), (x + s * .9, y - s * .6), (x + s, y - s * .4), (x - s * .9, y + s * .45)], col, int(a * .25))
        pen.line([(x - s, y + s * .25), (x + s * .9, y - s * .6), (x + s, y - s * .4), (x - s * .9, y + s * .45), (x - s, y + s * .25)], col, w, a)
        for i in range(1, 9):
            u = i / 9
            bx, by = x - s + u * 1.9 * s, y + s * .25 - u * .85 * s
            pen.line([(bx, by), (bx + s * .06, by + s * (.18 if i % 2 else .1))], col, w * .6, a)


class MysteryPath(Kind):
    def __init__(self, scene, spec):
        super().__init__(scene, spec)
        p = self.p
        self.st = [str(s) for s in (p.get("stations") or STATIONS)]
        self.at = float(p.get("at", 0))
        self.dd = float(p.get("dot_dur", 3.4))
        n = len(self.st)
        self.pts = [(140, 610), (330, 560)]
        self.sx = [(420 + i * 300, 470 + (70 if i % 2 else -40)) for i in range(n)]
        for sx, sy in self.sx:
            self.pts.append((sx, sy + 150))
        self.end = (1620, 380)
        self.pts.append((self.end[0] - 160, self.end[1] + 220))
        self.pts.append((self.end[0], self.end[1] + 190))
        q = np.asarray(self.pts, np.float32)
        seg = np.hypot(*np.diff(q, axis=0).T)
        self.cum = np.concatenate([[0], np.cumsum(seg)])
        self.st_f = [self.cum[2 + i] / self.cum[-1] for i in range(n)]
        self.ev(self.at, "m_pan")
        for f in self.st_f:
            self.ev(self.at + f * self.dd, "m_ping")
        self.ev(self.at + self.dd, "m_thud")
        self.word = str(scene.sc.get("cam", "pan-r"))

    def _pt(self, f):
        L = self.cum[-1] * min(max(f, 0), 1)
        i = int(np.clip(np.searchsorted(self.cum, L) - 1, 0, len(self.pts) - 2))
        k = (L - self.cum[i]) / max(self.cum[i + 1] - self.cum[i], 1e-6)
        a, b = self.pts[i], self.pts[i + 1]
        return a[0] + (b[0] - a[0]) * k, a[1] + (b[1] - a[1]) * k

    def frame(self, t):
        im = lit_rd(cx=W * .5, cy=H * .5, a=220, col=(40, 120, 128))
        pen = Pen()                                                     # perspective floor grid
        for i in range(-12, 13):
            pen.line([(960 + i * 40, 300), (960 + i * 240, H)], TEAL, 1.6, 60)
        for j in range(9):
            y = 300 + (j / 8) ** 1.6 * (H - 300)
            pen.line([(0, y), (W, y)], TEAL, 1.6, 55)
        im.alpha_composite(pen.image())
        f = ease(prog(t, self.at, self.at + self.dd)) if self.dd > 0 else 1
        pen = Pen()
        n = 64
        for i in range(n):                                              # dotted path
            u = i / (n - 1)
            x, y = self._pt(u)
            on = u <= f
            pen.ell(x, y, 6 if on else 4, fill=TEAL_L if on else (90, 110, 120), a=255 if on else 150)
        for i, (kind, (sx, sy)) in enumerate(zip(self.st, self.sx)):
            lit = f >= self.st_f[i]
            lk = prog(t, self.at + self.st_f[i] * self.dd, self.at + self.st_f[i] * self.dd + .3)
            pen.ell(sx, sy + 150, 46, 14, fill=TEAL if lit else (50, 60, 72), a=200)
            pen.line([(sx, sy + 150), (sx, sy + 70)], TEAL if lit else (70, 80, 92), 3)
            st_icon(pen, kind, sx, sy, 64 * (1 + .12 * (1 - lk) * lk * 4), TEAL_L if lit else (100, 112, 124), 5, 255 if lit else 170)
        ex, ey = self.end
        pen.rect(ex - 120, ey - 80, ex + 120, ey + 80, fill=(14, 30, 40))
        pen.rect(ex - 120, ey - 80, ex + 120, ey + 80, outline=TEAL_L, width=4)
        pen.line([(ex, ey + 80), (ex, ey + 190)], (60, 70, 84), 10)
        pen.ell(ex + 90, ey + 50, 18, fill=(180, 40, 40))
        im.alpha_composite(pen.image())
        lay = _layer()
        text(lay, (ex, ey), "?", 120, TEAL_L, 220)
        im.alpha_composite(lay.filter(ImageFilter.GaussianBlur(6 + 3 * math.sin(t * 4))))
        for i, (sx, sy) in enumerate(self.sx):
            if f >= self.st_f[i]:
                glow(im, "ell", (sx - 90, sy - 90, sx + 90, sy + 90), TEAL, 80, 26)
        dx, dy = self._pt(f)
        glow(im, "ell", (dx - 40, dy - 40, dx + 40, dy + 40), TEAL_L, 230, 16)
        pen = Pen()
        pen.ell(dx, dy, 14, fill=WHITE)
        im.alpha_composite(pen.image())
        if f >= 1:
            glow(im, "rect", (ex - 130, ey - 90, ex + 130, ey + 90), TEAL, 120 * (.6 + .4 * math.sin(t * 6)), 30)
        return finish_cam(im, self.word, t, self.d, self.src)


# ----------------------------------------------------------------------------- Fed exterior at dawn
class FedExt(Kind):
    def __init__(self, scene, spec):
        super().__init__(scene, spec)
        p = self.p
        self.at = float(p.get("at", 0))
        self.nw = int(p.get("walkers", 6))
        self.ev(self.at, "m_pan")
        self.ev(self.at + 1.6, "m_ping")                                  # window lights / first figure at the doors
        self.word = str(scene.sc.get("cam", "push"))

    def frame(self, t):
        if "rd_dawn" not in _C:
            yy = np.linspace(0, 1, H, dtype=np.float32)[:, None, None]
            top, mid, bot = np.array((40, 56, 96), np.float32), np.array((214, 150, 130), np.float32), np.array((250, 200, 150), np.float32)
            a = np.where(yy < .55, top * (1 - yy / .55) + mid * (yy / .55), mid * (1 - (yy - .55) / .45) + bot * ((yy - .55) / .45))
            sky = Image.fromarray(np.broadcast_to(a, (H, W, 3)).astype(np.uint8)).convert("RGBA")
            sky.alpha_composite(stage_pool(1500, 640, 500, 260, 170, (255, 220, 170)))
            pen = Pen()
            pen.rect(0, 850, W, H, fill=(70, 80, 70))
            pen.rect(0, 830, W, 860, fill=(150, 146, 140))
            sky.alpha_composite(pen.image())
            _C["rd_dawn"] = sky
        im = _C["rd_dawn"].copy()
        pen = Pen()
        for i in range(5):                                              # drifting clouds
            cx = (i * 430 + t * 18) % (W + 400) - 200
            pen.ell(cx, 120 + i * 30, 160, 26, fill=(250, 214, 200), a=90)
        wins = [(u, v, .6 + .4 * math.sin(t * 2 + u * 9)) for u in (.06, .12, .18, .82, .88, .94) for v in (.35, .55)]
        facade(pen, 900, 760, 1300, 460, col=(232, 230, 226), windows=wins, t=t)
        pen.line([(1620, 220), (1620, 830)], (180, 184, 190), 6)
        flag(pen, 1622, 228, t, 1.2)
        for i, tx in enumerate((150, 300, 1760)):                       # trees sway
            sw = math.sin(t * 1.8 + i) * 10
            pen.line([(tx, 840), (tx, 640)], (60, 44, 36), 16)
            for j, (u, v, r) in enumerate(((0, -230, 110), (-70, -170, 90), (70, -170, 90))):
                pen.ell(tx + u + sw * (1 + j * .2), 840 + v, r, r * .9, fill=(52, 96, 70) if j else (44, 84, 62))
        im.alpha_composite(pen.image())
        pen = Pen()
        for i in range(self.nw):                                        # suited figures climbing the steps
            st = self.at + i * .35
            k = prog(t, st, st + 2.6)
            sx = 560 + i * 100 + (900 - (560 + i * 100)) * k * .7
            fy = 900 - 140 * k
            h = 120 * (1 - .25 * k)
            if k > 0 and k < 1:
                walker(pen, sx, fy, h, t, 1 if sx < 900 else -1, col=SUITS[i % 5], skin=SKIN[i % 3], hc=HAIR[i % 5], k=i, phone=False)
        im.alpha_composite(pen.image())
        return finish_cam(im, self.word, t, self.d, self.src)


# ----------------------------------------------------------------------------- top-down table
class FedTable(Kind):
    def __init__(self, scene, spec):
        super().__init__(scene, spec)
        p = self.p
        self.n = int(p.get("seats", 12))
        self.at = float(p.get("at", 0))
        self.every = float(p.get("seat_every", .12))
        self.ev(self.at, "m_draw")
        for i in range(self.n):
            if i % 3 == 0:
                self.ev(self.at + .2 + i * self.every, "m_thud")
        self.word = str(scene.sc.get("cam", "drift"))

    def seats(self, cx, cy, rx, ry):
        out = []
        n = self.n
        side = (n - 2) // 2
        for i in range(side):
            x = cx - rx * .72 + i * (rx * 1.44) / max(side - 1, 1)
            out.append((x, cy - ry - 70, 90))
            out.append((x, cy + ry + 70, -90))
        out.append((cx - rx - 70, cy, 0))
        out.append((cx + rx + 70, cy, 180))
        order = sorted(range(len(out)), key=lambda j: math.atan2(out[j][1] - cy, out[j][0] - cx))
        return [out[j] for j in order][:n]

    def frame(self, t):
        if "rd_tabletop" not in _C:
            im = lit_rd(cx=W * .45, cy=H * .45, a=90, col=(40, 50, 70))
            pen = Pen()
            for i in range(0, W, 120):                                  # carpet pattern
                pen.line([(i, 0), (i, H)], (44, 40, 60), 2)
            im.alpha_composite(pen.image())
            _C["rd_tabletop"] = im
        big = Image.new("RGBA", (W, H), (12, 16, 24, 255))
        big.alpha_composite(_C["rd_tabletop"])
        cx, cy, rx, ry = 900, 480, 520, 190
        big.alpha_composite(stage_pool(cx, cy, 760, 420, 170, (255, 206, 140)))
        pen = Pen()
        pen.ell(cx, cy + 10, rx + 10, ry + 12, fill=(30, 20, 14))
        pen.ell(cx, cy, rx, ry, fill=(122, 74, 44))
        pen.ell(cx, cy, rx - 26, ry - 22, fill=(140, 88, 52))
        for i in range(6):
            pen.line([(cx - rx + 80, cy - 60 + i * 24), (cx + rx - 80, cy - 60 + i * 24)], (150, 98, 60), 2)
        pen.ell(cx, cy, 60, 30, fill=(214, 170, 40))                     # centre seal
        im_seats = self.seats(cx, cy, rx, ry)
        for i, (x, y, ang) in enumerate(im_seats):
            st = self.at + .15 + i * self.every
            k = ease(prog(t, st, st + .35))
            q = math.radians(ang)
            ox, oy = -math.cos(q) * 0, -math.sin(q) * 0
            dx, dy = math.cos(q) * 1, math.sin(q) * 1
            pen.ell(x - dx * 18, y - dy * 18, 40, fill=(40, 46, 60))       # chair
            if k > 0:
                px, py = x - dx * 120 * (1 - k), y - dy * 120 * (1 - k)
                pen.ell(px, py, 46, 30 if abs(dy) > .5 else 46, fill=SUITS[i % 5])
                pen.ell(px, py, 46 if abs(dy) > .5 else 30, 30 if abs(dy) > .5 else 46, fill=SUITS[i % 5])
                pen.ell(px, py, 24, fill=HAIR[i % 5])
            fk = out_back(prog(t, st + .25, st + .5))
            if fk > 0:
                fx, fy = x + dx * 70, y + dy * 70
                pen.rect(fx - 28 * fk, fy - 20 * fk, fx + 28 * fk, fy + 20 * fk, fill=(230, 200, 120) if i % 2 else (200, 220, 236))
        big.alpha_composite(pen.image())
        glow(big, "ell", (cx - 140, cy - 90, cx + 140, cy + 90), (255, 220, 160), 110 * (.8 + .2 * math.sin(t * 3)), 40)
        ang = -2.5 + 5 * ease(min(t / max(self.d, .1), 1))
        big = big.rotate(ang, resample=Image.BILINEAR, center=(cx, cy), fillcolor=(12, 16, 24, 255))
        e = ease(min(t / max(self.d, .1), 1))
        big = cam_xform(big, 1.08 + .05 * e if self.word != "pull" else 1.13 - .05 * e)
        footer(big, self.src)
        return big


# ----------------------------------------------------------------------------- roll-call vote
class FedVote(Kind):
    def __init__(self, scene, spec):
        super().__init__(scene, spec)
        p = self.p
        self.n = int(p.get("n", 12))
        self.yes = int(p.get("yes", self.n))
        self.at = float(p.get("at", 0))
        self.every = float(p.get("tick_every", .12))
        self.tally = bool(p.get("tally", True))
        self.ev(self.at, "m_draw")
        for i in range(self.n):
            if i % 2 == 0:
                self.ev(self.at + .3 + i * self.every, "m_ping")
        self.gavel = self.at + .3 + self.n * self.every + .35
        self.ev(self.gavel, "m_thud")
        self.word = str(scene.sc.get("cam", "pull"))

    def frame(self, t):
        im = lit_rd(cx=W * .4, cy=H * .5, a=120, col=(60, 70, 90))
        pen = Pen()                                                     # back wall drape + seal
        for i in range(14):
            pen.rect(i * 140, 0, i * 140 + 120, 560, fill=(34, 40, 60), a=200)
        pen.ell(720, 220, 90, fill=(214, 170, 40), a=120)
        pen.ell(720, 220, 70, outline=(240, 210, 120), width=4, a=140)
        im.alpha_composite(pen.image())
        x0, x1 = 110, 1290
        pen = Pen()
        hs = []
        for i in range(self.n):
            x = x0 + 50 + i * (x1 - x0 - 100) / max(self.n - 1, 1)
            h = 360 + (i % 3) * 14
            fy = 900
            hs.append((x, fy, h))
            style = ("short", "bald", "long", "short", "bun")[i % 5]
            if style in ("long", "bun"):
                hair(pen, x, fy, h, t, style, HAIR[i % 5], k=i, back=True)
            person(pen, x, fy, h, t, body=SUITS[i % 5], pants=(30, 32, 40), skin=SKIN[i % 3], hat=None, expr="neutral", k=i * .7,
                   gaze=math.sin(t + i) * .5, stripes=False)
            pen.poly([(x - .03 * h, fy - .74 * h), (x, fy - .64 * h), (x + .03 * h, fy - .74 * h)], (240, 240, 240))   # shirt
            pen.line([(x, fy - .73 * h), (x, fy - .6 * h)], ((150, 40, 40), (40, 60, 120), (120, 100, 40))[i % 3], .02 * h)
            hair(pen, x, fy, h, t, style, HAIR[i % 5], k=i)
        im.alpha_composite(pen.image())
        pen = Pen()
        pen.rect(x0 - 40, 680, x1 + 40, 720, fill=(150, 104, 66))
        pen.rect(x0 - 30, 720, x1 + 30, 960, fill=(96, 62, 40))
        for i in range(8):
            pen.line([(x0 + i * 160, 730), (x0 + i * 160, 950)], (80, 52, 34), 4)
        im.alpha_composite(pen.image())
        pen = Pen()
        done = 0
        for i, (x, fy, h) in enumerate(hs):
            st = self.at + .3 + i * self.every
            if t >= st and i < self.yes:
                tick(pen, x, fy - h - 40, 30, (t - st) / .3, col=GOLD, a=255)
                done += 1
        im.alpha_composite(pen.image())
        for i, (x, fy, h) in enumerate(hs):
            st = self.at + .3 + i * self.every
            if 0 <= t - st < .3 and i < self.yes:
                glow(im, "ell", (x - 60, fy - h - 100, x + 60, fy - h + 20), GOLD, 160 * (1 - (t - st) / .3), 20)
        if self.tally:
            pen = Pen()
            bx, by = 1450, 160
            pen.rect(bx - 20, by - 20, bx + 400, by + 250, fill=(8, 12, 18), a=235)
            pen.rect(bx - 20, by - 20, bx + 400, by + 250, outline=GOLD, width=3)
            s = f"{done:2d}"
            for j, ch in enumerate(s):
                if ch.strip():
                    seg7(pen, bx + 10 + j * 90, by + 70, 66, 140, SEG[ch], GOLD)
            seg7(pen, bx + 280, by + 70, 66, 140, SEG["0"], (120, 126, 136), 140)
            pen.line([(bx + 200, by + 110), (bx + 240, by + 110)], (150, 156, 166), 8)
            tick(pen, bx + 80, by + 25, 22, 1.0, col=GOLD)
            pen.line([(bx + 296, by + 6), (bx + 336, by + 46)], (130, 136, 146), 7)
            pen.line([(bx + 336, by + 6), (bx + 296, by + 46)], (130, 136, 146), 7)
            im.alpha_composite(pen.image())
        g = prog(t, self.gavel - .25, self.gavel)
        if t > self.at:                                                 # gavel lifts then taps
            pen = Pen()
            bx_, by_ = 1200, 676                                         # sound block on the table top
            lift = (1 - g) if t < self.gavel else prog(t, self.gavel + .15, self.gavel + .6)
            q = math.radians(-35 * lift)                                 # handle pivots at its right end
            px_, py_ = bx_ + 150, by_ - 40
            hx_, hy_ = px_ - math.cos(q) * 150, py_ + math.sin(q) * 150 * -1
            pen.ell(bx_, by_, 52, 12, fill=(60, 38, 24))
            pen.rect(bx_ - 52, by_ - 14, bx_ + 52, by_, fill=(84, 54, 34))
            pen.line([(px_, py_), (hx_, hy_)], (150, 100, 56), 10)
            pen.rect(hx_ - 22, hy_ - 34, hx_ + 22, hy_ + 18, fill=(100, 62, 36))
            pen.rect(hx_ - 22, hy_ - 14, hx_ + 22, hy_ - 6, fill=GOLD)
            gx = bx_
            im.alpha_composite(pen.image())
            if 0 <= t - self.gavel < .25:
                glow(im, "ell", (gx - 100, 600, gx + 100, 720), GOLD, 180 * (1 - (t - self.gavel) / .25), 20)
        return finish_cam(im, self.word, t, self.d, self.src, shake=.4 * (1 - prog(t, self.gavel, self.gavel + .2)) if t > self.gavel else 0)


# ----------------------------------------------------------------------------- quarter point
class RateQuarter(Kind, _RailMixin):
    def __init__(self, scene, spec):
        super().__init__(scene, spec)
        p = self.p
        self.v0, self.v1 = float(p.get("from", 4.0)), float(p.get("to", 4.25))
        self.at = float(p.get("at", 0))
        self.lift = float(p.get("lift_at", .6))
        self.ev(self.at, "m_pan")
        self.ev(self.lift, "m_draw")
        self.ev(self.lift + .8, "m_thud")
        self.ev(self.lift + .95, "m_ping")
        self.word = str(scene.sc.get("cam", "push"))

    def frame(self, t):
        im = lit_rd(cx=W * .45, cy=H * .45, a=150)
        drift_grid(im, t, a=18)
        x = 420
        lo, hi = self.v0 - 1.5, self.v1 + 1.25
        pen = Pen()
        Y, labs = self.rail(im, pen, x, 140, 900, lo, hi, 1.0, .25, w=100)
        land = prog(t, self.lift + .55, self.lift + .8)
        top = self.v0 + (self.v1 - self.v0) * (1 if land >= 1 else 0)
        self.block(im, pen, x, Y(lo) + 6, Y(self.v0), GOLD, w=100)
        im.alpha_composite(pen.image())
        self.labels(im, x, labs, w=100, size=36)
        # whole point bar cut into four (to the right)
        bx0, bx1, by0, by1 = 760, 1500, 340, 470
        sw = (bx1 - bx0) / 4
        k_in = ease(prog(t, self.at, self.at + .4))
        lift = prog(t, self.lift, self.lift + .3)
        fly = ease(prog(t, self.lift + .3, self.lift + .8))
        pen = Pen()
        for i in range(4):
            sx0 = bx0 + i * sw + 6
            if i == 0 and lift > 0:
                continue
            pen.rect(sx0, by0 + (1 - k_in) * 60, sx0 + sw - 12, by1 + (1 - k_in) * 60, fill=mix(GOLD, (0, 0, 0), .1), a=int(255 * k_in))
            pen.rect(sx0, by0 + (1 - k_in) * 60, sx0 + sw - 12, by0 + 26 + (1 - k_in) * 60, fill=mix(GOLD, WHITE, .3), a=int(255 * k_in))
        for i in range(1, 4):
            pen.line([(bx0 + i * sw, by0 - 20), (bx0 + i * sw, by1 + 20)], WHITE, 3, int(200 * prog(t, self.at + .3, self.at + .6)))
        if lift > 0:                                                    # the quarter slice lifts, flies, lands on the block
            sx0, sy0 = bx0 + 6, by0 - 80 * ease(lift)
            tx0, ty0 = x - 44, Y(self.v1)
            th = Y(self.v0) - Y(self.v1)
            cx0 = sx0 + (tx0 - sx0) * fly
            cy0 = sy0 + (ty0 - sy0) * fly - math.sin(fly * math.pi) * 160
            w_ = (sw - 12) + (88 - (sw - 12)) * fly
            h_ = (by1 - by0) + (th - (by1 - by0)) * fly
            pen.rect(cx0, cy0, cx0 + w_, cy0 + h_, fill=mix(GOLD, WHITE, .1 + .2 * (1 - fly)))
            pen.rect(cx0, cy0, cx0 + w_, cy0 + 12, fill=mix(GOLD, WHITE, .45))
        im.alpha_composite(pen.image())
        text(im, ((bx0 + bx1) / 2, by1 + 90), "1 POINT", 34, (180, 190, 200), int(200 * k_in))
        # magnifier slides over the rail top
        mk = ease(prog(t, self.at, self.at + .7))
        mx, my = lerp(1100, x, mk), lerp(780, Y(self.v1) - 10, mk)
        R = 130
        crop = im.crop((int(mx - R / 2), int(my - R / 2), int(mx + R / 2), int(my + R / 2))).resize((2 * R, 2 * R), Image.BILINEAR)
        mask = Image.new("L", (2 * R, 2 * R), 0)
        ImageDraw.Draw(mask).ellipse((0, 0, 2 * R - 1, 2 * R - 1), fill=255)
        im.paste(crop, (int(mx - R), int(my - R)), mask)
        pen = Pen()
        pen.ell(mx, my, R, outline=(220, 226, 236), width=10)
        pen.ell(mx, my, R, fill=(200, 240, 255), a=24)
        q = math.radians(45)
        pen.line([(mx + math.cos(q) * R, my + math.sin(q) * R), (mx + math.cos(q) * (R + 150), my + math.sin(q) * (R + 150))], (60, 66, 78), 26)
        im.alpha_composite(pen.image())
        if land > 0:
            for v in (self.v0, self.v1):
                glow(im, "line", [(x - 60, Y(v)), (x + 60, Y(v))], GOLD, 200 * (.6 + .4 * math.sin(t * 7)), 10, 10)
            if land < 1 or 0 <= t - self.lift - .8 < .3:
                glow(im, "ell", (x - 120, Y(self.v1) - 80, x + 120, Y(self.v1) + 60), GOLD, 160, 26)
        return finish_cam(im, self.word, t, self.d, self.src)


# ----------------------------------------------------------------------------- staircase
class RateSteps(Kind):
    def __init__(self, scene, spec):
        super().__init__(scene, spec)
        p = self.p
        self.steps = [(str(s[0]), float(s[1]), float(s[2])) for s in (p.get("steps") or [])]
        self.at = float(p.get("at", 0))
        self.climb = float(p.get("climb_at", .4))
        self.gap = float(p.get("climb_every", .8))
        self.count = bool(p.get("count", True))
        for i in range(len(self.steps) - 1):
            self.ev(self.climb + i * self.gap + .35, "m_thud")
        self.ev(self.at, "m_draw")
        self.word = str(scene.sc.get("cam", "pull"))

    def frame(self, t):
        im = lit_rd(cx=W * .42, cy=H * .5, a=150)
        drift_grid(im, t, a=16)
        n = len(self.steps)
        sw, sh, dep = 330, 150, 90
        bx, by = 190, 830
        tops = []
        pen = Pen()
        for i, (lab, lo, hi) in enumerate(self.steps):
            k = out_back(prog(t, self.at + i * .12, self.at + i * .12 + .4))
            x0 = bx + i * sw
            top = by - (i + 1) * sh * k
            pen.poly([(x0, top), (x0 + sw, top), (x0 + sw + dep, top - dep * .6), (x0 + dep, top - dep * .6)], (70, 110, 150))
            pen.rect(x0, top, x0 + sw, by, fill=NAVY_P)
            pen.poly([(x0 + sw, top), (x0 + sw + dep, top - dep * .6), (x0 + sw + dep, by - dep * .6), (x0 + sw, by)], (20, 30, 46))
            pen.line([(x0, top), (x0 + sw, top)], TEAL_L, 3, 200)
            tops.append((x0 + sw / 2 + dep / 2, top - dep * .3, lab, lo, hi, x0, top))
        im.alpha_composite(pen.image())
        for (cx, cy, lab, lo, hi, x0, top) in tops:
            text(im, (x0 + 165, top + 50), lab, 34, (200, 214, 226), 255)
            text(im, (x0 + 165, top + 100), f"{fmt(lo)}-{fmt(hi)}%", 28, mix(GOLD, WHITE, .3), 220)
        # gold cube hops step to step
        idx, f = 0, 0.0
        for i in range(n - 1):
            s0 = self.climb + i * self.gap
            if t >= s0:
                idx, f = i, prog(t, s0, s0 + .35)
        a, b = tops[idx], tops[min(idx + 1, n - 1)]
        cx = a[0] + (b[0] - a[0]) * f
        cy = a[1] + (b[1] - a[1]) * f - math.sin(f * math.pi) * 120
        land = 1 - prog(t, self.climb + idx * self.gap + .35, self.climb + idx * self.gap + .55) if f >= 1 else 0
        sq = 1 - .18 * land
        pen = Pen()
        c = 46
        pen.poly([(cx - c, cy - c * 1.6 * sq), (cx + c, cy - c * 1.6 * sq), (cx + c + 26, cy - c * 1.6 * sq - 18), (cx - c + 26, cy - c * 1.6 * sq - 18)], mix(GOLD, WHITE, .35))
        pen.rect(cx - c, cy - c * 1.6 * sq, cx + c, cy, fill=GOLD)
        pen.poly([(cx + c, cy - c * 1.6 * sq), (cx + c + 26, cy - c * 1.6 * sq - 18), (cx + c + 26, cy - 18), (cx + c, cy)], mix(GOLD, (0, 0, 0), .3))
        im.alpha_composite(pen.image())
        glow(im, "ell", (cx - 90, cy - 120, cx + 90, cy + 20), GOLD, 90 + 80 * land, 24)
        if self.count:
            climbs = sum(1 for i in range(n - 1) if t >= self.climb + i * self.gap + .35)
            pen = Pen()
            px, py = 1480, 170
            pen.rect(px - 110, py - 60, px + 110, py + 60, fill=(10, 16, 26), a=235)
            pen.rect(px - 110, py - 60, px + 110, py + 60, outline=GOLD, width=3)
            updown(pen, px - 55, py, 30, GOLD, up=True)
            im.alpha_composite(pen.image())
            pop = 1 + .25 * (1 - prog(t, self.climb + (climbs - 1) * self.gap + .35, self.climb + (climbs - 1) * self.gap + .6)) if climbs else 1
            text(im, (px + 40, py + 4), f"{climbs}", int(80 * pop), mix(GOLD, WHITE, .3))
        return finish_cam(im, self.word, t, self.d, self.src)


# ----------------------------------------------------------------------------- trio, Rate Desk palette
class TrioRD(Trio):
    """maps_bb.Trio with teal glass plinths and credit card / car key / house items; marks up (red flash + up tick) /
    down (teal down tick) / None (waits, softly breathing)."""

    def __init__(self, scene, spec):
        super().__init__(scene, spec)
        self.marks = list(self.p.get("marks") or [None] * len(self.items))
        while len(self.marks) < len(self.items):
            self.marks.append(None)
        for i, m in enumerate(self.marks):
            if m:
                self.ev(self.at[i] + self.draw + .2, "m_ping")

    def _plinths(self):
        key = ("trio_rd", self.xs)
        if key not in _C:
            im = backdrop().copy()
            im.alpha_composite(stage_pool(W / 2, 760, 1250, 420, 150, (30, 110, 110)))
            pen = Pen()
            pen.rect(0, 900, W, H, fill=(8, 14, 22), a=180)
            for x in self.xs:
                pen.poly([(x - 150, self.TOPY), (x + 150, self.TOPY), (x + 170, 920), (x - 170, 920)], (30, 130, 120), 80)
                pen.ell(x, 920, 170, 26, fill=(30, 130, 120), a=80)
                pen.ell(x, self.TOPY, 150, 28, fill=(80, 210, 190), a=110)
                pen.ell(x, self.TOPY, 150, 28, outline=(150, 245, 230), width=3, a=220)
                pen.line([(x - 150, self.TOPY), (x - 170, 920)], (150, 245, 230), 2, 150)
                pen.line([(x + 150, self.TOPY), (x + 170, 920)], (150, 245, 230), 2, 150)
            im.alpha_composite(pen.image())
            _C[key] = im
        return _C[key].copy()

    def frame(self, t):
        im = super().frame(t)
        pen = Pen()
        any_ = False
        for i, (x, m) in enumerate(zip(self.xs, self.marks)):
            st = self.at[i] + self.draw + .2
            if not m or t < st:
                continue
            any_ = True
            k = prog(t, st, st + .3)
            if m == "up":
                updown(pen, x + 140, 330 - 40 * ease(k), 40, RED, up=True, a=int(255 * k))
            else:
                updown(pen, x + 140, 330 + 40 * ease(k), 40, TEAL_L, up=False, a=int(255 * k))
        if any_:
            im.alpha_composite(pen.image())
        for i, (x, m) in enumerate(zip(self.xs, self.marks)):
            st = self.at[i] + self.draw + .2
            if m == "up" and 0 <= t - st < .5:
                glow(im, "ell", (x - 170, 280, x + 170, 620), RED, 150 * (1 - (t - st) / .5), 30)
            if m is None and t > self.at[i] + self.draw:
                glow(im, "ell", (x - 150, 300, x + 150, 600), TEAL, 50 + 30 * math.sin(t * 3), 30)
        return im

    def _credit_card(self, pen, x, y, f, q):
        w, h = 300, 190
        ang = math.radians(-8 + 4 * math.sin(q * 1.4))

        def P(u, v):
            return (x + u * math.cos(ang) - v * math.sin(ang), y + u * math.sin(ang) + v * math.cos(ang))
        out = [P(-w / 2, -h / 2), P(w / 2, -h / 2), P(w / 2, h / 2), P(-w / 2, h / 2), P(-w / 2, -h / 2)]
        if f >= 1:
            pen.poly(out[:-1], (40, 70, 140), 240)
            pen.poly([P(-w / 2, -h / 2 + 40), P(w / 2, -h / 2 + 40), P(w / 2, -h / 2 + 70), P(-w / 2, -h / 2 + 70)], (20, 24, 34), 255)
            pen.poly([P(-w / 2 + 30, -10), P(-w / 2 + 80, -10), P(-w / 2 + 80, 30), P(-w / 2 + 30, 30)], GOLD, 255)
            for k in range(4):
                pen.line([P(-w / 2 + 30 + k * 60, 60), P(-w / 2 + 70 + k * 60, 60)], (200, 210, 230), 6)
        partial(pen, [out], f, WHITE, 4)

    def _car_key(self, pen, x, y, f, q):
        sw = math.sin(q * 2.4) * 8
        polys = [ring(x - 60, y - 20 + sw * .2, 60, 70, 40), [(x, y - 20), (x + 140, y - 20 + sw * .3)],
                 [(x + 80, y - 20), (x + 80, y + 10)], [(x + 120, y - 20), (x + 120, y + 4)]]
        if f >= 1:
            pen.ell(x - 60, y - 20 + sw * .2, 60, 70, fill=(40, 44, 54))
            pen.ell(x - 60, y - 40 + sw * .2, 14, fill=RED)
            pen.ell(x - 60, y + 4 + sw * .2, 10, fill=(150, 156, 166))
            pen.line([(x, y - 20), (x + 140, y - 20 + sw * .3)], (200, 204, 212), 18)
        partial(pen, polys, f, WHITE if f < 1 else (200, 204, 212), 5)

    def _house(self, pen, x, y, f, q):
        s = 230
        polys = [[(x - s * .55, y + s * .4), (x - s * .55, y - s * .1), (x, y - s * .5), (x + s * .55, y - s * .1), (x + s * .55, y + s * .4),
                  (x - s * .55, y + s * .4)], [(x - s * .1, y + s * .4), (x - s * .1, y + s * .1), (x + s * .1, y + s * .1), (x + s * .1, y + s * .4)]]
        if f >= 1:
            house(pen, x, y + s * .4, s * 1.0, TEAL, lit=.6 + .4 * math.sin(q * 3))
        partial(pen, polys, f, TEAL_L, 4)
