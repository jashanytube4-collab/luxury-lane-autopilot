"""Abyss Archive engine batch 5 (director 2026-12-16, plan factory/plans/abyssarchive/giant-squid.yaml): anatomy parts in the
channel look (teal water, flat red squid, gold accents, cyan light). No narration words on screen: numbers and comparisons are
drawn (tape measures, pips, side-by-side eyes, a diver for scale), plan `label`s are never drawn.

  anatomy {animal, part}   parts (each its own picture so neighbours never look alike):
    beak             washed-up beak on wet sand, the wave pulls back and footprints walk up to it
    tentacle_specimen  top-down brine tub, the coiled tentacle with glinting suckers, a paper tag on the rim
    ruler            the old kraken engraving shrinks away, a yellow tape measure unrolls along the real squid
    tentacle_tips    a gold dot runs from the mantle tip to the clubs, the tentacle half glows, end ticks
    tentacle_stretch the two tentacles stretch out and spring back, arms stay
    mantle           everything dims but the mantle, a gold bracket draws over it, a diver slides in under it for scale
    arms_count       front view of the arm crown turning, 8 arms light one by one (white pips) + 2 tentacles in gold
    sucker_teeth     a magnifier grows out of one sucker: a ring of sharp teeth turning
    beak_parrot      inside the arm crown the beak bites open/shut, a gold parrot-head outline matches it
    brain_ring       x-ray side view: the throat draws from the beak through the gold ring brain to the stomach, food follows
    too_big          down-the-throat tunnel: bites pass through the ring, a big chunk jams it, red nerve sparks
    ammonium         light bubbles fill the mantle, the squid lifts and hangs still against scrolling depth ticks
    eye_compare      eyes to true scale in a row (giant, colossal, whale, human), crowns on the two squids
    eye_plate2       a dinner table: a plate slides in between knife and fork and opens as the eye
    eye_dark         the eye alone in the dark, pupil widening, a faint search cone, a light meter near zero
    eye_far          the eye bottom-left, a glowing whale trail far top-right, a dashed range line ticks across
    eye_radar        sonar arcs from the eye, fish blips ignored, a whale blip turns red, the eye widens
    whale_jaw        sperm-whale head, the narrow jaw drops, teeth light one by one, a diver for scale
    stomach          x-ray window: squid sink into acid and dissolve, only their beaks stay and pile up, a fast clock
    scars            whale skin, round scars pop one by one, a sucker ring in an inset flies down and matches one
    eye_red          a white lamp makes the eye flinch, a red lamp gets no reaction (gold tick)
    dna_merge        three helices rise from three ocean pins, fly together and merge into one gold helix
"""
import math
import random

from PIL import Image, ImageDraw, ImageFilter

from . import flat as F
from . import flat_kinds as K
from . import flat_lab as LAB
from . import flat_sea as FS
from .tech import ease, prog

W, H = F.W, F.H
GOLD, CYAN = K.GOLD, FS.CYAN
SQ, SQD, SQL = K.SQ, K.SQD, K.SQL
ALARM, GREEN = (236, 64, 52), (96, 214, 132)
DIMC = (40, 58, 68)
SKIN_RING = (120, 34, 36)
WHALE, WHALE_D, WHALE_L = (108, 112, 112), (78, 82, 84), (150, 152, 148)
PIN_COLS = [(236, 80, 70), (232, 176, 74), (120, 235, 214)]
_C = {}


def mixc(a, b, u):
    u = max(0.0, min(1.0, u))
    return tuple(int(a[i] + (b[i] - a[i]) * u) for i in range(3))


def _pop(q):
    if q <= 0:
        return 0.0
    if q >= 1:
        return 1.0
    return ease(q) + .22 * math.sin(math.pi * q) * (1 - q)


def _rp(x, y, cx, cy, a):
    c, s = math.cos(a), math.sin(a)
    return cx + (x - cx) * c - (y - cy) * s, cy + (x - cx) * s + (y - cy) * c


def _dashed(pen, a, b, col, w, dash=22, gap=14, frac=1.0, off=0.0):
    L = math.hypot(b[0] - a[0], b[1] - a[1]) or 1
    ux, uy = (b[0] - a[0]) / L, (b[1] - a[1]) / L
    s = -((off % (dash + gap)))
    while s < L * frac:
        s0, s1 = max(s, 0), min(s + dash, L * frac)
        if s1 > s0:
            pen.line([(a[0] + ux * s0, a[1] + uy * s0), (a[0] + ux * s1, a[1] + uy * s1)], col, w)
        s += dash + gap


def _tick(pen, x, y, s, col=GREEN):
    pen.line([(x - s * .8, y), (x - s * .2, y + s * .6), (x + s, y - s * .7)], col, max(s * .28, 3))


# ----------------------------------------------------------------------------- shared drawings
def side_squid(pen, xr, y, L, t, stretch=1.0, cols=None, sway=1.0):
    """giant squid side view facing left, true-ish proportions: mantle .17 L at the right (tip xr), head, 8 arms (~.21 L) and two
    thin feeding tentacles with clubs reaching L * stretch from the tip. Returns key points."""
    c = {"mantle": SQ, "head": SQ, "arms": SQ, "tent": SQD, "fin": SQD, "suck": SQL}
    c.update(cols or {})
    xm = xr - .17 * L
    xh = xm - .055 * L
    Lt = (xh - (xr - L)) * stretch
    th = 1 / max(stretch, 1) ** .6
    clubs = []
    for k in (-1, 1):                                                     # feeding tentacles (behind the arms)
        wv = math.sin(t * 1.1 + k) * .012 * L * sway
        pts = K.cubic((xh + 6, y + k * 4), (xh - Lt * .3, y + k * .03 * L + wv), (xh - Lt * .7, y + k * .012 * L - wv),
                      (xh - Lt, y + k * .02 * L + wv * 1.4), n=48)
        K.tentacle(pen, pts[:38], .011 * L * th, .006 * L * th, c["tent"], suck=False)
        K.tentacle(pen, pts[36:], .016 * L * th, .004 * L, c["tent"], suck=True, side=-k, sucker=c["suck"])
        clubs.append(pts[-1])
    for k in range(8):                                                    # arms
        o = k - 3.5
        sw = math.sin(t * 1.4 + k * .8) * .008 * L * sway
        pts = K.cubic((xh + 8, y + o * .0045 * L), (xh - .07 * L, y + o * .011 * L + sw), (xh - .15 * L, y + o * .018 * L - sw),
                      (xh - .21 * L, y + o * .026 * L + sw * 1.6), n=26)
        K.tentacle(pen, pts, .017 * L, .002 * L, c["arms"], suck=k % 3 == 0, side=1 if o < 0 else -1, sucker=c["suck"])
    pen.ell(xh + .03 * L, y, .034 * L, .029 * L, fill=c["head"])          # head
    top, bot = [], []
    for i in range(25):
        u = i / 24
        x = xm - .01 * L + (xr - xm + .01 * L) * u
        hh = .037 * L * (1 - u ** 2.4) ** .55 + .002 * L
        top.append((x, y - hh))
        bot.append((x, y + hh))
    pen.poly([(xr - .085 * L, y), (xr - .032 * L, y - .046 * L), (xr + .006 * L, y), (xr - .032 * L, y + .046 * L)], c["fin"])
    pen.poly(top + bot[::-1], c["mantle"])
    pen.line([(xm + .02 * L, y - .012 * L), (xr - .03 * L, y - .006 * L)], mixc(c["mantle"], (90, 20, 24), .5), max(.003 * L, 2))
    ex, ey = xh + .036 * L, y - .007 * L
    pen.ell(ex, ey, .012 * L, fill=(26, 28, 34))
    pen.ell(ex, ey, .0085 * L, fill=(110, 140, 152))
    pen.ell(ex, ey, .0055 * L, fill=(4, 6, 8))
    pen.ell(ex - .003 * L, ey - .003 * L, .0018 * L, fill=(236, 244, 248))
    return {"tip": (xr, y), "mf": (xm, y), "head": (xh + .03 * L, y), "eye": (ex, ey), "arm_end": xh - .21 * L, "clubs": clubs,
            "xh": xh, "xm": xm, "mh": .039 * L}


def draw_eye(im, cx, cy, R, op=1.0, pupil=.46, look=0.0, lookv=0.0, skin=SKIN_RING, iris=(96, 126, 138), iris_l=(150, 182, 192),
             sclera=(22, 26, 32), ring=.74, glint=1.0):
    """big eye: dark eyeball, silver iris, black pupil (pupil = fraction of R), lids by op (0 shut .. 1 open), skin ring round it."""
    R = max(R, 4)
    sz = int(R * 2 + 16)
    c0 = sz / 2
    if skin:
        p = K.Pen(im, (cx - R * 1.2, cy - R * 1.2, cx + R * 1.2, cy + R * 1.2))
        p.ell(cx, cy, R * 1.12, fill=skin)
        p.flush()
    eye = Image.new("RGBA", (sz, sz), (0, 0, 0, 0))
    p = K.Pen(eye, (0, 0, sz, sz))
    ox, oy = look * R * .16, lookv * R * .16
    p.ell(c0, c0, R, fill=sclera)
    p.ell(c0 + ox, c0 + oy, R * ring, fill=iris)
    p.ell(c0 + ox, c0 + oy, R * ring, outline=iris_l, width=max(R * .05, 2))
    p.ell(c0 + ox, c0 + oy, R * max(min(pupil, ring - .04), .04), fill=(4, 6, 8))
    if glint:
        p.ell(c0 + ox - R * .22, c0 + oy - R * .24, R * .09, fill=(236, 244, 248))
        p.ell(c0 + ox + R * .2, c0 + oy + R * .18, R * .035, fill=(200, 220, 228))
    p.flush()
    if op < .995:
        m = Image.new("L", eye.size, 0)
        ImageDraw.Draw(m).ellipse((c0 - R, c0 - R * max(op, .02), c0 + R, c0 + R * max(op, .02)), fill=255)
        eye.putalpha(Image.composite(eye.getchannel("A"), Image.new("L", eye.size, 0), m))
    im.paste(eye, (int(cx - c0), int(cy - c0)), eye)
    if op < .98 and skin:
        p = K.Pen(im, (cx - R * 1.2, cy - R * 1.2, cx + R * 1.2, cy + R * 1.2))
        hh = R * max(op, .02)
        for sg in (-1, 1):
            p.line([(cx - R * math.cos(math.pi * i / 24), cy + sg * hh * math.sin(math.pi * i / 24)) for i in range(25)],
                   (70, 18, 20), max(R * .03, 2))
        p.flush()


def sucker_top(pen, cx, cy, r, rot, teeth=22):
    """one sucker seen from above: soft cup, inner wall, chitin ring with sharp teeth pointing in, dark opening."""
    pen.ell(cx, cy, r, fill=(232, 168, 156))
    pen.ell(cx, cy, r * .8, fill=(196, 104, 102))
    pen.ell(cx, cy, r * .56, fill=(208, 182, 124))
    pen.ell(cx, cy, r * .42, fill=(66, 18, 24))
    for i in range(teeth):
        a = rot + 2 * math.pi * i / teeth
        da = math.pi / teeth * .8
        p0 = (cx + math.cos(a - da) * r * .5, cy + math.sin(a - da) * r * .5)
        p1 = (cx + math.cos(a + da) * r * .5, cy + math.sin(a + da) * r * .5)
        p2 = (cx + math.cos(a) * r * .27, cy + math.sin(a) * r * .27)
        pen.poly([p0, p1, p2], (246, 236, 206))
        pen.line([p1, p2], (150, 120, 80), max(r * .012, 1))


_UP = [(-1.0, .05), (-.85, -.55), (-.35, -.95), (.25, -.95), (.7, -.65), (.98, -.15), (1.02, .45), (.9, .85),
       (.8, .4), (.62, .02), (.3, -.18), (-.2, -.2), (-.6, .05)]
_LO = [(-.85, .2), (-.3, .05), (.25, .08), (.62, .28), (.74, .55), (.55, .62), (.2, .9), (-.3, .95), (-.75, .7)]


def beak_open(pen, x, y, s, gap, col=(52, 34, 26)):
    """the parrot_beak of flat_lab with the lower mandible rotated open by `gap` radians round its hinge."""
    def lo(px, py):
        qx, qy = _rp(px, py, -.6, .1, gap)
        return x + qx * s, y + qy * s
    pen.poly([lo(*q) for q in _LO], (col[0] + 26, col[1] + 18, col[2] + 14))
    pen.poly([(x + px * s, y + py * s) for px, py in _UP], col)
    pen.line([(x + px * s, y + py * s) for px, py in _UP[5:10]], (150, 116, 80), max(s * .05, 2))
    pen.line([(x + px * s, y + py * s) for px, py in _UP[1:4]], (96, 70, 52), max(s * .04, 2))


def helix(pen, cx, cy, h, w, ph, ca, cb, rung=(150, 170, 180), lw=6):
    """vertical double helix (back strand first, rungs, front strand)."""
    n = 60
    A = [(cx + w * math.sin(ph + i / n * 4 * math.pi), cy - h / 2 + h * i / n) for i in range(n + 1)]
    B = [(cx - w * math.sin(ph + i / n * 4 * math.pi), cy - h / 2 + h * i / n) for i in range(n + 1)]
    for i in range(0, n + 1, 4):
        pen.line([A[i], B[i]], rung, max(lw * .5, 2))
    for i in range(n):
        front = math.cos(ph + i / n * 4 * math.pi) > 0
        pen.line([B[i], B[i + 1]], cb if not front else mixc(cb, (10, 20, 26), .35), lw)
    for i in range(n):
        front = math.cos(ph + i / n * 4 * math.pi) > 0
        pen.line([A[i], A[i + 1]], ca if front else mixc(ca, (10, 20, 26), .35), lw)


def _whale_skin(w, h, seed=3):
    k = ("wskin", w, h, seed)
    if k not in _C:
        im = Image.new("RGB", (w, h), WHALE)
        d = ImageDraw.Draw(im)
        for y in range(h):
            v = int(14 * (y / h))
            d.line([(0, y), (w, y)], fill=(WHALE[0] - v, WHALE[1] - v, WHALE[2] - v))
        rnd = random.Random(seed)
        for _ in range(150):                                              # wrinkles
            x, y = rnd.uniform(0, w), rnd.uniform(0, h)
            L = rnd.uniform(60, 200)
            pts = [(x + i * L / 10, y + math.sin(i * .9 + x) * 6) for i in range(11)]
            d.line(pts, fill=(90, 94, 96), width=2)
        _C[k] = im.filter(ImageFilter.GaussianBlur(1.2))
    return _C[k]


# ============================================================================= parts
def a_beak(sc, ctx):
    """washed-up beak on wet sand: the wave pulls back, the beak glints, footprints walk up to it."""
    d = ctx.d
    ctx.events += [(.05, "wave"), (min(1.5, d * .5), "ping")]
    if "sand" not in _C:
        im = Image.new("RGB", (W, H))
        dr = ImageDraw.Draw(im)
        for y in range(H):
            dr.line([(0, y), (W, y)], fill=mixc((112, 98, 78), (150, 130, 100), y / H))
        rnd = random.Random(5)
        for _ in range(5000):
            x, y = rnd.uniform(0, W), rnd.uniform(0, H)
            v = rnd.randint(-22, 18)
            dr.point((x, y), fill=(130 + v, 112 + v, 86 + v))
        _C["sand"] = im.filter(ImageFilter.GaussianBlur(.6))
    sand = _C["sand"]
    bx, by = W * .55, H * .62
    steps = [(W * .08 + i * 130, H * .98 - i * 52 + (18 if i % 2 else -18)) for i in range(6)]

    def frame(t, im):
        im.paste(sand, (0, 0))
        yw = H * (.74 - .5 * ease(prog(t, .05, 1.4))) + H * .03 * math.sin(t * 1.7)
        ywet = H * (.78 - .2 * ease(prog(t, .8, d + 1)))
        pen = K.Pen(im)
        pen.poly([(0, 0), (W, 0), (W, ywet), (0, ywet)], (60, 48, 36, 80))    # wet sand (blended, not overwritten)
        pen.flush()
        pen = K.Pen(im, (bx - 260, by - 220, bx + 260, by + 220))
        pen.ell(bx + 10, by + 70, 150, 34, fill=(70, 58, 44))             # shadow
        LAB.parrot_beak(pen, bx, by, 150, -.25)
        pen.flush()
        g = prog(t, 1.0, 1.6)
        if g > 0:
            FS.soft_glow(im, bx + 120, by + 10, 26, (255, 236, 200), math.sin(math.pi * min(g, 1)) * .9 + .15)
        pen = K.Pen(im)
        for i, (fx, fy) in enumerate(steps):                              # footprints walking in
            q = prog(t, 1.2 + i * .28, 1.4 + i * .28)
            if q > 0:
                rot = -.42
                for (ox, oy, rx, ry) in ((0, 0, 30, 46), (0, -58, 22, 26)):
                    px, py = _rp(fx + ox, fy + oy, fx, fy, rot)
                    pen.ell(px, py, rx, ry, fill=(96, 80, 60, int(200 * q)))
        pen.flush()
        pen = K.Pen(im)
        edge = [(x, yw + 22 * math.sin(x / 140 + t * 2.2) + 10 * math.sin(x / 47 - t * 3)) for x in range(-20, W + 40, 40)]
        pen.poly([(-20, -20)] + edge + [(W + 40, -20)], (40, 104, 116, 205))
        pen.flush()
        pen = K.Pen(im)
        pen.poly([(-20, -20), (W + 40, -20), (W + 40, H * .12), (-20, H * .1)], (22, 70, 84, 180))
        pen.line(edge, (236, 244, 240, 230), 12)
        for j in range(30):
            x = (j * 97 + t * 40) % W
            pen.ell(x, edge[min(int((x + 20) / 40), len(edge) - 1)][1] + 14 + (j % 3) * 8, 4 + j % 3, fill=(236, 244, 240, 170))
        pen.flush()
    return .3, ctx.idx, frame


def a_tentacle_specimen(sc, ctx):
    """top-down brine tub on a plank floor: the coiled tentacle, suckers glinting, a paper tag on the rim fluttering."""
    d = ctx.d
    ctx.events += [(.3, "ping"), (min(1.6, d * .5), "drip")]
    if "planks" not in _C:
        im = Image.new("RGB", (W, H), (58, 44, 34))
        dr = ImageDraw.Draw(im)
        rnd = random.Random(8)
        for i in range(10):
            y0 = i * 120
            v = rnd.randint(-8, 8)
            dr.rectangle((0, y0, W, y0 + 118), fill=(62 + v, 46 + v, 34 + v))
            dr.line([(0, y0 + 118), (W, y0 + 118)], fill=(30, 22, 16), width=4)
            for _ in range(9):
                yy = y0 + rnd.uniform(14, 104)
                dr.line([(x, yy + 3 * math.sin(x / 90 + yy)) for x in range(0, W + 60, 60)], fill=(52 + v, 38 + v, 28 + v), width=2)
        _C["planks"] = im
    cx, cy, R = W * .5, H * .52, 430
    th1 = 4.3 * math.pi
    spiral = [(lambda th: (cx + (52 + 330 * th / th1) * math.cos(th), cy + (52 + 330 * th / th1) * math.sin(th)))(th1 * (1 - i / 160))
              for i in range(161)]
    knot = (cx + R * math.cos(-.75), cy + R * math.sin(-.75))

    def frame(t, im):
        im.paste(_C["planks"], (0, 0))
        FS.soft_glow(im, W * .3, H * .25, 260, (255, 214, 160), .35)
        pen = K.Pen(im)
        pen.ell(cx + 18, cy + 24, R + 20, fill=(20, 16, 12, 150))         # shadow
        pen.flush()
        pen = K.Pen(im)
        pen.ell(cx, cy, R + 14, fill=(128, 136, 140))
        pen.ell(cx, cy, R - 14, fill=(30, 70, 66))
        pen.ell(cx, cy, R - 10, outline=(84, 92, 96), width=5)
        a = .03 * math.sin(t * .9)
        pts = [_rp(x, y, cx, cy, a) for x, y in spiral]
        K.tentacle(pen, pts[:128], 46, 26, SQ, suck=True, side=1)
        K.tentacle(pen, pts[126:], 50, 12, SQ, suck=True, side=1)
        pen.ell(pts[0][0], pts[0][1], 23, fill=(214, 150, 140))           # cut end
        pen.flush()
        pen = K.Pen(im)
        pen.ell(cx, cy, R - 14, fill=(150, 210, 200, 34))                 # brine on top
        for j in range(3):                                                # ripples
            ph = (t * .55 + j / 3) % 1
            pen.ell(cx - 120 + j * 90, cy - 90 + j * 60, 30 + 180 * ph, 18 + 108 * ph, outline=(200, 240, 236, int(110 * (1 - ph))), width=3)
        for j in range(5):                                                # glints running along the suckers
            i = int((t * 34 + j * 32) % 150)
            x, y = pts[i]
            pen.ell(x, y, 7, fill=(255, 250, 240, 220))
        pen.flush()
        sw = math.sin(t * 2.6) * .22 * math.exp(-t * .15) + .35
        tag_c = (knot[0] + math.cos(sw) * 120, knot[1] + math.sin(sw) * 120 - 30)
        pen = K.Pen(im)
        pen.line([knot, ((knot[0] + tag_c[0]) / 2, (knot[1] + tag_c[1]) / 2 + 20), tag_c], (206, 196, 170), 3)
        box = [(-80, -46), (70, -46), (92, 0), (70, 46), (-80, 46)]
        rot = sw + .2
        P = [_rp(tag_c[0] + 80 + x, tag_c[1] + y, tag_c[0], tag_c[1], rot) for x, y in box]
        pen.poly(P, (226, 214, 180))
        hole = _rp(tag_c[0] + 150, tag_c[1], tag_c[0], tag_c[1], rot)
        pen.ell(hole[0], hole[1], 8, fill=(58, 44, 34))
        for r_ in range(3):                                               # handwriting squiggles (no words)
            row = [_rp(tag_c[0] + 18 + i * 9, tag_c[1] - 22 + r_ * 22 + 5 * math.sin(i * 1.7 + r_), tag_c[0], tag_c[1], rot)
                   for i in range(12 - r_ * 3)]
            pen.line(row, (60, 44, 30), 3)
        pen.flush()
    return .3, ctx.idx, frame


def a_ruler(sc, ctx):
    """the old kraken engraving shrinks and pops away; a yellow tape measure unrolls along the real squid."""
    d = ctx.d
    ctx.events += [(.5, "whoosh"), (min(.9, d * .3), "scratch")]
    eng = K.engraving(int(W * .5))
    L, xr, y = 1500, W * .9, H * .44

    def frame(t, im):
        s = 1 - ease(prog(t, .1, .7))
        if s > .02:
            e2 = eng.resize((max(int(eng.width * s), 2), max(int(eng.height * s), 2)), Image.BILINEAR)
            ex, ey = W * .5 - (W * .32) * (1 - s), H * .48 - (H * .3) * (1 - s)
            F.blit(im, e2, ex - e2.width / 2, ey - e2.height / 2, min(1, s * 2.5))
        q = prog(t, .62, 1.0)
        if 0 < q < 1:
            pen = K.Pen(im)
            px, py = W * .18, H * .18
            pen.ell(px, py, 30 + 120 * q, outline=(232, 220, 190, int(200 * (1 - q))), width=6)
            for j in range(10):
                a = j * .628
                pen.ell(px + math.cos(a) * 150 * q, py + math.sin(a) * 150 * q, 8 * (1 - q) + 2, fill=(232, 220, 190, int(220 * (1 - q))))
            pen.flush()
        a = ease(prog(t, .25, .9))
        pen = K.Pen(im)
        kp = side_squid(pen, xr, y, L, t)
        pen.flush(a)
        x0 = kp["clubs"][0][0] - 70
        ty = y + 150
        u = ease(prog(t, .9, max(d - .5, 1.6)))
        x1 = x0 + (xr - x0) * u
        pen = K.Pen(im)
        pen.poly([(x0 - 70, ty - 50), (x0 + 30, ty - 50), (x0 + 40, ty + 50), (x0 - 70, ty + 50)], (226, 182, 52))
        pen.ell(x0 - 15, ty, 30, fill=(60, 50, 30))
        pen.ell(x0 - 15, ty, 12, fill=(226, 182, 52))
        if u > 0:
            pen.poly([(x0 + 30, ty - 15), (x1, ty - 15), (x1, ty + 15), (x0 + 30, ty + 15)], (242, 206, 74))
            k = 0
            x = x0 + 40
            while x < x1 - 4:
                tall = k % 5 == 0
                pen.line([(x, ty - 15), (x, ty - 15 + (22 if tall else 11))], (40, 30, 16), 3 if tall else 2)
                x += 24
                k += 1
            pen.poly([(x1 - 4, ty - 26), (x1 + 6, ty - 26), (x1 + 6, ty + 15), (x1 - 4, ty + 15)], (70, 70, 74))
        if u >= 1:
            for xx in (kp["clubs"][0][0], xr):
                _dashed(pen, (xx, y - 80), (xx, ty - 18), (232, 176, 74), 3, 12, 10)
        pen.flush()
    return .5, ctx.idx, frame


def a_tentacle_tips(sc, ctx):
    """a gold dot runs from the mantle tip to the club ends; the tentacle half glows cyan; end ticks pop."""
    d = ctx.d
    ctx.events += [(.2, "whoosh"), (max(d * .72, 1.4), "ping")]
    L, xr, y = 1660, W * .95, H * .46

    def frame(t, im):
        u = ease(prog(t, .15, max(d * .72, 1.4)))
        pen = K.Pen(im)
        kp = side_squid(pen, xr, y, L, t, sway=.6)
        pen.flush()
        xe = min(c[0] for c in kp["clubs"])
        xd = xr + (xe - xr) * u
        ly = y + .09 * L
        xa = kp["xh"]
        if xd < xa:                                                       # tentacle glow once the dot passes the arms
            g = min((xa - xd) / max(xa - xe, 1), 1)
            for c in kp["clubs"]:
                FS.soft_glow(im, c[0] + 30, c[1], 40, CYAN, .7 * g)
        pen = K.Pen(im)
        pen.line([(xr, ly), (max(xd, xa), ly)], GOLD, 6)
        if xd < xa:
            pen.line([(xa, ly), (xd, ly)], CYAN, 6)
            pen.ell(xa, ly, 9, fill=(236, 244, 248))
        pen.line([(xr, ly - 22), (xr, ly + 22)], GOLD, 5)
        pen.ell(xd, ly, 15, fill=(255, 236, 190))
        if u >= 1:
            q = _pop(prog(t, max(d * .72, 1.4), max(d * .72, 1.4) + .35))
            pen.line([(xe, ly - 26 * q), (xe, ly + 26 * q)], CYAN, 5)
            for c in kp["clubs"]:
                ph = (t * 1.2) % 1
                pen.ell(c[0], c[1], 20 + 60 * ph, outline=CYAN + (int(220 * (1 - ph)),), width=4)
        pen.flush()
        FS.soft_glow(im, xd, ly, 22, (255, 220, 150), .8)
    return .5, ctx.idx, frame


def a_tentacle_stretch(sc, ctx):
    """the two feeding tentacles stretch out and spring back like elastic (arms stay)."""
    d = ctx.d
    ctx.events += [(.2, "whoosh"), (1.25, "impact")]
    L, xr, y = 1240, W * .96, H * .5

    def st(t):
        if t < 1.15:
            return 1 + .36 * ease(prog(t, .15, 1.15))
        return 1 + .36 * math.exp(-(t - 1.15) * 3.2) * math.cos((t - 1.15) * 11)

    def frame(t, im):
        s = st(t)
        if t > 1.0:                                                       # ghost marker where the clubs reached
            pen = K.Pen(im)
            gx = xr - .225 * L - (xr - .225 * L - (xr - L)) * 1.36
            _dashed(pen, (gx, y - 120), (gx, y + 120), (150, 200, 210, 160), 3, 14, 10)
            pen.flush()
        pen = K.Pen(im)
        kp = side_squid(pen, xr, y, L, t, stretch=s, sway=.3)
        pen.flush()
        v = abs(st(t + .03) - st(t)) / .03
        if v > .25:
            pen = K.Pen(im)
            for c in kp["clubs"]:
                for j in range(4):
                    yy = c[1] - 30 + j * 20
                    pen.line([(c[0] + 30, yy), (c[0] + 30 + 60 * min(v, 2), yy)], (200, 230, 236, int(140 * min(v, 1.5) / 1.5)), 3)
            pen.flush()
    return .55, ctx.idx, frame


def a_mantle(sc, ctx):
    """the rest of the squid dims, a gold bracket draws over the mantle, a diver slides in under it (1.8 m vs ~2 m)."""
    d = ctx.d
    ctx.events += [(.5, "ping"), (1.2, "whoosh")]
    L, xr, y = 1900, W * .97, H * .44
    dv, _ = F.sprite("diver", int(.17 * L * .9 / 1.08))

    def frame(t, im):
        m = ease(prog(t, .15, .8)) * .72
        cols = {"arms": mixc(SQ, DIMC, m), "tent": mixc(SQD, DIMC, m), "head": mixc(SQ, DIMC, m * .8), "suck": mixc(SQL, DIMC, m),
                "mantle": mixc(SQ, (206, 74, 66), m * .6)}
        pen = K.Pen(im)
        kp = side_squid(pen, xr, y, L, t, cols=cols, sway=.5)
        pen.flush()
        xm = kp["xm"] - .01 * L
        if m > .3:
            FS.soft_glow(im, (xm + xr) / 2, y, 120, (255, 120, 100), .25 * m)
        q = ease(prog(t, .45, 1.3))
        by = y - kp["mh"] - 40
        pen = K.Pen(im)
        if q > 0:
            xq = xm + (xr - xm) * q
            pen.line([(xm, by), (xq, by)], GOLD, 5)
            pen.line([(xm, by - 20), (xm, by + 20)], GOLD, 5)
            if q >= 1:
                pen.line([(xr, by - 20), (xr, by + 20)], GOLD, 5)
        pen.flush()
        u = ease(prog(t, .8, 1.8))
        dx = W + 40 + (xm - W - 40) * u
        F.blit(im, dv, dx, y + kp["mh"] + 70 + math.sin(t * 2) * 5, min(1, u * 3))
        if u >= 1:
            pen = K.Pen(im)
            yy = y + kp["mh"] + 70 + dv.height + 22
            pen.line([(xm, yy), (xm + dv.width, yy)], (200, 214, 222), 4)
            pen.line([(xm, yy - 14), (xm, yy + 14)], (200, 214, 222), 4)
            pen.line([(xm + dv.width, yy - 14), (xm + dv.width, yy + 14)], (200, 214, 222), 4)
            pen.flush()
    return .5, ctx.idx, frame


def _crown_arm(pen, cx, cy, ang, r0, ln, w0, col, t, k, club=False, suck=SQL):
    pts = []
    for i in range(25):
        u = i / 24
        r = r0 + ln * u
        a = ang + .12 * math.sin(t * 1.3 + k + u * 3) * u
        pts.append((cx + math.cos(a) * r, cy + math.sin(a) * r))
    if club:
        K.tentacle(pen, pts[:17], w0 * .55, w0 * .35, col, suck=False)
        K.tentacle(pen, pts[15:], w0 * .75, w0 * .12, col, suck=True, sucker=suck)
    else:
        K.tentacle(pen, pts, w0, w0 * .1, col, suck=True, sucker=suck)
    return pts[-1]


def a_arms_count(sc, ctx):
    """front view of the arm crown slowly turning: 8 arms light one by one (8 white pips), then 2 tentacles in gold (2 gold pips)."""
    d = ctx.d
    cx, cy = W * .5, H * .44
    span = max(d - .9, 1.4)
    tk = [.2 + k * span * .72 / 8 for k in range(8)]
    tt = .2 + span * .8
    for k in range(0, 8, 2):
        ctx.events.append((tk[k], "click"))
    ctx.events.append((tt, "ping"))

    def frame(t, im):
        rot = .1 * t
        pen = K.Pen(im)
        for j, ang in enumerate((math.radians(83), math.radians(97))):
            lit = prog(t, tt, tt + .3)
            col = mixc(SQD, GOLD, lit)
            _crown_arm(pen, cx, cy, ang + rot * .3, 70, 360, 40, col, t, 9 + j, club=True, suck=mixc(SQL, (255, 236, 190), lit))
        tips = []
        for k in range(8):
            ang = rot + math.radians(-67.5 + k * 45)
            lit = prog(t, tk[k], tk[k] + .25)
            col = mixc(SQ, (244, 150, 136), lit)
            tips.append((_crown_arm(pen, cx, cy, ang, 60, 300, 58, col, t, k), lit))
        pen.ell(cx, cy, 92, fill=SQD)
        pen.ell(cx, cy, 64, fill=(60, 14, 20))
        LAB.parrot_beak(pen, cx, cy, 30, math.sin(t * 2) * .1)
        for (x, y), lit in tips:
            if lit > 0:
                s = 16 * _pop(lit)
                pen.ell(x, y, s, fill=(240, 244, 246))
        pen.flush()
        pen = K.Pen(im, (W * .2, H * .86, W * .8, H))
        for i in range(10):
            x = W * .5 + (i - 4.5) * 54 + (24 if i >= 8 else 0)
            yy = H * .935
            on = prog(t, tk[i], tk[i] + .25) if i < 8 else prog(t, tt, tt + .3)
            col = (240, 244, 246) if i < 8 else GOLD
            pen.ell(x, yy, 17, outline=col + (150,), width=3)
            if on > 0:
                pen.ell(x, yy, 14 * _pop(on), fill=col)
        pen.flush()
    return .5, ctx.idx, frame


def a_sucker_teeth(sc, ctx):
    """a big arm with its suckers; a magnifier grows out of one sucker: a ring of sharp teeth turning."""
    d = ctx.d
    ctx.events += [(.3, "whoosh"), (1.0, "ping")]
    arm = K.cubic((-160, H * 1.05), (W * .1, H * .7), (W * .26, H * .45), (W * .46, H * .12), n=40)
    suckers = []
    poly, l_, r_ = K.taper(arm, 260, 90)
    for i in range(4, 38, 4):
        u = i / 40
        x, y = arm[i]
        ex, ey = l_[i]
        suckers.append((x + (ex - x) * .35, y + (ey - y) * .35, 34 - 14 * u))
    S0 = suckers[4]
    fx, fy, FR = W * .7, H * .5, 330

    def frame(t, im):
        pen = K.Pen(im)
        pen.poly(poly, SQ)
        for (x, y, r) in suckers:
            pen.ell(x, y, r, fill=(232, 168, 156))
            pen.ell(x, y, r * .5, fill=(150, 60, 62))
        pen.flush()
        g = ease(prog(t, .2, 1.0))
        R = 40 + (FR - 40) * g
        ix, iy = S0[0] + (fx - S0[0]) * g, S0[1] + (fy - S0[1]) * g
        pen = K.Pen(im)
        pen.ell(S0[0], S0[1], S0[2] + 10, outline=GOLD, width=5)
        if g > .05:
            for s in (-1, 1):
                a = math.atan2(iy - S0[1], ix - S0[0]) + s * math.pi / 2
                pen.line([(S0[0] + math.cos(a) * (S0[2] + 10), S0[1] + math.sin(a) * (S0[2] + 10)),
                          (ix + math.cos(a) * R, iy + math.sin(a) * R)], GOLD + (180,), 3)
        pen.flush()
        sz = int(R * 2 + 4)
        lay = Image.new("RGBA", (sz, sz), (0, 0, 0, 0))
        p = K.Pen(lay, (0, 0, sz, sz))
        c0 = sz / 2
        p.ell(c0, c0, R, fill=(206, 120, 114))
        sucker_top(p, c0, c0, R * .86, .35 * t)
        p.flush()
        gl = (t * .9) % 1
        p = K.Pen(lay, (0, 0, sz, sz))
        a = 2 * math.pi * gl
        p.ell(c0 + math.cos(a) * R * .4, c0 + math.sin(a) * R * .4, R * .05, fill=(255, 255, 255, 200))
        p.flush()
        m = Image.new("L", lay.size, 0)
        ImageDraw.Draw(m).ellipse((2, 2, sz - 2, sz - 2), fill=255)
        lay.putalpha(Image.composite(lay.getchannel("A"), Image.new("L", lay.size, 0), m))
        im.paste(lay, (int(ix - c0), int(iy - c0)), lay)
        pen = K.Pen(im, (ix - R - 12, iy - R - 12, ix + R + 12, iy + R + 12))
        pen.ell(ix, iy, R, outline=GOLD, width=8)
        pen.flush()
    return .5, ctx.idx, frame


def _parrot(pen, x, y, s, col, w):
    """gold parrot head facing right whose upper beak sits on (x, y) with beak scale s: translucent fill, one closed outline,
    crest feathers and a bright eye, so it reads as a parrot at a glance."""
    hx, hy, hr = x - 1.35 * s, y - .55 * s, 1.25 * s
    fill = tuple(col[:3]) + (70,)
    a0, a1 = math.radians(38), math.radians(-207)                       # head arc, open where the neck joins
    arc = [(hx + hr * math.cos(a0 + (a1 - a0) * i / 60), hy + hr * math.sin(a0 + (a1 - a0) * i / 60)) for i in range(61)]
    neck = [(hx - hr * 1.02, hy + hr * 1.75), (hx + hr * .62, hy + hr * 1.75)]
    for j in range(3):                                                    # crest feathers (behind the head)
        a = math.radians(-150 + j * 22)
        bx_, by_ = hx + hr * .85 * math.cos(a), hy + hr * .85 * math.sin(a)
        tx, ty = hx + hr * (1.55 - j * .12) * math.cos(a - .35), hy + hr * (1.55 - j * .12) * math.sin(a - .35)
        nx, ny = -(ty - by_) * .18, (tx - bx_) * .18
        pen.poly([(bx_ + nx, by_ + ny), (tx, ty), (bx_ - nx, by_ - ny)], fill)
        pen.line([(bx_ + nx, by_ + ny), (tx, ty), (bx_ - nx, by_ - ny)], col, w * .7)
    pen.poly(arc + [neck[1], neck[0]], fill)
    pen.line([neck[0]] + arc[::-1][:1] + arc[::-1] + [neck[1]], col, w)
    ex, ey = hx + .45 * hr, hy - .15 * hr
    pen.ell(ex, ey, .2 * hr, fill=(250, 246, 236), outline=col, width=w * .7)
    pen.ell(ex + .04 * hr, ey, .09 * hr, fill=(16, 12, 10))
    pen.line([(x + px * s, y + py * s) for px, py in _UP[:9]], col, w * 1.3)


def a_beak_parrot(sc, ctx):
    """inside the arm crown (arms part as we fly in) the beak bites open and shut; a gold parrot head outline matches it."""
    d = ctx.d
    cx, cy = W * .5, H * .5
    ctx.events += [(.6, "chop"), (1.25, "chop"), (max(d * .55, 1.5), "ping")]

    def frame(t, im):
        part = ease(prog(t, 0, 1.0))
        pen = K.Pen(im)
        for k in range(8):
            ang = math.radians(-70 + k * 45) + .05 * math.sin(t + k)
            r0 = 300 + 260 * part
            _crown_arm(pen, cx, cy, ang, r0, 700, 200, SQ, t, k)
        pen.ell(cx, cy, 300 + 200 * part, fill=SQD)
        pen.ell(cx, cy, 250 + 170 * part, fill=(70, 18, 24))
        for j in range(16):
            a = j * math.pi / 8 + .1 * t
            pen.ell(cx + math.cos(a) * (270 + 186 * part), cy + math.sin(a) * (270 + 186 * part), 18, fill=(150, 40, 46))
        gap = .34 * max(0.0, math.sin((t - .3) * 5.2)) ** 2 if t < 2.0 else .05
        beak_open(pen, cx + 30, cy, 190, gap)
        pen.flush()
        q = ease(prog(t, max(d * .5, 1.3), max(d * .5, 1.3) + .6))
        if q > 0:
            pen = K.Pen(im)
            _parrot(pen, cx + 30, cy, 190, GOLD, 7)
            pen.flush(q)
    return .5, ctx.idx, frame


def a_brain_ring(sc, ctx):
    """x-ray side view: the throat draws from the beak through the gold ring brain to the stomach; bites follow it."""
    d = ctx.d
    ctx.events += [(.3, "whoosh"), (1.0, "ping")]
    hx, hy = W * .38, H * .5
    tube = K.cubic((W * .14, hy + 10), (W * .3, hy + 30), (W * .5, hy - 20), (W * .8, hy + 30), n=60)
    rx = W * .385

    def frame(t, im):
        pen = K.Pen(im)
        for k in range(4):                                                # arm bases leaving left
            o = (k - 1.5) * 60
            K.tentacle(pen, K.cubic((W * .2, hy + o * .6), (W * .1, hy + o), (W * .02, hy + o * 1.4), (-60, hy + o * 1.8), n=20),
                       80, 40, (110, 34, 38), suck=False)
        pen.ell(hx, hy, 340, 230, fill=(120, 36, 40))
        top = [(W * .6 + i * 20, hy - 250 + 6 * math.sin(i * .3 + t)) for i in range(40)]
        pen.poly([(W * .56, hy - 200)] + top + [(W + 40, hy + 260), (W * .56, hy + 200)], (120, 36, 40))
        pen.ell(W * .82, hy + 30, 150, 96, fill=(70, 30, 38))
        pen.flush()
        pen = K.Pen(im)                                                   # x-ray outline
        pen.ell(hx, hy, 340, 230, outline=CYAN + (110,), width=3)
        pen.line([(W * .56, hy - 200)] + top, CYAN + (110,), 3)
        pen.ell(W * .82, hy + 30, 150, 96, outline=CYAN + (160,), width=4)
        pen.flush()
        g = ease(prog(t, .1, 1.0))
        r = ease(prog(t, .35, 1.1))
        ry = 150
        pen = K.Pen(im)
        if r > 0:
            arc = [(rx + 70 * math.cos(a), hy + ry * math.sin(a)) for a in [math.pi / 2 + i * math.pi / 30 for i in range(int(31 * r))]]
            pen.line(arc, (170, 120, 50), 34)
        K.tentacle(pen, K.grow(tube, g), 34, 30, (80, 190, 180), suck=False)
        if r > 0:
            n = int(31 * r)
            arc = [(rx + 70 * math.cos(a), hy + ry * math.sin(a)) for a in [-math.pi / 2 + i * math.pi / 30 for i in range(n)]]
            pen.line(arc, GOLD, 34)
        draw_bits = t > 1.0
        if draw_bits:
            for j in range(6):
                u = ((t - 1.0) * .45 + j / 6) % 1
                i = int(u * 60)
                x, y = tube[i]
                pen.ell(x, y, 11, fill=(236, 120, 110))
        LAB.parrot_beak(pen, W * .14, hy + 6, 48, 3.0)
        pen.flush()
        if r >= 1:
            FS.soft_glow(im, rx, hy, 90, GOLD, .35 + .2 * math.sin(t * 4))
        draw_eye(im, W * .33, hy - 120, 62, pupil=.4, look=.4 * math.sin(t), skin=(120, 36, 40))
    return .5, ctx.idx, frame


def a_too_big(sc, ctx):
    """down the throat: rings of the tube scroll in, small bites pass through the gold ring, a big chunk jams it: red sparks."""
    d = ctx.d
    cx, cy = W * .5, H * .5
    tj = max(d * .45, 1.1)
    ctx.events += [(.2, "whoosh"), (tj + .25, "impact")]
    ZR = 2.3
    bites = [(.05 + k * .26, (k * 1.7) % (2 * math.pi), 90 + (k % 3) * 20) for k in range(int(tj / .26))]
    rnd = random.Random(4)

    def frame(t, im):
        ImageDraw.Draw(im).rectangle((0, 0, W, H), fill=(74, 30, 38))
        jam = prog(t, tj + .15, tj + .35)
        pen = K.Pen(im)
        for i in range(1, 15):                                            # tunnel rings: near (big) first, far (small, darker) on top
            z = i - (t * 1.6) % 1
            r = 640 / max(z, .4)
            sh = int(120 - 90 * min(z / 14, 1))
            pen.ell(cx, cy, r, r * .9, fill=(sh + 20, sh // 3 + 10, sh // 3 + 18))
            pen.ell(cx, cy, r, r * .9, outline=(min(sh + 70, 255), sh // 2 + 30, sh // 2 + 40), width=max(14 / z, 2))
        pen.ell(cx, cy, 40, 36, fill=(10, 4, 6))
        pen.flush()
        items = []
        for (t0, a, s) in bites:
            z = .8 + (t - t0) * 3.2
            if t >= t0 and z < 14:
                items.append((z, a, s, False))
        zb = .8 + (t - tj) * 2.4
        if t >= tj:
            items.append((min(zb, ZR - .12), 0.3, 520, True))

        def draw_item(pen, z, a, s, big):
            r = s / z
            off = 140 / z if not big else 0
            x, y = cx + math.cos(a) * off, cy + math.sin(a) * off * .9
            pen.ell(x, y, r, r * .85, fill=(216, 96, 90) if not big else (200, 80, 76))
            pen.ell(x - r * .3, y - r * .3, r * .3, fill=(240, 150, 140))
        pen = K.Pen(im)
        for z, a, s, big in sorted(items, reverse=True):
            if z > ZR:
                draw_item(pen, z, a, s, big)
        pen.flush()
        st = 1 + .12 * jam + (.025 * math.sin(t * 28) if jam > 0 else 0)
        rr = 640 / ZR * st
        col = mixc(GOLD, ALARM, jam * (.7 + .3 * math.sin(t * 14)))
        pen = K.Pen(im)
        pen.ell(cx, cy, rr, rr * .9, outline=col, width=44)
        pen.ell(cx, cy, rr, rr * .9, outline=(255, 236, 190, 90), width=8)
        pen.flush()
        pen = K.Pen(im)
        for z, a, s, big in sorted(items, reverse=True):
            if z <= ZR:
                draw_item(pen, z, a, s, big)
        if jam > 0:
            for j in range(10):                                           # nerve sparks round the ring
                a0 = j * .628 + rnd.random() * .3
                pts = []
                for i in range(7):
                    a = a0 + i * .06
                    r = rr + 30 + rnd.uniform(-1, 1) * 26 + i * 12
                    pts.append((cx + math.cos(a) * r, cy + math.sin(a) * r * .9))
                pen.line(pts, ALARM + (int(230 * jam),), 5)
        pen.flush()
        if jam > 0:
            v = int(110 * jam * (.6 + .4 * math.sin(t * 10)))
            pen = K.Pen(im)                                                # blended red vignette pulse (thin, fades inward)
            for i in range(5):
                m = 9 + i * 18
                pen.line([(m, m), (W - m, m), (W - m, H - m), (m, H - m), (m, m)], (220, 30, 30, v // (i + 1)), 18)
            pen.flush()
    return .5, ctx.idx, frame


def a_ammonium(sc, ctx):
    """light bubbles fill the mantle, the squid lifts and then hangs still while depth ticks scroll and fish swim past."""
    d = ctx.d
    ctx.events += [(.1, "bubbles"), (1.0, "bubbles")]
    L, xr = 1250, W * .8
    rnd = random.Random(30)
    seeds = [(rnd.uniform(.05, .9), rnd.uniform(-1, 1), .05 + i * .035, rnd.uniform(5, 11)) for i in range(48)]
    fish, _ = F.sprite("fish", 120)

    def yy(t):
        return H * .6 - 110 * ease(prog(t, .3, 1.7)) + 7 * math.sin(t * 1.5)

    def frame(t, im):
        y = yy(t)
        pen = K.Pen(im)                                                   # depth ticks (scroll down as it lifts)
        off = (H * .6 - y) * 1.0
        for i in range(-2, 16):
            ty = (i * 80 + off) % (H + 160) - 80
            pen.line([(W * .955, ty), (W * .955 + (34 if i % 5 == 0 else 18), ty)], (170, 196, 206), 3)
        pen.line([(W * .955, 0), (W * .955, H)], (120, 150, 160), 2)
        pen.poly([(W * .94, y), (W * .925, y - 14), (W * .925, y + 14)], GOLD)
        pen.flush()
        for j in range(2):
            fx = (t * 160 + j * 900) % (W + 400) - 200
            F.blit(im, fish, fx, H * (.22 + .5 * j) + 10 * math.sin(t * 3 + j), .85)
        pen = K.Pen(im)
        kp = side_squid(pen, xr, y, L, t, sway=.35)
        pen.flush()
        pen = K.Pen(im)
        xm = kp["xm"]
        for (u, v, t0, r) in seeds:
            if t < t0:
                continue
            x = xm + (xr - xm) * u
            hh = .037 * L * (1 - u ** 2.4) ** .55
            ph = ((t - t0) * .5 + (v + 1) / 2) % 1
            by = y + hh * .8 - ph * hh * 1.6
            a = min((t - t0) / .3, 1)
            pen.ell(x, by, r, fill=(210, 244, 255, int(170 * a)))
            pen.ell(x - r * .3, by - r * .3, r * .3, fill=(255, 255, 255, int(220 * a)))
        pen.flush()
        g = prog(t, .2, 1.2)
        FS.soft_glow(im, (xm + xr) / 2, y, 70, (170, 230, 255), .35 * g)
        if t > 1.7:
            pen = K.Pen(im)
            _dashed(pen, (kp["arm_end"] - 40, y + 70), (xr + 40, y + 70), (150, 200, 210, 140), 3, 16, 12)
            pen.flush()
    return .55, ctx.idx, frame


def _crown(pen, x, y, s, col=GOLD):
    pen.poly([(x - s, y + s * .5), (x - s, y - s * .3), (x - s * .5, y + s * .05), (x, y - s * .55), (x + s * .5, y + s * .05),
              (x + s, y - s * .3), (x + s, y + s * .5)], col)
    for px in (-s, 0, s):
        pen.ell(x + px, y - (s * .55 if px == 0 else s * .3), s * .14, fill=(255, 236, 190))


def a_eye_compare(sc, ctx):
    """eyes to true scale in a row: giant squid ~27 cm, colossal ~27 cm, blue whale ~15 cm, human 2.4 cm; crowns on the squids."""
    d = ctx.d
    k = 7.2
    row = [(W * .15, 27 * k, "sq"), (W * .4, 27.5 * k, "sq"), (W * .64, 15 * k, "wh"), (W * .82, 2.4 * k, "hu")]
    ts = [-.25, .3, .7, 1.0]
    tc = max(1.5, d * .55)
    ctx.events += [(max(t_, 0.02), "ping") for t_ in ts[:2]] + [(tc, "ping")]
    cy = H * .45
    sq, _ = F.sprite("squid", 220)
    co = K._shade(F.sprite("squid", 250)[0], .7)
    wh, _ = F.sprite("blue_whale", 260)

    def frame(t, im):
        for i, (x, R, kind) in enumerate(row):
            g = _pop(prog(t, ts[i], ts[i] + .45))
            if g <= .01:
                continue
            if kind == "sq":
                draw_eye(im, x, cy, R * g, pupil=.42, look=.3 * math.sin(t + i), skin=SKIN_RING if i == 0 else (98, 30, 40))
            elif kind == "wh":
                draw_eye(im, x, cy, R * g, pupil=.36, skin=WHALE_D, iris=(70, 60, 50), iris_l=(110, 96, 80), sclera=(30, 28, 26))
            else:
                draw_eye(im, x, cy, max(R * g, 2), pupil=.22, skin=None, iris=(110, 72, 40), iris_l=(140, 100, 60), sclera=(236, 236, 232),
                         ring=.5, glint=0)
                pen = K.Pen(im, (x - 60, cy - 60, x + 60, cy + 60))
                pen.ell(x, cy, 40 * g, outline=(200, 214, 222, 160), width=3)
                pen.flush()
        icons = [(sq, row[0][0]), (co, row[1][0]), (wh, row[2][0])]
        for i, (sp, x) in enumerate(icons):
            a = prog(t, ts[i] + .2, ts[i] + .6)
            F.blit(im, sp, x - sp.width / 2, H * .82 - sp.height / 2, a)
        a = prog(t, ts[3] + .2, ts[3] + .6)
        if a > 0:
            pen = K.Pen(im)
            K.figure(pen, row[3][0], H * .9, 130, "stand", t, col=(200, 214, 222))
            pen.flush(a)
        q = _pop(prog(t, tc, tc + .4))
        if q > 0:
            pen = K.Pen(im)
            for x, R, kind in row[:2]:
                _crown(pen, x, cy - R - 70, 46 * q)
            pen.flush()
            for x, R, kind in row[:2]:
                FS.soft_glow(im, x, cy - R - 70, 40, GOLD, .4 * q)
    return .55, ctx.idx, frame


def a_eye_plate2(sc, ctx):
    """dinner table: a plate slides in between knife and fork, settles, then opens as the squid's eye and looks around."""
    d = ctx.d
    ctx.events += [(.05, "whoosh"), (.7, "impact"), (1.1, "ping")]
    if "table" not in _C:
        im = Image.new("RGB", (W, H), (66, 44, 32))
        dr = ImageDraw.Draw(im)
        rnd = random.Random(12)
        for i in range(12):
            x0 = i * 170
            v = rnd.randint(-8, 8)
            dr.rectangle((x0, 0, x0 + 168, H), fill=(70 + v, 47 + v, 33 + v))
            dr.line([(x0 + 168, 0), (x0 + 168, H)], fill=(34, 22, 16), width=4)
            for _ in range(6):
                xx = x0 + rnd.uniform(12, 156)
                dr.line([(xx + 3 * math.sin(y / 80 + xx), y) for y in range(0, H + 60, 60)], fill=(58 + v, 38 + v, 26 + v), width=2)
        dr.rounded_rectangle((W * .2, H * .08, W * .8, H * .92), 30, fill=(150, 140, 120))
        dr.rounded_rectangle((W * .2 + 16, H * .08 + 16, W * .8 - 16, H * .92 - 16), 22, outline=(170, 160, 138), width=4)
        _C["table"] = im
    cx, cy, R = W * .5, H * .5, 330

    def frame(t, im):
        im.paste(_C["table"], (0, 0))
        pen = K.Pen(im)
        fx = W * .27
        pen.poly([(fx - 12, cy - 60), (fx + 12, cy - 60), (fx + 9, cy + 330), (fx - 9, cy + 330)], (196, 200, 204))
        pen.poly([(fx - 44, cy - 300), (fx + 44, cy - 300), (fx + 36, cy - 70), (fx - 36, cy - 70)], (196, 200, 204))
        for j in range(3):
            pen.poly([(fx - 30 + j * 30 - 6, cy - 400), (fx - 30 + j * 30 + 6, cy - 400), (fx - 30 + j * 30 + 6, cy - 290),
                      (fx - 30 + j * 30 - 6, cy - 290)], (196, 200, 204))
        kx = W * .73
        pen.poly([(kx - 12, cy - 30), (kx + 12, cy - 30), (kx + 10, cy + 330), (kx - 10, cy + 330)], (60, 46, 38))
        pen.poly([(kx - 14, cy - 30), (kx - 14, cy - 400), (kx + 6, cy - 420), (kx + 22, cy - 380), (kx + 14, cy - 30)], (206, 210, 214))
        pen.flush()
        u = prog(t, 0, .7)
        x = W + R + 40 + (cx - W - R - 40) * (1 - (1 - u) ** 3) + (10 * math.sin((t - .7) * 18) * math.exp(-(t - .7) * 6) if t > .7 else 0)
        pen = K.Pen(im)
        pen.ell(x + 16, cy + 22, R + 6, fill=(30, 22, 16, 120))
        pen.flush()
        pen = K.Pen(im)
        pen.ell(x, cy, R, fill=(236, 234, 228))
        K.plate(pen, x, cy, R, t * .6)
        pen.flush()
        e = ease(prog(t, .95, 1.7))
        if e > 0:
            draw_eye(im, x, cy, R * .78, op=e, pupil=.44 + .04 * math.sin(t * 2), look=math.sin((t - 1.2) * 1.6) * .8 if t > 1.2 else 0,
                     skin=None)
            pen = K.Pen(im)
            pen.ell(x, cy, R * .8, outline=(200, 200, 196), width=6)
            pen.flush()
    return .3, ctx.idx, frame


def a_eye_dark(sc, ctx):
    """the eye alone in the dark: pupil widens, it scans left and right, a faint search cone finds nothing, light meter near zero."""
    d = ctx.d
    ctx.events += [(.2, "sonar"), (1.4, "sonar")]
    cx, cy, R = W * .5, H * .45, 220

    def frame(t, im):
        FS._veil(im, 110)
        pool = FS._pool(cx, cy, 640, (46, 108, 126), 170)
        im.paste(pool, (0, 0), pool)
        look = math.sin(t * 1.3) * .9
        pen = K.Pen(im)
        th = look * 1.05
        fx, fy = cx + 1000 * math.sin(th), cy + 1000 * math.cos(th)
        nx, ny = math.cos(th) * 300, -math.sin(th) * 300
        pen.poly([(cx, cy), (fx - nx, fy - ny), (fx + nx, fy + ny)], (150, 210, 220, 30))
        pen.flush()
        draw_eye(im, cx, cy, R, pupil=.3 + .34 * ease(prog(t, .2, 1.8)), look=look)
        gx, gy, gr = W * .12, H * .88, 92                                  # light meter, needle near zero
        pen = K.Pen(im, (gx - 130, gy - 130, gx + 130, gy + 40))
        arc = [(gx + gr * math.cos(a), gy + gr * math.sin(a)) for a in [math.radians(180 + i * 6) for i in range(31)]]
        pen.line(arc, (110, 140, 150), 8)
        pen.line(arc[:6], ALARM, 8)
        na = math.radians(184 + 3 * math.sin(t * 9))
        pen.line([(gx, gy), (gx + (gr - 10) * math.cos(na), gy + (gr - 10) * math.sin(na))], (236, 240, 242), 5)
        pen.ell(gx, gy, 10, fill=(236, 240, 242))
        pen.ell(gx + gr + 34, gy - 8, 13, fill=(232, 200, 110))
        for j in range(8):
            a = j * math.pi / 4
            pen.line([(gx + gr + 34 + math.cos(a) * 18, gy - 8 + math.sin(a) * 18), (gx + gr + 34 + math.cos(a) * 26, gy - 8 + math.sin(a) * 26)],
                     (232, 200, 110), 3)
        pen.flush()
    return .9, ctx.idx, frame


def a_eye_far(sc, ctx):
    """the eye bottom-left; far top-right a thin glowing whale trail; a dashed range line draws across, ticks run along it."""
    d = ctx.d
    ctx.events += [(.1, "sonar"), (1.0, "ping")]
    ex, ey, R = W * .17, H * .7, 150
    tx, ty = W * .8, H * .2
    wh, _ = F.sprite("sperm_whale", 280)
    whs = FS._sil(wh, (16, 30, 40))

    def frame(t, im):
        im.paste(FS._pool(tx, ty, 360, (60, 140, 160), 70), (0, 0), FS._pool(tx, ty, 360, (60, 140, 160), 70))
        pen = K.Pen(im)
        trail = [(W * .62 + i * 18, H * .16 + 30 * math.sin(i * .25 + t * 1.2) + i * 2.2) for i in range(26)]
        pen.line(trail, (180, 240, 250, 120), 18)
        pen.line(trail, (230, 252, 255), 5)
        pen.flush()
        for j in range(0, 26, 5):
            FS.soft_glow(im, trail[j][0], trail[j][1], 26, (170, 240, 255), .45 + .2 * math.sin(t * 3 + j))
        F.blit(im, whs, W * .62 - wh.width - 10 + t * 12, H * .16 - wh.height / 2, .9)
        pen = K.Pen(im)
        sk = [(-80, H * .44), (W * .36, H * .52), (W * .42, H + 20), (-80, H + 20)]
        pen.poly(sk, (130, 38, 40))
        pen.flush()
        q = ease(prog(t, .3, 1.4))
        a, b = (ex + R * .8, ey - R * .6), (tx - 60, ty + 60)
        pen = K.Pen(im)
        _dashed(pen, a, b, GOLD, 4, 20, 14, q)
        L = math.hypot(b[0] - a[0], b[1] - a[1])
        ux, uy = (b[0] - a[0]) / L, (b[1] - a[1]) / L
        s = (t * 160) % 60
        while s < L * q:
            px, py = a[0] + ux * s, a[1] + uy * s
            pen.line([(px - uy * 16, py + ux * 16), (px + uy * 16, py - ux * 16)], (220, 230, 236), 3)
            s += 60
        if q >= 1:
            ph = (t * 1.3) % 1
            pen.ell(b[0], b[1], 20 + 80 * ph, outline=GOLD + (int(220 * (1 - ph)),), width=5)
        pen.flush()
        draw_eye(im, ex, ey, R, pupil=.5 - .2 * ease(prog(t, .8, 1.8)), look=.9 * ease(prog(t, .2, .8)), lookv=-.6 * ease(prog(t, .2, .8)))
    return .75, ctx.idx, frame


def a_eye_radar(sc, ctx):
    """sonar arcs from the eye, a sweep finds fish blips (ignored) and then a whale blip that turns red; the eye widens."""
    d = ctx.d
    tw_ = max(d * .5, 1.3)
    ctx.events += [(.1, "sonar"), (.9, "sonar"), (tw_ + .1, "alarm")]
    ex, ey, R = W * .2, H * .5, 140
    fish = [(W * .5, H * .3), (W * .62, H * .66), (W * .44, H * .74), (W * .7, H * .45)]
    wx, wy = W * .8, H * .25
    wh, _ = F.sprite("sperm_whale", 300)

    def frame(t, im):
        pen = K.Pen(im)
        for j in range(4):
            ph = ((t * .9) + j / 4) % 1
            r = R + 1300 * ph
            arc = [(ex + r * math.cos(a), ey + r * math.sin(a)) for a in [math.radians(-55 + i * 3.6) for i in range(31)]]
            pen.line(arc, CYAN + (int(150 * (1 - ph)),), 4)
        sa = math.radians(-50 + 100 * (.5 + .5 * math.sin(t * 2.2 - 1.2)))
        for k in range(10):
            a2 = sa - k * .03 * math.copysign(1, math.cos(t * 2.2 - 1.2))
            pen.line([(ex, ey), (ex + 1500 * math.cos(a2), ey + 1500 * math.sin(a2))], CYAN + (int(80 * (1 - k / 10)),), 6)
        for (fx, fy) in fish:
            pen.ell(fx, fy, 10, fill=(130, 200, 160, 200))
            pen.ell(fx, fy, 22, outline=(130, 200, 160, 90), width=2)
        pen.flush()
        on = prog(t, tw_, tw_ + .3)
        if on > 0:
            red = mixc((150, 190, 200), ALARM, prog(t, tw_ + .2, tw_ + .5))
            F.blit(im, FS._sil(wh, red), wx - wh.width / 2, wy - wh.height / 2, on)
            pen = K.Pen(im)
            for j in range(2):
                ph = ((t - tw_) * 1.1 + j * .5) % 1
                pen.ell(wx, wy, 120 + 200 * ph, 60 + 100 * ph, outline=ALARM + (int(200 * (1 - ph) * on),), width=5)
            pen.flush()
        wide = ease(prog(t, tw_ + .2, tw_ + .6))
        if wide > 0:
            FS.soft_glow(im, ex, ey, R * .9, (170, 230, 255), .5 * wide)
        draw_eye(im, ex, ey, R, pupil=.34 + .3 * wide, look=.7 * math.sin(t * 2.2 - 1.2) * (1 - wide) + .9 * wide, lookv=-.5 * wide)
    return .7, ctx.idx, frame


def a_whale_jaw(sc, ctx):
    """sperm-whale head close-up: the narrow lower jaw drops open, its teeth light one by one; a diver for scale."""
    d = ctx.d
    n = 18
    t0, t1 = .7, max(d - .5, 1.9)
    tt = [t0 + i * (t1 - t0) / n for i in range(n)]
    ctx.events += [(.15, "creak")] + [(tt[i], "click") for i in range(0, n, 4)]
    skin = _whale_skin(int(W * 1.1), int(H * .62))
    hinge = (W * .84, H * .56)
    diver, _ = F.sprite("diver", 210)

    def frame(t, im):
        m = Image.new("L", skin.size, 0)
        ImageDraw.Draw(m).rounded_rectangle((0, 0, skin.width + 400, skin.height), 220, fill=255)
        im.paste(skin, (int(W * .12), int(H * -.04)), m)
        pen = K.Pen(im)
        for i in range(n):
            x = W * .2 + i * (hinge[0] - W * .22) / n
            pen.ell(x + 20, H * .565, 12, 8, fill=(54, 56, 58))
        pen.ell(W * .9, H * .42, 12, fill=(16, 18, 20))
        pen.flush()
        ang = math.radians(16) * ease(prog(t, .05, .7)) + math.radians(1.2) * math.sin(t * 1.8)
        Lj = hinge[0] - W * .14
        def J(u, off):
            return _rp(hinge[0] - Lj * u, hinge[1] + off, hinge[0], hinge[1], -ang)
        pen = K.Pen(im)
        top = [J(i / 30, -28 + 10 * i / 30) for i in range(31)]
        bot = [J(i / 30, 34 - 8 * i / 30) for i in range(31)]
        pen.poly(top + bot[::-1], WHALE_L)
        pen.line(top, (206, 206, 200), 6)
        for i in range(n):
            u = .08 + .86 * i / n
            bx, by = J(u, -28 + 10 * u)
            tip = J(u, -28 + 10 * u - 50)
            l0, r0 = J(u - .014, -26 + 10 * u), J(u + .014, -26 + 10 * u)
            lit = prog(t, tt[n - 1 - i], tt[n - 1 - i] + .2)
            pen.poly([l0, r0, tip], mixc((226, 220, 200), GOLD, lit))
        pen.flush()
        for i in range(n):
            lit = prog(t, tt[n - 1 - i], tt[n - 1 - i] + .2)
            if 0 < lit < 1 or (lit >= 1 and i == 0):
                u = .08 + .86 * i / n
                x, y = J(u, -28 + 10 * u - 30)
                FS.soft_glow(im, x, y, 22, GOLD, .6 * math.sin(math.pi * min(lit, 1)) + (.25 if lit >= 1 else 0))
        F.blit(im, diver, W * .62 + 20 * math.sin(t * .8), H * .8 + 8 * math.sin(t * 2), 1)
    return .45, ctx.idx, frame


def a_stomach(sc, ctx):
    """x-ray window into the whale: squid sink into acid and dissolve, only their beaks stay and pile up; a clock spins fast."""
    d = ctx.d
    ctx.events += [(.15, "bubbles"), (1.2, "bubbles")]
    wh, _ = F.sprite("sperm_whale", int(W * 1.7))
    whd = K._shade(wh, .75)
    cx, cy, R = W * .5, H * .58, 330
    sqs = [(.05 + i * .32, cx + (i % 3 - 1) * 110 + (i % 2) * 40) for i in range(max(int((d - .8) / .32), 5))]
    sq, _ = F.sprite("squid", 170)
    pile = [(cx + (i % 5 - 2) * 46 + (i // 5) * 18, cy + R * .62 - (i // 5) * 22, (i * .7) % 2 - 1) for i in range(len(sqs))]

    def frame(t, im):
        F.blit(im, whd, W * .5 - wh.width * .42, H * .08 - wh.height * .3)
        pen = K.Pen(im, (cx - R - 20, cy - R - 20, cx + R + 20, cy + R + 20))
        pen.ell(cx, cy, R, fill=(16, 26, 32))
        pen.ell(cx, cy, R * .86, R * .72, fill=(96, 40, 48))
        pen.flush()
        lv = cy + R * .2
        pen = K.Pen(im, (cx - R, cy - R, cx + R, cy + R))
        pts = [(cx - R * .86 + i * R * 1.72 / 30, lv + 6 * math.sin(i * .7 + t * 3)) for i in range(31)]
        pen.poly(pts + [(cx + R * .7, cy + R * .6), (cx, cy + R * .74), (cx - R * .7, cy + R * .6)], (92, 150, 70, 200))
        pen.flush()
        pen = K.Pen(im, (cx - R, cy - R, cx + R, cy + R))
        done = 0
        for i, (t0, x) in enumerate(sqs):
            if t < t0:
                continue
            u = t - t0
            if u > 1.0:
                done += 1
        for i in range(done):
            px, py, r = pile[i]
            K.beak(pen, px, py, 20, (54, 36, 28), r)
            K.beak(pen, px - 1, py - 1, 11, (120, 92, 70), r)
        pen.flush()
        for i, (t0, x) in enumerate(sqs):
            if t < t0:
                continue
            u = t - t0
            if u <= 1.0:
                y = cy - R * .5 + min(u / .35, 1) * R * .62
                dis = prog(u, .35, 1.0)
                k = 1 - .7 * dis
                s2 = sq.resize((max(int(sq.width * k), 4), max(int(sq.height * k), 4)), Image.BILINEAR)
                F.blit(im, s2, x - s2.width / 2, y - s2.height / 2, 1 - dis)
                pen = K.Pen(im, (x - 60, y - 60, x + 60, cy + R))
                bx, by = x, y + (pile[i][1] - y) * prog(u, .7, 1.0)
                K.beak(pen, bx, by, 20, (54, 36, 28), pile[i][2])
                for j in range(4):
                    pen.ell(x - 30 + j * 20, y - 20 * ((u * 3 + j * .3) % 1) * 3, 4, fill=(200, 240, 170, int(200 * dis)))
                pen.flush()
        pen = K.Pen(im, (cx - R - 20, cy - R - 20, cx + R + 20, cy + R + 20))
        pen.ell(cx, cy, R, outline=CYAN, width=6)
        pen.flush()
        ccx, ccy = cx + R + 120, cy - R + 60                              # fast clock (time passing)
        pen = K.Pen(im, (ccx - 70, ccy - 70, ccx + 70, ccy + 70))
        pen.ell(ccx, ccy, 56, fill=(14, 28, 36))
        pen.ell(ccx, ccy, 56, outline=(220, 230, 236), width=5)
        a = t * 9
        pen.line([(ccx, ccy), (ccx + 42 * math.sin(a), ccy - 42 * math.cos(a))], GOLD, 5)
        pen.line([(ccx, ccy), (ccx + 26 * math.sin(a / 12), ccy - 26 * math.cos(a / 12))], (220, 230, 236), 6)
        pen.flush()
    return .5, ctx.idx, frame


def a_scars(sc, ctx):
    """close on the whale's head skin: round scars pop one by one; a sucker ring in an inset flies down and matches one."""
    d = ctx.d
    rnd = random.Random(17)
    scars = []
    for i in range(10):
        scars.append((rnd.uniform(W * .1, W * .62), rnd.uniform(H * .3, H * .9), rnd.uniform(26, 52), .2 + i * .14))
    big = (W * .44, H * .58, 58)
    tm = max(d * .62, 1.8)
    ctx.events += [(scars[i][3], "click") for i in range(0, 10, 3)] + [(.4, "ping"), (tm, "impact")]
    skin = _whale_skin(W, H, 9)
    ix, iy, IR = W * .8, H * .3, 150

    def scar(pen, x, y, r, a=1.0):
        pen.ell(x, y, r, outline=(206, 208, 204, int(235 * a)), width=max(r * .16, 4))
        pen.ell(x, y, r * .7, outline=(150, 152, 150, int(150 * a)), width=3)
        for j in range(12):
            q = j * math.pi / 6
            pen.ell(x + math.cos(q) * r * 1.12, y + math.sin(q) * r * 1.12, max(r * .05, 2), fill=(196, 198, 194, int(220 * a)))

    def frame(t, im):
        im.paste(skin, (0, 0))
        pen = K.Pen(im)
        pen.poly([(-20, -20), (W + 20, -20), (W + 20, H * .12), (W * .6, H * .16), (W * .3, H * .2), (-20, H * .3)], (20, 60, 76))
        pen.ell(W * .9, H * .8, 16, fill=(14, 16, 18))
        pen.flush()
        pen = K.Pen(im)
        for (x, y, r, t0) in scars:
            q = _pop(prog(t, t0, t0 + .3))
            if q > 0:
                scar(pen, x, y, r * q)
        q = _pop(prog(t, tm, tm + .3))
        if q > 0:
            scar(pen, big[0], big[1], big[2] * q)
        pen.flush()
        a = ease(prog(t, .3, .7))
        if a > 0:
            fl = prog(t, tm - .6, tm)
            x, y = ix + (big[0] - ix) * ease(fl), iy + (big[1] - iy) * ease(fl)
            r = IR + (big[2] * 1.2 - IR) * ease(fl)
            pen = K.Pen(im, (x - r - 12, y - r - 12, x + r + 12, y + r + 12))
            pen.ell(x, y, r, fill=(206, 120, 114))
            sucker_top(pen, x, y, r * .86, t * .4)
            pen.ell(x, y, r, outline=GOLD, width=6)
            pen.flush(a * (1 - prog(t, tm, tm + .3)))
            if fl <= 0:
                pen = K.Pen(im)
                _dashed(pen, (ix - IR * .7, iy + IR * .7), (big[0] + 40, big[1] - 40), GOLD, 3, 14, 12, ease(prog(t, .6, 1.2)))
                pen.flush()
        if q > 0:
            ph = prog(t, tm, tm + .8)
            pen = K.Pen(im)
            pen.ell(big[0], big[1], big[2] + 80 * ph, outline=GOLD + (int(230 * (1 - ph)),), width=6)
            pen.flush()
    return .3, ctx.idx, frame


def a_eye_red(sc, ctx):
    """a white lamp makes the eye flinch (pupil snaps small, lids close half); a red lamp gets no reaction (gold tick)."""
    d = ctx.d
    w0, w1, r0 = .25, max(d * .45, 1.2), max(d * .55, 1.45)
    ctx.events += [(w0, "impact"), (r0, "click"), (min(r0 + .6, d - .2), "ping")]
    ex, ey, R = W * .64, H * .5, 230
    lx, ly = W * .1, H * .5

    def frame(t, im):
        white = w0 <= t < w1
        red = t >= r0
        pen = K.Pen(im)
        pen.poly([(lx - 90, ly - 70), (lx + 20, ly - 70), (lx + 50, ly - 50), (lx + 50, ly + 50), (lx + 20, ly + 70), (lx - 90, ly + 70)], (40, 48, 56))
        lens = (236, 244, 248) if white else (236, 52, 44) if red else (80, 90, 96)
        pen.ell(lx + 50, ly, 44, 56, fill=lens)
        pen.flush()
        if white or red:
            col = (230, 240, 246, 70) if white else (236, 52, 44, 60)
            pen = K.Pen(im)
            pen.poly([(lx + 50, ly - 56), (ex - R * .6, ey - R * 1.3), (ex + R * 1.6, ey - R * 1.6), (ex + R * 1.6, ey + R * 1.6),
                      (ex - R * .6, ey + R * 1.3), (lx + 50, ly + 56)], col)
            pen.flush()
            FS.soft_glow(im, lx + 50, ly, 70, (255, 255, 255) if white else (255, 60, 50), .7)
        f = ease(prog(t, w0, w0 + .12)) * (1 - ease(prog(t, w1, w1 + .3)))
        jit = 6 * f * math.sin(t * 60)
        draw_eye(im, ex + jit, ey, R, op=1 - .45 * f, pupil=.48 - .32 * f, look=-.3 * f)
        q = _pop(prog(t, r0 + .5, r0 + .85))
        if q > 0:
            pen = K.Pen(im)
            pen.ell(ex + R * 1.15, ey - R * 1.0, 56 * q, fill=(16, 40, 30))
            _tick(pen, ex + R * 1.15, ey - R * 1.0, 32 * q)
            pen.flush()
    return .6, ctx.idx, frame


def a_dna_merge(sc, ctx):
    """three helices rise from three ocean pins, fly together and merge into one gold helix."""
    d = ctx.d
    lay, P = F.land([-170, -58, 180, 84])
    pins = [P(-35, 42), P(150, 30), P(172, -44)]
    tf, tm = .5, max(d * .6, 1.5)
    ctx.events += [(.1, "ping"), (.3, "ping"), (.5, "ping"), (tf, "whoosh"), (tm, "riser")]
    cx, cy = W * .5, H * .5

    def frame(t, im):
        F.blit(im, lay, 0, 0, .55)
        pen = K.Pen(im)
        for i, (x, y) in enumerate(pins):
            q = _pop(prog(t, .05 + i * .18, .35 + i * .18))
            if q > 0:
                pen.ell(x, y - 26 * q, 16 * q, fill=PIN_COLS[i])
                pen.poly([(x - 10 * q, y - 20 * q), (x + 10 * q, y - 20 * q), (x, y)], PIN_COLS[i])
        pen.flush()
        u = ease(prog(t, tf, tm))
        merge = prog(t, tm - .15, tm + .35)
        if merge < 1:
            pen = K.Pen(im)
            for i, (x, y) in enumerate(pins):
                g = ease(prog(t, .2 + i * .18, .6 + i * .18))
                if g <= 0:
                    continue
                hx = x + (cx + (i - 1) * 60 * (1 - u) - x) * u
                hy = (y - 160) + (cy - (y - 160)) * u
                hh = (160 + 440 * u) * g
                helix(pen, hx, hy, hh, 28 + 50 * u, t * 3 + i, PIN_COLS[i], mixc(PIN_COLS[i], (240, 240, 236), .4), lw=4 + 3 * u)
            pen.flush(1 - merge)
        if merge > 0:
            pen = K.Pen(im)
            helix(pen, cx, cy, 600, 80, t * 3, GOLD, (255, 236, 190), lw=8)
            pen.flush(merge)
            FS.soft_glow(im, cx, cy, 160, GOLD, .35 * merge * (1 - prog(t, tm + .4, tm + 1.4)) + .1 * merge)
            if merge < 1:
                pen = K.Pen(im)
                pen.ell(cx, cy, 60 + 400 * merge, outline=GOLD + (int(220 * (1 - merge)),), width=8)
                pen.flush()
    return .5, ctx.idx, frame


PARTS = {"beak": a_beak, "tentacle_specimen": a_tentacle_specimen, "ruler": a_ruler, "tentacle_tips": a_tentacle_tips,
         "tentacle_stretch": a_tentacle_stretch, "mantle": a_mantle, "arms_count": a_arms_count, "sucker_teeth": a_sucker_teeth,
         "beak_parrot": a_beak_parrot, "brain_ring": a_brain_ring, "too_big": a_too_big, "ammonium": a_ammonium,
         "eye_compare": a_eye_compare, "eye_plate2": a_eye_plate2, "eye_dark": a_eye_dark, "eye_far": a_eye_far,
         "eye_radar": a_eye_radar, "whale_jaw": a_whale_jaw, "stomach": a_stomach, "scars": a_scars, "eye_red": a_eye_red,
         "dna_merge": a_dna_merge}
