"""Flat engine (Abyss Archive / Leviathan Lore): flat-vector animal scenes drawn locally with PIL, piped to ffmpeg. profile engine == 'flat'.
Style family = the competitors (dark teal water gradient + light rays + drifting particles, flat grey animals, tiny diver for scale,
sparse small tracked caps text, thin rules, one red accent word), polished: eased motion, parallax, count-ups, 2x supersampled sprites.
All animals are drawn procedurally (no downloads, nothing to credit).

A beat may carry "scene": {...} or a list [{...},{...}] shown one after another (optional "w" weight). *word* = accent colour.
  ocean {"animal","len":0.62,"y":0.52,"dir":1|-1,"diver":true,"label","sub","cap","depth":0..1,"glow":true,"school":true}
  depth {"to":1000,"marks":[{"d":200,"t":"SUNLIGHT FADES"}],"animal":"sperm_whale","label":"..","unit":"M"}      diver descends a depth gauge
  scale {"title","items":[{"animal":"blue_whale","m":30,"label":"BLUE WHALE"},{"animal":"diver","m":1.8},{"animal":"bus","m":12}]}
  bars  {"title","unit":"KM/H","items":[{"label","value","animal"?}],"hl":[idx],"dec":0,"prefix":""}   size / bite force / speed bars
  pin   {"title","region":[lon0,lat0,lon1,lat1],"pins":[{"lon","lat","label"}]}                      simple map pins on Natural Earth land
  cards {"title","cards":[{"animal","label"}],"hl":idx}
  big   {"big":300,"prefix":"~","suffix":" TEETH","caption":"..","animal":"shark"}
  text  {"text":"You would *never* see it coming"}
animals: blue_whale sperm_whale orca shark fish squid diver bus ship"""
import math
import os
import subprocess
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter, ImageOps

from . import core
from .tech import font, ease, mix, prog

W, H, FPS = 1920, 1080, 30
ANTON, MONT = "Anton-Regular.ttf", "Montserrat-ExtraBold.ttf"
INK, MUTED, DIM = (228, 234, 238), (132, 156, 168), (70, 98, 112)
RED = (224, 69, 43)
S = 2                                                  # sprite supersampling
_SP, _BG, _RAYS, _LAND = {}, {}, {}, {}

_PIL_DRAW = getattr(ImageDraw.Draw, "_pil_draw", ImageDraw.Draw)


def _draw_blending(im, mode=None):
    """ImageDraw.Draw that BLENDS translucent ink on a scene frame (frame_canvas() marks it). PIL replaces the pixels
    (alpha included) when drawing on an RGBA image, and convert('RGB') then shows the raw ink: since the frames became RGBA
    (8c15071) every full-frame wash in the RGB-era kinds wiped the picture (abyss giant-squid-v3 Medusa red-light shots =
    flat dark red, glow shots = one dot). Only marked frames change; sprite layers keep PIL's normal replace behaviour."""
    d = _PIL_DRAW(im, mode)
    if getattr(im, "_blend_draw", False) and im.mode == "RGBA":
        d.draw = Image.core.draw(im.im, 1)
    return d


_draw_blending._pil_draw = _PIL_DRAW
ImageDraw.Draw = _draw_blending


def frame_canvas(t, depth, seed):
    """the RGBA scene frame every kind draws on (backdrop + blending ImageDraw)"""
    im = backdrop(t, depth, seed).convert("RGBA")
    im._blend_draw = True
    return im


def rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


# ----------------------------------------------------------------------------- animal sprites (flat vector, face right)
def _shade(canvas_wh, body_pts, col, belly, belly_frac, cy, extra=(), line=None):
    """body polygon filled col; lower part (below cy + belly_frac*half) lightened; extra = [(pts, colour)] drawn on top (inside body only if flagged)."""
    w, h = canvas_wh
    m = Image.new("L", (w, h), 0)
    ImageDraw.Draw(m).polygon(body_pts, fill=255)
    lay = Image.new("RGBA", (w, h), col + (255,))
    if belly:
        bl = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        ys = [p[1] for p in body_pts]
        y_cut = cy + (max(ys) - cy) * belly_frac
        ImageDraw.Draw(bl).rectangle((0, y_cut, w, h), fill=belly + (255,))
        bl = bl.filter(ImageFilter.GaussianBlur(S * 1.5))
        lay.alpha_composite(bl)
    for pts, c in extra:
        ImageDraw.Draw(lay).polygon(pts, fill=c)
    out = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    out.paste(lay, (0, 0), m)
    return out


def _outline_pts(L, hf, cy, x0, n=90, top=1.0, bot=1.0):
    ts = [(x0 + (i / n) * L, cy - hf(i / n) * L * top) for i in range(n + 1)]
    bs = [(x0 + (i / n) * L, cy + hf(i / n) * L * bot) for i in range(n, -1, -1)]
    return ts + bs


def _cetacean(L, kind):
    L = int(L)
    cw, ch = int(L * 1.14) * S, int(L * 0.42) * S
    LL, x0, cy = L * S, int(L * 0.02) * S, int(L * 0.27) * S
    a = {"blue_whale": 0.09, "sperm_whale": 0.125, "orca": 0.11}[kind]

    def hf(u):
        if u < 0.3:
            p = {"sperm_whale": 6, "blue_whale": 2.4, "orca": 1.7}[kind]
            return a * (1 - ((0.3 - u) / 0.3) ** p) ** (0.4 if kind == "sperm_whale" else 0.5)
        return a * (1 - ((u - 0.3) / 0.7) ** 1.7) ** 0.8 + 0.005

    col = {"blue_whale": (112, 128, 140), "sperm_whale": (108, 112, 112), "orca": (14, 18, 24)}[kind]
    belly = {"blue_whale": (150, 164, 172), "sperm_whale": (134, 138, 136), "orca": (238, 242, 246)}[kind]
    pts = _outline_pts(LL, hf, cy, x0, top=1.0, bot=1.06)
    h_at = lambda u: hf(u) * LL
    fl = [(x0 + .92 * LL, cy - .004 * LL), (x0 + 1.035 * LL, cy - .072 * LL), (x0 + 1.065 * LL, cy - .045 * LL), (x0 + 1.0 * LL, cy),
          (x0 + 1.07 * LL, cy + .045 * LL), (x0 + 1.04 * LL, cy + .075 * LL), (x0 + .92 * LL, cy + .012 * LL)]
    dh = {"blue_whale": .035, "sperm_whale": .03, "orca": .13}[kind]
    du = {"blue_whale": .72, "sperm_whale": .66, "orca": .42}[kind]
    dorsal = [(x0 + (du - .06) * LL, cy - h_at(du - .06)), (x0 + (du + .045) * LL, cy - h_at(du + .045)), (x0 + du * LL, cy - h_at(du) - dh * LL)]
    flip = [(x0 + .27 * LL, cy + h_at(.27) * .7), (x0 + .39 * LL, cy + h_at(.39) * .7), (x0 + .31 * LL, cy + h_at(.3) + .06 * LL)]
    body = _shade((cw, ch), pts, col, belly, 0.12 if kind != "orca" else 0.15, cy)
    d = ImageDraw.Draw(body)
    fc = tuple(max(c - 14, 0) for c in col)
    d.polygon(fl, fill=fc + (255,))
    d.polygon(dorsal, fill=fc + (255,))
    d.polygon(flip, fill=fc + (255,))
    ex, ey = x0 + .12 * LL, cy - h_at(.12) * .25
    if kind == "orca":
        d.ellipse((ex + .03 * LL, ey - .03 * LL, ex + .1 * LL, ey + .005 * LL), fill=(240, 244, 248, 255))
        d.polygon([(x0 + .52 * LL, cy - h_at(.52) * .5), (x0 + .6 * LL, cy - h_at(.6) * .3), (x0 + .5 * LL, cy - h_at(.5) * .1)], fill=(120, 128, 136, 255))
    d.ellipse((ex - 4 * S, ey - 4 * S, ex + 4 * S, ey + 4 * S), fill=(10, 14, 18, 255))
    mouth = [(x0 + .02 * LL, cy + h_at(.04) * .15), (x0 + .2 * LL, cy + h_at(.2) * .45)]
    d.line(mouth, fill=tuple(max(c - 40, 0) for c in col) + (255,), width=2 * S)
    img = body.resize((cw // S, ch // S), Image.LANCZOS)
    return img, {"eye": (ex / S, ey / S), "fy": cy / S}


def _shark(L):
    L = int(L)
    cw, ch = int(L * 1.12) * S, int(L * 0.4) * S
    LL, x0, cy = L * S, int(L * 0.02) * S, int(L * 0.26) * S
    a = 0.07

    def hf(u):
        if u < 0.38:
            return a * (1 - ((0.38 - u) / 0.38) ** 1.6) ** 0.7
        return a * (1 - ((u - 0.38) / 0.62) ** 1.35) ** 0.9 + 0.008
    pts = _outline_pts(LL, hf, cy, x0, top=1, bot=0.9)
    hh = lambda u: hf(u) * LL
    dorsal = [(x0 + .33 * LL, cy - hh(.33)), (x0 + .46 * LL, cy - hh(.46)), (x0 + .41 * LL, cy - hh(.4) - .11 * LL)]
    pect = [(x0 + .3 * LL, cy + hh(.3) * .7), (x0 + .4 * LL, cy + hh(.4) * .8), (x0 + .24 * LL, cy + hh(.3) + .1 * LL)]
    tail = [(x0 + .84 * LL, cy), (x0 + .96 * LL, cy - .15 * LL), (x0 + 1.0 * LL, cy - .15 * LL), (x0 + .95 * LL, cy - .01 * LL),
            (x0 + .985 * LL, cy + .085 * LL), (x0 + .95 * LL, cy + .085 * LL)]
    body = _shade((cw, ch), pts, (92, 108, 120), (200, 210, 214), 0.22, cy)
    d = ImageDraw.Draw(body)
    for q in (dorsal, pect, tail):
        d.polygon(q, fill=(76, 92, 104, 255))
    ex, ey = x0 + .1 * LL, cy - hh(.1) * .2
    d.ellipse((ex - 3 * S, ey - 3 * S, ex + 3 * S, ey + 3 * S), fill=(8, 12, 16, 255))
    for k in range(3):
        gx = x0 + (.27 + .012 * k) * LL
        d.line([(gx, cy - hh(.27) * .3), (gx - 2 * S, cy + hh(.27) * .35)], fill=(60, 74, 86, 255), width=S)
    d.line([(x0 + .01 * LL, cy + hh(.1) * .5), (x0 + .15 * LL, cy + hh(.2) * .55)], fill=(50, 62, 72, 255), width=S)
    return body.resize((cw // S, ch // S), Image.LANCZOS), {"eye": (ex / S, ey / S), "fy": cy / S}


def _fish(L):
    L = int(L)
    cw, ch = int(L * 1.1) * S, int(L * 0.5) * S
    LL, cy = L * S, int(L * 0.25) * S
    im = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.ellipse((0, cy - .17 * LL, .82 * LL, cy + .17 * LL), fill=(150, 170, 178, 255))
    d.polygon([(.74 * LL, cy), (1.05 * LL, cy - .2 * LL), (1.0 * LL, cy), (1.05 * LL, cy + .2 * LL)], fill=(120, 140, 150, 255))
    d.ellipse((.14 * LL, cy - .06 * LL, .2 * LL, cy), fill=(10, 14, 18, 255))
    return im.resize((cw // S, ch // S), Image.LANCZOS), {"eye": (.17 * L, .25 * L), "fy": .25 * L}


def _squid(L):
    L = int(L)
    cw, ch = int(L * 1.05) * S, int(L * 0.34) * S
    LL, cy = L * S, int(L * 0.17) * S
    red, dk = (178, 52, 52, 255), (140, 38, 42, 255)
    im = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.ellipse((.6 * LL, cy - .1 * LL, 1.04 * LL, cy + .1 * LL), fill=red)          # mantle (rear, right)
    d.polygon([(.86 * LL, cy), (1.04 * LL, cy - .15 * LL), (1.04 * LL, cy + .15 * LL)], fill=dk)   # fins
    d.ellipse((.42 * LL, cy - .07 * LL, .66 * LL, cy + .07 * LL), fill=red)          # head
    d.ellipse((.5 * LL, cy - .045 * LL, .56 * LL, cy + .005 * LL), fill=(14, 10, 12, 255))
    for k in range(8):
        yy = cy + (k - 3.5) * .016 * LL
        d.line([(.44 * LL, yy), (.22 * LL, yy + (k - 3.5) * .02 * LL), (0, yy + (k - 3.5) * .045 * LL)], fill=red, width=int(.012 * LL))
    for k in (3, 4):
        d.line([(.44 * LL, cy), (.2 * LL, cy + (k - 3.5) * .05 * LL), (0.02 * LL, cy + (k - 3.5) * .1 * LL)], fill=dk, width=int(.008 * LL))
    return im.resize((cw // S, ch // S), Image.LANCZOS), {"eye": (.53 * L, .15 * L), "fy": .17 * L}


def _rr(d, box, r, fill):
    """rounded_rectangle that tolerates float boxes / radius larger than half the height (older Pillow raises)."""
    x0, y0, x1, y1 = [int(round(v)) for v in box]
    x1, y1 = max(x1, x0 + 1), max(y1, y0 + 1)
    try:
        d.rounded_rectangle((x0, y0, x1, y1), max(0, min(int(r), (y1 - y0 - 2) // 2, (x1 - x0 - 2) // 2)), fill=fill)
    except ValueError:
        d.rectangle((x0, y0, x1, y1), fill=fill)


def _diver(L0):
    L0 = int(L0)
    L = max(L0, 120)
    cw, ch = int(L * 1.1) * S, int(L * 0.4) * S
    LL, cy = L * S, int(L * 0.2) * S
    im = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    _rr(d, (.2 * LL, cy - .05 * LL, .62 * LL, cy + .05 * LL), .05 * LL, fill=(22, 30, 40, 255))     # torso
    _rr(d, (.55 * LL, cy - .035 * LL, .92 * LL, cy + .035 * LL), .035 * LL, fill=(30, 40, 52, 255))  # legs
    d.polygon([(.9 * LL, cy - .02 * LL), (1.06 * LL, cy - .09 * LL), (1.08 * LL, cy + .05 * LL), (.9 * LL, cy + .035 * LL)], fill=(236, 190, 40, 255))
    _rr(d, (.26 * LL, cy - .1 * LL, .5 * LL, cy - .035 * LL), .03 * LL, fill=(200, 206, 210, 255))   # tank
    _rr(d, (.1 * LL, cy - .03 * LL, .34 * LL, cy + .025 * LL), .025 * LL, fill=(30, 40, 52, 255))    # arm
    d.ellipse((.05 * LL, cy - .06 * LL, .19 * LL, cy + .045 * LL), fill=(26, 34, 44, 255))                       # head
    _rr(d, (.02 * LL, cy - .04 * LL, .1 * LL, cy + .01 * LL), .02 * LL, fill=(120, 190, 210, 255))   # mask
    k = L0 / L
    im = im.resize((max(int(cw // S * k), 2), max(int(ch // S * k), 2)), Image.LANCZOS)
    return im, {"eye": (.06 * L0, .2 * L0), "fy": .2 * L0}


def _bus(L):
    L = int(L)
    cw, ch = int(L * 1.02) * S, int(L * 0.3) * S
    LL = L * S
    im = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    top, bot = .02 * LL, .22 * LL
    _rr(d, (.005 * LL, top, .995 * LL, bot), .02 * LL, fill=(232, 176, 34, 255))
    d.rectangle((.005 * LL, bot - .04 * LL, .995 * LL, bot), fill=(190, 140, 24, 255))
    for k in range(8):
        x = (.06 + k * .105) * LL
        _rr(d, (x, top + .025 * LL, x + .08 * LL, top + .09 * LL), .008 * LL, fill=(40, 56, 66, 255))
    for x in (.18, .78):
        d.ellipse(((x - .045) * LL, bot - .04 * LL, (x + .045) * LL, bot + .05 * LL), fill=(18, 22, 28, 255))
        d.ellipse(((x - .02) * LL, bot - .015 * LL, (x + .02) * LL, bot + .025 * LL), fill=(120, 128, 134, 255))
    d.text((.5 * LL, top + .13 * LL), "CITY BUS", font=font(MONT, max(int(.03 * LL), 8)), fill=(90, 62, 10, 255), anchor="mm")
    return im.resize((cw // S, ch // S), Image.LANCZOS), {"eye": (L * .5, L * .1), "fy": L * .12}


def _ship(L):
    L = int(L)
    cw, ch = int(L * 1.0) * S, int(L * 0.4) * S
    LL = L * S
    im = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    y = .28 * LL
    d.polygon([(0, y - .08 * LL), (LL, y - .08 * LL), (.9 * LL, y + .05 * LL), (.06 * LL, y + .05 * LL)], fill=(34, 42, 50, 255))
    d.rectangle((0, y - .08 * LL, LL, y - .065 * LL), fill=(176, 56, 44, 255))
    d.rectangle((.3 * LL, y - .15 * LL, .7 * LL, y - .08 * LL), fill=(214, 220, 224, 255))
    d.rectangle((.4 * LL, y - .2 * LL, .6 * LL, y - .15 * LL), fill=(188, 196, 202, 255))
    d.rectangle((.64 * LL, y - .22 * LL, .7 * LL, y - .15 * LL), fill=(176, 56, 44, 255))
    for k in range(6):
        d.rectangle(((.33 + k * .06) * LL, y - .13 * LL, (.37 + k * .06) * LL, y - .1 * LL), fill=(40, 56, 66, 255))
    return im.resize((cw // S, ch // S), Image.LANCZOS), {"eye": (L * .5, L * .2), "fy": L * .2}


def _tentacle(L):
    """a severed squid arm (Abyss Archive scale shot: 'chopped off a piece of tentacle nearly six metres long'):
    thin wavy tip on the left, thick cut end on the right with pale flesh, a sucker row along the underside."""
    L = int(L)
    cw, ch = int(L * 1.03) * S, int(L * 0.18) * S
    LL, cy = L * S, int(L * 0.09) * S
    red, dk, sk = (178, 52, 52, 255), (120, 32, 36, 255), (232, 196, 170, 255)
    im = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    n = 90
    pts = []
    for i in range(n + 1):
        u = i / n
        x = (.015 + .97 * u) * LL
        y = cy + .03 * LL * math.sin(u * 5.2 + .6) * (1 - .7 * u)
        r = (.004 + .034 * u ** .8) * LL
        pts.append((x, y, r))
    for x, y, r in pts:                                    # dark rim
        d.ellipse((x - r - S, y - r - S, x + r + S, y + r + S), fill=dk)
    for x, y, r in pts:
        d.ellipse((x - r, y - r, x + r, y + r), fill=red)
    for i in range(8, n - 3, 4):                           # sucker row on the underside, bigger toward the cut
        x, y, r = pts[i]
        sr = max(r * .3, 1.5 * S)
        sx, sy = x, y + r * .62
        d.ellipse((sx - sr, sy - sr, sx + sr, sy + sr), fill=sk)
        d.ellipse((sx - sr * .45, sy - sr * .45, sx + sr * .45, sy + sr * .45), fill=dk)
    x, y, r = pts[-1]                                      # clean cut: pale flesh face
    d.ellipse((x - r * .45, y - r, x + r * .45, y + r), fill=sk)
    d.ellipse((x - r * .22, y - r * .55, x + r * .22, y + r * .55), fill=(214, 150, 140, 255))
    return im.resize((cw // S, ch // S), Image.LANCZOS), {"eye": (.97 * L, .09 * L), "fy": .09 * L}


MAKERS = {"blue_whale": lambda L: _cetacean(L, "blue_whale"), "sperm_whale": lambda L: _cetacean(L, "sperm_whale"),
          "orca": lambda L: _cetacean(L, "orca"), "shark": _shark, "fish": _fish, "squid": _squid, "diver": _diver, "bus": _bus, "ship": _ship,
          "tentacle": _tentacle}


def sprite(name, L, flip=False):
    k = (name, int(L), flip)
    if k not in _SP:
        im, meta = MAKERS[name](max(int(L), 6))
        if flip:
            meta = dict(meta, eye=(im.width - meta["eye"][0], meta["eye"][1]))
            im = ImageOps.mirror(im)
        _SP[k] = (im, meta)
    return _SP[k]


def aspect(name):
    im, _ = sprite(name, 400)
    return im.height / 400.0


# ----------------------------------------------------------------------------- background (water gradient, rays, particles)
def water(depth):
    k = round(depth, 1)
    if k not in _BG:
        top = mix((26, 84, 104), (6, 18, 30), min(1, k * 1.15))
        bot = mix((8, 38, 52), (2, 6, 12), min(1, k * 1.15 + .1))
        col = Image.new("RGB", (1, H))
        for y in range(H):
            col.putpixel((0, y), tuple(int(v) for v in mix(top, bot, ease(y / H))))
        _BG[k] = col.resize((W, H)).convert("RGBA")
    return _BG[k]


def rays():
    if "r" not in _RAYS:
        im = Image.new("RGBA", (W * 2, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        for i in range(9):
            x = int(W * 2 * (i + .5) / 9 + (i % 3 - 1) * 90)
            wd = 70 + (i * 53) % 110
            d.polygon([(x - wd // 3, 0), (x + wd // 3, 0), (x + wd * 2 + 160, H), (x - wd * 2 + 160, H)], fill=(150, 215, 230, 20 + (i * 7) % 14))
        _RAYS["r"] = im.filter(ImageFilter.GaussianBlur(26))
    return _RAYS["r"]


def backdrop(t, depth, seed):
    bg = water(depth).copy()
    if depth < .85:
        r = rays()
        ox = int((t * 14 + seed * 130) % W)
        lay = r.crop((ox, 0, ox + W, H))
        a = lay.getchannel("A").point(lambda v: int(v * max(0, 1 - depth * 1.2)))
        lay.putalpha(a)
        bg.alpha_composite(lay)
    d = ImageDraw.Draw(bg, "RGBA")
    for i in range(46):                                   # drifting plankton
        h1 = (i * 7919 + seed * 104729) % 10007
        x = (h1 * 13 % W + t * (6 + i % 5 * 3)) % W
        y = (H - (h1 * 7 % H) - t * (10 + i % 6 * 4)) % H
        r_ = 1 + i % 3
        d.ellipse((x - r_, y - r_, x + r_, y + r_), fill=(190, 225, 235, 30 + i % 5 * 16))
    return bg.convert("RGB")


# ----------------------------------------------------------------------------- drawing helpers
def tw(s, size, track=0, fname=MONT):
    """Drawn width of s (same tracking rule as T)."""
    f = font(fname, size)
    return sum(f.getlength(c) + track for c in s) - track if track and s else f.getlength(s or "")


def fit(s, size, maxw, track=0, fname=MONT, smin=24):
    """Largest font size <= size at which s fits in maxw px (card labels ran into the next card)."""
    while size > smin and tw(s, size, track, fname) > maxw:
        size -= 2
    return size


def T(im, s, x, y, size, fill=INK, a=1.0, anchor="mm", fname=MONT, track=0):
    f = font(fname, size)
    if a <= 0.01 or not s:
        return
    wd = sum(f.getlength(c) + track for c in s) - track if track else f.getlength(s)
    lay = Image.new("RGBA", (int(wd) + 40, int(size * 1.6)), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    if track:
        cx = 20
        for c in s:
            d.text((cx, lay.height // 2), c, font=f, fill=fill + (255,), anchor="lm")
            cx += f.getlength(c) + track
    else:
        d.text((20, lay.height // 2), s, font=f, fill=fill + (255,), anchor="lm")
    if a < .99:
        lay.putalpha(lay.getchannel("A").point(lambda v: int(v * a)))
    px = x - 20 - (wd / 2 if anchor[0] == "m" else wd if anchor[0] == "r" else 0)
    im.paste(lay, (int(px), int(y - lay.height / 2)), lay)


def rich(im, s, x, y, size, acc, a=1.0, anchor="mm", fname=MONT, track=0, base=INK):
    """text with *accent* words (centered/left)."""
    parts, on = [], False
    for chunk in s.split("*"):
        if chunk:
            parts.append((chunk, acc if on else base))
        on = not on
    f = font(fname, size)
    ws = [f.getlength(c) + track * len(c) for c, _ in parts]
    tot = sum(ws)
    cx = x - tot / 2 if anchor[0] == "m" else x
    for (c, col), w in zip(parts, ws):
        T(im, c, cx, y, size, col, a, "l", fname, track)
        cx += w


def blit(im, sp, x, y, a=1.0):
    if a <= .01:
        return
    if a < .99:
        sp = sp.copy()
        sp.putalpha(sp.getchannel("A").point(lambda v: int(v * a)))
    im.paste(sp, (int(x), int(y)), sp)


def glow_dot(im, x, y, r, col, a=1.0):
    lay = Image.new("RGBA", (int(r * 6), int(r * 6)), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    for k in range(8, 0, -1):
        d.ellipse((r * 3 - r * k / 2.2, r * 3 - r * k / 2.2, r * 3 + r * k / 2.2, r * 3 + r * k / 2.2), fill=col + (int(10 * a),))
    d.ellipse((r * 3 - r / 3, r * 3 - r / 3, r * 3 + r / 3, r * 3 + r / 3), fill=(255, 190, 170, int(255 * a)))
    im.paste(lay, (int(x - r * 3), int(y - r * 3)), lay)


def title(im, ctx, text, t, y=92):
    rich(im, text, W / 2, y, 48, ctx.acc, a=ease(prog(t, .15, .7)), track=5)
    ln = ease(prog(t, .2, .9)) * 90
    if ln > 1:
        d = ImageDraw.Draw(im)
        d.line([(W / 2 - ln, y + 44), (W / 2 + ln, y + 44)], fill=DIM, width=3)


class Ctx:
    def __init__(self, prof, idx, chap, d):
        self.acc = rgb(prof.get("accent", "#e0452b"))
        self.idx, self.chap, self.d = idx, chap, d
        self.events = []
        self.tone = prof.get("tone", 0)


# ----------------------------------------------------------------------------- scenes: each returns (depth, seed, frame(t, im))
def s_ocean(sc, ctx):
    name = sc.get("animal", "blue_whale")
    L = int(W * sc.get("len", .62))
    dr = sc.get("dir", 1)
    flip = dr < 0
    sp, meta = sprite(name, L, flip)
    dv = sprite("diver", max(int(L * 1.8 / {"blue_whale": 28, "sperm_whale": 16, "orca": 7, "shark": 5.5, "squid": 12}.get(name, 10)), 220), flip) if sc.get("diver") else None
    y0 = H * sc.get("y", .5)
    d = ctx.d
    ctx.events.append((0.1, "bubbles")) if sc.get("diver") else None

    def frame(t, im):
        e = ease(t / max(d, .1))
        x = (W - sp.width) / 2 + dr * (e - .5) * W * .1
        y = y0 - sp.height / 2 + math.sin(t * .9 + ctx.idx) * 9
        if sc.get("school"):
            for k in range(14):
                fs, _ = sprite("fish", 46 + k % 3 * 10, False)
                fx = (W * (.1 + (k * .137) % .8) + (t * (60 + k * 5)) * -dr) % (W + 200) - 100
                blit(im, fs, fx, H * (.18 + (k * .31) % .5) + math.sin(t + k) * 12, .55)
        blit(im, sp, x, y, ease(prog(t, 0, .6)))
        if sc.get("glow"):
            ex, ey = meta["eye"]
            glow_dot(im, x + ex, y + ey, 16 + 5 * math.sin(t * 3), ctx.acc, ease(prog(t, .5, 1.1)))
        if dv:
            dsp, _ = dv
            xd = W * (.12 if dr > 0 else .72) - dr * e * W * .05
            yd = H * .26 + math.sin(t * .7) * 10
            a_ = ease(prog(t, .2, .8))
            blit(im, dsp, xd, yd, a_)
            T(im, "YOU", xd + dsp.width / 2, yd + dsp.height + 26, 26, MUTED, a_, "mm", MONT, 4)
        if sc.get("label"):
            lx, ly = x + sp.width * (.5), min(y + sp.height + 64, H * .72)   # keep clear of burned-in subtitles
            a = ease(prog(t, .6, 1.1))
            animal_label(im, sc["label"], sc.get("sub", ""), lx, ly, a, ly - 34 < y + sp.height)  # plate when clamped onto the body
        if sc.get("cap"):
            rich(im, sc["cap"], W / 2, 150 if not dv else 110, 60, ctx.acc, ease(prog(t, .35, .9)), track=4)
    return sc.get("depth", .3), ctx.idx, frame


def s_depth(sc, ctx):
    to = float(sc.get("to", 1000))
    unit = sc.get("unit", "M")
    gx, y0, y1 = int(W * .74), 170, 770
    d = ctx.d
    marks = sc.get("marks", [])
    animal = sc.get("animal")
    diver, _ = sprite("diver", 230)
    dvr = diver.rotate(-90, expand=True)
    asp = sprite(animal, 560)[0] if animal else None
    ctx.events.append((0.1, "bubbles"))
    ctx.events.append((max(d * .55, .5), "ping")) if animal else None
    tmax = to * 1.12
    Y = lambda m: y0 + (y1 - y0) * m / tmax
    step = 10 ** int(math.log10(max(to / 4, 1)))
    step = step * (5 if to / step > 8 else 2 if to / step > 5 else 1)

    def frame(t, im):
        e = ease(prog(t, .25, max(d - .6, 1.0)))
        cur = to * e
        dd = ImageDraw.Draw(im, "RGBA")
        dd.line([(gx, y0), (gx, y1)], fill=DIM + (255,), width=2)
        m = 0
        while m <= tmax:
            yy = Y(m)
            dd.line([(gx - 12, yy), (gx, yy)], fill=DIM + (255,), width=2)
            T(im, f"{int(m):,} {unit}" if m else f"0 {unit}", gx + 22, yy, 28, MUTED, 1, "l", MONT, 2)
            m += step
        for mk in marks:
            a = ease(prog(cur, mk["d"] - to * .02, mk["d"] + to * .03))
            yy = Y(mk["d"])
            T(im, mk["t"], gx - 34, yy, 30, INK, a, "r", MONT, 3)
            dd.line([(gx - 28, yy), (gx - 12, yy)], fill=ctx.acc + (int(255 * a),), width=3)
        my = Y(cur)
        dd.polygon([(gx - 2, my), (gx - 24, my - 13), (gx - 24, my + 13)], fill=ctx.acc + (255,))
        blit(im, dvr, gx + 215 - dvr.width / 2, my - dvr.height / 2 + 30)   # right of the tick labels: never covers a mark label
        T(im, f"{int(cur):,}", W * .5, 300, 190, INK, 1, "r", ANTON)
        T(im, unit + (" DOWN" if to >= 100 else ""), W * .5 + 20, 330, 40, ctx.acc, 1, "l", MONT, 5)
        if asp is not None:
            a = ease(prog(t, d * .55, d * .55 + .8))
            blit(im, asp, W * .12, Y(to) - asp.height / 2 + math.sin(t) * 8, a)
            if sc.get("label"):
                T(im, sc["label"], W * .12 + asp.width / 2, Y(to) + asp.height / 2 + 40, 34, INK, a, "mm", MONT, 4)
    return .08 + .9 * min(1, to / 4000), ctx.idx, frame


def s_scale(sc, ctx):
    items = sc["items"]
    ctx.events.append((.4, "whoosh"))
    availW = W - 460
    mx = max(i["m"] for i in items)
    scl = availW / mx
    top = 210 if sc.get("title") else 130             # label sits 30 px above each sprite: clear of the title rule
    gap, minw = 96, 90

    def hgt(i, sl):
        return aspect(i["animal"]) * max(i["m"] * sl, minw)
    bottom = H * .76                                  # keep measure labels clear of the burned-in subtitles
    while top + sum(hgt(i, scl) + gap for i in items) > bottom:
        scl *= .95
    x0 = (W - max(i["m"] * scl for i in items if True)) / 2
    x0 = max(x0, 120)
    rows, y = [], top
    for k, it in enumerate(items):
        Lpx = max(int(it["m"] * scl), minw)
        sp, _ = sprite(it["animal"], Lpx)
        rows.append((it, sp, y, k))
        y += sp.height + gap
    shift = max(0, (bottom - y) / 2) * .9

    def frame(t, im):
        if sc.get("title"):
            title(im, ctx, sc["title"], t)
        dd = ImageDraw.Draw(im, "RGBA")
        for it, sp, ry, k in rows:
            a = ease(prog(t, .3 + k * .5, .85 + k * .5))
            yy = ry + shift
            blit(im, sp, x0 + (1 - a) * -40, yy, a)
            ly = yy + sp.height + 20
            ln = ease(prog(t, .5 + k * .5, 1.3 + k * .5))
            x1 = x0 + sp.width * ln
            dd.line([(x0, ly), (x1, ly)], fill=MUTED + (int(255 * a),), width=3)
            for xe in (x0, x1):
                dd.line([(xe, ly - 9), (xe, ly + 9)], fill=MUTED + (int(255 * a),), width=3)
            v = it["m"] * ln
            txt = (f"~{v:.0f} M" if it["m"] >= 10 else f"~{v:.1f} M")
            T(im, txt, x1 + 24, ly, 38, INK, a, "lm", MONT, 4)   # beside the ruler end: never runs into the next row's label
            if it.get("label"):
                T(im, it["label"], x0, yy - 30, 40, ctx.acc if it.get("hl") else MUTED, a, "l", MONT, 4)
    return .25, ctx.idx, frame


def s_bars(sc, ctx):
    its = sc["items"]
    mx = max(i["value"] for i in its)
    hl = set(sc.get("hl", []))
    dec, pre, unit = sc.get("dec", 0), sc.get("prefix", ""), sc.get("unit", "")
    bx0, bx1 = 640, 1640
    rh = min(170, 600 // len(its))
    bh = max(20, min(44, rh * .3))                     # half bar thickness, thicker when there are few bars
    top = max(230, (H - (len(its) - 1) * rh) / 2 - 10)  # few bars -> centred, not stuck at the top
    ctx.events.append((.5, "whoosh"))
    ctx.events.append((.9 + len(its) * .22, "impact")) if hl else None

    def frame(t, im):
        title(im, ctx, sc.get("title", ""), t)
        dd = ImageDraw.Draw(im, "RGBA")
        for k, it in enumerate(its):
            a = ease(prog(t, .05 + k * .15, .4 + k * .15))   # bars visible fast: no blank-looking first second
            e = ease(prog(t, .2 + k * .15, 1.1 + k * .15))
            y = top + k * rh
            T(im, it["label"].upper(), bx0 - 40, y, 42, INK if k in hl else MUTED, a, "r", MONT, 3)
            dd.rounded_rectangle((bx0, y - bh, bx1, y + bh), 8, fill=(255, 255, 255, int(14 * a)))
            wv = (bx1 - bx0) * it["value"] / mx * e
            if wv > 4:
                dd.rounded_rectangle((bx0, y - bh, bx0 + wv, y + bh), 8, fill=(ctx.acc if k in hl else (96, 138, 156)) + (int(255 * a),))
            v = it["value"] * e
            T(im, f"{pre}{v:,.{dec}f}{(' ' + unit) if unit else ''}", bx0 + wv + 24, y, 40, INK, a * min(1, e * 4), "l", MONT, 2)
    return .35, ctx.idx, frame


def land(region):
    k = tuple(region)
    if k not in _LAND:
        from . import charts
        bx0, by0, bx1, by1 = 110, 150, W - 110, 820
        sc_ = min((bx1 - bx0) / (region[2] - region[0]), (by1 - by0) / (region[3] - region[1]))
        ox = bx0 + ((bx1 - bx0) - sc_ * (region[2] - region[0])) / 2
        oy = by0 + ((by1 - by0) - sc_ * (region[3] - region[1])) / 2
        P = lambda lon, lat: (ox + (lon - region[0]) * sc_, oy + (region[3] - lat) * sc_)
        lay = Image.new("RGBA", (W * 2, H * 2), (0, 0, 0, 0))
        ld = ImageDraw.Draw(lay)
        for c in charts.countries():
            for ring in c["rings"]:
                ld.polygon([(P(x, y)[0] * 2, P(x, y)[1] * 2) for x, y in ring], fill=(28, 66, 80, 255), outline=(52, 108, 124, 255))
        _LAND[k] = (lay.reduce(2), P)
    return _LAND[k]


def s_pin(sc, ctx):
    region = sc.get("region", [-170, -58, 180, 84])
    lay, P = land(region)
    pins = sc["pins"]
    gap = .6 if len(pins) < 4 else .35
    for k in range(len(pins)):
        ctx.events.append((.5 + k * gap, "ping"))
    route = [P(lon, lat) for lon, lat in sc.get("route", [])]
    seg = [math.hypot(route[i + 1][0] - route[i][0], route[i + 1][1] - route[i][1]) for i in range(len(route) - 1)]
    mover = sprite("sailship", 110) if sc.get("mover") and route else None

    def along(f):
        L, tot = sum(seg) * f, 0
        for i, s_ in enumerate(seg):
            if tot + s_ >= L:
                u = (L - tot) / (s_ or 1)
                return route[i][0] + (route[i + 1][0] - route[i][0]) * u, route[i][1] + (route[i + 1][1] - route[i][1]) * u
            tot += s_
        return route[-1]

    def dotted(dd, a, b, frac, col, arc=0.0):
        """dotted line a -> b drawn up to frac; arc > 0 bows it upward (quadratic) so long links never run over each other."""
        L = math.hypot(b[0] - a[0], b[1] - a[1])
        cx, cy = (a[0] + b[0]) / 2, (a[1] + b[1]) / 2 - arc * L
        n = int(L * (1 + arc) * frac / 22)
        for j in range(n):
            u = j * 22 / max(L * (1 + arc), 1)
            x = (1 - u) ** 2 * a[0] + 2 * u * (1 - u) * cx + u * u * b[0]
            y = (1 - u) ** 2 * a[1] + 2 * u * (1 - u) * cy + u * u * b[1]
            dd.ellipse((x - 4, y - 4, x + 4, y + 4), fill=col)

    def frame(t, im):
        im.paste(lay, (0, 0), lay)
        if sc.get("title"):
            title(im, ctx, sc["title"], t)
        dd = ImageDraw.Draw(im, "RGBA")
        if sc.get("dots"):
            for k in range(1, len(pins)):
                f = prog(t, .5 + k * gap - gap * .9, .5 + k * gap)
                if f > 0:
                    dotted(dd, P(pins[k - 1]["lon"], pins[k - 1]["lat"]), P(pins[k]["lon"], pins[k]["lat"]), f, ctx.acc + (230,), .18 + .06 * (k % 2))
        if route:
            f = ease(prog(t, .2, max(ctx.d * .8, .8)))
            L, tot = sum(seg) * f, 0
            for i, s_ in enumerate(seg):
                if tot >= L:
                    break
                dotted(dd, route[i], route[i + 1], min(1, (L - tot) / (s_ or 1)), ctx.acc + (230,))
                tot += s_
            if mover:
                mx, my = along(f)
                sp_, mm = mover
                blit(im, sp_, mx - sp_.width / 2, my - mm["wl"] + math.sin(t * 2) * 2)
        for k, p in enumerate(pins):
            t0 = .5 + k * gap
            a = ease(prog(t, t0, t0 + .4))
            x, y = P(p["lon"], p["lat"])
            ph = (t - t0) % 1.6 / 1.6
            if t > t0:
                r = 14 + 60 * ph
                ImageDraw.Draw(im, "RGBA").ellipse((x - r, y - r, x + r, y + r), outline=ctx.acc + (int(200 * (1 - ph)),), width=3)
            r2 = 11 * (1 + .4 * (1 - a))
            ImageDraw.Draw(im, "RGBA").ellipse((x - r2, y - r2, x + r2, y + r2), fill=ctx.acc + (int(255 * a),), outline=(255, 255, 255, int(255 * a)), width=2)
            if p.get("label"):
                left = x >= W * .7 or any(0 < P(q["lon"], q["lat"])[0] - x < tw(p["label"], 36, 3) + 60 and abs(P(q["lon"], q["lat"])[1] - y) < 50
                                          for q in pins if q is not p)   # a pin close on the right -> label on the left
                if left and x < W * .7:                           # crowded on the right: centred under the pin (pans never clip it)
                    T(im, p["label"], x, y + 42, 36, INK, a, "mm", MONT, 3)
                else:
                    T(im, p["label"], x - 28 if left else x + 28, y - 4, 36, INK, a, "r" if left else "l", MONT, 3)
    return .7, ctx.idx, frame


def s_cards(sc, ctx):
    cs = sc["cards"]
    hl = sc.get("hl", -1)
    cw_, chh = 420, 560
    gap = 70
    tot = len(cs) * cw_ + (len(cs) - 1) * gap
    x0 = (W - tot) / 2
    ctx.events.append((.5, "whoosh"))

    def frame(t, im):
        if sc.get("title"):
            title(im, ctx, sc["title"], t)
        dd = ImageDraw.Draw(im, "RGBA")
        for k, c in enumerate(cs):
            a = ease(prog(t, .3 + k * .35, .8 + k * .35))
            x, y = x0 + k * (cw_ + gap), 190 + (1 - a) * 40
            on = k == hl
            dd.rounded_rectangle((x, y, x + cw_, y + chh), 18, fill=(255, 255, 255, int(14 * a)),
                                 outline=(ctx.acc if on else (60, 92, 106)) + (int(255 * a),), width=3)
            lab = (c.get("label") or "").upper()
            cy = y + chh / 2 - (20 if lab else 0) + math.sin(t * .8 + k) * 6
            if c.get("icon"):
                card_icon(im, c["icon"], x, y + (0 if lab else 30), cw_, chh - (70 if lab else 30), t, a, ctx.acc, k)
            else:
                sp, _ = sprite(c["animal"], cw_ - 90, bool(c.get("flip")))
                dx = -60 * ease(prog(t, .9 + k * .35, 2.2 + k * .35)) if c.get("move") == "back" else 0
                blit(im, sp, x + 45 + dx, cy - sp.height / 2, a)
            if lab:
                T(im, lab, x + cw_ / 2, y + chh - 72, fit(lab, 42, cw_ - 36, 4), INK, a, "mm", MONT, 4)
            T(im, f"{k + 1:02d}", x + cw_ / 2, y + chh - 30, 22, ctx.acc if on else DIM, a, "mm", MONT, 3)
    return .3, ctx.idx, frame


CARD_ICONS = ("hourglass", "pair", "count", "lamp", "ocean")


def card_icon(im, name, x, y, w, h, t, a, acc, k=0):
    """Word-free pictures for s_cards (owner 2026-12-14: no narration-echo text): each one moves.
    hourglass = sand running down; pair = two squid drifting toward each other, gold '?' between; count = squid silhouettes
    popping in on a grid, a gold '?' counter; lamp = a diver's light beam sweeping, a squid backing out of it; ocean = a vast
    dark sea under a wave line, one faint eye glow far down."""
    cx, cy = x + w / 2, y + h / 2
    dd = ImageDraw.Draw(im, "RGBA")
    A = int(255 * a)
    if name == "hourglass":
        hw, hh = 120, 170
        dd.line([(cx - hw, cy - hh), (cx + hw, cy - hh)], fill=INK + (A,), width=8)
        dd.line([(cx - hw, cy + hh), (cx + hw, cy + hh)], fill=INK + (A,), width=8)
        dd.line([(cx - hw + 14, cy - hh), (cx - 12, cy), (cx - hw + 14, cy + hh)], fill=INK + (A,), width=5)
        dd.line([(cx + hw - 14, cy - hh), (cx + 12, cy), (cx + hw - 14, cy + hh)], fill=INK + (A,), width=5)
        f = .15 + .7 * ((t * .25) % 1)                                  # share of sand already fallen
        top = (1 - f) * (hh - 20)
        wt = (hw - 24) * top / hh
        dd.polygon([(cx - wt, cy - top), (cx + wt, cy - top), (cx, cy - 6)], fill=acc + (A,))
        bot = f * (hh - 30)
        dd.polygon([(cx - (hw - 24) * bot / hh - 10, cy + hh - 4), (cx + (hw - 24) * bot / hh + 10, cy + hh - 4),
                    (cx, cy + hh - 4 - bot)], fill=acc + (A,))
        dd.line([(cx, cy - 4), (cx, cy + hh - 6 - bot)], fill=acc + (int(A * .8),), width=4)
    elif name == "pair":
        sp, _ = sprite("squid", int(w * .52))
        sp2, _ = sprite("squid", int(w * .52), True)
        g = ease(prog(t, 0, 2.5))
        blit(im, sp2, x + 6 + 40 * g - 40, cy - sp.height - 40 + math.sin(t) * 6, a)
        blit(im, sp, x + w - sp.width - 6 - 40 * g + 40, cy + 40 + math.sin(t + 1) * 6, a)
        T(im, "?", cx, cy, 120, acc, a * ease(prog(t, .6, 1.2)), "mm", ANTON)
    elif name == "count":
        sp, _ = sprite("squid", 112)
        for j in range(9):
            q = ease(prog(t, .3 + j * .18, .6 + j * .18))
            gx, gy = x + 36 + (j % 3) * 124, y + 50 + (j // 3) * 92
            blit(im, sp, gx, gy, a * q * (.5 if j != 4 else 1))
        T(im, "?", cx, y + h - 110, 150, acc, a * ease(prog(t, 1.4, 2.0)), "mm", ANTON)
    elif name == "lamp":
        dv, _ = sprite("diver", int(w * .42))
        dx, dy = x + 20, cy - dv.height / 2 - 40
        blit(im, dv, dx, dy, a)
        ang = math.radians(8 * math.sin(t * 1.3))
        ox, oy = dx + dv.width, dy + dv.height / 2
        L = w * .62
        pts = [(ox, oy)] + [(ox + L * math.cos(ang + s_), oy + L * math.sin(ang + s_)) for s_ in (-.32, .32)]
        dd.polygon(pts, fill=(236, 244, 248, int(70 * a)))
        sq, _ = sprite("squid", int(w * .38), True)
        back = ease(prog(t, .5, 2.6))
        blit(im, sq, x + w * .5 + back * 70, cy + 70 + back * 40, a * (1 - .45 * back))
    elif name == "ocean":
        wy = y + 120
        for j in range(5):                                              # deeper = darker bands
            dd.rectangle((x + 8, wy + j * (h - 140) / 5, x + w - 8, wy + (j + 1) * (h - 140) / 5),
                         fill=(30 - j * 5, 90 - j * 14, 110 - j * 16, int(200 * a)))
        pts = [(x + 8 + i * (w - 16) / 24, wy + 10 * math.sin(i * .8 + t * 2)) for i in range(25)]
        dd.line(pts, fill=INK + (A,), width=4)
        gx, gy = cx + 60 * math.sin(t * .5), y + h - 70
        glow_dot(im, gx, gy, 14 + 4 * math.sin(t * 3), acc, a * ease(prog(t, .6, 1.4)))
    else:
        raise ValueError(f"card icon {name!r} not in {CARD_ICONS}")


def s_big(sc, ctx):
    big = sc["big"]
    ctx.events.append((.6, "impact"))
    an = sc.get("animal")
    sp = sprite(an, 900)[0] if an else None

    def frame(t, im):
        if sp is not None:
            blit(im, sp, W / 2 - sp.width / 2 + math.sin(t * .5) * 20, H * .42 - sp.height / 2, .22)
        e = ease(prog(t, .2, 1.2))
        v = big * e
        s = f"{sc.get('prefix', '')}{v:,.{sc.get('dec', 0)}f}{sc.get('suffix', '')}"
        T(im, s, W / 2, 400, 230, INK, ease(prog(t, 0, .4)), "mm", ANTON)
        ln = ease(prog(t, .8, 1.4)) * 90
        ImageDraw.Draw(im).line([(W / 2 - ln, 528), (W / 2 + ln, 528)], fill=ctx.acc, width=4)
        rich(im, sc.get("caption", ""), W / 2, 580, 36, ctx.acc, ease(prog(t, .9, 1.5)), track=5, base=MUTED)
    return sc.get("depth", .5), ctx.idx, frame


def s_text(sc, ctx):
    words = []
    on = False
    for chunk in sc["text"].split("*"):
        if words and chunk and not chunk[0].isspace() and not chunk[0].isalnum():
            lead = chunk.split(" ", 1)
            words[-1] = (words[-1][0] + lead[0], words[-1][1])
            chunk = lead[1] if len(lead) > 1 else ""
        for w in chunk.split():
            words.append((w, on))
        on = not on
    sz = 150 if len(words) <= 2 else 88                    # one/two-word slam (pace_split variant) reads big
    f = font(MONT, sz)
    lines, cur, wd = [], [], 0
    for w, o in words:
        l_ = f.getlength(w.upper() + " ")
        if wd + l_ > W - 360 and cur:
            lines.append(cur); cur, wd = [], 0
        cur.append((w.upper(), o, l_)); wd += l_
    lines.append(cur)
    n = 0
    an = sc.get("animal")
    bg = sprite(an, 900, sc.get("dir", 1) < 0)[0] if an else None   # faint silhouette so text scenes are never blank
    fish = sprite("fish", 56, sc.get("dir", 1) > 0)[0]

    def frame(t, im):
        if bg is not None:
            blit(im, bg, W / 2 - bg.width / 2 + math.sin(t * .5) * 20, H * .5 - bg.height / 2, .2 * (.5 + .5 * ease(prog(t, 0, .6))))
        else:
            dr = sc.get("dir", 1)
            for j in range(10):
                fx = (W * ((j * .173 + ctx.idx * .07) % 1) - dr * t * (40 + j * 6)) % (W + 200) - 100
                blit(im, fish, fx, H * (.12 + (j * .37) % .76) + math.sin(t + j) * 10, .28)
        k = 0
        lh = sz * 124 // 88
        y = H * .42 - (len(lines) - 1) * lh / 2
        for ln in lines:
            tot = sum(w[2] for w in ln)
            x = W / 2 - tot / 2
            for w, o, l_ in ln:
                a = ease(prog(t, k * .1 - .12, .25 + k * .1))   # first word ~1/3 in on frame 0: no empty card opening a cut
                T(im, w, x, y + (1 - a) * 24, sz, ctx.acc if o else INK, a, "l", MONT)
                x += l_; k += 1
            y += lh
    return sc.get("depth", .45), ctx.idx, frame


SCENES = {"ocean": s_ocean, "depth": s_depth, "scale": s_scale, "bars": s_bars, "pin": s_pin, "cards": s_cards, "big": s_big, "text": s_text}


# ----------------------------------------------------------------------------- render
def render_scene(sc, prof, idx, chap, d, out: Path, nframes, trans=None):
    ctx = Ctx(prof, idx, chap, d)
    depth, seed, frame = SCENES[sc["kind"]](sc, ctx)
    z0, z1 = (1.0, 1.06) if idx % 2 == 0 else (1.06, 1.0)
    side = 1 if idx % 3 else -1
    cam = sc.get("cam")
    if cam in CAMS:                                           # plan camera move for the whole shot (Fable plan v2)
        z0, z1, side = CAMS[cam]
    for k, nm in enumerate(sc.get("sfx", [])[:2]):
        ctx.events.append((.02 if k == 0 else max(.4, d * .45), SFX_MAP.get(nm, "ping")))
    lead = .8 if idx == 0 and sc["kind"] in OLD_KINDS else .5 if cam in CAMS and sc["kind"] in ("ocean", "big", "cards", "scale") else 0
    toff = float(sc.get("_t0", 0))                            # close-up variant continues the wide shot's animation
    foc = sc.get("_focus")
    if foc:
        z0, z1, side = CLOSE_Z, CLOSE_Z + .06, 0
    cmd = [core.FF, "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", FPS, "-i", "-",
           "-vf", f"{prof['grade']}{core._fade(trans)},format=yuv420p", "-c:v", "libx264", "-preset", "veryfast", "-crf", "18",
           "-pix_fmt", "yuv420p", "-threads", "3", out]
    p = subprocess.Popen([str(c) for c in cmd], stdin=subprocess.PIPE, stderr=subprocess.PIPE)
    try:
        for i in range(nframes):
            t = i / FPS
            im = frame_canvas(t, depth, seed)                 # new kinds (flat_sea/enc/info/set/lab) alpha_composite onto it; tests already pass RGBA
            frame(t + toff + lead, im)                        # video opens on a full picture, not an empty fade-in frame
            e = ease(t / max(d, .1))
            zz = z0 + (z1 - z0) * e
            cw_, ch_ = W / zz, H / zz
            px = (W - cw_) * (.5 + (.1 if abs(side) < 2 else 1.0) * (side / max(abs(side), 1)) * (e - .5))
            py = (H - ch_) * .5
            if foc:
                px = min(max(foc[0] * W - cw_ / 2, 0), W - cw_)
                py = min(max(foc[1] * H - ch_ / 2, 0), H - ch_)
            fr = im.convert("RGB").resize((W, H), Image.BILINEAR, box=(px, py, px + cw_, py + ch_))
            if foc:
                overlay(fr, ctx, sc.get("_ovl") or {})
            if sc.get("pill") or sc.get("chip"):
                pill(fr, ctx, sc.get("pill", ""), sc.get("chip", ""), t)
            try:
                p.stdin.write(fr.tobytes())
            except OSError:
                break
        try:
            p.stdin.close()
        except OSError:
            pass
        err = p.stderr.read().decode()[-600:]
        p.wait()
        if p.returncode:
            raise RuntimeError(err)
    finally:
        if p.poll() is None:
            p.kill()
    return ctx.events


def scene_events(sc, prof, idx, chap, d):
    """The SFX events render_scene would return, without drawing a frame (scene setup only appends events)."""
    ctx = Ctx(prof, idx, chap, d)
    SCENES[sc["kind"]](sc, ctx)
    for k, nm in enumerate(sc.get("sfx", [])[:2]):
        ctx.events.append((.02 if k == 0 else max(.4, d * .45), SFX_MAP.get(nm, "ping")))
    return ctx.events


def _resumable(sp: Path, nf):
    """A shot file left by a crashed run is reused only if it is complete (right length) and passes shot QA."""
    if not sp.exists() or sp.stat().st_size < 10000:
        return False
    _, _, length = core.probe(str(sp))
    return bool(length) and abs(length - nf / FPS) < 1.5 / FPS and core.shot_ok(sp)


OLD_KINDS = ("ocean", "depth", "scale", "bars", "pin", "cards", "big", "text")
# z0, z1, side: side +-2 = full lateral slide (pans), +-1 = the old small drift
CAMS = {"push": (1.0, 1.10, 1), "pull": (1.10, 1.0, -1), "fly": (1.0, 1.14, 0), "pan-l": (1.07, 1.07, -2), "pan-r": (1.07, 1.07, 2)}
SFX_MAP = {"riser": "whoosh", "whoosh": "whoosh", "thud": "impact", "impact": "impact", "ping": "ping", "bubbles": "bubbles",
           "splash": "splash", "creak": "creak", "wave": "wave", "scratch": "scratch", "drip": "bubbles", "hum": "bubbles", "alarm": "bubbles",
           "rope": "creak", "tear": "scratch", "chop": "impact", "shot": "impact", "click": "ping", "page": "scratch", "flash": "ping",
           "sonar": "ping"}


def pill(im, ctx, text, chip, t):
    """Plan label (<= 4 words) as a small dark pill top-left with a gold edge; year/role chip under it. Drawn after the camera."""
    a = ease(prog(t, 0, .25))
    d = ImageDraw.Draw(im, "RGBA")
    y = 58
    if text:
        wd = tw(text, 32, 3) + 44
        d.rounded_rectangle((60, y, 60 + wd, y + 56), 28, fill=(6, 14, 20, int(200 * a)), outline=ctx.acc + (int(255 * a),), width=2)
        T(im, text, 82, y + 28, 32, INK, a, "l", MONT, 3)
        y += 70
    if chip:
        wd = tw(str(chip), 26, 3) + 34
        d.rounded_rectangle((60, y, 60 + wd, y + 42), 21, fill=ctx.acc + (int(230 * a),))
        T(im, str(chip), 77, y + 21, 26, (20, 16, 10), a, "l", MONT, 3)


def auto_scene(b):
    ws = [w.strip(".,;:!?\"'") for w in b["text"].split() if len(w) > 3]
    return {"kind": "text", "text": " ".join(ws[:4]) or b["text"][:30]}


CLOSE_Z = 1.36


def overlay(im, ctx, ov):
    """Heading of a close-up shot, drawn after the zoom at its normal place/size (a zoomed heading would be cut at the top)."""
    if ov.get("cap"):
        rich(im, ov["cap"], W / 2, 110 if ov.get("diver") else 150, 60, ctx.acc, 1.0, track=4)
    if ov.get("title"):
        title(im, ctx, ov["title"], 9.0)
    if ov.get("label"):          # a zoomed label would slide down into the burned-in subtitles (giant-squid 0:24, 7:43)
        animal_label(im, ov["label"], ov.get("sub", ""), W / 2, H * .72, 1.0, True)


def animal_label(im, label, sub, lx, ly, a, plate):
    """Name + small sub line under an ocean animal; dark plate behind it when it sits on the body (or on a close-up)."""
    if plate:
        wd = max(tw(label, 46, 5), tw(sub, 34, 2)) + 56
        ImageDraw.Draw(im, "RGBA").rounded_rectangle(
            (lx - wd / 2, ly - 36, lx + wd / 2, ly + (82 if sub else 34)), 14, fill=(6, 14, 20, int(190 * a)))
    T(im, label, lx, ly, 46, INK, a, "mm", MONT, 5)
    if sub:
        T(im, sub, lx, ly + 52, 34, MUTED, a, "mm", MONT, 2)


def close_focus(sc):
    """Centre (0..1) of a close-up for an ocean / pin scene, or None when it would not hold the subject:
    ocean -> the animal (scene y); pin -> the pins' centre, only if all pins fit well inside the close-up crop."""
    if sc.get("kind") == "ocean":
        return None if sc.get("diver") else (.5, float(sc.get("y", .5)))   # diver scale shot needs the whole frame
    if sc.get("kind") == "pin" and sc.get("pins"):
        _, P = land(sc.get("region", [-170, -58, 180, 84]))
        xs, ys = zip(*[P(p["lon"], p["lat"]) for p in sc["pins"]])
        if max(xs) - min(xs) > W / CLOSE_Z * .7 or max(ys) - min(ys) > H / CLOSE_Z * .6:
            return None
        return (round((max(xs) + min(xs)) / 2 / W, 3), round((max(ys) + min(ys)) / 2 / H, 3))
    return None


def pace_split(sc, sd, pace):
    """A one-idea card (text / big number) held longer than ~1.5x the channel pace (profile pace_max) -> 2-3 shots so the
    picture changes every <= pace s (giant-squid render: 19 text cards held 7-11 s, text = 286 of 579 s, vs pace_max 4.5).
    Variants re-stage the SAME words, never new ones: text -> its highlighted word(s) alone as a slam, then the full card
    again; big -> number + caption as a text card. Animal / depth / direction are kept so the scene still reads as one.
    Long ocean / map-pin shots (giant-squid re-render: squid and ship scenes still sat 12-17 s, Ogasawara map 12 s) ->
    wide shot + a close-up camera cut on the animal / the pins (same drawing, animation continued, no repeated sounds).
    Other moving scenes (depth, scale, bars, cards) stay whole."""
    import re
    kind = sc.get("kind")
    if sd <= pace * 1.5:
        return [sc]
    if kind in ("ocean", "pin"):
        foc = close_focus(sc)
        if not foc:
            return [sc]
        cl = {k: v for k, v in sc.items() if k not in ("cap", "title", "label", "sub")}   # heading + label re-drawn unzoomed
        cl.update(_focus=foc, _t0=round(sd / 2, 3), _var=True,
                  _ovl={"cap": sc.get("cap"), "title": sc.get("title"), "diver": bool(sc.get("diver")),
                        "label": sc.get("label"), "sub": sc.get("sub", "")})
        return [sc, cl]
    if kind not in ("text", "big"):
        return [sc]
    keep = {k: sc[k] for k in ("animal", "depth", "dir") if k in sc}
    if kind == "big":
        cap = sc.get("caption", "").strip()
        num = f"{sc.get('prefix', '')}{float(sc['big']):,.{sc.get('dec', 0)}f}{sc.get('suffix', '')}"
        return [sc, dict(keep, kind="text", text=f"*{num}* {cap}".strip(), _var=True)] if cap else [sc]
    txt = sc.get("text", "").strip()
    starred = [s.strip(" .,;:!?") for s in re.findall(r"\*([^*]+)\*", txt)]
    toks = [w.strip(".,;:!?\"'()*") for w in txt.split()]
    keys = [s for s in starred if s] or [max(toks or ["NOW"], key=len)]
    if keys[0].upper() == txt.replace("*", "").strip(" .,!?").upper():
        return [sc]                                        # the card IS one word already: nothing to re-stage
    n = min(int(math.ceil(sd / pace)), 3)
    out = [sc]
    for k in range(1, n):
        if k == 1 or len(keys) > 1:
            out.append(dict(keep, kind="text", text=f"*{keys[(k - 1) % len(keys)]}*", _var=True))
        else:
            out.append(dict(sc, _var=True))
    return out


def plan_shots(beats, timing, prof, work: Path, broll=()):
    shots, events, t = [], [], 0.0
    (work / "shots").mkdir(exist_ok=True)
    chap, since_flash = 0, 99
    pace = float(prof.get("pace_max", 4.5))
    for bi, (b, tm) in enumerate(zip(beats, timing)):
        D = tm["dur"]
        scs = b.get("scene") or auto_scene(b)
        scs = scs if isinstance(scs, list) else [scs]
        ws0 = [float(s.get("w", 1)) for s in scs]
        exp, ws = [], []
        for sc0, w0 in zip(scs, ws0):
            parts = pace_split(sc0, D * w0 / sum(ws0), pace)
            exp += parts; ws += [w0 / len(parts)] * len(parts)
        scs = exp
        mood = core.mood(b["text"])
        if bi > 0 and b.get("chapter", bi % 4 == 0):
            chap += 1
        st = t
        for si, sc in enumerate(scs):
            sd = D * ws[si] / sum(ws)
            f0, f1 = round(st * FPS), round((st + sd) * FPS)
            nf = max(f1 - f0, 2)
            trans = None
            if si == 0 and bi > 0:
                if mood == "reveal" and since_flash >= 6:
                    trans, since_flash = "flash", 0
                elif b.get("chapter", bi % 4 == 0):
                    trans = "dip"
            since_flash += 1
            sp = work / "shots" / f"f{bi:03d}_{si}.mp4"
            if sc.get("clip"):                             # real footage (owner 2026-12-14: real deep-sea clips mixed in)
                render_clip(sc, prof, nf / FPS, sp)
                evs = [(0.0, SFX_MAP.get(n, "whoosh")) for n in (sc.get("sfx") or ["whoosh"])[:1]]
            elif os.environ.get("FACTORY_RESUME") and _resumable(sp, nf):    # crash relaunch: keep finished animated shots
                evs = scene_events(sc, prof, bi * 3 + si, chap, nf / FPS)
            else:
                evs = render_scene(sc, prof, bi * 3 + si, chap, nf / FPS, sp, nf, trans)
            if not sc.get("_t0"):                          # a continued close-up must not replay the wide shot's sounds
                events += [(st + e, k) for e, k in evs]
            if trans:
                events.append((max(st - .1, 0), "whoosh"))
            shots.append((sp, nf / FPS))
            st += nf / FPS
        t = st
        t = max(t, tm["start"] + D) if abs(t - (tm["start"] + D)) < .1 else t
    credits = sorted({str(sc_.get('credit')) for b_ in beats for sc_ in (b_.get('scene') if isinstance(b_.get('scene'), list) else []) if sc_.get('clip') and sc_.get('credit')})
    return shots, credits, events


CLIP_GRADE = "eq=saturation=0.82:contrast=1.05:brightness=-0.02,colorbalance=rs=-0.06:gs=0.01:bs=0.05:rm=-0.04:bm=0.03"


def render_clip(sc, prof, d, out: Path):
    """A real clip graded to the channel look (cooler teal, softer colour, the channel vignette) so stock and the flat
    animation read as one film; no text on it (labels repeat the voice)."""
    src = str(sc["clip"])
    w, h, length = core.probe(src)
    if not w or not length:
        raise ValueError(f"flat clip unreadable: {src}")
    start = max(0.0, min(float(sc.get("start", 0)), length - d - 0.1))
    lift = float(sc.get("lift") or 0)                  # very dark sources (10-bit deep-sea footage) would grade to near-black
    pre = f"eq=gamma={lift:.2f}," if lift > 0 else ""
    gp = dict(prof, grade=f"{pre}{CLIP_GRADE},{prof['grade']}")
    core.cut_clip(src, start, d, out, gp, None, w / h)
    if not core.shot_ok(out):
        raise ValueError(f"flat clip failed shot QA: {src}")


def sfx_bank(sr):
    import numpy as np
    rng = np.random.default_rng(23)
    n = int(1.6 * sr)
    tt = np.arange(n) / sr
    ping = np.sin(2 * np.pi * 1180 * tt) * np.exp(-tt * 5.5)                     # sonar ping + soft echo
    echo = np.zeros(n, np.float32)
    k = int(.45 * sr)
    echo[k:] = ping[:n - k] * .3
    ping = (.28 * (ping + echo) / 1.0).astype(np.float32)
    m = int(.9 * sr)
    t2 = np.arange(m) / sr
    b = np.zeros(m, np.float32)
    for st in (0, .12, .27, .4, .6):                                              # rising bubbles
        i0 = int(st * sr)
        ln = int(.09 * sr)
        tb = np.arange(ln) / sr
        if i0 + ln <= m:
            b[i0:i0 + ln] += np.sin(2 * np.pi * (420 + 2600 * tb + rng.uniform(0, 300)) * tb) * np.exp(-tb * 45) * .12
    def nz(n_, k=1.0):
        return rng.standard_normal(n_).astype(np.float32) * k

    def lp(x, a):
        y, s_ = np.empty_like(x), 0.0
        for i in range(len(x)):
            s_ += a * (x[i] - s_); y[i] = s_
        return y
    n2 = int(1.1 * sr)
    t3 = np.arange(n2) / sr
    splash = lp(nz(n2), .35) * (np.exp(-t3 * 6) * np.minimum(1, t3 * 60))      # water splash: filtered noise burst
    splash = (.5 * splash / (np.abs(splash).max() + 1e-6)).astype(np.float32)
    n3 = int(1.2 * sr)
    t4 = np.arange(n3) / sr
    creak = np.sin(2 * np.pi * (110 + 30 * np.sin(2 * np.pi * 3 * t4)) * t4) * (np.sign(np.sin(2 * np.pi * 23 * t4)) * .5 + .5)
    creak = lp(creak.astype(np.float32), .2) * np.sin(np.pi * t4 / 1.2) ** 2              # wooden hull creak
    creak = (.35 * creak / (np.abs(creak).max() + 1e-6)).astype(np.float32)
    n4 = int(1.6 * sr)
    t5 = np.arange(n4) / sr
    wave = lp(nz(n4), .08) * np.sin(np.pi * t5 / 1.6) ** 2                                  # soft wave wash
    wave = (.4 * wave / (np.abs(wave).max() + 1e-6)).astype(np.float32)
    n5 = int(.5 * sr)
    sc_ = nz(n5) * (np.abs(np.sin(2 * np.pi * 9 * np.arange(n5) / sr)) ** 6)
    scratch = (.18 * sc_ / (np.abs(sc_).max() + 1e-6)).astype(np.float32)                    # quill / paper scratch
    return {"ping": ping, "bubbles": b, "splash": splash, "creak": creak, "wave": wave, "scratch": scratch}


from . import flat_kinds  # noqa: E402,F401  (registers stage / encounter / anatomy / cam_drop)
