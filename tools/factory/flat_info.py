"""Abyss Archive engine batch 4 (director 2026-12-16, plan factory/plans/abyssarchive/giant-squid.yaml): split screens, icon
explainers and timelines in the channel look (teal water, flat red squid, gold accents, cyan light). No narration words on screen.

  split    {mode: ring_jam | blood | flash_fish | engraving_real | lure_two | giant_colossal | cones}
           two half-frame panels (each its own water/light) slide in, a gold divider draws down the middle
  icon     {icon: doughnut_straw | three_hearts | beak_pile | dna_barcodes, counter: [0, 1000]}
  timeline {style: film (items: [{year, icon}], hl)  |  axis (from, to, marks: [{y, icon, label}])}
           film: a film strip scrolls, the highlighted frame develops white -> sepia and gets pinned
           axis: a year line scrolls left to right, marks pop as they arrive, faded dead-squid dots fill the empty century
"""
import math
import random

from PIL import Image, ImageDraw, ImageFilter, ImageOps

from . import flat as F
from . import flat_kinds as K
from . import flat_sea as FS
from .tech import ease, prog

W, H = F.W, F.H
GOLD, CYAN = K.GOLD, FS.CYAN
GREEN, ALARM = (96, 214, 132), (236, 64, 52)
SEPIA, SEPIA_D = (196, 168, 120), (92, 66, 40)
BLUE = (70, 140, 236)
_C = {}

SPLIT_MODES = ("ring_jam", "blood", "flash_fish", "engraving_real", "lure_two", "giant_colossal", "cones")
ICONS = ("doughnut_straw", "three_hearts", "beak_pile", "dna_barcodes")
TL_STYLES = ("film", "axis")


def supported(sc):
    k = sc.get("kind")
    if k == "split":
        return sc.get("mode") in SPLIT_MODES
    if k == "icon":
        return sc.get("icon") in ICONS
    if k == "timeline":
        return _tl_style(sc) in TL_STYLES
    return False


def _tl_style(sc):
    return sc.get("style") or ("axis" if "marks" in sc else "film" if "items" in sc else None)


def _pop(q):
    """0 -> 1 with a small overshoot (icon pop)."""
    if q <= 0:
        return 0.0
    if q >= 1:
        return 1.0
    return ease(q) + .22 * math.sin(math.pi * q) * (1 - q)


# ============================================================================= split
PW = W // 2
PX0 = (W - PW) // 2                       # panels are drawn on a full canvas centred at W/2, then cropped to x PX0..PX0+PW


def _panel_bg(t, depth, seed):
    return F.backdrop(t, depth, seed).convert("RGBA")


def _crop(im):
    return im.crop((PX0, 0, PX0 + PW, H))


def _divider(im, t):
    g = ease(prog(t, 0, .35))
    if g <= 0:
        return
    pen = K.Pen(im, (W / 2 - 40, 0, W / 2 + 40, H))
    y0, y1 = H / 2 - H / 2 * g, H / 2 + H / 2 * g
    pen.poly([(W / 2 - 16, y0), (W / 2 + 16, y0), (W / 2 + 16, y1), (W / 2 - 16, y1)], (2, 8, 14, 200))
    pen.poly([(W / 2 - 3, y0), (W / 2 + 3, y0), (W / 2 + 3, y1), (W / 2 - 3, y1)], GOLD)
    pen.flush()


def _chip_rec(im, t, x0, y0=40):
    """panel-local REC corner (the full-frame one sits outside a half panel)."""
    pen = K.Pen(im, (x0 - 10, y0 - 10, x0 + 330, y0 + 70))
    pen.poly([(x0, y0), (x0 + 300, y0), (x0 + 300, y0 + 56), (x0, y0 + 56)], (4, 10, 16, 160))
    if int(t * 1.6) % 2 == 0:
        pen.ell(x0 + 30, y0 + 28, 11, fill=(230, 50, 46))
    pen.flush()
    F.T(im, "REC", x0 + 52, y0 + 28, 30, F.INK, 1, "l", F.MONT, 4)
    s = int(t * 25)
    F.T(im, f"{(s // 25) // 60:02d}:{(s // 25) % 60:02d}:{s % 25:02d}", x0 + 140, y0 + 28, 24, F.MUTED, 1, "l", F.MONT, 2)


def _flag(im, x, y, which, a=1.0):
    """small flag chip, no words: jp = white + red disc, us = stripes + blue canton."""
    if a <= .01:
        return
    w, h = 96, 64
    pen = K.Pen(im, (x - 6, y - 6, x + w + 6, y + h + 6))
    pen.poly([(x - 4, y - 4), (x + w + 4, y - 4), (x + w + 4, y + h + 4), (x - 4, y + h + 4)], (4, 10, 16, int(170 * a)))
    if which == "jp":
        pen.poly([(x, y), (x + w, y), (x + w, y + h), (x, y + h)], (240, 240, 236, int(255 * a)))
        pen.ell(x + w / 2, y + h / 2, h * .3, fill=(200, 30, 46, int(255 * a)))
    else:
        for i in range(7):
            yy = y + i * h / 7
            pen.poly([(x, yy), (x + w, yy), (x + w, yy + h / 7), (x, yy + h / 7)], ((190, 34, 52) if i % 2 == 0 else (240, 240, 236)) + (int(255 * a),))
        pen.poly([(x, y), (x + w * .44, y), (x + w * .44, y + h * 4 / 7), (x, y + h * 4 / 7)], (40, 60, 130, int(255 * a)))
        for i in range(3):
            for j in range(2):
                pen.ell(x + 8 + i * 13, y + 9 + j * 16, 2.4, fill=(240, 240, 236, int(255 * a)))
    pen.flush()


def _tick(pen, x, y, s, col=GREEN, a=1.0):
    pen.line([(x - s, y), (x - s * .3, y + s * .7), (x + s, y - s * .8)], col + (int(255 * a),), s * .32)


# ---- ring_jam: small bites slip through the brain ring (green ticks); one big lump jams it, the ring flashes red
def _ring_scene(im, t, d, big):
    cx, cy = W / 2, H * .52
    pen = K.Pen(im)
    pen.ell(cx + 40, cy, 330, 260, fill=K.SQD + (70,))                       # faint head around the ring
    for ex in (-1, 1):
        pen.ell(cx + 40 + ex * 250, cy - 40, 30, fill=(20, 16, 20, 170))
    tube_y = cy
    lump_x = None
    if big:
        go = ease(prog(t, .2, 1.3))
        lump_x = PX0 + 40 + (cx - 150 - PX0 - 40) * go + (6 * math.sin(t * 30) if t > 1.3 else 0)
    # throat tube (cyan), bulging round the big lump
    pts_top, pts_bot = [], []
    for i in range(61):
        x = PX0 - 20 + (PW + 40) * i / 60
        r = 26
        if lump_x is not None:
            r += 46 * math.exp(-((x - lump_x) / 70) ** 2)
        pts_top.append((x, tube_y - r))
        pts_bot.append((x, tube_y + r))
    pen.poly(pts_top + pts_bot[::-1], CYAN + (110,))
    pen.line(pts_top, CYAN + (200,), 3)
    pen.line(pts_bot, CYAN + (200,), 3)
    # bites (left) / lump (right)
    if not big:
        for k in range(12):
            t0 = .1 + k * .42
            q = (t - t0) / 1.5
            if 0 <= q <= 1:
                pen.ell(PX0 + 10 + (PW - 20) * q, tube_y + 4 * math.sin(k + t * 5), 15, fill=K.SQ)
    else:
        pen.ell(lump_x, tube_y, 64, fill=K.SQ)
        pen.ell(lump_x - 18, tube_y - 20, 16, fill=K.SQL + (150,))
    pen.flush()
    # brain ring (drawn after the tube -> the throat runs through it)
    jam = prog(t, 1.25, 1.5) if big else 0
    st = 1 + .14 * jam + (.03 * math.sin(t * 26) if jam >= 1 else 0)
    flash = (.5 + .5 * math.sin(t * 14)) if jam > 0 else 0
    col = tuple(int(GOLD[i] + (ALARM[i] - GOLD[i]) * jam * (.6 + .4 * flash)) for i in range(3))
    pen = K.Pen(im)
    pen.ell(cx, cy, 92 * st, 150 * st, outline=col, width=30)
    pen.ell(cx, cy, 92 * st, 150 * st, outline=(255, 236, 190, 90), width=6)
    if jam > 0:
        for j in range(2):                                                  # alarm rings
            ph = ((t - 1.3) * 1.2 + j * .5) % 1
            pen.ell(cx, cy, 120 + 220 * ph, 170 + 220 * ph, outline=ALARM + (int(200 * (1 - ph) * jam),), width=6)
    if not big:                                                             # a green tick for every bite that got through
        n = sum(1 for k in range(12) if (t - (.1 + k * .42)) / 1.5 > (cx + 92 - PX0 - 10) / (PW - 20))
        for j in range(min(n, 6)):
            tq = t - (.1 + j * .42) - 1.5 * (cx + 92 - PX0 - 10) / (PW - 20)
            s = 26 * _pop(min(tq / .3, 1))
            if s > 1:
                _tick(pen, PX0 + 150 + j * 120, H * .2, s)
    pen.flush()
    if big and jam > 0:
        pen = K.Pen(im)
        s = 40 * _pop(prog(t, 1.45, 1.75))
        if s > 1:
            x0, y0 = cx + 250, H * .2
            pen.line([(x0 - s, y0 - s), (x0 + s, y0 + s)], ALARM, s * .3)
            pen.line([(x0 + s, y0 - s), (x0 - s, y0 + s)], ALARM, s * .3)
        pen.flush()


# ---- blood: red iron blood drop vs the squid's drop turning blue with copper
def _drop(pen, cx, cy, r, col):
    pts = []
    for i in range(41):
        a = math.pi * 2 * i / 40
        x = math.sin(a) * r
        y = -math.cos(a) * r
        if y < 0:                                                          # top half pulled up into a point
            k = (-y / r)
            x *= (1 - k) ** 1.3 + .02
            y *= 1 + .9 * k
        pts.append((cx + x, cy + y))
    pen.poly(pts, col)


def _atom(im, cx, cy, sym, ncol, t, a=1.0):
    pen = K.Pen(im)
    for j, tilt in enumerate((25, -25, 90)):
        r = math.radians(tilt)
        orb = [(cx + 118 * math.cos(u) * math.cos(r) - 40 * math.sin(u) * math.sin(r),
                cy + 118 * math.cos(u) * math.sin(r) + 40 * math.sin(u) * math.cos(r)) for u in [i * math.pi / 30 for i in range(61)]]
        pen.line(orb, (230, 240, 246, int(150 * a)), 3)
        u = t * (2.2 + j * .6) + j * 2
        ex = cx + 118 * math.cos(u) * math.cos(r) - 40 * math.sin(u) * math.sin(r)
        ey = cy + 118 * math.cos(u) * math.sin(r) + 40 * math.sin(u) * math.cos(r)
        pen.ell(ex, ey, 10, fill=(240, 248, 252, int(255 * a)))
    pen.ell(cx, cy, 46, fill=ncol + (int(255 * a),))
    pen.flush()
    F.T(im, sym, cx, cy + 2, 42, (255, 255, 255), a, "mm", F.MONT, 1)


def _human_icon(pen, x, y, s, col=(214, 226, 232)):
    pen.ell(x, y - s * 1.1, s * .42, fill=col)
    pen.poly([(x - s * .75, y + s * .9), (x - s * .6, y - s * .35), (x, y - s * .55), (x + s * .6, y - s * .35), (x + s * .75, y + s * .9)], col)


def _blood_scene(im, t, d, right):
    cx, cy = W / 2, H * .46
    turn = ease(prog(t, .5, 1.5)) if right else 0
    col = tuple(int((196, 34, 44)[i] + (BLUE[i] - (196, 34, 44)[i]) * turn) for i in range(3))
    pen = K.Pen(im)
    _drop(pen, cx, cy + 30, 190, col)
    _drop(pen, cx - 70, cy - 10, 34, tuple(min(255, int(v * .55 + 255 * .45)) for v in col))
    for j in range(7):                                                      # bubbles rising inside the drop
        ph = (t * .5 + j * .14) % 1
        pen.ell(cx - 90 + j * 30, cy + 170 - ph * 260, 5 + j % 3 * 2, outline=(255, 255, 255, int(120 * (1 - ph))), width=2)
    pen.flush()
    _atom(im, cx, cy + 60, "Cu" if right else "Fe", (184, 115, 51) if right else (120, 128, 138), t, ease(prog(t, .15, .5)))
    q = _pop(prog(t, .3, .7))
    if right:
        sp, _ = F.sprite("squid", int(330 * max(q, .05)))
        F.blit(im, sp, cx - sp.width / 2, H * .86 - sp.height / 2, min(q, 1))
    else:
        pen = K.Pen(im)
        if q > .02:
            _human_icon(pen, cx, H * .87, 54 * q)
        pen.flush()


# ---- flash_fish: a fish in the dark, invisible; the same fish outlined by the plankton flashes it sets off
def _fish_path(t, d):
    u = t / max(d, .1)
    return PX0 + 140 + (PW - 300) * u, H * .5 + 50 * math.sin(u * 5)


def _flash_scene(im, t, d, lit):
    F.blit(im, FS._pool(W / 2, H * .5, 620, (24, 96, 112), 150), 0, 0, 1.0)
    fx, fy = _fish_path(t, d)
    sp, _ = F.sprite("fish", 300)
    if not lit:
        F.blit(im, K._shade(sp, .45), fx - sp.width / 2, fy - sp.height / 2, .28)
        return
    pen = K.Pen(im)
    rnd = random.Random(5)
    for k in range(90):                                                    # flashes left behind along the path
        tk = rnd.uniform(0, d)
        if tk > t or t - tk > 1.0:
            continue
        px, py = _fish_path(tk, d)
        px += rnd.uniform(-170, 60)
        py += rnd.uniform(-90, 90)
        fade = 1 - (t - tk) / 1.0
        pen.ell(px, py, 4 + 6 * fade, fill=CYAN + (int(230 * fade),))
    pen.flush()
    for k in range(10):
        tk = (k * .37) % max(d, .1)
        if 0 <= t - tk < .5:
            px, py = _fish_path(tk, d)
            FS.soft_glow(im, px - 60, py + (k % 3 - 1) * 50, 16, CYAN, 1 - (t - tk) / .5)
    rim = Image.new("RGBA", sp.size, CYAN + (255,))
    rim.putalpha(sp.getchannel("A").filter(ImageFilter.MaxFilter(9)).filter(ImageFilter.GaussianBlur(6)))
    F.blit(im, rim, fx - sp.width / 2, fy - sp.height / 2, .85)
    F.blit(im, sp, fx - sp.width / 2, fy - sp.height / 2, .9)


# ---- engraving_real: the old engraving vs the real animal; a gold '=' pops on the divider
def _eng_scene(im, t, d, right):
    cx, cy = W / 2, H * .5
    if not right:
        eng = K.engraving(840)
        r = 1.5 * math.sin(t * 1.1)
        e2 = eng.rotate(r, resample=Image.BICUBIC, expand=True)
        F.blit(im, e2, cx - e2.width / 2, cy - e2.height / 2 + 4 * math.sin(t))
        return
    k = 1.0 + .05 * ease(prog(t, 0, d))
    K._squid_draw(im, 700, k, cx + 20 * math.sin(t * .6), cy + 10 * math.sin(t * .9), .9)
    sp, meta = F.sprite("squid", 700)
    ex = cx + 20 * math.sin(t * .6) - sp.width * k / 2 + meta["eye"][0] * k
    ey = cy + 10 * math.sin(t * .9) - sp.height * k / 2 + meta["eye"][1] * k
    FS.soft_glow(im, ex, ey, 12 + 3 * math.sin(t * 3), (150, 214, 236), .8)


def _equals(im, t, t0):
    s = _pop(prog(t, t0, t0 + .35))
    if s <= .01:
        return
    pen = K.Pen(im, (W / 2 - 90, H / 2 - 90, W / 2 + 90, H / 2 + 90))
    pen.ell(W / 2, H / 2, 62 * s, fill=(10, 18, 26))
    pen.ell(W / 2, H / 2, 62 * s, outline=GOLD, width=6)
    for dy in (-12, 12):
        pen.poly([(W / 2 - 28 * s, H / 2 + dy * s - 5 * s), (W / 2 + 28 * s, H / 2 + dy * s - 5 * s),
                  (W / 2 + 28 * s, H / 2 + dy * s + 5 * s), (W / 2 - 28 * s, H / 2 + dy * s + 5 * s)], GOLD)
    pen.flush()


# ---- lure_two: red-lit squid wraps the lure (Japan) | a young squid grabs the lure (Gulf of Mexico)
def _lure_scene(im, t, d, right):
    F.blit(im, FS._pool(W / 2, H * .55, 560, (40, 70, 86), 120), 0, 0, 1.0)
    if not right:                                   # Japan: lure low-left, the big squid comes in from the right and wraps it
        K._paste_cone(im, "red", PX0 + 10, H * .2, 28, 1.0)
        lx, ly, L = W / 2 - 150, H * .62, 600
        go = ease(prog(t, .05, 1.2))
        sp, _ = F.sprite("squid", L)
        w = sp.width
        cx = (PX0 + PW + w / 2 + 20) + (lx - 20 + w / 2 - (PX0 + PW + w / 2 + 20)) * go
        cy = ly + 6 * math.sin(t * 1.4)
        pen = K.Pen(im)
        K._lure(pen, lx, ly, t, 1.0 - .5 * prog(t, 1.2, 1.6))
        pen.flush()
        K._squid_draw(im, L, 1.0, cx, cy, .75)
        g = prog(t, 1.15, 1.6)
    else:                                           # Gulf of Mexico: lure high, a young squid rises from below and grabs it
        K._paste_cone(im, "red", PX0 + 10, H * .05, 48, 1.0)
        lx, ly, L = W / 2 + 40, H * .36, 420
        go = ease(prog(t, .4, 1.6))
        sp, _ = F.sprite("squid", L)
        w = sp.width
        cy = (H + w / 2 + 20) + (ly + 20 + w / 2 - (H + w / 2 + 20)) * go
        cx = lx + 4 * math.sin(t * 1.4)
        pen = K.Pen(im)
        K._lure(pen, lx, ly, t, 1.0 - .5 * prog(t, 1.6, 2.0))
        pen.flush()
        K._squid_draw(im, L, 1.0, cx, cy, .75, 1.0, False, -90)
        g = prog(t, 1.55, 2.0)
    if g > 0:
        pen = K.Pen(im)
        r = 46 + 8 * math.sin(t * 14)
        pen.ell(lx, ly, r, outline=K.SQ, width=12)
        pen.ell(lx, ly, r + 22 * ease(g), outline=K.SQ + (int(160 * (1 - g)),), width=5)
        pen.flush()
    _chip_rec(im, t, PX0 + 40)
    _flag(im, PX0 + PW - 140, 44, "us" if right else "jp", 1.0)


# ---- giant_colossal: slim giant vs bulky colossal (short thick arms with hooks) that sinks lower: heavier
def _colossal(im, cx, cy, s, t):
    pen = K.Pen(im)
    mx = cx + 120 * s
    for k in range(8):                                                      # short thick arms with hooks
        a = math.radians(180 + (k - 3.5) * 9)
        bx, by = cx - 70 * s, cy + (k - 3.5) * 12 * s
        L = (290 + (k % 3) * 30) * s
        wv = 18 * s * math.sin(t * 2 + k)
        pts = K.cubic((bx, by), (bx + math.cos(a) * L * .4, by + math.sin(a) * L * .4 + wv),
                      (bx + math.cos(a) * L * .75, by + math.sin(a) * L * .75 - wv), (bx + math.cos(a) * L, by + math.sin(a) * L + wv * .5), 16)
        K.tentacle(pen, pts, 44 * s, 16 * s, K.SQD, False)
        for i in (4, 7, 10, 13):
            x, y = pts[i]
            pen.line([(x + 4 * s, y - 14 * s), (x - 8 * s, y - 4 * s), (x - 2 * s, y + 8 * s)], (240, 232, 206), 4 * s)
    pen.ell(mx, cy, 240 * s, 130 * s, fill=K.SQ)                            # wide heavy mantle
    pen.ell(mx + 40 * s, cy - 50 * s, 120 * s, 34 * s, fill=(200, 78, 74))
    pen.poly([(mx + 200 * s, cy), (mx + 290 * s, cy - 110 * s), (mx + 290 * s, cy + 110 * s)], K.SQD)
    pen.ell(cx - 30 * s, cy, 90 * s, 80 * s, fill=K.SQ)                     # head
    pen.ell(cx - 30 * s, cy - 18 * s, 26 * s, fill=(14, 10, 12))
    pen.ell(cx - 38 * s, cy - 26 * s, 7 * s, fill=(236, 244, 248))
    pen.flush()


def _gc_scene(im, t, d, right):
    ref = H * .42
    pen = K.Pen(im)
    for x in range(PX0, PX0 + PW, 36):
        pen.line([(x, ref), (x + 18, ref)], GOLD + (150,), 3)
    pen.flush()
    if not right:
        y = ref + 8 * math.sin(t * 1.2)
        K._squid_draw(im, 780, 1.0, W / 2, y, .95)
        x0, x1 = W / 2 - 410, W / 2 + 410
    else:
        sink = ease(prog(t, .5, 2.0))
        y = ref + 230 * sink + 6 * math.sin(t * 1.2) * (1 - sink)
        _colossal(im, W / 2 - 40, y, .85, t)
        x0, x1 = W / 2 - 330, W / 2 + 270
        if sink > .05:                                                      # gold arrow: heavier, sinks lower
            pen = K.Pen(im)
            ax = PX0 + PW - 70
            pen.line([(ax, ref + 20), (ax, ref + 20 + 200 * sink)], GOLD, 10)
            pen.poly([(ax - 26, ref + 10 + 200 * sink), (ax + 26, ref + 10 + 200 * sink), (ax, ref + 50 + 200 * sink)], GOLD)
            pen.flush()
    q = ease(prog(t, .3, 1.0))                                              # length bracket under each animal
    if q > 0:
        by = H * .86
        pen = K.Pen(im)
        xa, xb = W / 2 - (W / 2 - x0) * q, W / 2 + (x1 - W / 2) * q
        pen.line([(xa, by), (xb, by)], GOLD, 5)
        for xe in (xa, xb):
            pen.line([(xe, by - 18), (xe, by + 18)], GOLD, 5)
        pen.flush()


# ---- cones: white light, empty water (a glint leaves) | red light, the squid stays close
def _cones_scene(im, t, d, right):
    if not right:
        K._paste_cone(im, "white", PX0 + 10, H * .3, 20, 1.0)
        go = ease(prog(t, 0, d))
        K._squid_draw(im, 600, .4, PX0 + PW - 120 + 160 * go, H * .78 + 40 * go, .05, max(.05, .6 - .6 * go))
        return
    K._paste_cone(im, "red", PX0 + 10, H * .3, 20, 1.0)
    K._squid_draw(im, 700, 1.0, W / 2 + 20 * math.sin(t * .7), H * .5 + 12 * math.sin(t * 1.1), .7)


_SPLITS = {"ring_jam": (_ring_scene, (.45, .45)), "blood": (_blood_scene, (.4, .4)), "flash_fish": (_flash_scene, (.95, .95)),
           "engraving_real": (_eng_scene, (.5, .55)), "lure_two": (_lure_scene, (.85, .85)), "giant_colossal": (_gc_scene, (.6, .6)),
           "cones": (_cones_scene, (.85, .85))}


def s_split(sc, ctx):
    mode = sc.get("mode")
    fn, depths = _SPLITS[mode]
    d = ctx.d
    ctx.events.append((.05, "whoosh"))
    if mode == "ring_jam":
        ctx.events.append((1.3, "impact"))
    if mode == "engraving_real":
        ctx.events.append((min(1.2, d * .4), "impact"))
    if mode == "blood":
        ctx.events.append((.6, "bubbles"))

    def frame(t, im):
        for side in (0, 1):
            if mode == "engraving_real" and side == 0:
                pan = Image.new("RGBA", (W, H), (178, 158, 120, 255))
            else:
                pan = _panel_bg(t, depths[side], ctx.idx + side * 3)
            fn(pan, t, d, side == 1)
            im.paste(_crop(pan).convert("RGB"), (side * PW, 0))
        _divider(im, t)
        if mode == "engraving_real":
            _equals(im, t, min(1.2, d * .4))
    return depths[0], ctx.idx, frame


# ============================================================================= icon explainers
def _doughnut_layers(rx, ry):
    """gold doughnut (the brain) standing on its edge, cut down the middle into a back (left) and a front (right) half so a
    straw (the throat) threads through the hole."""
    k = ("dough", rx, ry)
    if k not in _C:
        S = 2
        w, h = int(rx * 2 + 80) * S, int(ry * 2 + 20) * S
        im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        cx, cy = w / 2, h / 2
        d.ellipse((cx - rx * S + 30 * S, cy - ry * S, cx + rx * S + 30 * S, cy + ry * S), fill=(176, 120, 46, 255))       # side
        d.ellipse((cx - rx * S, cy - ry * S, cx + rx * S, cy + ry * S), fill=GOLD + (255,))
        d.ellipse((cx - rx * .8 * S, cy - ry * .8 * S, cx + rx * .7 * S, cy + ry * .78 * S), fill=(246, 204, 120, 255))    # sheen
        rnd = random.Random(3)
        for _ in range(30):                                                  # sprinkles
            a, r = rnd.uniform(0, 6.28), rnd.uniform(.5, .85)
            x, y = cx + math.cos(a) * rx * r * S, cy + math.sin(a) * ry * r * S
            col = rnd.choice([(120, 235, 214), (236, 80, 70), (250, 250, 250)])
            d.line([(x - 2 * S, y - 6 * S), (x + 2 * S, y + 6 * S)], fill=col + (255,), width=4 * S)
        hx, hy = rx * .32, ry * .3
        d.ellipse((cx - hx * S + 10 * S, cy - hy * S, cx + hx * S + 10 * S, cy + hy * S), fill=(120, 76, 30, 255))       # inner wall
        d.ellipse((cx - hx * S, cy - hy * S, cx + hx * S, cy + hy * S), fill=(0, 0, 0, 0))
        im = im.resize((w // S, h // S), Image.LANCZOS)
        back = im.crop((0, 0, im.width // 2, im.height))
        front = im.crop((im.width // 2, 0, im.width, im.height))
        _C[k] = (back, front, im.size)
    return _C[k]


def _icon_doughnut(sc, ctx):
    d = ctx.d
    ctx.events.append((.15, "ping"))

    def frame(t, im):
        cx, cy = W / 2, H * .44
        pen = K.Pen(im)
        pen.ell(cx, cy + 285, 540, 120, fill=(4, 10, 16, 120))
        pen.ell(cx, cy + 262, 520, 112, fill=(230, 236, 238))
        pen.ell(cx, cy + 262, 420, 84, outline=(200, 210, 214), width=5)
        pen.flush()
        back, front, (w, h) = _doughnut_layers(150, 250)
        s = _pop(prog(t, -.2, .35))
        if s < .02:
            return
        if abs(s - 1) > .01:
            back = back.resize((max(int(back.width * s), 2), max(int(back.height * s), 2)), Image.BILINEAR)
            front = front.resize((max(int(front.width * s), 2), max(int(front.height * s), 2)), Image.BILINEAR)
        by = cy + 250 - back.height + 10 * (1 - s)                          # sits on the plate
        F.blit(im, back, cx - back.width, by)
        g = ease(prog(t, .35, 1.2))                                          # the straw (throat) threads through the hole
        sy = lambda x: by + back.height / 2 + (x - cx) * .03
        sx0, sx1 = cx - 1000, cx - 1000 + 2000 * g
        if g > 0:
            pen = K.Pen(im)
            pen.poly([(sx0, sy(sx0) - 30), (sx1, sy(sx1) - 30), (sx1, sy(sx1) + 30), (sx0, sy(sx0) + 30)], (236, 246, 246))
            for x in range(int(sx0), int(sx1) - 40, 70):
                pen.poly([(x, sy(x) - 30), (x + 26, sy(x) - 30), (x + 48, sy(x) + 30), (x + 22, sy(x) + 30)], CYAN)
            pen.flush()
        q = prog(t, 1.2, d - .1)                                             # a bite slides down the straw through the hole
        if q > 0:
            bx = cx - 800 + 1600 * ease(q)
            pen = K.Pen(im)
            pen.ell(bx, sy(bx), 24, fill=K.SQ)
            pen.ell(bx - 7, sy(bx) - 8, 7, fill=K.SQL)
            pen.flush()
        F.blit(im, front, cx, by)
    return .45, ctx.idx, frame


def _heart(pen, cx, cy, s, col):
    pts = []
    for i in range(48):
        a = math.pi * 2 * i / 48
        x = 16 * math.sin(a) ** 3
        y = -(13 * math.cos(a) - 5 * math.cos(2 * a) - 2 * math.cos(3 * a) - math.cos(4 * a))
        pts.append((cx + x * s / 16, cy + y * s / 16))
    pen.poly(pts, col)


def _icon_hearts(sc, ctx):
    d = ctx.d
    for i in range(3):
        ctx.events.append((.25 + i * .32, "impact" if i == 2 else "ping"))
    sq, _ = F.sprite("squid", 1500)
    ghost = K._shade(sq, .6)

    def frame(t, im):
        F.blit(im, ghost, W * .42 - sq.width / 2, H * .5 - sq.height / 2, .35)
        hx = [W * .3 + i * 190 for i in range(3)]
        hy = H * .46
        pen = K.Pen(im)
        for i, x in enumerate(hx):                                          # vessels from each heart (blue pulses run out)
            on = prog(t, .25 + i * .32, .5 + i * .32)
            if on <= 0:
                continue
            path = K.cubic((x, hy + 50), (x, hy + 200), (x + (i - 1) * 160, hy + 260), (x + (i - 1) * 330, H * .97), 30)
            path = K.grow(path, ease(on))
            pen.line(path, (50, 90, 160), 8)
            for j in range(3):
                ph = (t * .9 + j / 3 + i * .2) % 1
                if t > .5 + i * .32 and len(path) > 3:
                    px, py = path[min(int(ph * (len(path) - 1)), len(path) - 1)]
                    pen.ell(px, py, 9, fill=BLUE)
        for i, x in enumerate(hx):
            t0 = .25 + i * .32
            if t < t0:
                pen.ell(x, hy, 6, fill=F.DIM)
                continue
            beat = max(0.0, math.sin((t - t0) * math.pi / .45)) ** 3 if ((t - t0) % 1.1) < .45 else 0
            s = 74 * _pop(min((t - t0) / .3, 1)) * (1 + .16 * beat)
            _heart(pen, x, hy, s, (206, 54, 66))
            _heart(pen, x - s * .22, hy - s * .28, s * .28, (238, 128, 136))
        for i in range(3):                                                  # 1-2-3 counter pips
            on = t > .25 + i * .32
            pen.ell(W * .3 + i * 190, hy - 120, 13, fill=GOLD if on else (60, 80, 92))
        hum = prog(t, 1.4, 1.9)                                             # one human heart, beats once
        hxh, hyh = W * .84, H * .5
        if hum > 0:
            a = ease(min(hum * 2, 1))
            _human_icon(pen, hxh, hyh + 40, 130, (60, 84, 98, int(255 * a)))
            bt = math.sin(math.pi * min(max((t - 1.6) / .4, 0), 1)) if t > 1.6 else 0
            _heart(pen, hxh, hyh - 10, 46 * (1 + .18 * bt) * a, (206, 54, 66, int(255 * a)))
        pen.flush()
    return .45, ctx.idx, frame


def _icon_beaks(sc, ctx):
    d = ctx.d
    c0, c1 = (sc.get("counter") or [0, 1000])[:2]
    whale, _ = F.sprite("sperm_whale", int(W * .9))
    ghost = K._shade(whale, .5)
    rnd = random.Random(9)
    N = 64
    beaks = []
    for i in range(N):
        t0 = (d - .6) * (i / N) ** .9 - .3
        layer = int(math.sqrt(i) * 1.2)
        x = W / 2 + rnd.uniform(-1, 1) * (40 + 330 * (1 - min(layer / 10, .9)) * rnd.uniform(.4, 1))
        y = H * .9 - layer * 18 - rnd.uniform(0, 14)
        beaks.append((t0, x, y, rnd.uniform(-1.2, 1.2), rnd.uniform(22, 32)))
    ctx.events.append((.4, "impact"))

    def frame(t, im):
        F.blit(im, ghost, W / 2 - whale.width / 2, H * .3 - whale.height / 2, .4)
        sx, sy = W * .5, H * .32
        pen = K.Pen(im)
        arc = [(sx + 260 * math.cos(a), sy + 120 * math.sin(a)) for a in [math.radians(110 + i * 5.3) for i in range(61)]]
        pen.line(arc, GOLD, 7)                                             # the stomach, open at the bottom
        pen.ell(sx, sy, 230, 96, fill=(120, 40, 46, 120))
        for (t0, x, y, r, s) in beaks:
            if t < t0:
                continue
            q = min((t - t0) / .45, 1)
            ox, oy = sx + (x - sx) * .15, sy + 110
            bx = ox + (x - ox) * q
            by = oy + (y - oy) * q * q
            K.beak(pen, bx, by, s, (54, 36, 28), r + (1 - q) * 3)
            K.beak(pen, bx - 1, by - 1, s * .55, (120, 92, 70), r + (1 - q) * 3)
        pen.flush()
        q = ease(prog(t, .15, d - .2))
        v = int(c0 + (c1 - c0) * q)
        F.T(im, f"{v:,}{'+' if q >= 1 else ''}", W * .85, H * .8, 96, F.INK, ease(prog(t, .1, .35)), "mm", F.ANTON)
        pen = K.Pen(im)
        K.beak(pen, W * .85, H * .68, 34, GOLD, .2)
        pen.flush()
    return .5, ctx.idx, frame


PIN_COLS = [(236, 80, 70), (232, 176, 74), (120, 235, 214), (150, 170, 250), (240, 240, 236)]


def _icon_dna(sc, ctx):
    d = ctx.d
    rnd = random.Random(21)
    base = [rnd.choice((0, 0, 1, 2)) for _ in range(46)]
    diffs = {1: 12, 3: 30, 4: 7}
    ctx.events.append((.1, "whoosh"))
    ctx.events.append((max(d - .45, .8), "ping"))

    def frame(t, im):
        x0, x1 = W * .3, W * .86
        scan = ease(prog(t, .9, d - .35))
        sxl = x0 + (x1 - x0) * scan
        pen = K.Pen(im)
        for i in range(24):
            y = H * .2 + i * 28
            ph = t * 3 + i * .5
            xa, xb = W * .14 + 50 * math.sin(ph), W * .14 - 50 * math.sin(ph)
            pen.line([(xa, y), (xb, y)], (90, 120, 136), 3)
            pen.ell(xa, y, 7, fill=CYAN)
            pen.ell(xb, y, 7, fill=GOLD)
        for r in range(5):
            y = H * .22 + r * 140
            q = ease(prog(t, -.25 + r * .12, .2 + r * .12))
            if q <= 0:
                continue
            off = (1 - q) * 900
            pen.ell(x0 - 60 + off, y + 40, 18, fill=PIN_COLS[r])
            for j, b in enumerate(base):
                bx = x0 + j * (x1 - x0) / len(base) + off
                wv = (5, 12, 20)[b]
                diff = diffs.get(r) == j
                col = (200, 214, 222)
                if bx < sxl:
                    col = (ALARM if diff else GREEN)
                pen.poly([(bx, y), (bx + wv, y), (bx + wv, y + 80), (bx, y + 80)], col)
        if 0 < scan < 1:
            pen.poly([(sxl - 4, H * .18), (sxl + 4, H * .18), (sxl + 4, H * .92), (sxl - 4, H * .92)], CYAN)
        tq = _pop(prog(t, d - .45, d - .1))
        if tq > .02:
            pen.ell(x1 + 90, H * .55, 64 * tq, fill=(16, 40, 30))
            _tick(pen, x1 + 90, H * .55, 36 * tq)
        pen.flush()
        if 0 < scan < 1:
            FS.soft_glow(im, sxl, H * .55, 30, CYAN, .5)
    return .5, ctx.idx, frame


def s_icon(sc, ctx):
    return {"doughnut_straw": _icon_doughnut, "three_hearts": _icon_hearts, "beak_pile": _icon_beaks, "dna_barcodes": _icon_dna}[sc["icon"]](sc, ctx)


# ============================================================================= timelines
def _bathtub_photo(w, h, dev):
    """sepia photo of a giant squid draped over a bathtub; dev 0 = blank white, 1 = developed."""
    k = ("tub", w, h)
    if k not in _C:
        im = Image.new("RGBA", (w, h), SEPIA + (255,))
        pen = K.Pen(im, (0, 0, w, h))
        pen.poly([(0, h * .7), (w, h * .7), (w, h), (0, h)], (168, 140, 96))                    # floor
        tx0, tx1, ty = w * .16, w * .84, h * .5
        pen.poly([(tx0, ty), (tx1, ty), (tx1 - w * .04, h * .78), (tx0 + w * .04, h * .78)], (226, 214, 190))   # tub
        pen.line([(tx0 - 6, ty), (tx1 + 6, ty)], (120, 96, 66), 8)
        for fx in (tx0 + w * .08, tx1 - w * .08):
            pen.ell(fx, h * .8, 10, fill=SEPIA_D)
        for k_ in range(7):                                                  # arms hanging over the rim
            x = tx0 + w * .08 + k_ * w * .07
            pts = K.cubic((x, ty - 4), (x + 10, ty + 40), (x - 16, h * .7), (x + 6 * math.sin(k_), h * .9), 14)
            K.tentacle(pen, pts, 14, 4, (110, 70, 46), False)
        pen.ell(w * .5, ty - h * .06, w * .3, h * .08, fill=(122, 78, 52))  # mantle lying along the rim
        pen.ell(w * .26, ty - h * .05, 12, fill=(40, 26, 18))
        pen.flush()
        _C[k] = im
    out = _C[k].copy()
    if dev < 1:
        wh = Image.new("RGBA", out.size, (250, 248, 240, int(255 * (1 - dev))))
        out.alpha_composite(wh)
    return out


def _film_icon(pen, im, kind, cx, cy, t, s=1.0):
    if kind == "camera":                                                     # box camera on a tripod, flash pops
        pen.poly([(cx - 70, cy - 50), (cx + 70, cy - 50), (cx + 70, cy + 40), (cx - 70, cy + 40)], (60, 44, 30))
        pen.ell(cx, cy - 4, 34, fill=(20, 16, 14))
        pen.ell(cx, cy - 4, 16, fill=(120, 140, 150))
        for dx in (-50, 0, 50):
            pen.line([(cx, cy + 40), (cx + dx, cy + 120)], (60, 44, 30), 6)
        pen.line([(cx + 40, cy - 50), (cx + 40, cy - 90)], (60, 44, 30), 5)
    elif kind == "hatchet":
        pen.line([(cx - 60, cy + 70), (cx + 30, cy - 50)], (120, 84, 50), 12)
        pen.poly([(cx + 10, cy - 70), (cx + 70, cy - 50), (cx + 56, cy - 4), (cx + 30, cy - 24)], (190, 196, 200))
        pts = K.cubic((cx - 90, cy + 60), (cx - 40, cy + 20), (cx + 20, cy + 90), (cx + 90, cy + 50), 18)
        K.tentacle(pen, pts, 18, 8, K.SQ, True)


def _tl_film(sc, ctx):
    d = ctx.d
    items = sc.get("items") or []
    hl = int(sc.get("hl", len(items) - 1))
    frames = [{"year": 1861, "icon": "engraving"}, {"year": 1873, "icon": "hatchet"}] + list(items) + [{"icon": "blank"}]
    hl += 2                                                                 # the legend + the beat-17 hatchet lead into this beat
    fw, fh, gap = 470, 330, 60
    ctx.events.append((max(d * .55, .9), "ping"))
    ctx.events.append((.35, "ping"))

    def frame(t, im):
        cy = H * .5
        target = W / 2 - (hl * (fw + gap) + fw / 2)                        # highlighted frame ends centred
        start = target + (fw + gap) * 1.3
        ox = start + (target - start) * ease(prog(t, 0, d * .6))
        pen = K.Pen(im)
        pen.poly([(-10, cy - fh / 2 - 60), (W + 10, cy - fh / 2 - 60), (W + 10, cy + fh / 2 + 60), (-10, cy + fh / 2 + 60)], (14, 12, 12, 235))
        hx = (ox % 70) - 70
        for x in range(int(hx), W + 70, 70):                                # sprocket holes
            for yy in (cy - fh / 2 - 34, cy + fh / 2 + 34):
                pen.poly([(x, yy - 11), (x + 30, yy - 11), (x + 30, yy + 11), (x, yy + 11)], (210, 200, 180, 200))
        pen.flush()
        for i, it in enumerate(frames):
            x = ox + i * (fw + gap)
            if x > W or x + fw < 0:
                continue
            if it.get("icon") == "photo_squid":
                dev = .18 + .82 * ease(prog(t, d * .1, d * .7))
                ph = _bathtub_photo(fw, fh, dev)
                im.paste(ph.convert("RGB"), (int(x), int(cy - fh / 2)))
            elif it.get("icon") == "engraving":
                eng = K.engraving(fw)
                im.paste(eng.crop((0, 0, fw, min(fh, eng.height))).convert("RGB"), (int(x), int(cy - fh / 2)))
            elif it.get("icon") == "blank":
                pen = K.Pen(im)
                pen.poly([(x, cy - fh / 2), (x + fw, cy - fh / 2), (x + fw, cy + fh / 2), (x, cy + fh / 2)], (54, 36, 22))
                pen.flush()
            else:
                pen = K.Pen(im)
                pen.poly([(x, cy - fh / 2), (x + fw, cy - fh / 2), (x + fw, cy + fh / 2), (x, cy + fh / 2)], (172, 150, 112))
                _film_icon(pen, im, it.get("icon"), x + fw / 2, cy - 10, t)
                pen.flush()
                if it.get("icon") == "camera":
                    fl = max(0.0, 1 - abs(t - .4) / .25)
                    if fl > 0:
                        FS.soft_glow(im, x + fw / 2 + 40, cy - 110, 60, (255, 250, 230), fl)
            F.T(im, str(it.get("year") or ""), x + fw / 2, cy + fh / 2 + 100, 34, F.MUTED, 1, "mm", F.MONT, 3)
            if i == hl:
                g = ease(prog(t, d * .8, d * .95))
                if g > 0:
                    pen = K.Pen(im)
                    pen.poly([(x - 8, cy - fh / 2 - 8), (x + fw + 8, cy - fh / 2 - 8), (x + fw + 8, cy - fh / 2 - 2), (x - 8, cy - fh / 2 - 2)], GOLD + (int(255 * g),))
                    pen.poly([(x - 8, cy + fh / 2 + 2), (x + fw + 8, cy + fh / 2 + 2), (x + fw + 8, cy + fh / 2 + 8), (x - 8, cy + fh / 2 + 8)], GOLD + (int(255 * g),))
                    pen.line([(x - 8, cy - fh / 2 - 8), (x - 8, cy + fh / 2 + 8)], GOLD + (int(255 * g),), 6)
                    pen.line([(x + fw + 8, cy - fh / 2 - 8), (x + fw + 8, cy + fh / 2 + 8)], GOLD + (int(255 * g),), 6)
                    s = _pop(prog(t, d * .82, d * .97))                    # gold pin
                    pen.ell(x + fw / 2, cy - fh / 2 - 6, 22 * s, fill=GOLD)
                    pen.ell(x + fw / 2 - 6, cy - fh / 2 - 12, 7 * s, fill=(255, 236, 190))
                    pen.flush()
    return .6, ctx.idx, frame


def _mark_icon(pen, im, kind, x, y, s):
    if kind == "beak":
        K.beak(pen, x, y, 30 * s, (70, 48, 34))
    elif kind == "ship":
        sp, _ = F.sprite("ship", int(110 * max(s, .05)))
        F.blit(im, sp, x - sp.width / 2, y - sp.height / 2)
    elif kind == "hatchet":
        pen.line([(x - 26 * s, y + 30 * s), (x + 14 * s, y - 22 * s)], (150, 104, 60), 7 * s)
        pen.poly([(x + 4 * s, y - 34 * s), (x + 34 * s, y - 24 * s), (x + 26 * s, y), (x + 14 * s, y - 10 * s)], (200, 206, 210))
    elif kind == "photo":
        pen.poly([(x - 36 * s, y - 28 * s), (x + 36 * s, y - 28 * s), (x + 36 * s, y + 28 * s), (x - 36 * s, y + 28 * s)], (236, 230, 214))
        pen.poly([(x - 28 * s, y - 20 * s), (x + 28 * s, y - 20 * s), (x + 28 * s, y + 20 * s), (x - 28 * s, y + 20 * s)], SEPIA)
        pen.ell(x, y, 14 * s, 7 * s, fill=(122, 78, 52))
    elif kind == "book":
        pen.poly([(x - 34 * s, y - 24 * s), (x, y - 18 * s), (x, y + 26 * s), (x - 34 * s, y + 20 * s)], (236, 230, 214))
        pen.poly([(x + 34 * s, y - 24 * s), (x, y - 18 * s), (x, y + 26 * s), (x + 34 * s, y + 20 * s)], (216, 206, 186))
        pen.line([(x - 26 * s, y - 8 * s), (x - 8 * s, y - 5 * s)], (82, 54, 32), 3)


def _tl_axis(sc, ctx):
    d = ctx.d
    y0, y1 = int(sc.get("from", 1857)), int(sc.get("to", 1960))
    marks = sc.get("marks") or []
    ppy = 26.0
    ay = H * .56
    rnd = random.Random(4)
    dead = [(yy + rnd.uniform(-2, 2), rnd.choice((-1, 1))) for yy in range(y0 + 8, y1 - 4, 6)]
    span = (y1 - y0) * ppy
    for m in marks:
        ctx.events.append((max(.05, (m["y"] - y0) * ppy / max(span, 1) * (d * .8) - .25), "ping"))

    def X(yr, ox):
        return ox + (yr - y0) * ppy

    def frame(t, im):
        e = ease(prog(t, 0, d * .85))
        ox0 = W * .14
        ox1 = W * .82 - span
        ox = ox0 + (ox1 - ox0) * e
        head = X(y0, ox) + 260 + (span - 220) * ease(prog(t, 0, d * .8))   # the line draws ahead of the scroll
        pen = K.Pen(im)
        pen.line([(X(y0, ox) - 30, ay), (min(head, W + 20), ay)], GOLD, 6)
        for yr in range((y0 // 10 + 1) * 10, y1 + 1, 10):
            x = X(yr, ox)
            if x < head and -50 < x < W + 50:
                pen.line([(x, ay - 14), (x, ay + 14)], GOLD, 4)
        for (yr, side) in dead:                                             # the empty century: dead bodies washed up, nothing alive
            x = X(yr, ox)
            if x < head - 20 and -50 < x < W + 50:
                yy = ay + side * 84
                for j in range(4):                                          # limp arms
                    pen.line([(x - 26, yy), (x - 52, yy + (j - 1.5) * 5 + 8 * side)], (150, 104, 104), 4)
                pen.ell(x + 8, yy, 36, 13, fill=(150, 104, 104))
                pen.ell(x - 18, yy, 13, 11, fill=(150, 104, 104))
                pen.line([(x - 24, yy - 6), (x - 12, yy + 6)], (40, 30, 34), 3)
                pen.line([(x - 24, yy + 6), (x - 12, yy - 6)], (40, 30, 34), 3)
        pen.flush()
        if head < X(y1, ox) + 30:
            FS.soft_glow(im, head, ay, 16, GOLD, .9)
        for yr in range((y0 // 10 + 1) * 10, y1 + 1, 10):
            x = X(yr, ox)
            if x < head and -50 < x < W + 50:
                F.T(im, str(yr), x, ay + 38, 24, F.MUTED, 1, "mm", F.MONT, 2)
        for j, m in enumerate(marks):
            x = X(m["y"], ox)
            if x > head or not (-120 < x < W + 120):
                continue
            tm = (m["y"] - y0) * ppy / max(span, 1) * (d * .8) - .25
            q = prog(t, tm, tm + .35)
            s = _pop(q)
            up = -1 if j % 2 == 0 else 1
            yy = ay + up * 190
            pen = K.Pen(im)
            pen.line([(x, ay), (x, yy - up * 60 * s)], GOLD + (180,), 3)
            pen.ell(x, ay, 12 * s, fill=GOLD)
            pen.ell(x, yy, 62 * s, fill=(10, 22, 32, 220))
            pen.ell(x, yy, 62 * s, outline=GOLD, width=4)
            pen.flush()
            if s > .05:
                pen = K.Pen(im)
                _mark_icon(pen, im, m.get("icon"), x, yy, s)
                pen.flush()
            F.T(im, str(m["y"]), x, yy + up * 92, 30, GOLD, min(1, s), "mm", F.MONT, 2)
            if m.get("label") and s > .5:
                F.T(im, str(m["label"]).upper(), x, yy + up * 134, 26, F.INK, min(1, (s - .5) * 2), "mm", F.MONT, 3)
    return .5, ctx.idx, frame


def s_timeline(sc, ctx):
    return (_tl_film if _tl_style(sc) == "film" else _tl_axis)(sc, ctx)


F.SCENES.update(split=s_split, icon=s_icon, timeline=s_timeline)
