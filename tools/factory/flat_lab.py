"""Abyss Archive stage bg `lab` + its props (director engine batch 2, 2026-12-16, plan factory/plans/abyssarchive/giant-squid.yaml).
Same look as the other flat sets: dark silhouette people, red squid, gold accent, warm hanging-lamp pool, cool blue-grey wall.

Wall props (drawn behind the people): wall_map, chalkboard, chalk_eye, chalk_q, screen, screen_graph, spectrum_bar, whiteboard,
chain_drawing.  Bench props (sit on the bench top, drawn in front): reports, balance, squid_small, tray, beak_big, beak_small,
magnifier, table_photo, play_icon, name_chip, rig_medusa.  No prop writes words (owner: no text that repeats the narration)."""
import math
import random

from PIL import Image, ImageDraw, ImageFilter

from . import flat as F
from .tech import ease, prog

W, H = F.W, F.H
FIG_H, FIG_Y = .58, 1.0                                       # lab people: height and feet (fractions of H)
BENCH = .8                                                   # bench top (fraction of H)
WALL = ("wall_map", "chalkboard", "chalk_eye", "chalk_q", "screen", "screen_graph", "spectrum_bar", "whiteboard", "chain_drawing")
BENCHP = ("reports", "balance", "squid_small", "tray", "beak_big", "beak_small", "magnifier", "table_photo", "play_icon", "name_chip",
          "rig_medusa")
PROPS = WALL + BENCHP
CHALK, MARKER, MRED, LURE = (232, 234, 222), (34, 58, 110), (196, 44, 40), (120, 205, 255)
FLAGS = {"KUBODERA": "jp", "WIDDER": "us", "O'SHEA": "nz"}
EV = {"reports": "scratch", "wall_map": "ping", "balance": "impact", "chalk_eye": "scratch", "chalk_q": "scratch", "screen_graph": "ping",
      "beak_big": "ping", "beak_small": "impact", "play_icon": "ping", "name_chip": "ping", "spectrum_bar": "ping", "chain_drawing": "scratch"}
_C = {}


def stroke(pen, pts, g, col, w):
    """first fraction g of a polyline (by length) - a line being drawn; returns the pen tip."""
    if g <= 0 or len(pts) < 2:
        return None
    seg = [math.hypot(b[0] - a[0], b[1] - a[1]) for a, b in zip(pts, pts[1:])]
    goal, out = sum(seg) * min(g, 1), [pts[0]]
    for (a, b), s in zip(zip(pts, pts[1:]), seg):
        if goal <= s:
            f = goal / s if s else 1
            out.append((a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f))
            break
        out.append(b)
        goal -= s
    pen.line(out, col, w)
    return out[-1]


def arc(cx, cy, rx, ry, a0, a1, n=40):
    return [(cx + rx * math.cos(math.radians(a0 + (a1 - a0) * i / n)), cy + ry * math.sin(math.radians(a0 + (a1 - a0) * i / n)))
            for i in range(n + 1)]


def lab_static(Pen):
    """cool wall + tile lines + left shelf of specimen jars + steel-topped bench (front drawn separately over the people)."""
    if "lab" not in _C:
        col = Image.new("RGB", (1, H))
        for y in range(H):
            f = y / H
            col.putpixel((0, y), (int(40 - 14 * f), int(58 - 18 * f), int(64 - 18 * f)))
        im = col.resize((W, H)).convert("RGBA")
        p = Pen(im)
        for y in range(60, int(BENCH * H), 96):                                       # faint tile courses
            p.line([(0, y), (W, y)], (54, 74, 80, 90), 2)
        for x in range(0, W, 160):
            p.line([(x, 0), (x, BENCH * H)], (54, 74, 80, 60), 2)
        rnd = random.Random(11)
        for j in range(3):                                                            # shelves with jars (left wall)
            y = .2 * H + j * 150
            p.poly([(20, y), (300, y), (300, y + 12), (20, y + 12)], (70, 76, 74))
            for b in range(4):
                jx, jh = 54 + b * 66, 70 + rnd.randint(0, 40)
                p.poly([(jx - 24, y - jh), (jx + 24, y - jh), (jx + 24, y), (jx - 24, y)], (176, 140, 70, 120))   # amber fluid
                p.poly([(jx - 26, y - jh - 14), (jx + 26, y - jh - 14), (jx + 26, y - jh), (jx - 26, y - jh)], (60, 66, 68))
                if (b + j) % 2 == 0:                                                  # pickled squid / fish shape
                    p.ell(jx, y - jh * .62, 9, 20, fill=(178, 70, 60, 200))
                    for k in range(4):
                        p.line([(jx - 6 + k * 4, y - jh * .45), (jx - 9 + k * 6, y - 10)], (178, 70, 60, 200), 3)
                else:
                    p.ell(jx, y - jh * .5, 16, 7, fill=(150, 150, 120, 200))
                p.line([(jx - 16, y - jh + 8), (jx - 16, y - 8)], (255, 255, 255, 60), 4)
        p.flush()
        _C["lab"] = im
    return _C["lab"]


def bench_front(Pen):
    if "bench" not in _C:
        im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        p = Pen(im)
        y = BENCH * H
        p.poly([(0, y + 16), (W, y + 16), (W, H), (0, H)], (46, 40, 36))
        for x in range(0, W, 320):                                                    # cupboard doors
            p.poly([(x + 20, y + 60), (x + 300, y + 60), (x + 300, H - 20), (x + 20, H - 20)], (54, 48, 42))
            p.ell(x + 280, y + 150, 7, fill=(150, 140, 120))
        p.poly([(0, y), (W, y), (W, y + 18), (0, y + 18)], (148, 156, 158))            # steel top
        p.line([(0, y + 1), (W, y + 1)], (206, 214, 214), 3)
        p.flush()
        _C["bench"] = im
    return _C["bench"]


def lamp(im, Pen, t, flick):
    g = F.blit
    key = "lamp_glow"
    if key not in _C:
        lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(lay)
        for i in range(30, 0, -1):
            r = 760 * i / 30
            d.ellipse((W / 2 - r, .2 * H - r * .7, W / 2 + r, .2 * H + r * .7), fill=(255, 196, 120, int(3 + (30 - i) * 1.3)))
        _C[key] = lay.filter(ImageFilter.GaussianBlur(40))
    g(im, _C[key], 0, 0, flick)
    p = Pen(im, (int(W / 2) - 120, 0, int(W / 2) + 120, int(.2 * H)))
    p.line([(W / 2, 0), (W / 2, .1 * H)], (30, 30, 30), 4)
    p.poly([(W / 2 - 18, .1 * H), (W / 2 + 18, .1 * H), (W / 2 + 90, .17 * H), (W / 2 - 90, .17 * H)], (54, 70, 66))
    p.ell(W / 2, .17 * H, 40, 9, fill=(255, 226, 170))
    p.flush()


def _flag(pen, x, y, kind, w=54):
    h = w * .62
    x0, y0 = x - w / 2, y - h / 2
    if kind == "jp":
        pen.poly([(x0, y0), (x0 + w, y0), (x0 + w, y0 + h), (x0, y0 + h)], (244, 244, 240))
        pen.ell(x, y, h * .3, fill=(200, 30, 46))
    elif kind == "us":
        for i in range(7):
            pen.poly([(x0, y0 + i * h / 7), (x0 + w, y0 + i * h / 7), (x0 + w, y0 + (i + 1) * h / 7), (x0, y0 + (i + 1) * h / 7)],
                     (190, 30, 46) if i % 2 == 0 else (244, 244, 240))
        pen.poly([(x0, y0), (x0 + w * .42, y0), (x0 + w * .42, y0 + h * .54), (x0, y0 + h * .54)], (40, 52, 110))
    else:                                                                             # nz: blue field, union corner, 4 red stars
        pen.poly([(x0, y0), (x0 + w, y0), (x0 + w, y0 + h), (x0, y0 + h)], (16, 34, 104))
        pen.line([(x0, y0), (x0 + w / 2, y0 + h / 2)], (240, 240, 240), 4)
        pen.line([(x0 + w / 2, y0), (x0, y0 + h / 2)], (240, 240, 240), 4)
        pen.line([(x0 + w / 4, y0), (x0 + w / 4, y0 + h / 2)], (200, 30, 46), 4)
        pen.line([(x0, y0 + h / 4), (x0 + w / 2, y0 + h / 4)], (200, 30, 46), 4)
        for sx, sy in ((.75, .25), (.66, .5), (.86, .45), (.75, .8)):
            pen.ell(x0 + w * sx, y0 + h * sy, 3.5, fill=(210, 30, 40))


def _eye(pen, x, y, r, g, col, w):
    """chalk/marker eye: upper lid, lower lid, iris, pupil - drawn in that order as g goes 0 -> 1."""
    up = [(x + r * 1.25 * u, y - r * .62 * (1 - u * u)) for u in [i / 20 - 1 for i in range(41)]]
    lo = [(x + r * 1.25 * u, y + r * .5 * (1 - u * u)) for u in [1 - i / 20 for i in range(41)]]
    stroke(pen, up, g * 3, col, w)
    stroke(pen, lo, g * 3 - 1, col, w)
    stroke(pen, arc(x, y, r * .45, r * .45, 0, 360), g * 3 - 1.8, col, w)
    if g > .85:
        pen.ell(x, y, r * .2, fill=col)


def draw(name, pen, im, p, t, u, x, y, sc_, props, figs, Pen, figure):
    """one lab prop; u = seconds since the prop's `at`. Returns nothing (draws into pen / im)."""
    anim = p.get("anim", "")
    by = BENCH * H + 2                                                               # bench top line
    if name == "wall_map":
        mw, mh = 440, 300
        pen.poly([(x - mw / 2, y - mh / 2), (x + mw / 2, y - mh / 2 + 4), (x + mw / 2 - 3, y + mh / 2), (x - mw / 2 + 3, y + mh / 2 - 3)],
                 (206, 192, 158))
        rnd = random.Random(5)
        for cx, cy, r in ((-.3, -.2, 70), (.05, .15, 90), (.32, -.25, 50), (.3, .25, 40)):          # coast blobs
            pts = [(x + cx * mw + math.cos(a) * r * (1 + .25 * rnd.random()), y + cy * mh + math.sin(a) * r * .7 * (1 + .25 * rnd.random()))
                   for a in [i * math.pi / 9 for i in range(18)]]
            pen.poly(pts, (170, 150, 110))
            pen.line(pts + pts[:1], (110, 86, 60), 3)
        for k, (cx, cy) in enumerate(((-.2, -.05), (.16, -.08), (-.05, .3), (.38, .05), (.22, .38))):
            k0 = .25 + k * .35
            if u > k0:
                s = 1 + .6 * (1 - ease(prog(u, k0, k0 + .25)))
                pen.line([(x + cx * mw, y + cy * mh), (x + cx * mw, y + cy * mh - 22 * s)], (60, 50, 40), 3)
                pen.ell(x + cx * mw, y + cy * mh - 24 * s, 9 * s, fill=(206, 40, 36))
        for cx, cy in ((-.47, -.46), (.47, -.45), (-.46, .46), (.46, .47)):
            pen.ell(x + cx * mw, y + cy * mh, 6, fill=(232, 176, 74))
    elif name == "chalkboard":
        bw, bh = 820, 400
        pen.poly([(x - bw / 2 - 18, y - bh / 2 - 18), (x + bw / 2 + 18, y - bh / 2 - 18), (x + bw / 2 + 18, y + bh / 2 + 18),
                  (x - bw / 2 - 18, y + bh / 2 + 18)], (104, 76, 48))
        pen.poly([(x - bw / 2, y - bh / 2), (x + bw / 2, y - bh / 2), (x + bw / 2, y + bh / 2), (x - bw / 2, y + bh / 2)], (34, 62, 52))
        for k in range(5):
            pen.ell(x - 260 + k * 140, y - 60 + (k * 37) % 120, 90, 30, fill=(38, 67, 57))
        pen.poly([(x - bw / 2 - 18, y + bh / 2 + 10), (x + bw / 2 + 18, y + bh / 2 + 10), (x + bw / 2 + 18, y + bh / 2 + 28),
                  (x - bw / 2 - 18, y + bh / 2 + 28)], (120, 90, 58))
    elif name == "chalk_eye":                                                        # giant eye, then a tiny human eye beside it
        g = prog(u, 0, 1.4)
        _eye(pen, x - 60, y, 120, g, CHALK, 7)
        _eye(pen, x + 200, y + 90, 16, prog(u, 1.5, 2.0), CHALK, 4)
    elif name == "chalk_q":
        g = prog(u, 0, .8)
        stroke(pen, arc(x, y - 20, 44, 44, 190, 400) + [(x + 4, y + 50), (x + 4, y + 72)], g, CHALK, 9)
        if g >= 1:
            pen.ell(x + 4, y + 102, 8, fill=CHALK)
    elif name == "screen":
        sw, sh = 600, 360
        pen.poly([(x - sw / 2 - 14, y - sh / 2 - 14), (x + sw / 2 + 14, y - sh / 2 - 14), (x + sw / 2 + 14, y + sh / 2 + 14),
                  (x - sw / 2 - 14, y + sh / 2 + 14)], (22, 24, 26))
        pen.poly([(x - sw / 2, y - sh / 2), (x + sw / 2, y - sh / 2), (x + sw / 2, y + sh / 2), (x - sw / 2, y + sh / 2)], (10, 24, 40))
        for k in range(1, 6):
            pen.line([(x - sw / 2 + k * sw / 6, y - sh / 2), (x - sw / 2 + k * sw / 6, y + sh / 2)], (30, 54, 74), 1)
            pen.line([(x - sw / 2, y - sh / 2 + k * sh / 6), (x + sw / 2, y - sh / 2 + k * sh / 6)], (30, 54, 74), 1)
        pen.poly([(x - 30, y + sh / 2 + 14), (x + 30, y + sh / 2 + 14), (x + 50, BENCH * H), (x - 50, BENCH * H)], (30, 32, 34))
    elif name == "screen_graph":                     # flashes in the dark + a curve: bigger eye -> sees glowing things much farther
        sw, sh = 600, 360
        x0, y0 = x - sw / 2 + 50, y + sh / 2 - 46
        pen.line([(x0, y - sh / 2 + 30), (x0, y0), (x + sw / 2 - 30, y0)], (150, 180, 196), 3)
        for k in range(14):                                                           # bioluminescent flashes (sparkle field)
            ph = (t * 1.4 + k * .37) % 1
            fx, fy = x0 + 20 + (k * 97) % (sw - 110), y - sh / 2 + 30 + (k * 53) % (sh - 100)
            b = max(0.0, 1 - abs(ph - .5) * 4)
            if b > 0:
                pen.ell(fx, fy, 3 + 6 * b, fill=LURE + (int(200 * b),))
        pts = [(x0 + i * (sw - 100) / 30, y0 - (sh - 110) * (i / 30) ** 1.7) for i in range(31)]
        tip = stroke(pen, pts, prog(u, 0, 1.6), (232, 176, 74), 6)
        for k, i in enumerate((6, 16, 28)):
            if u > .3 + k * .5:
                ex, ey = pts[i]
                r = 8 + k * 9
                pen.ell(ex, ey + 34 + k * 10, r * 1.3, r * .7, fill=(230, 236, 236))
                pen.ell(ex, ey + 34 + k * 10, r * .55, fill=(20, 24, 30))
        if tip:
            pen.ell(tip[0], tip[1], 10, fill=(255, 220, 140))
    elif name == "spectrum_bar":                     # colour bar wipes in, deep-animal eye sees blue, cannot see the red end
        bw, bh = 680, 54
        g = ease(prog(u, 0, .7))
        cols = [(110, 60, 190), (40, 90, 220), (30, 170, 200), (60, 190, 90), (230, 210, 60), (236, 140, 40), (214, 40, 36)]
        n = 34
        for i in range(int(n * g)):
            f = i / (n - 1) * (len(cols) - 1)
            a, b = cols[int(f)], cols[min(int(f) + 1, len(cols) - 1)]
            c = tuple(int(a[j] + (b[j] - a[j]) * (f - int(f))) for j in range(3))
            pen.poly([(x - bw / 2 + i * bw / n, y), (x - bw / 2 + (i + 1) * bw / n + 1, y), (x - bw / 2 + (i + 1) * bw / n + 1, y + bh),
                      (x - bw / 2 + i * bw / n, y + bh)], c)
        pen.line([(x - bw / 2, y), (x + bw / 2 * (2 * g - 1), y)], (20, 20, 20), 2)
        if u > .8:                                                                    # sees blue-green: open eye + bracket
            a = ease(prog(u, .8, 1.1))
            pen.line(arc(x - 120, y - 6, 190, 50, 200, 340), (150, 220, 240, int(230 * a)), 5)
            pen.ell(x - 120, y - 92, 40, 20, fill=(230, 236, 236, int(255 * a)))
            pen.ell(x - 120, y - 92, 13, fill=(20, 24, 30, int(255 * a)))
        if u > 1.4:                                                                   # red end: eye slashed out
            a = ease(prog(u, 1.4, 1.7))
            o = 6 + 3 * math.sin(t * 6)
            pen.line([(x + bw / 2 - 150, y - o), (x + bw / 2 + o, y - o), (x + bw / 2 + o, y + bh + o), (x + bw / 2 - 150, y + bh + o),
                      (x + bw / 2 - 150, y - o)], (255, 90, 70, int(255 * a)), 5)
            ex, ey = x + bw / 2 - 75, y - 92
            pen.ell(ex, ey, 40, 20, fill=(150, 156, 160, int(255 * a)))
            pen.ell(ex, ey, 13, fill=(40, 44, 50, int(255 * a)))
            pen.line([(ex - 46, ey + 30), (ex + 46, ey - 30)], (214, 40, 36, int(255 * a)), 8)
    elif name == "whiteboard":
        bw, bh = 860, 420
        pen.poly([(x - bw / 2 - 10, y - bh / 2 - 10), (x + bw / 2 + 10, y - bh / 2 - 10), (x + bw / 2 + 10, y + bh / 2 + 10),
                  (x - bw / 2 - 10, y + bh / 2 + 10)], (170, 176, 180))
        pen.poly([(x - bw / 2, y - bh / 2), (x + bw / 2, y - bh / 2), (x + bw / 2, y + bh / 2), (x - bw / 2, y + bh / 2)], (236, 238, 236))
        pen.poly([(x + 120, y - bh / 2), (x + 200, y - bh / 2), (x + 40, y + bh / 2), (x - 40, y + bh / 2)], (244, 245, 244))
    elif name == "chain_drawing":                    # small fish bites a jelly -> jelly flashes (alarm) -> arrow -> giant squid comes
        g = prog(u, 0, 2.4)
        fx, jx, sx = x - 300, x - 110, x + 205
        stroke(pen, arc(fx, y + 10, 50, 24, 0, 360) + [(fx - 50, y + 10), (fx - 86, y - 14), (fx - 86, y + 34), (fx - 50, y + 10)],
               g * 5, MARKER, 6)
        stroke(pen, arc(jx, y, 56, 46, 180, 360) + [(jx - 56, y)], g * 5 - 1, MARKER, 6)
        for k in range(4):
            stroke(pen, [(jx - 36 + k * 24, y + 2), (jx - 40 + k * 24 + 8 * math.sin(t * 3 + k), y + 70)], g * 5 - 1.6, MARKER, 4)
        if g > .4:                                                                    # alarm flashes (blue rays)
            fl = .5 + .5 * math.sin(t * 10)
            for k in range(8):
                a = k * math.pi / 4 + .2
                pen.line([(jx + math.cos(a) * 74, y - 10 + math.sin(a) * 64), (jx + math.cos(a) * (100 + 16 * fl), y - 10 + math.sin(a) * (88 + 14 * fl))],
                         (40, 140, 230), 6)
        stroke(pen, [(jx + 120, y), (sx - 130, y)], g * 5 - 2.4, MARKER, 7)
        if g > .62:
            pen.poly([(sx - 120, y), (sx - 150, y - 20), (sx - 150, y + 20)], MARKER)
        gs = g * 5 - 3                                                                # squid: mantle, fins, eye, four arms
        stroke(pen, arc(sx + 90, y, 100, 34, 180, 540, 36), gs, MRED, 8)
        stroke(pen, [(sx + 160, y - 22), (sx + 215, y - 52), (sx + 190, y), (sx + 215, y + 52), (sx + 160, y + 22)], gs - .3, MRED, 7)
        for k in range(4):
            yy = (k - 1.5) * 12
            arm = [(sx - 10, y + yy * .6)] + [(sx - 10 - i * 22, y + yy * (1 + i * .25) + 9 * math.sin(i * .9 + k + t * 3)) for i in range(1, 6)]
            stroke(pen, arm, gs - .5, MRED, 6)
        if gs > .4:
            pen.ell(sx + 18, y - 8, 11, fill=MRED)
    elif name == "reports":                                                         # paper stack, the top sheet flips over
        cx, cy = x, by - 6
        for k in range(6):
            pen.poly([(cx - 150 + k * 3, cy - k * 7), (cx + 150 + k * 2, cy - k * 7 - 3), (cx + 170, cy - k * 7 + 20), (cx - 132, cy - k * 7 + 22)],
                     (214, 202, 172) if k % 2 else (196, 182, 150))
        top = cy - 42
        if anim == "flip":
            ph = (u * .9) % 1
            c = math.cos(ph * math.pi)
            hx = cx - 150 + (300 * (1 + c) / 2)
            lift = math.sin(ph * math.pi) * 90
            pen.poly([(cx - 150, top), (hx, top - lift - 4), (hx + 12, top - lift + 20), (cx - 132, top + 22)], (232, 222, 196))
            for j in range(3):
                pen.line([(cx - 120, top + 6 + j * 5), (cx - 120 + (hx - cx + 110) * .8, top - lift * .8 + j * 5)], (150, 130, 100), 2)
    elif name == "balance":                                       # 3 small men land on the right pan, then the squid outweighs them
        px, py = x, by - 330
        drops = [.2, .6, 1.0]
        tsq = 1.6
        ang = sum(4 * ease(prog(u, d0, d0 + .25)) for d0 in drops)                    # men side (right) goes down: +12 deg
        if u > tsq:                                                                   # squid lands left: damped swing to -13 deg
            v = u - tsq
            ang = -13 + (12 + 13) * math.exp(-v * 3.2) * math.cos(v * 9)
        a = math.radians(ang)
        L = 420
        ends = [(px - L * math.cos(a), py - L * math.sin(a)), (px + L * math.cos(a), py + L * math.sin(a))]
        pen.poly([(px - 90, by), (px + 90, by), (px + 60, by - 26), (px - 60, by - 26)], (120, 96, 52))
        pen.line([(px, by - 26), (px, py)], (150, 120, 60), 20)
        pen.poly([(px - 26, py + 10), (px + 26, py + 10), (px, py - 26)], (232, 176, 74))
        pen.line([ends[0], ends[1]], (200, 160, 70), 16)
        pens = []
        for ex, ey in ends:
            bot = ey + 170
            pen.line([(ex, ey), (ex - 160, bot)], (190, 160, 90), 3)
            pen.line([(ex, ey), (ex + 160, bot)], (190, 160, 90), 3)
            pen.poly([(ex - 200, bot), (ex + 200, bot), (ex + 165, bot + 24), (ex - 165, bot + 24)], (200, 160, 70))
            pens.append((ex, bot))
        (lx, ly), (rx, ry) = pens
        for k, d0 in enumerate(drops):                                                # right pan: three grown men
            if u > d0:
                dy = (1 - ease(prog(u, d0, d0 + .25))) * -260
                figure(pen, rx - 96 + k * 96, ry + dy, 210, "stand", t, k % 2 == 1, k=k)
        if u > tsq - .3:                                                              # left pan: the squid drops in (over the strings)
            sq, _ = F.sprite("squid", 470)
            dy = (1 - ease(prog(u, tsq - .3, tsq))) * -320
            return lambda: F.blit(im, sq, lx - sq.width / 2 + 40, ly - sq.height + 12 + dy)
    elif name == "squid_small":
        if any(q.get("name") == "balance" for q in props):
            return                                                                    # the balance carries it
        sq, _ = F.sprite("squid", int(300 * sc_))
        F.blit(im, sq, x - sq.width / 2, by - sq.height + 6, ease(prog(u, 0, .3)))
    elif name == "tray":
        pen.poly([(x - 220, by - 4), (x + 220, by - 4), (x + 190, by - 30), (x - 190, by - 30)], (176, 184, 186))
        pen.poly([(x - 200, by - 10), (x + 200, by - 10), (x + 176, by - 26), (x - 176, by - 26)], (140, 148, 150))
    elif name == "beak_big":                                                        # lifts off the tray, turns in the light
        lift = ease(prog(u, .2, 1.0)) * 24
        parrot_beak(pen, x - 60, by - 110 - lift, 100 * sc_, rot=-.15 + .18 * math.sin(t * 1.4))
    elif name == "beak_small":
        for k in range(3):
            k0 = k * .25
            if u > k0:
                dy = (1 - ease(prog(u, k0, k0 + .2))) * -140
                parrot_beak(pen, x + 40 + k * 70, by - 40 + dy - (k % 2) * 6, 28, rot=k * .9 - .4)
    elif name == "magnifier":                         # held by the `hold` person (handle in the hand), lens sweeps over the big beak
        holder = next((f for f in figs if f.get("pose") == "hold"), None)
        a = ease(prog(u, 0, .3))
        if holder:
            hx, hy = hand(holder)
            ang = math.radians(26 + 8 * math.sin(u * 1.6))
            mx, my = hx + math.cos(ang) * 190, hy + math.sin(ang) * 190
            grip = (hx - math.cos(ang) * 20, hy - math.sin(ang) * 20)
        else:
            mx, my = x + 140 * math.sin(u * 1.3), by - 170 + 16 * math.cos(u * 1.7)
            grip = (mx - 150, my + 150)
        pen.line([grip, (mx - (mx - grip[0]) * 84 / max(math.hypot(mx - grip[0], my - grip[1]), 1),
                         my - (my - grip[1]) * 84 / max(math.hypot(mx - grip[0], my - grip[1]), 1))], (70, 50, 36, int(255 * a)), 18)
        return lambda: _lens(im, Pen, mx, my, a)
    elif name == "table_photo":                                                     # print of a deep-sea squid photo lying on the bench
        k = ("photo",)
        if k not in _C:
            ph = F.water(.85).crop((300, 200, 300 + 380, 200 + 250)).convert("RGBA")
            sq, _ = F.sprite("squid", 260)
            ph.paste(sq, (60, 80), sq)
            fr = Image.new("RGBA", (ph.width + 28, ph.height + 28), (238, 236, 228, 255))
            fr.paste(ph, (14, 14))
            _C[k] = fr.rotate(-4, expand=True, resample=Image.BICUBIC)
        fr = _C[k]
        if sc_ != 1:
            fr = fr.resize((int(fr.width * sc_), int(fr.height * sc_)), Image.BILINEAR)
        F.blit(im, fr, x - fr.width / 2, by - fr.height + 24)
    elif name == "play_icon":
        if u > 0:
            s = 1 + .35 * math.exp(-u * 5) * math.cos(u * 18)
            r = 64 * s * ease(prog(u, 0, .15))
            cy = by - 140
            pen.ell(x, cy, r + 14, fill=(232, 176, 74, 60))
            pen.ell(x, cy, r, fill=(232, 176, 74))
            pen.poly([(x - r * .3, cy - r * .45), (x - r * .3, cy + r * .45), (x + r * .5, cy)], (24, 24, 28))
    elif name == "name_chip":                                                       # flag pill under a person (no words)
        near = min(figs, key=lambda f: abs(f.get("x", .5) - p.get("x", .5)), default={})
        kind = p.get("flag") or FLAGS.get(str(near.get("name", "")).upper(), "")
        if kind and u > 0:
            s = 1 + .3 * math.exp(-u * 6) * math.cos(u * 20)
            cy = by + 70
            pen.ell(x - 40 * s, cy, 30 * s, fill=(232, 176, 74))
            pen.ell(x + 40 * s, cy, 30 * s, fill=(232, 176, 74))
            pen.poly([(x - 40 * s, cy - 30 * s), (x + 40 * s, cy - 30 * s), (x + 40 * s, cy + 30 * s), (x - 40 * s, cy + 30 * s)], (232, 176, 74))
            _flag(pen, x, cy, kind, 64 * s)
    elif name == "rig_medusa":                       # Widder's camera rig on the bench (no float line indoors), its dim red lamp on
        rx, ry = x - 60, by - 140
        pen.poly([(rx - 150, by), (rx + 150, by), (rx + 120, by - 20), (rx - 120, by - 20)], (90, 96, 98))          # stand
        pen.line([(rx - 60, by - 20), (rx - 60, ry + 30)], (128, 138, 142), 10)
        pen.line([(rx + 40, by - 20), (rx + 40, ry + 30)], (128, 138, 142), 10)
        pen.ell(rx - 110, ry, 30, fill=(196, 204, 206))                               # camera housing (white cylinder)
        pen.poly([(rx - 110, ry - 30), (rx + 70, ry - 30), (rx + 70, ry + 30), (rx - 110, ry + 30)], (196, 204, 206))
        pen.line([(rx - 60, ry - 30), (rx - 60, ry + 30)], (150, 158, 160), 3)
        pen.ell(rx + 76, ry, 30, fill=(30, 36, 42))
        pen.ell(rx + 80, ry, 20, fill=(14, 20, 30))
        pen.ell(rx + 74, ry - 7, 6, fill=(140, 200, 230))
        pen.poly([(rx - 10, ry - 92), (rx + 52, ry - 92), (rx + 52, ry - 60), (rx - 10, ry - 60)], (70, 78, 84))   # lamp head
        pen.line([(rx + 20, ry - 60), (rx + 20, ry - 30)], (128, 138, 142), 6)
        pen.ell(rx + 56, ry - 76, 12, fill=(236, 90, 80))
        on = .65 + .35 * math.sin(t * 4)
        return lambda: _red_glow(im, rx + 70, ry - 76, on)


def parrot_beak(pen, x, y, s, rot=0.0, col=(52, 34, 26)):
    """giant-squid beak: hooked upper mandible over a smaller lower one (dark chitin, a lighter cutting edge)."""
    c, sn = math.cos(rot), math.sin(rot)
    R = lambda px, py: (x + (px * c - py * sn) * s, y + (px * sn + py * c) * s)
    up = [(-1.0, .05), (-.85, -.55), (-.35, -.95), (.25, -.95), (.7, -.65), (.98, -.15), (1.02, .45), (.9, .85),   # dome -> hook
          (.8, .4), (.62, .02), (.3, -.18), (-.2, -.2), (-.6, .05)]
    lo = [(-.85, .2), (-.3, .05), (.25, .08), (.62, .28), (.74, .55), (.55, .62), (.2, .9), (-.3, .95), (-.75, .7)]
    pen.poly([R(*q) for q in lo], (col[0] + 26, col[1] + 18, col[2] + 14))
    pen.poly([R(*q) for q in up], col)
    pen.line([R(*q) for q in up[5:10]], (150, 116, 80), max(s * .05, 2))                 # sharp cutting edge
    pen.line([R(*q) for q in up[1:4]], (96, 70, 52), max(s * .04, 2))                    # sheen on the dome


def hand(f, bg="lab"):
    """front-hand position of a lab figure in the `hold` pose (mirrors flat_kinds.figure + s_stage sizes)."""
    h, fy = FIG_H * H, FIG_Y * H
    s = -1 if f.get("flip") else 1
    sh = (f.get("x", .5) * W + s * .012 * h, fy - .775 * h)
    return sh[0] + s * .455 * h, sh[1] - .002 * h


def _lens(im, Pen, mx, my, a):
    p = Pen(im, (int(mx - 110), int(my - 110), int(mx + 110), int(my + 110)))
    p.ell(mx, my, 84, fill=(200, 230, 240, int(46 * a)))
    p.ell(mx - 30, my - 30, 22, 10, fill=(255, 255, 255, int(120 * a)))
    p.flush()
    p = Pen(im, (int(mx - 110), int(my - 110), int(mx + 110), int(my + 110)))
    p.ell(mx, my, 84, outline=(36, 36, 36), width=12)
    p.flush(a)


def _red_glow(im, x, y, on):
    k = "redglow"
    if k not in _C:
        lay = Image.new("RGBA", (300, 300), (0, 0, 0, 0))
        d = ImageDraw.Draw(lay)
        for i in range(20, 0, -1):
            r = 130 * i / 20
            d.ellipse((150 - r, 150 - r, 150 + r, 150 + r), fill=(255, 70, 50, int(6 + (20 - i) * 3)))
        _C[k] = lay.filter(ImageFilter.GaussianBlur(12))
    F.blit(im, _C[k], x - 150, y - 150, on)


def events(props):
    out = []
    for p in props:
        ev, at = EV.get(p.get("name")), float(p.get("at", 0))
        if p.get("name") == "balance":
            out += [(at + .3, "impact"), (at + 1.65, "impact")]
        elif ev:
            out.append((max(at, 0) + (.15 if at <= .05 else 0), ev))
    return out
