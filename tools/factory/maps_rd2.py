"""Rate Desk batch 2a (fed-hike-mortgage-down full, 2026-12-18, Opus director): same house look as maps_rd (navy + teal
(18, 165, 148), Fed GOLD, RED for cost / up), lit + moving from frame one, bottom-right ~30% x 34% (presenter window) kept
free of key content, no word that repeats the narration (units / dates / month initials only), SFX events per reveal,
unknown modes raise.

  bank_night:  {mode lend|cushion}. lend {send_at, coins}: two lit bank buildings at night either side of a glowing bridge,
               a gold coin stack slides left -> right, the moon rises. cushion {squish_at}: a small bank building drops onto a
               soft teal pillow resting on a gold slab (squash / stretch), holds.
  calendar_rd: {mode night|weeks|back}. night {spin_at, return_at}: wall clock + window, hands race 12 h, moon sets / sun
               rises, the day page flips once, the coin stack slides back with one tiny extra coin. weeks {month, circle,
               pins_at}: true Mon-first December 2026 wall calendar, the 9th circled gold, pins pop on it, earlier days tick
               off. back {months, dur}: pages fly backwards month by month (month tabs only).
  short_loan:  {item card, flip_at, dir up}: a credit card slides across a dark counter under a lamp; the APR slip beside it
               flips +0.00 -> +0.25 (prime follows the Fed hike) with a red up tick.
  coin_jar:    {mode savings|fill|stacks}. savings {drip_at}: glass jar at a bank window, teal coins drip in faster, a %
               tag with a teal up tick. fill {color, years}: red coins drop, year marks slide behind, the jar fills.
               stacks {n, every}: n small coin stacks pop in a row, month initials under them.
  term_ribbon: {mode compare|cut|service|loan}. compare {unroll_at}: a tiny moon block blinks out, a house at the start of
               a long teal year ribbon that unrolls. cut {cut_at, at_year}: the ribbon unrolls, scissors snip it, the rest
               falls. service {bills}: envelopes ride along the ribbon, year marks slide. loan {amount, build_at}: house +
               gold coin tower with a $ counter, then the ribbon wraps round both.
"""
import math

import numpy as np
from PIL import Image

from .maps_bb import RED, WHITE, _C, partial, ring
from .maps_bb2 import glow, text
from .maps_ff import GOLD, H, W, Kind, backdrop, stage_pool
from .maps_rd import NAVY_P, TEAL, TEAL_L, drift_grid, finish_cam, house, lerp, lit_rd, motes, updown
from .maps_stage import Pen
from .tech import ease, mix, out_back, prog

RD2_KINDS = ("bank_night", "calendar_rd", "short_loan", "coin_jar", "term_ribbon")
MODES = {"bank_night": ("lend", "cushion"), "calendar_rd": ("night", "weeks", "back"), "short_loan": ("card",),
         "coin_jar": ("savings", "fill", "stacks"), "term_ribbon": ("compare", "cut", "service", "loan")}
DEFAULT = {"bank_night": "lend", "calendar_rd": "night", "short_loan": "card", "coin_jar": "savings", "term_ribbon": "compare"}
MONTHS = ("JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC")
COIN_COL = {"gold": GOLD, "teal": TEAL, "red": RED}
CREAM = (238, 234, 222)


def _mode(k, p):
    return str(p.get("item" if k == "short_loan" else "mode", DEFAULT[k]))


def supported(k, p):
    if k not in RD2_KINDS:
        return False
    if _mode(k, p) not in MODES[k]:
        return False
    if k == "short_loan" and str(p.get("dir", "up")) not in ("up", "down"):
        return False
    if k == "coin_jar" and str(p.get("color", "teal")) not in COIN_COL:
        return False
    if k == "calendar_rd" and _mode(k, p) == "weeks" and str(p.get("month", "DEC")) != "DEC":
        return False                                                    # only the true Dec 2026 layout is drawn
    return True


def make(scene, k):
    p = scene.sc[k]
    if not supported(k, p):
        raise ValueError(f"maps_rd2: unsupported {k} spec {p!r}")
    return {"bank_night": BankNight, "calendar_rd": CalendarRD, "short_loan": ShortLoan, "coin_jar": CoinJar,
            "term_ribbon": TermRibbon}[k](scene, p)


# ----------------------------------------------------------------------------- shared drawing
def coin(pen, x, y, rx, col=GOLD, a=255, th=None):
    """one coin seen at 3/4: rim (thickness th) + face + inner ring."""
    ry = rx * .34
    th = rx * .26 if th is None else th
    dark = mix(col, (0, 0, 0), .42)
    pen.rect(x - rx, y, x + rx, y + th, fill=dark, a=a)
    pen.ell(x, y + th, rx, ry, fill=dark, a=a)
    pen.ell(x, y, rx, ry, fill=col, a=a)
    pen.ell(x, y, rx * .72, ry * .72, outline=mix(col, (255, 255, 255), .35), width=max(rx * .06, 1.5), a=a)
    pen.line([(x - rx, y + th * .5), (x + rx, y + th * .5)], mix(col, (255, 255, 255), .12), max(th * .18, 1.2), a)
    pen.line([(x - rx * .98, y + th), (x + rx * .98, y + th)], mix(col, (0, 0, 0), .62), max(th * .12, 1.2), a)


def coin_stack(pen, x, base, n, rx=40, col=GOLD, a=255, pop=None, t=0.0):
    """n coins stacked upward from base; pop = list of per-coin 0..1 drop progress (None = all in)."""
    th = rx * .26
    for i in range(n):
        k = 1.0 if pop is None else pop[i]
        if k <= 0:
            continue
        y = base - i * th - (1 - out_back(k)) * 90
        coin(pen, x + 3 * math.sin(i * 2.7), y, rx, col, int(a * min(k * 2, 1)), th)
    return base - n * th


def night_sky(key, top=(6, 12, 28), bot=(28, 46, 78), hz=760):
    if key not in _C:
        yy = np.clip(np.linspace(0, 1, H, dtype=np.float32) * H / hz, 0, 1)[:, None, None]
        arr = np.array(top, np.float32) * (1 - yy) + np.array(bot, np.float32) * yy
        im = Image.fromarray(np.broadcast_to(arr, (H, W, 3)).astype(np.uint8)).convert("RGBA")
        bd = backdrop()
        im = Image.blend(im, bd, .25)
        _C[key] = im
    return _C[key].copy()


def stars(pen, t, n=70, seed=11, y1=560):
    rng = np.random.default_rng(seed)
    for x, y, ph in zip(rng.uniform(0, W, n), rng.uniform(0, y1, n), rng.uniform(0, 6.3, n)):
        pen.ell(x, y, 1.6 + .8 * math.sin(t * 3 + ph), fill=(230, 236, 255), a=int(120 + 100 * math.sin(t * 2.2 + ph)))


def bank(pen, cx, base, w, h, col=(206, 210, 220), lit=1.0, t=0.0, a=255, seed=3):
    """classic bank: steps, columns, pediment, lit windows between the columns."""
    x0, x1, top = cx - w / 2, cx + w / 2, base - h
    dark = mix(col, (0, 0, 0), .45)
    pen.rect(x0, top + h * .22, x1, base, fill=mix(col, (0, 0, 0), .2), a=a)
    pen.poly([(x0 - 22, top + h * .24), (cx, top), (x1 + 22, top + h * .24)], col, a)            # pediment
    pen.poly([(x0 + 26, top + h * .2), (cx, top + h * .06), (x1 - 26, top + h * .2)], dark, a)
    pen.rect(x0 - 22, top + h * .22, x1 + 22, top + h * .29, fill=mix(col, (255, 255, 255), .15), a=a)
    n = 5
    rng = np.random.default_rng(seed)
    for i in range(n):
        px = x0 + w * (.1 + .8 * i / (n - 1))
        pen.rect(px - w * .035, top + h * .29, px + w * .035, base - h * .1, fill=col, a=a)
        pen.rect(px - w * .02, top + h * .29, px - w * .005, base - h * .1, fill=mix(col, (255, 255, 255), .4), a=a)
        if i < n - 1:
            wx = px + w * .1
            fl = .75 + .25 * math.sin(t * (2 + rng.uniform(0, 3)) + rng.uniform(0, 6))
            pen.rect(wx - w * .04, top + h * .38, wx + w * .04, top + h * .6, fill=mix((40, 50, 66), (255, 210, 130), lit * fl), a=a)
    for i in range(3):
        pen.rect(x0 - 10 - i * 14, base - h * .1 + i * h * .034, x1 + 10 + i * 14, base - h * .1 + (i + 1) * h * .034,
                 fill=mix(col, (0, 0, 0), .1 + i * .08), a=a)


# ----------------------------------------------------------------------------- bank_night
class BankNight(Kind):
    def __init__(self, scene, spec):
        super().__init__(scene, spec)
        p = self.p
        self.mode = _mode("bank_night", p)
        self.at = float(p.get("at", 0))
        self.word = str(scene.sc.get("cam", "pan-r"))
        if self.mode == "lend":
            self.send = float(p.get("send_at", .5))
            self.n = int(p.get("coins", 6))
            self.ev(self.at, "m_draw")
            self.ev(self.send, "m_pan")
            self.ev(self.send + 1.35, "m_ping")
        else:
            self.squish = float(p.get("squish_at", .4))
            self.ev(self.at, "m_draw")
            self.ev(self.squish, "m_thud")
            self.ev(self.squish + .45, "m_ping")

    def frame(self, t):
        return self._lend(t) if self.mode == "lend" else self._cushion(t)

    def _lend(self, t):
        im = night_sky("rd2_night")
        im.alpha_composite(stage_pool(W * .45, 640, 1100, 420, 120, (40, 90, 120)))
        pen = Pen()
        stars(pen, t)
        mk = ease(t / max(self.d, .1))                                  # moon rises
        mx, my = 1530, 430 - 260 * mk
        im.alpha_composite(pen.image())
        glow(im, "ell", (mx - 110, my - 110, mx + 110, my + 110), (200, 220, 255), 90, 40)
        pen = Pen()
        pen.ell(mx, my, 52, fill=(236, 238, 226))
        for cx_, cy_, r_ in ((-14, -10, 9), (12, 14, 7), (8, -20, 5)):
            pen.ell(mx + cx_, my + cy_, r_, fill=(210, 212, 204))
        rng = np.random.default_rng(5)                                  # far skyline
        x = -20
        while x < W:
            bw, bh = rng.uniform(60, 130), rng.uniform(90, 260)
            pen.rect(x, 760 - bh, x + bw, 760, fill=(16, 24, 40))
            for j in range(int(bh // 30)):
                if rng.random() < .35:
                    pen.rect(x + 12, 760 - bh + 12 + j * 30, x + 20, 760 - bh + 20 + j * 30, fill=(255, 206, 120), a=120)
            x += bw + rng.uniform(4, 20)
        pen.rect(0, 760, W, H, fill=(10, 16, 28))
        pen.rect(0, 760, W, 766, fill=(40, 60, 80))
        for i in range(26):                                             # river: light streaks shimmer
            yy = 800 + i * 11
            xx = (i * 173 + t * 60 * (1 + i % 3)) % (W + 300) - 150
            pen.line([(xx, yy), (xx + 90 + 40 * (i % 4), yy)], (60, 110, 140) if i % 3 else (200, 170, 90), 3, 140)
        bank(pen, 330, 860, 470, 520, t=t, seed=3)
        bank(pen, 1060, 860, 470, 520, t=t + 1.3, seed=8)
        im.alpha_composite(pen.image())
        # glowing bridge between the two banks
        bx0, bx1, by = 566, 824, 690
        pts = [(lerp(bx0, bx1, u), by - math.sin(u * math.pi) * 70) for u in np.linspace(0, 1, 40)]
        k_b = ease(prog(t, self.at, self.at + .45))
        glow(im, "line", pts, TEAL, 150 * k_b * (.8 + .2 * math.sin(t * 4)), 14, 20)
        pen = Pen()
        partial(pen, [pts], k_b, TEAL_L, 7)
        for u in np.linspace(.08, .92, 9):
            x_, y_ = lerp(bx0, bx1, u), by - math.sin(u * math.pi) * 70
            if u <= k_b:
                pen.line([(x_, y_), (x_, by + 40)], (60, 140, 140), 3)
        pen.line([(bx0, by + 40), (bx1, by + 40)], (60, 140, 140), 5, int(255 * k_b))
        im.alpha_composite(pen.image())
        # the coin stack: coins pop in at the left door, slide across the bridge, land at the right door
        pop = [prog(t, self.at + .05 + i * (max(self.send - .1, .3) / self.n), self.at + .25 + i * (max(self.send - .1, .3) / self.n))
               for i in range(self.n)]
        f = ease(prog(t, self.send, self.send + 1.3))
        u = f
        sx = lerp(470, 920, u)
        uu = min(max((sx - bx0) / (bx1 - bx0), 0), 1)
        sy = 730 - math.sin(uu * math.pi) * 70
        pen = Pen()
        coin_stack(pen, sx, sy, self.n, 54, GOLD, pop=pop)
        im.alpha_composite(pen.image())
        glow(im, "ell", (sx - 90, sy - 120, sx + 90, sy + 30), GOLD, 60 + 30 * math.sin(t * 6), 26)
        arr = prog(t, self.send + 1.3, self.send + 1.7)
        if 0 < arr < 1:
            glow(im, "ell", (1060 - 240, 420, 1060 + 240, 860), GOLD, 120 * (1 - arr), 40)
        return finish_cam(im, self.word, t, self.d, self.src)

    def _cushion(self, t):
        im = lit_rd(cx=W * .42, cy=H * .5, a=170, col=(46, 120, 130))
        drift_grid(im, t, a=16)
        pen = Pen()
        motes(pen, t, n=20, col=TEAL_L, a=60)
        cx, sl_top = 760, 800                                           # gold slab (isometric)
        pen.poly([(cx - 460, sl_top), (cx + 380, sl_top), (cx + 470, sl_top - 70), (cx - 370, sl_top - 70)], mix(GOLD, WHITE, .3))
        pen.rect(cx - 460, sl_top, cx + 380, sl_top + 130, fill=GOLD)
        pen.poly([(cx + 380, sl_top), (cx + 470, sl_top - 70), (cx + 470, sl_top + 60), (cx + 380, sl_top + 130)], mix(GOLD, (0, 0, 0), .3))
        im.alpha_composite(pen.image())
        land = t - self.squish
        sq = 0.0
        if land > 0:
            sq = .34 * math.exp(-land * 5.5) * math.cos(land * 15)        # damped squash
        ph = 170 * (1 - sq)                                             # pillow height
        py1 = sl_top - 34
        py0 = py1 - ph
        pw = 360 * (1 + sq * .4)
        if land > 0:
            k = min(land / .5, 1)
            glow(im, "ell", (cx - 430, py0 - 60, cx + 430, py1 + 50), TEAL, 150 * (1 - k) + 60, 36)
        pen = Pen()
        pen.ell(cx, py1, pw, 34, fill=mix(TEAL, (0, 0, 0), .35))
        pen.rect(cx - pw, py0 + 30, cx + pw, py1, fill=TEAL)
        pen.ell(cx, py0 + 30, pw, 40, fill=mix(TEAL, WHITE, .25))
        for i in (-1, 1):                                               # stitched seams
            pen.line([(cx + i * pw * .55, py0 + 40), (cx + i * pw * .6, py1 - 8)], mix(TEAL, (0, 0, 0), .2), 4)
        pen.ell(cx - pw * .4, py0 + 24, pw * .3, 10, fill=mix(TEAL, WHITE, .5))
        # bank drops in from above, lands on the pillow
        fall = prog(t, self.at, self.squish)
        fall = fall * fall
        by = lerp(py0 + 40 - 240, py0 + 40, fall) if t < self.squish else py0 + 40
        stretch = 1 + .12 * (prog(t, self.at, self.squish) if t < self.squish else 0) - (sq * .6 if land > 0 else 0)
        bh = 380 * stretch
        bank(pen, cx, by, 380 / max(stretch, .8) ** .5, bh, t=t, seed=4)
        im.alpha_composite(pen.image())
        return finish_cam(im, self.word, t, self.d, self.src)


# ----------------------------------------------------------------------------- calendar_rd
def clock(pen, cx, cy, r, hour_a, min_a, a=255):
    pen.ell(cx, cy, r + 14, fill=(40, 46, 58), a=a)
    pen.ell(cx, cy, r, fill=CREAM, a=a)
    for i in range(12):
        q = math.radians(i * 30)
        r0 = r * (.8 if i % 3 else .72)
        pen.line([(cx + math.sin(q) * r0, cy - math.cos(q) * r0), (cx + math.sin(q) * r * .92, cy - math.cos(q) * r * .92)], (40, 46, 58),
                 r * (.035 if i % 3 else .06), a)
    for ang, ln, wd, col in ((hour_a, .5, .07, (30, 36, 46)), (min_a, .78, .045, (30, 36, 46))):
        pen.line([(cx, cy), (cx + math.sin(ang) * r * ln, cy - math.cos(ang) * r * ln)], col, r * wd, a)
    pen.ell(cx, cy, r * .06, fill=RED, a=a)


class CalendarRD(Kind):
    def __init__(self, scene, spec):
        super().__init__(scene, spec)
        p = self.p
        self.mode = _mode("calendar_rd", p)
        self.at = float(p.get("at", 0))
        self.word = str(scene.sc.get("cam", "push"))
        if self.mode == "night":
            self.spin, self.ret = float(p.get("spin_at", .2)), float(p.get("return_at", 2.2))
            self.ev(self.spin, "m_pan")
            self.ev((self.spin + self.ret) / 2, "m_draw")
            self.ev(self.ret + .5, "m_thud")
            self.ev(self.ret + .7, "m_ping")
        elif self.mode == "weeks":
            self.circle = int(p.get("circle", 9))
            self.pins = float(p.get("pins_at", .5))
            self.ev(self.at, "m_draw")
            for i in range(4):
                self.ev(self.pins + i * .32, "m_ping")
        else:
            self.n = int(p.get("months", 12))
            self.dur = float(p.get("dur", 2.0))
            self.ev(self.at, "m_pan")
            self.ev(self.at + self.dur, "m_thud")
            self.ev(self.at + self.dur + .1, "m_ping")

    def frame(self, t):
        return getattr(self, "_" + self.mode)(t)

    def _night(self, t):
        im = lit_rd(cx=W * .5, cy=H * .45, a=140, col=(40, 70, 100))
        k = prog(t, self.spin, self.ret - .2)                           # 0 night .. 1 morning
        pen = Pen()
        wx0, wy0, wx1, wy1 = 170, 130, 760, 620                          # window: sky goes night -> dawn
        for i in range(24):
            y0 = wy0 + (wy1 - wy0) * i / 24
            c_n = mix((8, 14, 34), (20, 34, 64), i / 24)
            c_d = mix((90, 150, 210), (255, 196, 140), (i / 24) ** 1.4)
            pen.rect(wx0, y0, wx1, y0 + (wy1 - wy0) / 24 + 1, fill=mix(c_n, c_d, k))
        im.alpha_composite(pen.image())
        mx, my = lerp(560, 640, k), lerp(240, 700, k)                    # moon sets
        sx, sy = lerp(300, 330, k), lerp(720, 330, k)                    # sun rises
        lay = Pen()
        lay.ell(sx, sy, 62, fill=(255, 212, 110), a=int(255 * min(k * 1.6, 1)))
        lay.ell(mx, my, 44, fill=(236, 238, 226), a=int(255 * (1 - k)))
        sk = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        sk.alpha_composite(lay.image())
        if k > .15:
            glow(sk, "ell", (sx - 140, sy - 140, sx + 140, sy + 140), (255, 200, 120), 120 * k, 40)
        mask = Image.new("L", (W, H), 0)
        from PIL import ImageDraw
        ImageDraw.Draw(mask).rectangle((wx0, wy0, wx1, wy1), fill=255)
        im.paste(sk, (0, 0), Image.composite(sk, Image.new("RGBA", (W, H)), mask).split()[3])
        pen = Pen()
        rng = np.random.default_rng(9)
        for i in range(10):                                             # rooftops in the window
            bx, bh = wx0 + i * 60, rng.uniform(40, 150)
            pen.rect(bx, wy1 - bh, bx + 56, wy1, fill=mix((14, 20, 34), (60, 70, 90), k))
        pen.rect(wx0, wy0, wx1, wy1, outline=(80, 90, 108), width=14)
        pen.line([((wx0 + wx1) / 2, wy0), ((wx0 + wx1) / 2, wy1)], (80, 90, 108), 10)
        pen.line([(wx0, (wy0 + wy1) / 2), (wx1, (wy0 + wy1) / 2)], (80, 90, 108), 10)
        # wall clock: 12 hours race past
        sp = ease(prog(t, self.spin, self.ret - .3))
        hour_a = math.radians(-60 + 360 * sp) + .02 * math.sin(t * 3)
        min_a = math.radians(360 * 12 * sp) + (0 if sp < 1 else .04 * math.sin(t * 5))
        clock(pen, 1150, 330, 190, hour_a, min_a)
        # desk + day page
        pen.rect(0, 760, W, H, fill=(42, 30, 22))
        pen.rect(0, 760, W, 772, fill=(84, 60, 40))
        im.alpha_composite(pen.image())
        glow(im, "ell", (1150 - 240, 90, 1150 + 240, 570), (255, 230, 180), 40 + 30 * sp * (1 - sp) * 4, 40)
        flip = prog(t, (self.spin + self.ret) / 2 - .2, (self.spin + self.ret) / 2 + .2)
        pen = Pen()
        dx0, dy0, dx1, dy1 = 900, 560, 1120, 750
        pen.rect(dx0, dy0, dx1, dy1, fill=CREAM)
        pen.rect(dx0, dy0, dx1, dy0 + 46, fill=RED)
        im.alpha_composite(pen.image())
        text(im, ((dx0 + dx1) / 2, dy0 + 24), "DEC", 30, WHITE)
        day = "9" if flip < .5 else "10"
        text(im, ((dx0 + dx1) / 2, dy0 + 120), day, 100, (40, 44, 54))
        if 0 < flip < 1:                                                # the old page peels up and away
            pen = Pen()
            hh = (dy1 - dy0 - 46) * (1 - flip)
            pen.poly([(dx0, dy0 + 46), (dx1, dy0 + 46), (dx1 + 30 * flip, dy0 + 46 + hh), (dx0 - 30 * flip, dy0 + 46 + hh)], (225, 220, 205),
                     int(255 * (1 - flip * .5)))
            im.alpha_composite(pen.image())
        # coin stack slides back with one tiny extra coin
        r = prog(t, self.ret, self.ret + .55)
        if r > 0:
            pen = Pen()
            cx = lerp(W + 120, 520, ease(r))
            top = coin_stack(pen, cx, 960, 8, 72, GOLD)
            ek = prog(t, self.ret + .5, self.ret + .8)
            if ek > 0:
                coin(pen, cx, top - 8 - 50 * (1 - out_back(ek)), 24, mix(GOLD, WHITE, .25), int(255 * min(ek * 2, 1)))
            im.alpha_composite(pen.image())
            if ek > 0:
                glow(im, "ell", (cx - 70, top - 70, cx + 70, top + 30), TEAL_L, 150 * (.6 + .4 * math.sin(t * 8)), 18)
        return finish_cam(im, self.word, t, self.d, self.src)

    def _weeks(self, t):
        im = lit_rd(cx=W * .4, cy=H * .45, a=150)
        drift_grid(im, t, a=14)
        x0, y0, x1, y1 = 400, 70, 1320, 930
        pen = Pen()
        pen.rect(x0 + 14, y0 + 18, x1 + 14, y1 + 18, fill=(0, 0, 0), a=90)
        pen.rect(x0, y0, x1, y1, fill=CREAM)
        pen.rect(x0, y0, x1, y0 + 120, fill=RED)
        for i in range(2):
            pen.ell(x0 + 180 + i * (x1 - x0 - 360), y0 - 6, 16, fill=(60, 64, 74))
        im.alpha_composite(pen.image())
        text(im, ((x0 + x1) / 2, y0 + 62), "DEC", 80, WHITE)
        cw, ch = (x1 - x0) / 7, (y1 - y0 - 180) / 5
        for i, dname in enumerate("MTWTFSS"):
            text(im, (x0 + cw * (i + .5), y0 + 150), dname, 30, (120, 124, 134))
        weeks = [[0, 1, 2, 3, 4, 5, 6], [7, 8, 9, 10, 11, 12, 13], [14, 15, 16, 17, 18, 19, 20], [21, 22, 23, 24, 25, 26, 27],
                 [28, 29, 30, 31, 0, 0, 0]]                             # true Mon-first December 2026
        cells = {}
        pen = Pen()
        for r_, wk in enumerate(weeks):
            for c_, dd in enumerate(wk):
                cx, cy = x0 + cw * (c_ + .5), y0 + 180 + ch * (r_ + .5)
                pen.line([(x0 + cw * c_, y0 + 180 + ch * r_), (x0 + cw * (c_ + 1), y0 + 180 + ch * r_)], (210, 206, 196), 2)
                if dd:
                    cells[dd] = (cx, cy)
        im.alpha_composite(pen.image())
        for dd, (cx, cy) in cells.items():
            text(im, (cx, cy), str(dd), 52, (50, 54, 64))
        pen = Pen()                                                     # earlier days tick off one by one
        for dd in range(1, self.circle):
            f = prog(t, self.at + .1 + (dd - 1) * .1, self.at + .3 + (dd - 1) * .1)
            if f > 0 and dd in cells:
                cx, cy = cells[dd]
                partial(pen, [[(cx - 34, cy - 30), (cx + 34, cy + 30)]], f, (150, 150, 158), 6)
        cx, cy = cells[self.circle]                                     # the 9th, circled gold (already)
        pts = ring(cx, cy, 58, 46, 50, -100, 250)
        partial(pen, [pts], min(.6 + prog(t, self.at, self.at + .4) * .4, 1), GOLD, 8)
        im.alpha_composite(pen.image())
        glow(im, "ell", (cx - 80, cy - 70, cx + 80, cy + 70), GOLD, 60 + 40 * math.sin(t * 4), 24)
        pen = Pen()                                                     # pins pop on the 9th from many hands
        rng = np.random.default_rng(21)
        pin_cols = [(220, 60, 60), (60, 140, 220), (40, 180, 120), (240, 180, 40), (180, 90, 200), (240, 120, 60)]
        for i in range(10):
            f = prog(t, self.pins + i * .16, self.pins + i * .16 + .14)
            if f <= 0:
                continue
            ang = rng.uniform(0, 6.28)
            rr = rng.uniform(20, 70)
            px, py = cx + math.cos(ang) * rr, cy + math.sin(ang) * rr * .7 - 10
            s = out_back(f)
            pen.line([(px, py), (px + 6, py + 22 * s)], (180, 180, 190), 3)
            pen.ell(px, py, 13 * s, fill=pin_cols[i % len(pin_cols)])
            pen.ell(px - 4 * s, py - 4 * s, 4 * s, fill=WHITE, a=170)
        im.alpha_composite(pen.image())
        return finish_cam(im, self.word, t, self.d, self.src)

    def _back(self, t):
        im = lit_rd(cx=W * .42, cy=H * .45, a=150)
        drift_grid(im, t, a=14)
        x0, y0, x1, y1 = 420, 150, 1140, 860
        per = self.dur / max(self.n, 1)
        idx = min(int(max(t - self.at, 0) / per), self.n)
        f = (max(t - self.at, 0) - idx * per) / per if idx < self.n else 1.0
        months = [MONTHS[(11 - i) % 12] for i in range(self.n + 1)]       # DEC, NOV, ... back to DEC
        cur = months[idx]
        nxt = months[min(idx + 1, self.n)]

        def page(pen_im, name, yoff, rot, a=255):
            lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            p = Pen()
            p.rect(x0, y0, x1, y1, fill=CREAM, a=a)
            p.rect(x0, y0, x1, y0 + 150, fill=RED if name == "DEC" else TEAL, a=a)
            for r_ in range(5):
                for c_ in range(7):
                    gx, gy = x0 + 30 + c_ * 96, y0 + 178 + r_ * 104
                    p.rect(gx, gy, gx + 80, gy + 88, fill=(222, 218, 206), a=a)
            lay.alpha_composite(p.image())
            text(lay, ((x0 + x1) / 2, y0 + 78), name, 96, WHITE, a)
            if rot or yoff:
                lay = lay.rotate(rot, resample=Image.BILINEAR, center=((x0 + x1) / 2, y0), translate=(0, yoff))
            pen_im.alpha_composite(lay)
        pen = Pen()
        for i in range(3):                                              # page block thickness
            pen.rect(x0 + 8 + i * 6, y0 + 10 + i * 6, x1 + 8 + i * 6, y1 + 10 + i * 6, fill=(200, 196, 184), a=200)
        im.alpha_composite(pen.image())
        if idx < self.n:
            page(im, cur, 0, 0)
            e = ease(f)                                                 # the older page drops in from above
            page(im, nxt, -900 * (1 - e), 18 * (1 - e), int(255 * min(e * 3, 1)))
        else:
            land = prog(t, self.at + self.dur, self.at + self.dur + .25)
            page(im, months[-1], -14 * math.sin(land * math.pi), 0)
            glow(im, "rect", (x0 - 30, y0 - 30, x1 + 30, y0 + 180), RED, 70 + 50 * math.sin(t * 4), 30)
        return finish_cam(im, self.word, t, self.d, self.src)


# ----------------------------------------------------------------------------- short_loan
def counter_bg(key="rd2_counter"):
    if key not in _C:
        im = lit_rd(cx=W * .45, cy=H * .3, a=120, col=(40, 80, 100))
        p = Pen()
        p.poly([(0, 560), (W, 560), (W, H), (0, H)], (24, 22, 26))
        rng = np.random.default_rng(3)
        for i in range(40):                                             # stone grain
            y = rng.uniform(570, H)
            p.line([(rng.uniform(0, W), y), (rng.uniform(0, W), y + rng.uniform(-6, 6))], (36, 34, 40), 2)
        p.rect(0, 556, W, 566, fill=(60, 58, 64))
        im.alpha_composite(p.image())
        im.alpha_composite(stage_pool(W * .42, 760, 640, 260, 130, (255, 214, 160)))
        _C[key] = im
    return _C[key].copy()


class ShortLoan(Kind):
    def __init__(self, scene, spec):
        super().__init__(scene, spec)
        p = self.p
        self.at = float(p.get("at", 0))
        self.flip = float(p.get("flip_at", .6))
        self.up = str(p.get("dir", "up")) == "up"
        self.word = str(scene.sc.get("cam", "pan-r"))
        self.ev(self.at, "m_pan")
        self.ev(self.flip, "m_draw")
        self.ev(self.flip + .4, "m_ping")

    def frame(self, t):
        im = counter_bg()
        lx = 800 + 8 * math.sin(t * 1.4)
        from .maps_bb import _layer, soft
        from PIL import ImageDraw
        gl = _layer()
        ImageDraw.Draw(gl).polygon([(lx - 50, 0), (lx + 50, 0), (lx + 520, 980), (lx - 520, 980)], fill=(255, 220, 160, 44))
        soft(im, gl, 40)
        pen = Pen()
        pen.poly([(lx - 90, 70), (lx + 90, 70), (lx + 40, 0), (lx - 40, 0)], (36, 40, 50))
        pen.ell(lx, 74, 60, 14, fill=(255, 236, 190))
        im.alpha_composite(pen.image())
        # credit card slides in from the left and settles with a slight turn
        k = ease(prog(t, self.at, self.at + .55))
        cx, cy = lerp(-260, 640, k), 770
        ang = math.radians(lerp(-24, -7, k) + 1.5 * math.sin(t * 1.3))
        w, h = 420, 265

        def P(u, v):
            return (cx + u * math.cos(ang) - v * math.sin(ang), cy + u * math.sin(ang) + v * math.cos(ang))
        pen = Pen()
        pen.poly([(x + 16, y + 20) for x, y in (P(-w / 2, -h / 2), P(w / 2, -h / 2), P(w / 2, h / 2), P(-w / 2, h / 2))], (0, 0, 0), 110)
        pen.poly([P(-w / 2, -h / 2), P(w / 2, -h / 2), P(w / 2, h / 2), P(-w / 2, h / 2)], (30, 56, 120))
        pen.poly([P(-w / 2, -h / 2), P(w / 2, -h / 2), P(w / 2, -h / 2 + 90), P(-w / 2, -h / 2 + 150)], (44, 80, 160))
        pen.poly([P(-w / 2 + 40, -30), P(-w / 2 + 110, -30), P(-w / 2 + 110, 22), P(-w / 2 + 40, 22)], GOLD)
        for j in range(4):
            pen.line([P(-w / 2 + 40 + j * 90, 72), P(-w / 2 + 104 + j * 90, 72)], (200, 210, 230), 8)
        pen.ell(*P(w / 2 - 70, h / 2 - 50), 26, fill=RED, a=220)
        pen.ell(*P(w / 2 - 40, h / 2 - 50), 26, fill=(240, 170, 40), a=220)
        im.alpha_composite(pen.image())
        sh = (int(255 * prog(t, self.at + .2, self.at + .7)))           # glint sweeps across
        if sh > 0:
            g = (t * .8) % 1.6
            glow(im, "line", [P(-w / 2 + g * 500 - 100, -h / 2), P(-w / 2 + g * 500 - 180, h / 2)], WHITE, 60, 10, 30)
        # APR slip: +0.00 -> +0.25 flips, red up tick (prime follows the Fed's quarter point)
        sk = out_back(prog(t, self.at + .25, self.at + .6))
        if sk > 0:
            sx0, sy0 = 960, 250
            pen = Pen()
            pen.rect(sx0 + 10, sy0 + 14, sx0 + 470 + 10, sy0 + 230 + 14, fill=(0, 0, 0), a=100)
            pen.rect(sx0, sy0 + (1 - sk) * 40, sx0 + 470, sy0 + 230 + (1 - sk) * 40, fill=(12, 18, 28), a=int(240 * min(sk, 1)))
            pen.rect(sx0, sy0 + (1 - sk) * 40, sx0 + 470, sy0 + 230 + (1 - sk) * 40, outline=RED if t > self.flip else TEAL, width=4)
            im.alpha_composite(pen.image())
            text(im, (sx0 + 70, sy0 + 40), "APR", 30, (170, 180, 196), int(255 * min(sk, 1)))
            fk = prog(t, self.flip, self.flip + .35)
            val = .25 * fk if self.up else -.25 * fk
            digits = f"{val:+.2f}%"
            if 0 < fk < 1:
                digits = f"+0.{int(t * 40) % 10}{int(t * 70) % 10}%"
            text(im, (sx0 + 240, sy0 + 135), digits, 100, RED if fk >= 1 and self.up else WHITE, int(255 * min(sk, 1)))
            if fk > .5:
                pen = Pen()
                updown(pen, sx0 + 430, sy0 + 140 - 30 * ease(prog(t, self.flip + .2, self.flip + .5)), 26, RED if self.up else TEAL_L,
                       up=self.up, a=int(255 * prog(t, self.flip + .2, self.flip + .4)))
                im.alpha_composite(pen.image())
            if 0 < t - self.flip - .35 < .5:
                glow(im, "rect", (sx0 - 20, sy0 - 20, sx0 + 490, sy0 + 250), RED, 120 * (1 - (t - self.flip - .35) / .5), 30)
        return finish_cam(im, self.word, t, self.d, self.src)


# ----------------------------------------------------------------------------- coin_jar
def jar(pen, cx, base, w, h, level, col, a=255):
    """glass jar: back wall, coin fill (0..1), front glass + rim + highlights. returns the fill top y."""
    x0, x1, top = cx - w / 2, cx + w / 2, base - h
    pen.rect(x0, top + 40, x1, base, fill=(120, 170, 190), a=40)
    fy = base - (h - 60) * level
    if level > 0:
        pen.rect(x0 + 8, fy, x1 - 8, base - 8, fill=mix(col, (0, 0, 0), .2))
        pen.ell(cx, fy, w / 2 - 8, 22, fill=col)
        for i in range(int((base - fy) // 26)):                         # coin edges in the fill
            yy = base - 14 - i * 26
            pen.line([(x0 + 12, yy), (x1 - 12, yy)], mix(col, (0, 0, 0), .4), 2, 160)
    pen.ell(cx, base, w / 2, 26, outline=(150, 190, 204), width=4)
    pen.line([(x0, top + 40), (x0, base)], (150, 190, 204), 5)
    pen.line([(x1, top + 40), (x1, base)], (150, 190, 204), 5)
    pen.rect(cx - w * .36, top, cx + w * .36, top + 40, fill=(150, 160, 172), a=a)
    pen.ell(cx, top, w * .36, 14, fill=(190, 198, 210), a=a)
    pen.rect(cx - 40, top - 4, cx + 40, top + 4, fill=(40, 44, 54), a=a)                  # coin slot
    pen.line([(x0 + 26, top + 70), (x0 + 26, base - 40)], (150, 180, 192) if level * (h - 60) < 40 else mix(col, WHITE, .45), 10)
    return fy


class CoinJar(Kind):
    def __init__(self, scene, spec):
        super().__init__(scene, spec)
        p = self.p
        self.mode = _mode("coin_jar", p)
        self.at = float(p.get("at", 0))
        self.col = COIN_COL[str(p.get("color", "teal" if self.mode != "stacks" else "gold"))]
        self.word = str(scene.sc.get("cam", "drift"))
        if self.mode == "savings":
            self.drip = float(p.get("drip_at", .4))
            self.ev(self.at, "m_draw")
            self.ev(self.drip + .6, "m_ping")
        elif self.mode == "fill":
            self.years = int(p.get("years", 30))
            self.ev(self.at, "m_pan")
            self.ev(self.d - .6, "m_thud")
            self.ev(.9, "m_ping")
        else:
            self.n = int(p.get("n", 12))
            self.every = float(p.get("every", .18))
            self.ev(self.at, "m_draw")
            for i in range(0, self.n, 3):
                self.ev(self.at + i * self.every + .1, "m_ping")
            self.ev(self.at + self.n * self.every + .2, "m_thud")

    def frame(self, t):
        return getattr(self, "_" + self.mode)(t)

    def _drops(self, pen, t, cx, top, fy, rate, t0, col, seed=1):
        """coins falling into the slot at `rate` per second from t0 (each falls in 0.35 s)."""
        if t < t0:
            return
        n = int((t - t0) * rate) + 1
        for i in range(max(0, n - 4), n):
            st = t0 + i / rate
            f = (t - st) / .35
            if 0 <= f <= 1:
                y = lerp(top - 240, fy, f * f)
                coin(pen, cx + 6 * math.sin(i * 1.7), y, 38, col)

    def _savings(self, t):
        im = lit_rd(cx=W * .4, cy=H * .45, a=160, col=(40, 100, 110))
        pen = Pen()                                                     # arched bank window + counter
        ax0, ax1, ay0, ay1 = 220, 1180, 90, 640
        pen.rect(ax0, ay0 + 200, ax1, ay1, fill=(26, 40, 58))
        pen.ell((ax0 + ax1) / 2, ay0 + 200, (ax1 - ax0) / 2, 200, fill=(26, 40, 58))
        for i in range(1, 4):
            x = ax0 + (ax1 - ax0) * i / 4
            pen.line([(x, ay0 + 40), (x, ay1)], (70, 84, 104), 8)
        pen.line([(ax0, ay0 + 260), (ax1, ay0 + 260)], (70, 84, 104), 8)
        pen.rect(0, 640, W, H, fill=(54, 40, 30))
        pen.rect(0, 640, W, 656, fill=(96, 72, 50))
        im.alpha_composite(pen.image())
        glow(im, "ell", (ax0, ay0, ax1, ay1), (120, 190, 210), 40 + 10 * math.sin(t * 2), 60)
        rate = 2.0 if t < self.drip else 2.0 + 5.0 * prog(t, self.drip, self.drip + .6)
        level = .34 + .08 * prog(t, self.drip, self.d)
        pen = Pen()
        cx, base = 720, 960
        fy = base - (560 - 60) * level
        self._drops(pen, t, cx, base - 560, fy, rate, self.at - .3, self.col)
        jar(pen, cx, base, 440, 560, level, self.col)
        im.alpha_composite(pen.image())
        # % tag on a string from the jar neck, teal up tick
        tk = out_back(prog(t, self.at + .2, self.at + .6))
        sw = math.sin(t * 2.6) * 4
        tx, ty = 1110 + sw, 470
        pen = Pen()
        pen.line([(cx + 150, base - 540), (tx - 100, ty)], (200, 200, 190), 3)
        pen.poly([(tx - 80, ty - 60), (tx + 80, ty - 60), (tx + 80, ty + 60), (tx - 80, ty + 60), (tx - 110, ty)], CREAM, int(255 * min(tk, 1)))
        pen.ell(tx - 82, ty, 8, fill=(80, 80, 80), a=int(255 * min(tk, 1)))
        upk = prog(t, self.drip + .4, self.drip + .8)
        if upk > 0:
            updown(pen, tx + 130, ty + 10 - 36 * ease(upk), 30, TEAL, up=True, a=int(255 * upk))
        im.alpha_composite(pen.image())
        text(im, (tx + 6, ty + 4), "%", int(90 * max(tk, .01)), TEAL, int(255 * min(tk, 1)))
        if 0 < t - self.drip - .6 < .5:
            glow(im, "ell", (tx - 120, ty - 100, tx + 180, ty + 100), TEAL, 140 * (1 - (t - self.drip - .6) / .5), 26)
        return finish_cam(im, self.word, t, self.d, self.src)

    def _fill(self, t):
        im = lit_rd(cx=W * .4, cy=H * .5, a=150, col=(70, 50, 60))
        drift_grid(im, t, col=(120, 60, 60), a=12)
        span = 1500                                                     # year ruler slides behind the jar
        f = ease(t / max(self.d, .1))
        off = -f * span * .8
        pen = Pen()
        y = 300
        pen.rect(0, y - 4, W, y + 4, fill=(90, 70, 80), a=160)
        im.alpha_composite(pen.image())
        pen = Pen()
        labs = []
        for yr in range(1, self.years + 1):
            x = 200 + yr * 80 + off
            if -50 < x < W + 50:
                big = yr % 5 == 0
                pen.line([(x, y - (26 if big else 12)), (x, y + (26 if big else 12))], (200, 150, 150), 4 if big else 2, 200)
                if big:
                    labs.append((x, yr))
        im.alpha_composite(pen.image())
        for x, yr in labs:
            text(im, (x, y - 64), f"{yr}", 44, (230, 190, 190), 230)
        text(im, (150, y - 64), "YR", 34, (200, 160, 160), 200)
        level = .08 + .86 * ease(prog(t, self.at, self.d - .3))
        pen = Pen()
        cx, base = 700, 960
        fy = base - (560 - 60) * level
        self._drops(pen, t, cx, base - 560, fy, 9.0, self.at - .3, self.col, seed=2)
        jar(pen, cx, base, 420, 560, level, self.col)
        im.alpha_composite(pen.image())
        if level > .9:
            glow(im, "ell", (cx - 260, base - 620, cx + 260, base - 420), RED, 110 * (.6 + .4 * math.sin(t * 6)), 30)
        return finish_cam(im, self.word, t, self.d, self.src)

    def _stacks(self, t):
        im = lit_rd(cx=W * .4, cy=H * .55, a=150)
        drift_grid(im, t, a=14)
        pen = Pen()
        pen.poly([(60, 600), (1400, 600), (1540, 860), (-80, 860)], (30, 44, 62))
        pen.line([(60, 600), (1400, 600)], TEAL_L, 3)
        im.alpha_composite(pen.image())
        xs = np.linspace(240, 1260, self.n)
        letters = "JFMAMJJASOND"
        pen = Pen()
        tops = []
        for i, x in enumerate(xs):
            st = self.at + i * self.every
            pop = [prog(t, st + j * .03, st + j * .03 + .16) if st > self.at else 1.0 for j in range(16)]
            top = coin_stack(pen, x, 730, 16, 42, self.col, pop=pop)
            tops.append((x, top, st))
        im.alpha_composite(pen.image())
        for i, (x, top, st) in enumerate(tops):
            a = int(255 * prog(t, st, st + .2))
            if a > 0:
                text(im, (x, 810), letters[i % 12], 38, (180, 200, 210), a, face="mont")
            if 0 < t - st - .2 < .35:
                glow(im, "ell", (x - 60, top - 40, x + 60, top + 40), GOLD, 150 * (1 - (t - st - .2) / .35), 20)
        bk = prog(t, self.at, self.at + self.n * self.every + .2)          # a bracket draws over the row
        pen = Pen()
        partial(pen, [[(xs[0] - 50, 470), (xs[0] - 50, 440), (xs[-1] + 50, 440), (xs[-1] + 50, 470)]], bk, GOLD, 5)
        im.alpha_composite(pen.image())
        done = self.at + self.n * self.every + .2
        if t > done:                                                    # a light sweep across the finished row
            g = (t - done) * 1400
            glow(im, "rect", (100 + g - 80, 560, 100 + g + 80, 800), GOLD, 70, 40)
        return finish_cam(im, self.word, t, self.d, self.src)


# ----------------------------------------------------------------------------- term_ribbon
def ribbon(im, x0, y, length, f, t, year_px, scroll=0.0, a=255, bend=0.0):
    """teal year ribbon from x0 to x0 + length * f (unrolled part) with year ticks every year_px (labels every 5 years)."""
    L = length * f
    pen = Pen()
    pts_top = [(x0 + u, y - 34 + math.sin((u + scroll) / 140 + t * 2) * 6 + bend * (u / max(length, 1)) ** 2) for u in np.linspace(0, L, 60)]
    pts_bot = [(x, yy + 68) for x, yy in pts_top]
    if L > 2:
        pen.poly(pts_top + pts_bot[::-1], TEAL, a)
        pen.line(pts_top, TEAL_L, 3, a)
    im.alpha_composite(pen.image())
    labels = []
    pen = Pen()
    yr = 1
    while True:
        u = yr * year_px - scroll
        if u > L:
            break
        if u >= 0:
            x = x0 + u
            yy = y - 34 + math.sin((u + scroll) / 140 + t * 2) * 6 + bend * (u / max(length, 1)) ** 2
            big = yr % 5 == 0
            pen.line([(x, yy + 6), (x, yy + (54 if big else 22))], (220, 250, 245), 4 if big else 2, a)
            if big:
                labels.append((x, yy + 104, yr))
        yr += 1
        if yr > 400:
            break
    im.alpha_composite(pen.image())
    for x, yy, yr in labels:
        text(im, (x, yy), f"{yr}", 34, (210, 240, 236), a)
    if 0 < f < 1:                                                       # the roll at the unrolling end
        ex = x0 + L
        ey = y + math.sin((L + scroll) / 140 + t * 2) * 6 + bend * (L / max(length, 1)) ** 2
        pen = Pen()
        pen.ell(ex, ey, 30, 46, fill=mix(TEAL, (0, 0, 0), .25), a=a)
        pen.ell(ex, ey, 12, 18, fill=mix(TEAL, (0, 0, 0), .55), a=a)
        im.alpha_composite(pen.image())


def envelope(pen, x, y, s=1.0, a=255):
    w, h = 90 * s, 60 * s
    pen.rect(x - w / 2, y - h / 2, x + w / 2, y + h / 2, fill=CREAM, a=a)
    pen.line([(x - w / 2, y - h / 2), (x, y + h * .1), (x + w / 2, y - h / 2)], (170, 166, 150), 3 * s, a)
    pen.rect(x + w * .22, y - h * .4, x + w * .42, y - h * .1, fill=TEAL, a=a)


class TermRibbon(Kind):
    YEAR = 40                                                           # px per year (30 years = 1200 px)

    def __init__(self, scene, spec):
        super().__init__(scene, spec)
        p = self.p
        self.mode = _mode("term_ribbon", p)
        self.at = float(p.get("at", 0))
        self.word = str(scene.sc.get("cam", "push"))
        if self.mode == "compare":
            self.unroll = float(p.get("unroll_at", .6))
            self.ev(self.at + .1, "m_ping")
            self.ev(self.unroll, "m_draw")
        elif self.mode == "cut":
            self.cut, self.at_year = float(p.get("cut_at", .9)), float(p.get("at_year", 7))
            self.ev(self.at, "m_draw")
            self.ev(self.cut, "m_ping")
            self.ev(self.cut + .6, "m_thud")
        elif self.mode == "service":
            self.bills = int(p.get("bills", 12))
            self.ev(self.at, "m_pan")
            for i in range(3):
                self.ev(self.at + .5 + i * .8, "m_ping")
        else:
            self.amount = float(p.get("amount", 400000))
            self.build = float(p.get("build_at", .3))
            self.ev(self.build, "m_draw")
            self.ev(self.build + 1.6, "m_ping")
            self.ev(self.build + 2.3, "m_pan")

    def frame(self, t):
        return getattr(self, "_" + self.mode)(t)

    def _compare(self, t):
        im = lit_rd(cx=W * .45, cy=H * .45, a=150)
        drift_grid(im, t, a=14)
        # one-night moon block blinks and is gone
        mk = 1 - prog(t, self.unroll - .25, self.unroll + .05)
        if mk > 0:
            s = 1.3 + .4 * out_back(prog(t, self.at, self.at + .3))
            bx, by = 230, 330
            pen = Pen()
            pen.rect(bx - 70 * s, by - 70 * s, bx + 70 * s, by + 70 * s, fill=(20, 28, 52), a=int(255 * mk))
            pen.rect(bx - 70 * s, by - 70 * s, bx + 70 * s, by + 70 * s, outline=(120, 140, 200), width=3, a=int(255 * mk))
            pen.ell(bx, by, 40 * s, fill=(236, 238, 226), a=int(255 * mk))
            pen.ell(bx + 18 * s, by - 10 * s, 36 * s, fill=(20, 28, 52), a=int(255 * mk))
            im.alpha_composite(pen.image())
            glow(im, "rect", (bx - 140, by - 140, bx + 140, by + 140), (150, 170, 255), 60 * mk * (.6 + .4 * math.sin(t * 9)), 24)
        else:
            k = prog(t, self.unroll + .05, self.unroll + .35)
            if k < 1:
                pen = Pen()
                for j in range(8):
                    q = j * .785
                    pen.ell(230 + math.cos(q) * 160 * k, 330 + math.sin(q) * 160 * k, 9 * (1 - k), fill=(200, 210, 255))
                im.alpha_composite(pen.image())
        hx, hy = 300, 680
        pen = Pen()
        house(pen, hx, hy, 280, TEAL, lit=.7 + .3 * math.sin(t * 2.5))
        im.alpha_composite(pen.image())
        f = ease(prog(t, self.unroll, self.d)) * .95
        ribbon(im, hx + 170, 610, 30 * self.YEAR, f, t, self.YEAR)
        return finish_cam(im, self.word, t, self.d, self.src)

    def _cut(self, t):
        im = lit_rd(cx=W * .45, cy=H * .45, a=150)
        drift_grid(im, t, a=14)
        hx, hy = 270, 570
        pen = Pen()
        house(pen, hx, hy, 200, TEAL, lit=.7 + .3 * math.sin(t * 2.5))
        im.alpha_composite(pen.image())
        x0, y = 380, 500
        cutx = x0 + self.at_year * self.YEAR
        f = ease(prog(t, self.at, self.cut - .1))
        if t < self.cut:
            ribbon(im, x0, y, 30 * self.YEAR, f, t, self.YEAR)
        else:
            ribbon(im, x0, y, self.at_year * self.YEAR, 1.0, t, self.YEAR)          # kept short piece
            fall = t - self.cut                                         # the long rest falls away and fades
            lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            rest = 30 * self.YEAR - self.at_year * self.YEAR
            ribbon(lay, cutx + 8, y, rest, 1.0, t, self.YEAR, scroll=self.at_year * self.YEAR, a=255)
            lay = lay.rotate(-min(fall * 22, 40), resample=Image.BILINEAR, center=(cutx, y), translate=(0, 400 * fall * fall))
            fade = max(0.0, 1 - fall / 1.4)
            if fade > 0:
                arr = np.asarray(lay).copy()
                arr[..., 3] = (arr[..., 3] * fade).astype(np.uint8)
                im.alpha_composite(Image.fromarray(arr))
            glow(im, "ell", (cutx - 60, y - 80, cutx + 60, y + 80), TEAL_L, 160 * max(0, 1 - fall / .5), 20)
        # scissors glide in and snip at cut_at
        sk = ease(prog(t, self.at + .2, self.cut - .15))
        sx, sy = lerp(cutx + 200, cutx, sk), lerp(y - 320, y - 30, sk)
        op = .45 * (1 - prog(t, self.cut - .15, self.cut)) + .06 + .25 * (1 - sk) + .2 * prog(t, self.cut + .1, self.cut + .4)
        out_ = prog(t, self.cut + .3, self.cut + .9)
        sy -= 260 * out_
        pen = Pen()
        for s in (-1, 1):                                               # two blades + two red finger loops
            pen.poly([(sx - 8, sy - 10), (sx + s * math.sin(op) * 150, sy + 140), (sx + 8, sy - 10)], (210, 216, 226))
            pen.ell(sx - s * math.sin(op) * 70, sy - 90, 34, 26, outline=RED, width=12)
            pen.line([(sx, sy - 10), (sx - s * math.sin(op) * 60, sy - 64)], RED, 12)
        pen.ell(sx, sy - 10, 9, fill=(80, 84, 96))
        im.alpha_composite(pen.image())
        return finish_cam(im, self.word, t, self.d, self.src)

    def _service(self, t):
        im = lit_rd(cx=W * .45, cy=H * .45, a=150)
        drift_grid(im, t, a=14)
        scroll = t * 150
        ribbon(im, 0, 600, W + 200, 1.0, t, self.YEAR * 2, scroll=scroll)
        pen = Pen()
        n = self.bills
        for i in range(n):                                              # envelopes loop: ride along the top, swing back below
            u = ((t * .35 + i / n) % 1.0)
            if u < .7:
                x = lerp(80, 1700, u / .7)
                y = 500 + 10 * math.sin(u * 30 + i)
            else:
                v = (u - .7) / .3
                x = lerp(1700, 80, v)
                y = 500 + math.sin(v * math.pi) * -300
            if x > 1330 and y > 700:
                continue
            envelope(pen, x, y, 1.25)
        im.alpha_composite(pen.image())
        hk = .5 + .5 * math.sin(t * 2.4)
        glow(im, "rect", (0, 560, W, 680), TEAL, 30 + 30 * hk, 40)
        return finish_cam(im, self.word, t, self.d, self.src)

    def _loan(self, t):
        im = lit_rd(cx=W * .42, cy=H * .5, a=150)
        drift_grid(im, t, a=14)
        hx, base = 470, 800
        tx = 820
        bk = prog(t, self.build, self.build + 1.6)
        n = int(1 + 23 * bk)
        pen = Pen()
        house(pen, hx, base, 300, TEAL, lit=.7 + .3 * math.sin(t * 2.4))
        top = coin_stack(pen, tx, base - 12, n, 80, GOLD)
        im.alpha_composite(pen.image())
        glow(im, "ell", (tx - 120, top - 70, tx + 120, top + 50), GOLD, 90 + 40 * math.sin(t * 5), 24)
        val = int(round(self.amount * bk / 1000.0)) * 1000 if bk < 1 else int(self.amount)
        text(im, (tx, min(top - 90, 400) if bk < 1 else 250), f"${val:,}", 74, mix(GOLD, WHITE, .3))
        # the teal year ribbon wraps round both
        wk = prog(t, self.build + 1.9, self.d - .2)
        if wk > 0:
            cx, cy = (hx + tx) / 2, base - 190
            pts = ring(cx, cy, 400, 290, 90, 200, 200 + 360 * 1.05)
            lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            p = Pen()
            partial(p, [pts], wk, TEAL, 46)
            partial(p, [pts], wk, TEAL_L, 6)
            lay.alpha_composite(p.image())
            glow(im, "line", pts[:max(2, int(len(pts) * wk))], TEAL, 90, 20, 40)
            im.alpha_composite(lay)
        return finish_cam(im, self.word, t, self.d, self.src)
