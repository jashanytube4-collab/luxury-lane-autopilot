"""Barrel Brief batch 3 full-frame kinds (fujairah-back-door plan, 2026-12-18, Opus director).
Same look as maps_bb / maps_bb2 (navy + map noise, gold oil, red = attack, cyan = other traffic, Barrel Brief orange,
Montserrat / Anton). Every kind is lit and moving from frame one, prints no word that repeats the narration (digits, date
chips and '?' only) and emits SFX events (m_draw / m_ping / m_thud / m_pan). Unknown modes raise.
NON-GRAPHIC rule: no people on the attacked ships (hulls, fire glow and smoke only).

  anchor_strike: {mode dive|bow|still, at, name}  side view of a loaded crude tanker at anchor off a dawn coast (low
            freeboard, red boot-top, accommodation aft, anchor chain into a calm sea, Hajar ridge behind).
            dive {drones, hits_at[], fire_at}: delta-wing drones come in from the top-left one at a time and dive on
            the deck; white flash + shock ring per hit, orange fire glow + smoke column from a deck valve at fire_at.
            bow {hit_at}: one drone, one hit on the bow, smoke only. still {clock}: the ship swings on her chain,
            a small clock chip ticks (waiting). name = small ship-name chip (unspoken info only).
  strike_board: {n, crude, at, hits_at[], crude_at, clock}  dark ops wall: n tanker cards in 2 rows under a sweeping
            24-hour ring (00/06/12/18 digits); each hit flashes a card red with an impact mark; at crude_at the first
            `crude` hulls fill dark crude + a barrel icon, the rest stay grey.
  anchorage: {mode wait|hits|count, ships, at, ...}  top-down sea off Fujairah (town grid, port, Hajar ridge on the left
            edge), tankers at anchor bow-to-wind. wait {safe_at, q_at}: green tint spreads from the coast, then a red
            pulse + '?' among the ships. hits {dates[], hits_at[]}: red pulses on 3 ships with date chips.
            count {days[], per_day[], step}: red hull tallies stack in day columns, the last column reaches its number.
  sts:      {mode transfer|interrupted, at, hose_at, cut_at}  two tankers side by side top-down, fenders pop between
            them, a hose arcs across, gold oil pulses through it, deck level gauges (one falls, one rises).
            interrupted: red flash at cut_at, the hose drops, the ships drift apart.
  trio items for maps_bb.Trio: strait / pipe / sts (line art drawing itself on the glass plinths).
"""
import math

import numpy as np
from PIL import Image, ImageDraw

from .maps_bb import GREEN, ORANGE, RED, WHITE, _C, _layer, partial, ring
from .maps_bb2 import B2, text
from .maps_ff import CYAN, GOLD, H, W, backdrop, soft_glow, stage_pool
from .maps_stage import Pen
from .tech import ease, mix, out_back, prog

B3_KINDS = ("anchor_strike", "strike_board", "anchorage", "sts")
MODES = {"anchor_strike": ("dive", "bow", "still"), "strike_board": ("board",), "anchorage": ("wait", "hits", "count"),
         "sts": ("transfer", "interrupted")}
DEFAULT = {"anchor_strike": "dive", "strike_board": "board", "anchorage": "wait", "sts": "transfer"}
CRUDE = (58, 36, 22)
HULL = (34, 38, 48)
BOOT = (176, 50, 42)
DECK = (128, 62, 50)
SMOKE = (44, 42, 46)


def supported(k, p):
    return k in MODES and str(p.get("mode", DEFAULT[k])) in MODES[k]


def make(scene, k):
    p = scene.sc[k]
    if not supported(k, p):
        raise ValueError(f"maps_bb3: unsupported {k} spec {p!r}")
    return {"anchor_strike": AnchorStrike, "strike_board": StrikeBoard, "anchorage": Anchorage, "sts": STS}[k](scene, p)


# ----------------------------------------------------------------------------- shared pieces
def rot(pts, cx, cy, ang):
    c, s = math.cos(ang), math.sin(ang)
    return [(cx + x * c - y * s, cy + x * s + y * c) for x, y in pts]


def clip_below(poly, level):
    """polygon part with y >= level (Sutherland-Hodgman against one horizontal half-plane)."""
    out = []
    n = len(poly)
    for i in range(n):
        p, q = poly[i], poly[(i + 1) % n]
        pin, qin = p[1] >= level, q[1] >= level
        if pin:
            out.append(p)
        if pin != qin:
            k = (level - p[1]) / (q[1] - p[1])
            out.append((p[0] + (q[0] - p[0]) * k, level))
    return out


def drone(pen, x, y, ang, s=1.0, a=255, col=(22, 22, 28)):
    """delta-wing drone silhouette heading `ang` (radians, 0 = right), soft rim light."""
    body = [(34, 0), (18, -5), (-26, -5), (-30, 0), (-26, 5), (18, 5)]
    wing = [(10, 0), (-22, -30), (-28, -30), (-20, 0), (-28, 30), (-22, 30)]
    fins = [(-22, -30), (-30, -36), (-30, -26)], [(-22, 30), (-30, 36), (-30, 26)]
    sc = [[(u * s, v * s) for u, v in shp] for shp in (wing, body) + fins]
    for i, shp in enumerate(sc):
        pen.poly(rot(shp, x, y, ang), col if i != 1 else mix(col, (90, 96, 110), .35), a)
    pen.line(rot([(-18 * s, -26 * s), (8 * s, -2 * s)], x, y, ang), mix(col, (255, 170, 90), .55), 2 * s, a)  # dawn rim on the wing


def bezier(p0, p1, p2, u):
    a = (1 - u) ** 2
    b = 2 * (1 - u) * u
    c = u * u
    return (a * p0[0] + b * p1[0] + c * p2[0], a * p0[1] + b * p1[1] + c * p2[1]), \
           (2 * (1 - u) * (p1[0] - p0[0]) + 2 * u * (p2[0] - p1[0]), 2 * (1 - u) * (p1[1] - p0[1]) + 2 * u * (p2[1] - p1[1]))


def smoke(im, x, y, t0, t, rate=9, rise=130, wind=46, r0=26, r1=150, life=2.6, col=SMOKE, a=210, seed=0):
    """smoke column from (x, y): puffs born every 1/rate s since t0, rising, drifting right, growing, fading."""
    if t < t0:
        return
    lay = _layer()
    d = ImageDraw.Draw(lay)
    n = int((t - t0) * rate) + 1
    for i in range(max(0, n - int(life * rate)), n):
        age = t - (t0 + i / rate)
        if age < 0 or age > life:
            continue
        k = age / life
        jit = math.sin(i * 12.9898 + seed) * 18
        px = x + wind * age + jit * k + 30 * k * k * wind / 46
        py = y - rise * age
        r = r0 + (r1 - r0) * math.sqrt(k)
        al = int(a * (1 - k) ** 1.2 * min(age / .15, 1))
        c = mix(col, (120, 110, 110), .25 * (1 - k))
        d.ellipse((px - r, py - r * .85, px + r, py + r * .85), fill=c + (al,))
    from PIL import ImageFilter
    im.alpha_composite(lay.filter(ImageFilter.GaussianBlur(9)))


def flash(im, pen, x, y, q, big=1.0):
    """impact at age q (s): white flash, orange core, expanding shock ring, sparks."""
    if q < 0 or q > 1.0:
        return
    f = max(0.0, 1 - q / .35)
    if f > 0:
        soft_glow(im, (x, y), 150 * big, 110 * big, (255, 236, 200), 230 * f, 30)
        soft_glow(im, (x, y), 60 * big, 46 * big, (255, 160, 60), 255 * f, 12)
    r = 30 + 260 * big * ease(min(q / .45, 1))
    al = int(150 * max(0.0, 1 - q / .45))
    if al > 0:
        pen.ell(x, y, r, r * .34, outline=(255, 236, 210), width=10 * (1 - q / .45) + 2, a=al)
    for j in range(11):                                                                     # glowing debris arcing out
        ang = -math.pi * (.08 + .84 * j / 10)
        sp = 300 + 140 * ((j * 7) % 3)
        px = x + math.cos(ang) * sp * q
        py = y + math.sin(ang) * sp * q * .9 + 420 * q * q
        a2 = int(255 * max(0.0, 1 - q / .8))
        if a2 > 0:
            pen.ell(px, py, 4.5 * big, fill=(255, 214, 130), a=a2)


def fire(im, pen, x, y, q, s=1.0):
    """orange fire on a deck valve, age q (s): flickering flames + big soft glow (no people)."""
    if q < 0:
        return
    on = min(q / .3, 1.0)
    fl = .85 + .15 * math.sin(q * 23) * math.sin(q * 7.3)
    soft_glow(im, (x, y - 40 * s), 220 * s * on, 150 * s * on, (255, 120, 40), 150 * on * fl, 40)
    for j, (dx, hh, c) in enumerate(((-26, 120, (220, 70, 30)), (0, 170, (250, 130, 40)), (24, 110, (230, 90, 30)),
                                     (-8, 100, (255, 200, 90)), (10, 80, (255, 236, 160)))):
        h = hh * s * on * (.8 + .25 * math.sin(q * (11 + j * 3) + j))
        w = (34 - j * 3) * s
        tip = (x + dx * s + 14 * s * math.sin(q * 9 + j), y - h)
        pen.poly([(x + dx * s - w, y), tip, (x + dx * s + w, y), (x + dx * s, y + 8 * s)], c, int(235 * on))


def ripples(pen, cx, cy, t, n=3, rx=900, ry=40, a=70, period=2.4):
    for i in range(n):
        k = ((t + i * period / n) % period) / period
        pen.ell(cx, cy, rx * (.6 + .5 * k), ry * (.6 + .9 * k), outline=(200, 214, 236), width=2, a=int(a * (1 - k)))


def hull_side(L, fb, bow_left=True):
    """side-view loaded tanker hull polygon around (0, 0) = waterline centre; fb = freeboard (px)."""
    h = L / 2
    pts = [(-h + 70, 0), (-h, -fb - 18), (-h + 40, -fb - 8), (h - 10, -fb), (h, -fb + 4), (h - 20, 0)]
    return pts if bow_left else [(-x, y) for x, y in pts]


def tanker_profile(pen, x, wl, L=1250, fb=72, s=1.0, crude=0.0, col=HULL, a=255, rim=True, bridge=True):
    """loaded crude tanker side view, bow left, waterline at wl; crude 0..1 fills the hull with dark crude (cards)."""
    hp = [(x + u * s, wl + v * s) for u, v in hull_side(L, fb)]
    pen.poly(hp, col, a)
    if crude > 0:
        top = min(p[1] for p in hp)
        lvl = wl - (wl - top) * ease(crude)
        cp = clip_below(hp, lvl)
        if len(cp) >= 3:
            pen.poly(cp, CRUDE, a)
            pen.line([(x - L / 2 * s + 20 * s, lvl), (x + L / 2 * s - 20 * s, lvl)], (110, 74, 40), 2 * s, a)
    pen.poly([(x + (-L / 2 + 66) * s, wl), (x + (-L / 2 + 58) * s, wl - 12 * s), (x + (L / 2 - 16) * s, wl - 12 * s),
              (x + (L / 2 - 20) * s, wl)], BOOT, a)                                       # red boot-top just above the water
    dk = wl - fb * s
    pen.rect(x + (-L / 2 + 40) * s, dk - 12 * s, x + (L / 2 - 10) * s, dk, fill=DECK, a=a)  # deck strip (seen slightly from above)
    pen.line([(x + (-L / 2 + 60) * s, dk - 16 * s), (x + (L / 2 - 240) * s, dk - 16 * s)], (170, 176, 186), 3 * s, a)  # deck pipes
    pen.line([(x + (-L / 2 + 60) * s, dk - 22 * s), (x + (L / 2 - 240) * s, dk - 22 * s)], (130, 136, 148), 2 * s, a)
    for k in range(9):                                                                     # pipe supports
        px = x + (-L / 2 + 90 + k * (L - 340) / 8) * s
        pen.line([(px, dk - 12 * s), (px, dk - 24 * s)], (110, 116, 128), 2 * s, a)
    mx = x + 20 * s                                                                        # manifold + hose crane
    pen.rect(mx - 26 * s, dk - 34 * s, mx + 26 * s, dk - 12 * s, fill=(150, 64, 52), a=a)
    pen.line([(mx + 40 * s, dk - 12 * s), (mx + 40 * s, dk - 110 * s), (mx - 30 * s, dk - 70 * s)], (200, 170, 60), 5 * s, a)
    pen.line([(x + (-L / 2 + 70) * s, dk - 12 * s), (x + (-L / 2 + 70) * s, dk - 90 * s)], (150, 156, 168), 4 * s, a)  # fore mast
    if bridge:
        ax0, ax1 = x + (L / 2 - 230) * s, x + (L / 2 - 50) * s
        pen.rect(ax0, dk - 200 * s, ax1, dk - 12 * s, fill=(226, 228, 232), a=a)            # accommodation block
        pen.rect(ax0 - 30 * s, dk - 214 * s, ax1 + 10 * s, dk - 196 * s, fill=(236, 238, 242), a=a)  # bridge wings
        for r in range(5):
            for c in range(7):
                lit = (r * 7 + c) % 4 == 1
                wx = ax0 + 16 * s + c * 23 * s
                wy = dk - 186 * s + r * 34 * s
                pen.rect(wx, wy, wx + 13 * s, wy + 12 * s, fill=(255, 214, 140) if lit else (60, 70, 86), a=a)
        fx = x + (L / 2 - 110) * s                                                          # funnel, Barrel Brief orange band
        pen.poly([(fx - 30 * s, dk - 200 * s), (fx - 22 * s, dk - 280 * s), (fx + 34 * s, dk - 280 * s), (fx + 30 * s, dk - 200 * s)],
                 (40, 44, 54), a)
        pen.rect(fx - 26 * s, dk - 252 * s, fx + 32 * s, dk - 232 * s, fill=ORANGE, a=a)
        pen.line([(fx - 120 * s, dk - 214 * s), (fx - 120 * s, dk - 300 * s)], (150, 156, 168), 3 * s, a)  # radar mast
    if rim:
        pen.line([(x + (-L / 2) * s, wl - (fb + 18) * s), (x + (-L / 2 + 40) * s, wl - (fb + 8) * s), (x + (L / 2 - 10) * s, dk)],
                 (255, 168, 90), 3 * s, int(a * .7))                                         # dawn rim light on the sheer
    return hp


def tanker_top(pen, x, y, L, B, ang, deck=DECK, a=255, glint=0.0, detail=False):
    """top-down crude tanker heading `ang` (bow = +x before rotation): pointed bow, red-brown deck, white house aft."""
    h = L / 2
    hull = [(h, 0), (h * .78, -B / 2), (-h, -B / 2), (-h - B * .1, 0), (-h, B / 2), (h * .78, B / 2)]
    pen.poly(rot([(u + 4, v + 6) for u, v in hull], x, y, ang), (0, 0, 0), int(a * .35))
    pen.poly(rot(hull, x, y, ang), (40, 44, 54), a)
    pen.poly(rot([(h * .74, -B * .36), (-h * .74, -B * .36), (-h * .74, B * .36), (h * .74, B * .36), (h * .9, 0)], x, y, ang), deck, a)
    if detail:                                                                                  # tank hatches, cross pipes, catwalk
        for k in range(10):
            u = h * .62 - k * h * 1.28 / 9
            pen.ell(*rot([(u, -B * .2)], x, y, ang)[0], B * .06, fill=(170, 90, 70), a=a)
            pen.ell(*rot([(u, B * .2)], x, y, ang)[0], B * .06, fill=(170, 90, 70), a=a)
        for u in (h * .05, -h * .05):
            pen.line(rot([(u, -B * .34), (u, B * .34)], x, y, ang), (206, 210, 218), max(B * .035, 1), a)
        pen.line(rot([(h * .7, B * .09), (-h * .7, B * .09)], x, y, ang), (150, 156, 166), max(B * .025, 1), a)
    pen.line(rot([(h * .7, 0), (-h * .7, 0)], x, y, ang), (196, 200, 208), max(B * .08, 1), a)   # centre pipe
    pen.poly(rot([(-h * .72, -B * .4), (-h * .95, -B * .4), (-h * .95, B * .4), (-h * .72, B * .4)], x, y, ang), (232, 234, 238), a)
    pen.poly(rot([(-h * .84, -B * .14), (-h * .93, -B * .14), (-h * .93, B * .14), (-h * .84, B * .14)], x, y, ang), ORANGE, a)
    if glint > 0:
        gx, gy = rot([(-h * .8, -B * .3)], x, y, ang)[0]
        pen.ell(gx, gy, 3 + 6 * glint, fill=(255, 250, 230), a=int(255 * glint))
    return rot([(h * .1, 0)], x, y, ang)[0]


def date_chip(im, x, y, s, a=255, col=RED, size=26):
    if a <= 0:
        return
    w = 40 + .66 * size * len(s)
    pen = Pen()
    pen.rect(x - w / 2, y - size * .75, x + w / 2, y + size * .75, fill=(12, 16, 24), a=int(a * .9))
    pen.rect(x - w / 2, y - size * .75, x - w / 2 + 6, y + size * .75, fill=col, a=a)
    im.alpha_composite(pen.image())
    text(im, (x + 6, y), s, size, WHITE, a, face="mont")


def clock_chip(im, pen, x, y, r, t, a=255):
    pen.ell(x, y, r + 8, fill=(12, 16, 24), a=int(a * .9))
    pen.ell(x, y, r, outline=GOLD, width=4, a=a)
    for k in range(12):
        q = k * math.pi / 6
        pen.line([(x + math.cos(q) * r * .8, y + math.sin(q) * r * .8), (x + math.cos(q) * r * .92, y + math.sin(q) * r * .92)], WHITE, 2, a)
    q = -math.pi / 2 + t * 2.4
    pen.line([(x, y), (x + math.cos(q) * r * .78, y + math.sin(q) * r * .78)], GOLD, 4, a)
    q2 = -math.pi / 2 + t * .2
    pen.line([(x, y), (x + math.cos(q2) * r * .5, y + math.sin(q2) * r * .5)], WHITE, 5, a)
    pen.ell(x, y, 5, fill=WHITE, a=a)


# ----------------------------------------------------------------------------- anchor_strike (side view, dawn)
WL = 760                                                                                   # waterline (screen y)
HORIZON = 540


def dawn_base():
    if "b3_dawn" in _C:
        return _C["b3_dawn"]
    yy = np.linspace(0, 1, HORIZON, dtype=np.float32)[:, None]
    top, mid, low = np.array((16, 26, 50), np.float32), np.array((74, 58, 96), np.float32), np.array((240, 146, 74), np.float32)
    sky = np.where(yy < .55, top + (mid - top) * (yy / .55), mid + (low - mid) * ((yy - .55) / .45))
    sky = np.broadcast_to(sky[:, None, :] if sky.ndim == 2 else sky, (HORIZON, W, 3)).copy()
    xx = np.linspace(0, 1, W, dtype=np.float32)[None, :]
    sun = np.exp(-(((xx - .78) * 3.2) ** 2) - (((np.linspace(0, 1, HORIZON)[:, None] - 1) * 4) ** 2))   # warm halo low right
    sky += sun[:, :, None] * np.array((60, 40, 10), np.float32)
    sy = np.linspace(0, 1, H - HORIZON, dtype=np.float32)[:, None]
    sea = np.array((70, 62, 92), np.float32) * (1 - sy) + np.array((12, 20, 38), np.float32) * sy
    sea = np.broadcast_to(sea[:, None, :], (H - HORIZON, W, 3)).copy()
    col = np.exp(-(((xx - .78) * 9) ** 2))[0][None, :, None] * np.exp(-sy * 2.6)[:, :, None]
    sea += col * np.array((150, 80, 30), np.float32)
    im = Image.fromarray(np.clip(np.concatenate([sky, sea], 0), 0, 255).astype(np.uint8)).convert("RGBA")
    pen = Pen()
    rng = np.random.default_rng(7)
    far = [(x, HORIZON - 70 - 60 * abs(math.sin(x / 260)) - 40 * abs(math.sin(x / 97 + 1))) for x in np.linspace(0, 1250, 60)]
    pen.poly(far + [(1300, HORIZON), (0, HORIZON)], (92, 70, 96))                          # Hajar ridge, haze
    near = [(x, HORIZON - 26 - 30 * abs(math.sin(x / 180 + 2))) for x in np.linspace(0, 900, 40)]
    pen.poly(near + [(960, HORIZON), (0, HORIZON)], (62, 48, 72))
    for x in rng.uniform(40, 900, 40):                                                     # coast town lights
        pen.ell(x, HORIZON - 4 - rng.uniform(0, 8), 2.2, fill=(255, 214, 150), a=200)
    for x, y, L in ((1180, HORIZON + 8, 150), (300, HORIZON + 14, 120), (1680, HORIZON + 10, 110)):   # distant anchored ships
        pen.rect(x - L / 2, y - 7, x + L / 2, y, fill=(40, 34, 54))
        pen.rect(x + L / 2 - 26, y - 22, x + L / 2 - 8, y - 7, fill=(40, 34, 54))
    pen.ell(W * .78, HORIZON - 6, 34, fill=(255, 214, 150), a=230)                         # low sun on the horizon
    im.alpha_composite(pen.image())
    _C["b3_dawn"] = im
    return im


class AnchorStrike(B2):
    CAM = "push"

    def __init__(self, scene, spec):
        super().__init__(scene, spec)
        self.mode = self.mode or "dive"
        p = self.p
        if self.mode == "dive":
            n = int(p.get("drones", 4))
            hits = [float(h) for h in (p.get("hits_at") or [self.t0 + 1.3 + .3 * i for i in range(n)])][:n]
            while len(hits) < n:
                hits.append(hits[-1] + .3 if hits else self.t0 + 1.3)
            self.hits = hits
            self.fire_at = float(p.get("fire_at", hits[0] + .2))
            self.targets = [(-330 + 230 * i * 3 / max(n - 1, 1), -1) for i in range(n)]       # spread along the deck
        elif self.mode == "bow":
            self.hits = [float(p.get("hit_at", self.t0 + 1.2))]
            self.fire_at = None
            self.targets = [(-520, -1)]
        else:
            self.hits, self.fire_at, self.targets = [], None, []
        self.fly = 1.4
        for h in self.hits:
            self.ev(max(h - self.fly + .1, 0.0), "m_pan")
            self.ev(h, "m_thud")
        if self.mode == "still":
            self.ev(self.t0 + .1, "m_draw")
            self.ev(self.t0 + 1.0, "m_ping")

    def _sway(self, t):
        return 3.0 * math.sin(t * 1.3), 6.0 * math.sin(t * .45)

    def frame(self, t):
        im = dawn_base().copy()
        dy, dx = self._sway(t)
        x, wl = 900 + dx, WL + dy
        pen = Pen()                                                                         # sea shimmer (moving)
        for j in range(26):
            yy = HORIZON + 20 + j * 21 + (j % 3) * 4
            off = (t * (18 + j % 5 * 4) + j * 97) % 260
            for xx in np.arange(-260 + off, W, 260):
                w = 60 + 50 * ((j * 7) % 3)
                c = (255, 190, 120) if abs(xx - W * .78) < 260 else (150, 140, 180)
                pen.line([(xx, yy), (xx + w, yy)], c, 2 + j // 9, int(60 + 50 * ((j + int(xx)) % 2)))
        im.alpha_composite(pen.image())
        pen = Pen()
        ripples(pen, x - 60, wl + 8, t, 3, 700, 30, 70)
        hx, hy = x - 625 + 70, wl - 72 - 4                                                   # anchor chain from the hawse
        pen.line([(hx, hy), (hx - 60, wl - 6), (hx - 150, wl + 70)], (70, 72, 80), 6)
        pen.line([(hx - 60, wl - 6), (hx - 150, wl + 70)], (40, 46, 70), 6, 120)
        pen.ell(x - 100, wl + 36, 700, 34, fill=(8, 12, 22), a=110)                          # hull shadow on the water
        im.alpha_composite(pen.image())
        pen = Pen()
        tanker_profile(pen, x, wl)
        im.alpha_composite(pen.image())
        pen = Pen()
        dk = wl - 72
        for i, h in enumerate(self.hits):                                                   # smoke + hits behind the drones
            tx = x + self.targets[i][0]
            if self.mode == "bow" or i != 0:
                smoke(im, tx, dk - 10, h + .15, t, rate=7, r0=16, r1=90, life=2.2, a=170, seed=i)
        if self.fire_at is not None:
            fx = x + 20
            smoke(im, fx, dk - 60, self.fire_at + .2, t, rate=10, rise=150, r0=30, r1=180, life=3.0, a=220, seed=9)
            fire(im, pen, fx, dk - 20, t - self.fire_at)
        for i, h in enumerate(self.hits):
            flash(im, pen, x + self.targets[i][0], dk - 16, t - h, big=1.2 if self.mode == "bow" else 1.0)
        im.alpha_composite(pen.image())
        pen = Pen()
        for i, h in enumerate(self.hits):                                                   # drones (in flight until their hit)
            u = (t - (h - self.fly)) / self.fly
            if 0 <= u < 1:
                tgt = (x + self.targets[i][0], dk - 16)
                p0 = (-20 + 70 * i, 90 + 50 * (i % 2))
                p1 = (tgt[0] - 260, 120 + 30 * i)
                (px, py), (vx, vy) = bezier(p0, p1, tgt, ease(u) * .35 + u * .65)
                drone(pen, px, py, math.atan2(vy, vx), 2.0 + .4 * u)
        if self.mode == "still":
            clock_chip(im, pen, 1660, 190, 96, t - self.t0)
        im.alpha_composite(pen.image())
        nm = str(self.p.get("name", "") or "")
        if nm:
            date_chip(im, x - 200, wl + 130, nm.upper(), int(255 * prog(t, self.t0 + .3, self.t0 + .7)), col=CYAN, size=40)
        return self.fin(im, t)


# ----------------------------------------------------------------------------- strike_board (ops wall at night)
class StrikeBoard(B2):
    CAM = "push"

    def __init__(self, scene, spec):
        super().__init__(scene, spec)
        p = self.p
        self.n = max(1, min(int(p.get("n", 8)), 10))
        self.crude = max(0, min(int(p.get("crude", 0)), self.n))
        hs = [float(h) for h in (p.get("hits_at") or [self.t0 + 1.0 + .25 * i for i in range(self.n)])][:self.n]
        while len(hs) < self.n:
            hs.append(hs[-1] + .25 if hs else self.t0 + 1.0)
        self.hits = hs
        self.crude_at = float(p.get("crude_at", hs[-1] + .6))
        self.clock = bool(p.get("clock", True))
        self.ev(self.t0 + .05, "m_draw")
        for h in hs:
            self.ev(h, "m_ping")
        if self.crude:
            self.ev(self.crude_at, "m_thud")
        cols = (self.n + 1) // 2
        self.pos = []
        for i in range(self.n):
            r, c = divmod(i, cols)
            nr = cols if r == 0 else self.n - cols
            self.pos.append((960 + (c - (nr - 1) / 2) * 430, 555 + r * 290))

    def _base(self):
        key = ("b3_board", self.n)
        if key in _C:
            return _C[key]
        im = backdrop().copy()
        im.alpha_composite(stage_pool(960, 560, 1150, 560, 175, (46, 92, 118)))
        pen = Pen()
        pen.rect(70, 40, W - 70, H - 40, fill=(10, 18, 30), a=150)
        for gx in range(70, W - 60, 60):
            pen.line([(gx, 40), (gx, H - 40)], (60, 120, 150), 1, 40)
        for gy in range(40, H - 30, 60):
            pen.line([(70, gy), (W - 70, gy)], (60, 120, 150), 1, 40)
        pen.rect(70, 40, W - 70, H - 40, outline=(80, 150, 180), width=3, a=140)
        im.alpha_composite(pen.image())
        _C[key] = im
        return im

    def frame(self, t):
        im = self._base().copy()
        pen = Pen()
        if self.clock:                                                                      # 24-hour ring, sweeping
            cx, cy, r = 960, 230, 150
            pen.ell(cx, cy, r + 20, fill=(8, 14, 24), a=220)
            pen.ell(cx, cy, r, outline=(60, 120, 150), width=10, a=200)
            sw = ease((t - self.t0) / max(self.hits[-1] + .3 - self.t0, .5)) * 360
            if sw > 1:
                pen.arc(cx, cy, r, -90, -90 + sw, ORANGE, 10)
            for h in range(24):
                q = math.radians(h * 15 - 90)
                L = .78 if h % 6 == 0 else .86
                pen.line([(cx + math.cos(q) * r * L, cy + math.sin(q) * r * L), (cx + math.cos(q) * r * .95, cy + math.sin(q) * r * .95)],
                         WHITE, 3 if h % 6 == 0 else 2, 220)
            q = math.radians(sw - 90)
            pen.line([(cx, cy), (cx + math.cos(q) * r * .9, cy + math.sin(q) * r * .9)], ORANGE, 5)
            pen.ell(cx, cy, 8, fill=ORANGE)
        dims = []
        for i, (x, y) in enumerate(self.pos):
            on = out_back(prog(t, self.t0 - .45 + .06 * i, self.t0 + .06 * i + .3))
            if on <= 0:
                continue
            hit = t >= self.hits[i]
            age = t - self.hits[i]
            w, h = 400 * on, 250 * on
            bg = mix((14, 26, 40), (90, 22, 20), .6 if hit else 0) if hit else (14, 26, 40)
            if hit and age < .3:
                bg = mix((230, 80, 60), bg, age / .3)
            pen.rect(x - w / 2 + 8, y - h / 2 + 10, x + w / 2 + 8, y + h / 2 + 10, fill=(0, 0, 0), a=120)
            pen.rect(x - w / 2, y - h / 2, x + w / 2, y + h / 2, fill=bg, a=235)
            fill = 0.0
            if i < self.crude:
                fill = prog(t, self.crude_at + .05 * i, self.crude_at + .05 * i + .7)
            after = t >= self.crude_at
            edge = mix(RED, GOLD, fill) if i < self.crude else (mix(RED, (110, 116, 128), prog(t, self.crude_at, self.crude_at + .5)) if hit else (80, 150, 180))
            pen.rect(x - w / 2, y - h / 2, x + w / 2, y + h / 2, outline=edge if hit else (80, 150, 180), width=4 + 2 * fill)
            if on < .9:
                continue
            grey = after and i >= self.crude
            hull = (150, 156, 168) if not grey else (96, 100, 110)
            tanker_profile(pen, x - 10, y + 62, L=320, fb=62, s=1.0, crude=0.0, col=hull, rim=False, bridge=False)
            if fill > 0:                                                                     # crude rises inside the hull (cut-away)
                hp = [(x - 10 + u, y + 62 + v) for u, v in hull_side(320, 62)]
                lvl = y + 62 - 76 * ease(fill)
                cp = clip_below(hp, lvl)
                if len(cp) >= 3:
                    pen.poly(cp, (92, 58, 30))
                    pen.line([(x - 150, lvl), (x + 140, lvl)], GOLD, 3)
            pen.rect(x + 76, y - 54, x + 124, y + 2, fill=(210, 214, 222))                  # small house aft
            pen.rect(x + 94, y - 74, x + 110, y - 54, fill=ORANGE)
            if hit:                                                                          # impact mark: red starburst on the deck
                s = out_back(min(age / .3, 1.0))
                ix, iy = x - 60 + (i * 37 % 80), y + 4
                pts = []
                for k in range(16):
                    rr = (30 if k % 2 == 0 else 13) * s
                    q = k * math.pi / 8
                    pts.append((ix + math.cos(q) * rr, iy + math.sin(q) * rr))
                pen.poly(pts, RED)
                pen.ell(ix, iy, 7 * s, fill=(255, 220, 160))
                pen.rect(x + w / 2 - 54, y - h / 2 + 14, x + w / 2 - 14, y - h / 2 + 54, fill=RED, a=int(255 * s))   # tick box
                pen.line([(x + w / 2 - 46, y - h / 2 + 34), (x + w / 2 - 36, y - h / 2 + 46), (x + w / 2 - 20, y - h / 2 + 22)], WHITE, 5,
                         int(255 * s))
            if fill > .4:                                                                    # barrel icon on crude hulls
                bx, by = x - w / 2 + 46, y - h / 2 + 50
                s2 = out_back(prog(fill, .4, 1.0))
                pen.rect(bx - 20 * s2, by - 28 * s2, bx + 20 * s2, by + 28 * s2, fill=GOLD)
                pen.line([(bx - 20 * s2, by - 10 * s2), (bx + 20 * s2, by - 10 * s2)], (120, 90, 20), 4)
                pen.line([(bx - 20 * s2, by + 10 * s2), (bx + 20 * s2, by + 10 * s2)], (120, 90, 20), 4)
            if grey:                                                                         # non-crude cards dim (own layer: Pen overwrites)
                dims.append((x - w / 2, y - h / 2, x + w / 2, y + h / 2))
        im.alpha_composite(pen.image())
        if dims:
            pen = Pen()
            for box in dims:
                pen.rect(*box, fill=(6, 10, 18), a=int(90 * prog(t, self.crude_at, self.crude_at + .5)))
            im.alpha_composite(pen.image())
        if self.clock:
            cx, cy, r = 960, 230, 150
            for h, lab in ((0, "00"), (6, "06"), (12, "12"), (18, "18")):
                q = math.radians(h * 15 - 90)
                text(im, (cx + math.cos(q) * r * .58, cy + math.sin(q) * r * .58), lab, 26, (190, 200, 214), face="mont")
        for i, (x, y) in enumerate(self.pos):
            age = t - self.hits[i]
            if 0 <= age < .5:
                soft_glow(im, (x, y), 200, 130, (255, 80, 60), 150 * (1 - age / .5), 30)
            if i < self.crude and 0 <= t - self.crude_at - .05 * i < .5:
                soft_glow(im, (x, y + 40), 170, 60, GOLD, 110 * (1 - (t - self.crude_at - .05 * i) / .5), 24)
        return self.fin(im, t)


# ----------------------------------------------------------------------------- anchorage (top-down off Fujairah)
COAST_X = 300


def anchorage_base():
    if "b3_anch" in _C:
        return _C["b3_anch"]
    from .maps import data
    noise = data()["noise"]
    xx = np.linspace(0, 1, W, dtype=np.float32)[None, :, None]
    sea = np.array((18, 52, 72), np.float32) * (1 - xx) + np.array((10, 30, 48), np.float32) * xx
    sea = np.broadcast_to(sea, (H, W, 3)) + (noise[:, :, None] - .5) * 10
    im = Image.fromarray(np.clip(sea, 0, 255).astype(np.uint8)).convert("RGBA")
    pen = Pen()
    rng = np.random.default_rng(3)
    shore = [(COAST_X + 30 * math.sin(y / 140) + 14 * math.sin(y / 37), y) for y in np.linspace(-20, H + 20, 60)]
    pen.poly([(0, -20)] + shore + [(0, H + 20)], (196, 176, 140))                              # sand + town
    pen.poly([(0, -20)] + [(x - 30, y) for x, y in shore] + [(0, H + 20)], (170, 150, 118))
    ridge = [(110 + 40 * math.sin(y / 90) + 20 * math.sin(y / 23), y) for y in np.linspace(-20, H + 20, 70)]
    pen.poly([(0, -20)] + ridge + [(0, H + 20)], (110, 86, 66))                                # Hajar ridge
    for _ in range(26):                                                                         # ridge shading (soft streaks)
        y0 = rng.uniform(0, H)
        pen.line([(20 + rng.uniform(0, 40), y0), (100 + rng.uniform(0, 30), y0 + rng.uniform(-40, 40))], (128, 102, 80), 6, 110)
    for _ in range(170):                                                                       # town blocks
        y = rng.uniform(80, H - 80)
        x = rng.uniform(150, COAST_X - 40 + 30 * math.sin(y / 140))
        w, h = rng.uniform(10, 24), rng.uniform(8, 20)
        pen.rect(x, y, x + w, y + h, fill=(226, 218, 204) if rng.random() < .7 else (150, 140, 126))
    for gy in range(100, H - 60, 70):                                                          # street grid
        pen.line([(150, gy), (COAST_X - 20, gy)], (120, 112, 100), 3, 180)
    py = 640                                                                                    # port breakwater + tanks
    pen.line([(COAST_X + 10, py - 120), (COAST_X + 150, py - 90), (COAST_X + 170, py + 20)], (200, 196, 186), 10)
    for k in range(6):
        pen.ell(200 + (k % 3) * 34, py - 210 + (k // 3) * 36, 14, fill=(232, 232, 228))
    for y in np.linspace(40, H - 40, 18):                                                       # surf line
        pen.line([(COAST_X + 34 * math.sin(y / 140) + 14 * math.sin(y / 37) + 6, y - 30),
                  (COAST_X + 34 * math.sin((y + 30) / 140) + 14 * math.sin((y + 30) / 37) + 6, y + 30)], (230, 240, 244), 3, 120)
    im.alpha_composite(pen.image())
    _C["b3_anch"] = im
    return im


class Anchorage(B2):
    CAM = "pull"

    def __init__(self, scene, spec):
        super().__init__(scene, spec)
        self.mode = self.mode or "wait"
        p = self.p
        n = max(4, min(int(p.get("ships", 24)), 40))
        rng = np.random.default_rng(int(p.get("seed", 11)))
        self.ships = []
        tries = 0
        while len(self.ships) < n and tries < 5000:                                               # scattered, never touching
            tries += 1
            x, y = rng.uniform(500, 1840), rng.uniform(90, 990)
            if all(math.hypot(x - a, (y - b) * 1.2) > 175 for a, b, _, _ in self.ships):
                self.ships.append((x, y, rng.uniform(0, 6.28), rng.uniform(.85, 1.15)))
        self.ships.sort(key=lambda s: (s[1], s[0]))
        self.ang = math.radians(-118)                                                            # bow to the wind (NNW)
        if self.mode == "wait":
            self.safe_at = float(p.get("safe_at", self.t0 + .8))
            self.q_at = float(p.get("q_at", self.t0 + 1.6))
            self.ev(self.safe_at, "m_draw")
            self.ev(self.q_at, "m_thud")
        elif self.mode == "hits":
            self.ev(self.t0 + .05, "m_pan")
            self.dates = [str(d).upper() for d in (p.get("dates") or ["13 DEC", "14 DEC", "16 DEC"])][:3]
            hs = [float(h) for h in (p.get("hits_at") or [self.t0 + .5 + .7 * i for i in range(len(self.dates))])]
            self.hit_t = (hs + [hs[-1] + .7] * 3)[:len(self.dates)] if hs else [self.t0 + .5]
            inner = [i for i, (x, y, _, _) in enumerate(self.ships) if 700 < x < 1650 and 220 < y < 880] or list(range(len(self.ships)))
            self.hit_ship = [inner[int(len(inner) * f) % len(inner)] for f in (.15, .5, .85)][:len(self.dates)]
            for h in self.hit_t:
                self.ev(h, "m_thud")
        else:
            self.ev(self.t0 + .05, "m_draw")
            self.days = [str(d).upper() for d in (p.get("days") or ["13 DEC", "14 DEC", "15 DEC", "16 DEC"])]
            self.per = [int(v) for v in (p.get("per_day") or [2, 3, 2, 7])][:len(self.days)]
            while len(self.per) < len(self.days):
                self.per.append(1)
            self.step = float(p.get("step", .14))
            self.col_at = []
            t = self.t0 + .4
            for v in self.per:
                self.col_at.append(t)
                self.ev(t, "m_ping")
                t += v * self.step + .25
            self.ev(self.col_at[-1] + self.per[-1] * self.step, "m_thud")

    def _ships(self, im, t, dim=0.0):
        pen = Pen()
        for i, (x, y, ph, sz) in enumerate(self.ships):
            sw = math.radians(4) * math.sin(t * .8 + ph)
            gl = max(0.0, math.sin(t * 2.3 + ph * 3)) ** 12
            dx = 3 * math.sin(t * .5 + ph)
            tanker_top(pen, x + dx, y, 150 * sz, 32 * sz, self.ang + sw, a=int(255 * (1 - .55 * dim)), glint=gl)
        im.alpha_composite(pen.image())

    def frame(self, t):
        im = anchorage_base().copy()
        pen = Pen()                                                                             # slow moving swell lines
        for j in range(16):
            yy = (j * 73 + t * 14) % (H + 80) - 40
            pen.line([(COAST_X + 80 + ((j * 211) % 300), yy), (COAST_X + 380 + ((j * 211) % 300), yy - 30)], (120, 180, 200), 2, 40)
            pen.line([(1100 + ((j * 157) % 600), yy + 30), (1360 + ((j * 157) % 600), yy)], (120, 180, 200), 2, 40)
        im.alpha_composite(pen.image())
        if self.mode == "wait":
            g = prog(t, self.safe_at, self.safe_at + 1.2)
            if g > 0:                                                                            # safe-side green tint spreads from the coast
                reach = COAST_X + 1900 * g
                xx = np.arange(W, dtype=np.float32)
                al = np.clip((reach - xx) / 260, 0, 1) * (70 + 40 * np.clip(1 - (xx - COAST_X) / 1600, 0, 1)) * (xx > COAST_X - 40)
                tint = np.zeros((H, W, 4), np.uint8)
                tint[..., 0], tint[..., 1], tint[..., 2] = GREEN
                tint[..., 3] = al.astype(np.uint8)[None, :]
                im.alpha_composite(Image.fromarray(tint))
            self._ships(im, t)
            q = t - self.q_at
            if q >= 0:
                cx, cy = 1180, 540
                pen = Pen()
                for k in range(3):
                    kk = ((q + k * .45) % 1.35) / 1.35
                    pen.ell(cx, cy, 60 + 420 * kk, 60 + 300 * kk, outline=RED, width=6, a=int(230 * (1 - kk)))
                s = out_back(min(q / .35, 1.0))
                pen.ell(cx, cy, 90 * s, fill=(120, 20, 18), a=230)
                pen.ell(cx, cy, 90 * s, outline=RED, width=7)
                im.alpha_composite(pen.image())
                soft_glow(im, (cx, cy), 200, 200, RED, 120 * max(0.0, 1 - q / .6), 30)
                if s > .3:
                    text(im, (cx, cy + 4), "?", int(120 * s), WHITE)
        elif self.mode == "hits":
            self._ships(im, t)
            for k, (h, si) in enumerate(zip(self.hit_t, self.hit_ship)):
                q = t - h
                if q < 0:
                    continue
                x, y = self.ships[si][0], self.ships[si][1]
                pen = Pen()
                for j in range(2):
                    kk = ((q + j * .5) % 1.0)
                    pen.ell(x, y, 30 + 160 * kk, outline=RED, width=5, a=int(230 * (1 - kk)))
                pen.ell(x, y, 22, outline=RED, width=6)
                im.alpha_composite(pen.image())
                soft_glow(im, (x, y), 90, 90, RED, 150 * max(.3, 1 - q / .5), 20)
                date_chip(im, x, y - 70, self.dates[k], int(255 * prog(q, .1, .4)))
        else:
            self._ships(im, t, dim=prog(t, self.t0, self.t0 + .4))
            lay = _layer()
            ImageDraw.Draw(lay).rectangle((0, 0, W, H), fill=(4, 8, 16, int(150 * prog(t, self.t0, self.t0 + .4))))
            im.alpha_composite(lay)
            nd = len(self.days)
            span = min(1500, 360 * nd)
            pen = Pen()
            for i, (dlab, v, ca) in enumerate(zip(self.days, self.per, self.col_at)):
                cx = 960 + (i - (nd - 1) / 2) * span / nd
                pen.line([(cx - 120, 900), (cx + 120, 900)], (120, 170, 200), 4, 200)
                shown = int(min(max((t - ca) / self.step + 1, 0), v)) if t >= ca else 0
                for j in range(shown):
                    yy = 870 - j * 82
                    s = out_back(min((t - ca - j * self.step) / .2, 1.0))
                    tanker_top(pen, cx, yy, 190 * s, 40 * s, 0.0, deck=(150, 40, 36))
                if shown:
                    pen.rect(cx - 70, 860 - shown * 82 - 70, cx + 70, 860 - shown * 82 - 6, fill=(12, 16, 24), a=220)
            im.alpha_composite(pen.image())
            for i, (dlab, v, ca) in enumerate(zip(self.days, self.per, self.col_at)):
                cx = 960 + (i - (nd - 1) / 2) * span / nd
                date_chip(im, cx, 950, dlab, int(255 * prog(t, self.t0 + .1 * i, self.t0 + .1 * i + .3)), size=28)
                shown = int(min(max((t - ca) / self.step + 1, 0), v)) if t >= ca else 0
                if shown:
                    last = i == nd - 1 and shown == v
                    text(im, (cx, 860 - shown * 82 - 38), str(shown), 52, RED if last else WHITE)
                    if last and t - ca - (v - 1) * self.step < .5:
                        soft_glow(im, (cx, 860 - shown * 82 - 38), 80, 60, RED, 160, 20)
        return self.fin(im, t)


# ----------------------------------------------------------------------------- sts (ship-to-ship transfer, top-down)
class STS(B2):
    CAM = "pan-r"

    def __init__(self, scene, spec):
        super().__init__(scene, spec)
        self.mode = self.mode or "transfer"
        self.hose_at = float(self.p.get("hose_at", self.t0 + .5))
        self.cut_at = float(self.p.get("cut_at", self.hose_at + 1.4)) if self.mode == "interrupted" else None
        self.ev(self.t0 + .05, "m_pan")
        self.ev(self.t0 + .2, "m_ping")                                                          # fenders pop
        self.ev(self.hose_at, "m_draw")
        self.ev(self.hose_at + .7, "m_ping")
        if self.cut_at is not None:
            self.ev(self.cut_at, "m_thud")

    def _water(self, t):
        key = "b3_sts_sea"
        if key not in _C:
            from .maps import data
            noise = data()["noise"]
            yy = np.linspace(0, 1, H, dtype=np.float32)[:, None, None]
            sea = np.array((20, 58, 80), np.float32) * (1 - yy) + np.array((12, 36, 56), np.float32) * yy
            sea = np.broadcast_to(sea, (H, W, 3)) + (noise[:, :, None] - .5) * 12
            _C[key] = Image.fromarray(np.clip(sea, 0, 255).astype(np.uint8)).convert("RGBA")
        im = _C[key].copy()
        pen = Pen()
        for j in range(22):
            y = 30 + j * 48
            off = (t * 40 + j * 131) % 320
            for x in np.arange(-320 + off, W + 40, 320):
                pen.arc(x, y, 26, 200, 340, (150, 200, 220), 2, 60)
        im.alpha_composite(pen.image())
        return im

    def frame(self, t):
        im = self._water(t)
        apart = 0.0
        if self.cut_at is not None and t > self.cut_at + .3:
            apart = ease((t - self.cut_at - .3) / 1.6) * 140
        ya, yb = 420 - apart, 690 + apart
        drift = 8 * math.sin(t * .7)
        im.alpha_composite(stage_pool(960, 560, 1000, 420, 90, (90, 150, 170)))
        pen = Pen()
        for y, L, ox in ((ya, 1380, 900), (yb, 1300, 950)):                                     # soft ripples around each hull
            ripples(pen, ox, y, t, 2, L * .62, 150, 60, 2.8)
        tanker_top(pen, 900 + drift, ya, 1380, 230, 0.0, detail=True)
        tanker_top(pen, 950 - drift, yb, 1300, 220, 0.0, detail=True)
        im.alpha_composite(pen.image())
        pen = Pen()
        gap = (ya + 115 + yb - 110) / 2
        for k in range(7):                                                                      # fenders pop between the hulls
            fx = 360 + k * 170
            sc = out_back(prog(t, self.t0 + .05 + .07 * k, self.t0 + .3 + .07 * k))
            if sc > 0 and apart < 50:
                pen.ell(fx + 4, gap + 6, 36 * sc, 22 * sc, fill=(0, 0, 0), a=90)
                pen.ell(fx, gap, 36 * sc, 22 * sc, fill=(40, 40, 46))
                pen.ell(fx, gap, 36 * sc, 22 * sc, outline=(240, 196, 40), width=5)
                pen.line([(fx - 20 * sc, gap), (fx + 20 * sc, gap)], (240, 196, 40), 3)
        hx = 900 + drift + 40
        p0, p2 = (hx, ya + 30), (hx + 40 - 2 * drift, yb - 30)
        p1 = ((p0[0] + p2[0]) / 2 + 260, (p0[1] + p2[1]) / 2)
        f = prog(t, self.hose_at, self.hose_at + .6)
        cut = self.cut_at is not None and t >= self.cut_at
        pts = [bezier(p0, p1, p2, u)[0] for u in np.linspace(0, 1, 48)]
        for pp in (p0, p2):                                                                     # manifold cranes on both decks
            pen.rect(pp[0] - 34, pp[1] - 26, pp[0] + 34, pp[1] + 26, fill=(150, 64, 52))
            pen.ell(pp[0], pp[1], 16, fill=(200, 170, 60))
        if cut:                                                                                 # hose drops: the lower half falls away
            q = t - self.cut_at                                                                 # hangs from the upper manifold, swings
            sw = math.sin(q * 5) * 30 * math.exp(-q * 1.5)
            Lh = 150 + 40 * min(q / .4, 1)
            fall = [(p0[0] + sw * k * k + 50 * k * (1 - min(q / .4, 1)), p0[1] + Lh * k) for k in np.linspace(0, 1, 16)]
            pen.line(fall, (20, 20, 24), 22)
            pen.line(fall, (84, 88, 98), 7)
            if q < .7:
                for j in range(10):
                    a2 = j * math.pi / 5
                    pen.ell(fall[-1][0] + math.cos(a2) * (24 + 120 * q), fall[-1][1] + math.sin(a2) * (24 + 120 * q), 7, fill=GOLD,
                            a=int(255 * (1 - q / .7)))
        elif f > 0:
            partial(pen, [pts], f, (20, 20, 24), 22)
            partial(pen, [pts], f, (84, 88, 98), 7)
            if f >= 1:
                for j in range(7):                                                              # oil pulses along the hose
                    u = ((t - self.hose_at - .6) * .9 + j / 7) % 1
                    x, y = pts[int(u * 47)]
                    pen.ell(x, y, 15, fill=GOLD)
                    pen.ell(x, y, 7, fill=(255, 236, 150))
        im.alpha_composite(pen.image())
        pen = Pen()
        for x, y, src in ((470 + drift, ya, True), (520 - drift, yb, False)):                   # deck level gauges (cargo tanks)
            fl = prog(min(t, self.cut_at) if cut else t, self.hose_at + .6, self.d + 1.5)
            lvl = (.88 - .55 * fl) if src else (.18 + .55 * fl)
            pen.rect(x - 150, y - 46, x + 150, y + 46, fill=(10, 14, 22), a=235)
            pen.rect(x - 140, y - 36, x - 140 + 280 * lvl, y + 36, fill=GOLD)
            pen.rect(x - 150, y - 46, x + 150, y + 46, outline=WHITE, width=4)
            for k in range(1, 4):
                pen.line([(x - 150 + 75 * k, y - 46), (x - 150 + 75 * k, y - 30)], WHITE, 3)
            ax = x - 140 + 280 * lvl
            pen.poly([(ax, y - 52), (ax - 12, y - 70), (ax + 12, y - 70)], WHITE)
            pen.poly([(x + 176, y + (14 if src else -14)), (x + 162, y + (-8 if src else 8)), (x + 190, y + (-8 if src else 8))],
                     RED if src else GREEN)
        im.alpha_composite(pen.image())
        if cut and t - self.cut_at < .5:
            lay = _layer()
            ImageDraw.Draw(lay).rectangle((0, 0, W, H), fill=RED + (int(110 * (1 - (t - self.cut_at) / .5)),))
            im.alpha_composite(lay)
        return self.fin(im, t)


# ----------------------------------------------------------------------------- trio line-art items (maps_bb.Trio)
def trio_strait(pen, x, y, f, q, draw=.75):
    """two headlands narrowing to a gap (organic coast), a tiny tanker sliding through, cyan gate line."""
    up = [(x - 170, y - 110), (x - 110, y - 92), (x - 50, y - 60), (x - 6, y - 24), (x + 50, y - 56), (x + 110, y - 84), (x + 170, y - 104)]
    dn = [(x - 170, y + 104), (x - 100, y + 84), (x - 40, y + 56), (x + 10, y + 24), (x + 56, y + 62), (x + 120, y + 92), (x + 170, y + 110)]
    if f >= 1:
        a = int(200 * prog(q, draw, draw + .3))
        pen.poly(up + [(x + 150, y - 150), (x, y - 172), (x - 150, y - 150)], (120, 104, 80), a)
        pen.poly(dn + [(x + 150, y + 150), (x, y + 172), (x - 150, y + 150)], (120, 104, 80), a)
    partial(pen, [up, dn], f, (226, 206, 160), 6)
    if f >= 1:
        u = ((q - draw) * .35) % 1
        sx = x - 150 + 300 * u
        tanker_top(pen, sx, y + 3 * math.sin(u * 6), 84, 20, 0.0)
        pen.line([(x + 2, y - 22), (x + 2, y + 22)], CYAN, 4, int(160 + 90 * math.sin(q * 5)))


def trio_pipe(pen, x, y, f, q, draw=.75):
    """long thick pipe on supports from a pump house; gold pulses run through it."""
    L = [(x - 120, y + 30), (x - 50, y + 30), (x - 10, y - 10), (x + 180, y - 10)]
    pump = [(x - 190, y - 50), (x - 120, y - 50), (x - 120, y + 80), (x - 190, y + 80), (x - 190, y - 50)]
    sup = [[(x + 10 + k * 55, y + 4), (x + 10 + k * 55, y + 80)] for k in range(4)]
    partial(pen, [pump, L] + sup, f, (210, 216, 224), 6)
    if f < 1:
        return
    pen.rect(x - 186, y - 46, x - 124, y + 76, fill=(70, 78, 92), a=230)
    pen.poly([(x - 196, y - 50), (x - 155, y - 78), (x - 114, y - 50)], (90, 98, 112))
    pen.line(L, (150, 156, 166), 26)
    pen.line(L, (200, 206, 214), 10)
    for k in range(4):
        pen.line(sup[k], (150, 156, 166), 8)
    ang = q * 6
    pen.ell(x - 155, y + 14, 20, outline=ORANGE, width=4)
    pen.line([(x - 155, y + 14), (x - 155 + 18 * math.cos(ang), y + 14 + 18 * math.sin(ang))], ORANGE, 5)
    seg = np.cumsum([0] + [math.hypot(b[0] - a[0], b[1] - a[1]) for a, b in zip(L[:-1], L[1:])])
    for j in range(4):
        u = ((q - draw) * .8 + j / 4) % 1
        sd = u * seg[-1]
        i = max(0, min(int(np.searchsorted(seg, sd)) - 1, len(L) - 2))
        k = (sd - seg[i]) / max(seg[i + 1] - seg[i], 1e-6)
        px, py = L[i][0] + (L[i + 1][0] - L[i][0]) * k, L[i][1] + (L[i + 1][1] - L[i][1]) * k
        pen.ell(px, py, 11, fill=GOLD)


def trio_sts(pen, x, y, f, q, draw=.75):
    """two hulls side by side + a hose arc between them, a gold pulse crossing."""
    def hull(cy):
        return [(x + 170, cy), (x + 124, cy - 30), (x - 160, cy - 30), (x - 172, cy), (x - 160, cy + 30), (x + 124, cy + 30), (x + 170, cy)]
    a, b = hull(y - 56), hull(y + 56)
    arc = [(x - 10 + 40 * math.sin(math.pi * k), y - 30 + 60 * k) for k in np.linspace(0, 1, 16)]
    if f >= 1:
        pen.poly(a[:-1], (40, 44, 54), 230)
        pen.poly(b[:-1], (40, 44, 54), 230)
        for cy in (y - 56, y + 56):
            pen.poly([(x + 110, cy - 20), (x - 150, cy - 20), (x - 150, cy + 20), (x + 110, cy + 20), (x + 140, cy)], DECK)
            pen.rect(x - 160, cy - 22, x - 116, cy + 22, fill=(232, 234, 238))
        pen.line(arc, (24, 24, 28), 10)
    partial(pen, [a, b, arc], f, (210, 216, 224), 5)
    if f >= 1:
        u = ((q - draw) * 1.2) % 1
        px, py = arc[int(u * 15)]
        pen.ell(px, py, 10, fill=GOLD)
