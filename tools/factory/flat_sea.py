"""Abyss Archive engine batch 3 (director 2026-12-16, plan factory/plans/abyssarchive/giant-squid.yaml): open-water encounter
moves + the `glow` scene kind. Same look as flat_kinds (channel water, flat red squid, suckers, cyan plankton light).

  encounter action face  {depth, glow, types: [xray | eye_open | shimmer]}   front view of the squid: turns to camera + ring brain
                         (xray), close-up eyes opening wide (eye_open), face to face through a sub porthole, silver/gold (shimmer)
  encounter action fight {actors: [whale, squid], types: [silhouette, flashes]}  squid arms on a sperm whale's head, round sucker
                         scars left behind as the arms drag; silhouette = both dark, lit only by plankton flashes
  encounter action shy   {light_from: left|top, glow}                        the squid backs out of a lamp cone into the dark
  glow {actor: sperm_whale, trail, pov, flashes, what: alarm}               diving whale + glowing wake; squid's-eye POV that
                         focuses on a far trail; jellyfish burglar alarm + lunging silhouette; far red light + a giant eye opening
"""
import math
import random

from PIL import Image, ImageDraw, ImageFilter

from . import flat as F
from . import flat_kinds as K
from .tech import ease, prog

W, H = F.W, F.H
CYAN = (120, 235, 214)
SILVER, GOLDS = (214, 222, 228), (240, 196, 98)
DARK = (6, 12, 18)
_C = {}


def _veil(im, a, col=(2, 8, 14)):
    if a > 0:
        ImageDraw.Draw(im, "RGBA").rectangle((0, 0, W, H), fill=col + (int(a),))


def _pool(cx, cy, r, col, a):
    """cached soft light pool (keeps dark deep-sea frames above the QA brightness gate without a flat grey wash)."""
    k = ("pool", int(cx), int(cy), int(r), col, a)
    if k not in _C:
        im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        for i in range(24, 0, -1):
            rr = r * i / 24
            d.ellipse((cx - rr, cy - rr * .8, cx + rr, cy + rr * .8), fill=col + (int(a * (1 - i / 24) ** .7),))
        _C[k] = im.filter(ImageFilter.GaussianBlur(40))
    return _C[k]


def soft_glow(im, x, y, r, col, a=1.0):
    """soft round glow (cached blurred disc) - flat.glow_dot leaves a visible square at big radii."""
    if a <= .01:
        return
    r = max(int(r), 2)
    k = ("glow", r, col)
    if k not in _C:
        g = Image.new("RGBA", (r * 6, r * 6), col + (0,))
        m = Image.new("L", g.size, 0)
        ImageDraw.Draw(m).ellipse((r * 1.6, r * 1.6, r * 4.4, r * 4.4), fill=150)
        ImageDraw.Draw(m).ellipse((r * 2.5, r * 2.5, r * 3.5, r * 3.5), fill=255)
        g.putalpha(m.filter(ImageFilter.GaussianBlur(r * .7)))
        _C[k] = g
    F.blit(im, _C[k], x - r * 3, y - r * 3, min(a, 1.0))


def _sil(sp, col=DARK):
    out = Image.new("RGBA", sp.size, col + (255,))
    out.putalpha(sp.getchannel("A"))
    return out


def _rim(sp, col, blur=10):
    """soft glow outline of a sprite, cached per sprite (only call with long-lived sprites)."""
    k = ("rim", id(sp), sp.size, col, blur)
    if k not in _C:
        g = Image.new("RGBA", (sp.width + 4 * blur, sp.height + 4 * blur), col + (0,))
        a = Image.new("L", g.size, 0)
        a.paste(sp.getchannel("A"), (2 * blur, 2 * blur))
        g.putalpha(a.filter(ImageFilter.MaxFilter(5)).filter(ImageFilter.GaussianBlur(blur)))
        _C[k] = g
    return _C[k], 2 * blur


def _flashes(pen, t, n, box, seed, col=CYAN, rate=1.0):
    """plankton flashes: each dot pops bright then fades, on its own phase (never all at once)."""
    x0, y0, x1, y1 = box
    for j in range(n):
        h1 = (j * 7919 + seed * 104729) % 10007
        per = 1.6 + (h1 % 13) * .11
        ph = ((t * rate + h1 * .013) % per) / per
        b = math.exp(-ph * 6)
        x = x0 + (h1 * 13 % 997) / 997 * (x1 - x0)
        y = y0 + (h1 * 7 % 991) / 991 * (y1 - y0)
        if b > .05:
            pen.ell(x, y, 10 + 16 * b, fill=col + (int(46 * b),))
            pen.ell(x, y, 2.5 + 3 * b, fill=col + (int(255 * b),))


# ----------------------------------------------------------------------------- the squid seen from the front
def front_squid(im, cx, cy, s, t, spread=1.0, eye=1.0, ring=0.0, shimmer=0.0, glow=0.0, eye_r=1.0, a=1.0):
    """head + two eyes facing camera, mantle receding up behind, 8 arms + 2 feeding tentacles fanning down (spread 0..1)."""
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    pen = K.Pen(lay)
    sw = math.sin(t * .7) * 8 * s
    tip = (cx + sw, cy - 390 * s)
    fin_y = cy - 330 * s
    pen.poly([(tip[0], tip[1] - 30 * s), (cx + sw * .8 - 170 * s, fin_y), (cx + sw * .6, fin_y + 70 * s),
              (cx + sw * .8 + 170 * s, fin_y)], K.SQD)                                     # fins (far, darker)
    side = [(cx + sw * u + 108 * s * (1 - u ** 1.7) ** .55, cy - 40 * s - u * 350 * s) for u in [i / 16 for i in range(17)]]
    pen.poly(side + [(2 * (cx + sw * u) - x, y) for (x, y), u in zip(side[::-1], [i / 16 for i in range(16, -1, -1)])],
             (160, 46, 48))                                                                # mantle
    pen.line([(cx, cy - 60 * s), (cx + sw, cy - 360 * s)], (138, 36, 40), 6 * s)
    for k_ in (-1, 1):                                                                     # feeding tentacles (behind the arms)
        ang = math.radians(90 + k_ * (30 + 46 * spread))
        L = 560 * s
        b0 = (cx + k_ * 30 * s, cy + 60 * s)
        end = (b0[0] + math.cos(ang) * L + 30 * s * math.sin(t * 1.3 + k_), b0[1] + math.sin(ang) * L)
        mid = (b0[0] + math.cos(ang) * L * .5 + 50 * s * math.sin(t * 1.1 + k_), b0[1] + math.sin(ang) * L * .5)
        pts = K.cubic(b0, mid, (end[0] - 30 * s * k_, end[1] - 60 * s), end, 26)
        K.tentacle(pen, pts, 14 * s, 7 * s, col=K.SQD, suck=False)
        pen.ell(end[0], end[1], 22 * s, 13 * s, fill=K.SQD)
    order = sorted(range(8), key=lambda i: -abs(i - 3.5))
    for i in order:                                                                         # 8 arms, outer ones first
        u = (i - 3.5) / 3.5
        ang = math.radians(90 + u * (14 + 58 * spread))
        L = (300 - 40 * abs(u)) * s
        b0 = (cx + u * 70 * s, cy + 52 * s)
        wob = 28 * s * math.sin(t * 1.6 + i * .9)
        p1 = (b0[0] + math.cos(ang) * L * .35, b0[1] + math.sin(ang) * L * .35)
        p2 = (b0[0] + math.cos(ang) * L * .7 - math.sin(ang) * wob, b0[1] + math.sin(ang) * L * .7 + math.cos(ang) * wob)
        p3 = (b0[0] + math.cos(ang) * L + math.sin(ang) * wob * .6, b0[1] + math.sin(ang) * L)
        K.tentacle(pen, K.cubic(b0, p1, p2, p3, 22), 36 * s, 8 * s, side=1 if u < 0 else -1)
    pen.ell(cx, cy, 132 * s, 100 * s, fill=K.SQ)                                           # head
    pen.ell(cx, cy + 58 * s, 46 * s, 20 * s, fill=K.SQD)                                   # arm crown
    pen.ell(cx, cy + 60 * s, 14 * s * (.4 + .6 * spread), fill=(36, 20, 18))              # beak opening
    if ring > 0:                                                                            # x-ray: the brain ring + the throat through it
        pen.ell(cx, cy - 18 * s, 92 * s, 64 * s, fill=(30, 10, 16, int(150 * ring)))
        rc, rx, ry = (cx, cy - 18 * s), 54 * s, 22 * s
        arc = lambda a0, a1: [(rc[0] + rx * math.cos(math.radians(v)), rc[1] + ry * math.sin(math.radians(v))) for v in range(a0, a1 + 1, 6)]
        pulse = .75 + .25 * math.sin(t * 5)
        pen.line(arc(180, 360), K.GOLD + (int(230 * ring * pulse),), 17 * s)
        pen.line([(cx, cy + 56 * s), (cx, cy - 120 * s)], (150, 214, 236, int(235 * ring)), 15 * s)
        pen.line(arc(0, 180), K.GOLD + (int(255 * ring * pulse),), 17 * s)
    pen.flush()
    if shimmer > 0:                                                                         # silver + gold light ripples down the skin
        from PIL import ImageChops
        sh = _sheen()
        off = int((t * 300) % 720)
        crop = sh.crop((0, off, W, off + H))
        crop.putalpha(ImageChops.multiply(crop.getchannel("A"), lay.getchannel("A")).point(lambda v: int(v * shimmer)))
        lay.alpha_composite(crop)
    if ring > .05:
        soft_glow(lay, cx, cy - 18 * s, 34 * s, K.GOLD, .55 * ring)
    R = 40 * s * eye_r
    eyes = [(cx + k_ * 88 * s, cy - 12 * s) for k_ in (-1, 1)]
    if glow > 0:                                                                            # halo on the skin round each eye
        for ex, ey in eyes:
            soft_glow(lay, ex, ey, 30 * s * eye_r, (150, 214, 236), glow)
    pen = K.Pen(lay)
    for ex, ey in eyes:
        op = max(eye, .06)
        pen.ell(ex, ey, R * 1.12, R * 1.12 * max(op, .2), fill=K.SQD)                       # lid
        pen.ell(ex, ey, R, R * op, fill=SILVER)
        pen.ell(ex, ey, R * .68 * (.8 + .2 * eye), R * .68 * op, fill=(10, 12, 16))
        if op > .3:
            pen.ell(ex - R * .25, ey - R * .25 * op, R * .14, fill=(255, 255, 255))
    pen.flush()
    F.blit(im, lay, 0, 0, a)
    return eyes


def _sheen():
    """tall strip of soft gold and silver bands (period 360 px), tiled twice so a moving crop always fits."""
    if "sheen" not in _C:
        im = Image.new("RGBA", (W, H + 720), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        for y in range(H + 720):
            ph = (y % 360) / 360
            g = math.exp(-((ph - .25) / .07) ** 2)
            sv = math.exp(-((ph - .7) / .09) ** 2)
            col = GOLDS if g >= sv else SILVER
            d.line([(0, y), (W, y)], fill=col + (int(170 * max(g, sv)),))
        _C["sheen"] = im
    return _C["sheen"]


def _layer_squash(lay, sx, cx):
    if sx >= .995:
        return lay
    bb = lay.getbbox()
    if not bb:
        return lay
    part = lay.crop(bb)
    nw = max(int(part.width * sx), 2)
    out = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    out.paste(part.resize((nw, part.height), Image.BILINEAR), (int(cx - (cx - bb[0]) * sx), bb[1]))
    return out


def enc_face(sc, ctx):
    d = ctx.d
    types = set(sc.get("types") or ())
    glow = bool(sc.get("glow"))
    ev = ctx.events
    if "eye_open" in types:
        ev.append((d * .3, "whoosh"))
    elif "shimmer" in types:
        ev.append((.1, "bubbles"))
    else:
        ev.append((d * .2, "whoosh"))
        ev.append((d * .55, "ping"))

    def frame(t, im):
        if "eye_open" in types:                                       # close on the face: the eyes open wide and glow
            im.alpha_composite(_pool(W / 2, H * .42, 760, (60, 140, 160), 70))
            o = ease(prog(t, d * .22, d * .62))
            front_squid(im, W / 2, H * .44, 2.1 + .12 * prog(t, 0, d), t, spread=.6, eye=.12 + .88 * o, eye_r=1.25,
                        glow=(.3 + .7 * o) if glow else 0)
            return
        if "shimmer" in types:                                        # face to face through the sub's porthole
            im.alpha_composite(_pool(W / 2, H * .5, 820, (120, 150, 120), 77))
            cx = W / 2 + 60 * math.sin(t * .5)
            front_squid(im, cx, H * .48 + 10 * math.sin(t * .8), 1.05, t, spread=.75 + .2 * math.sin(t * .9),
                        eye=1.0, shimmer=ease(prog(t, .2, 1.2)), glow=.5 if glow else 0)
            im.alpha_composite(_porthole())
            return
        turn = ease(prog(t, d * .1, d * .5))                          # xray: side-on squid turns to face us, arms open, ring glows
        im.alpha_composite(_pool(W / 2, H * .45, 700, (70, 130, 150), 66))
        if turn < 1:
            sq = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            K._squid_draw(sq, W * .62, 1.0, W / 2, H * .45, .9)
            F.blit(im, _layer_squash(sq, max(1 - turn, .05), W / 2), 0, 0, 1 - turn)
        if turn > 0:
            lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            front_squid(lay, W / 2, H * .5, 1.02, t, spread=ease(prog(t, d * .35, d * .8)), eye=1.0,
                        ring=ease(prog(t, d * .5, d * .75)), glow=.45 if glow else 0)
            F.blit(im, _layer_squash(lay, .25 + .75 * turn, W / 2), 0, 0, turn)
    return sc.get("depth", .65), ctx.idx, frame


def _porthole():
    if "port" not in _C:
        im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        m = Image.new("L", (W, H), 255)
        ImageDraw.Draw(m).ellipse((W / 2 - 600, H / 2 - 600, W / 2 + 600, H / 2 + 600), fill=0)
        dark = Image.new("RGBA", (W, H), (10, 16, 20, 255))
        im.paste(dark, (0, 0), m.filter(ImageFilter.GaussianBlur(6)))
        d = ImageDraw.Draw(im, "RGBA")
        d.ellipse((W / 2 - 620, H / 2 - 620, W / 2 + 620, H / 2 + 620), outline=(92, 104, 108, 255), width=34)
        d.ellipse((W / 2 - 600, H / 2 - 600, W / 2 + 600, H / 2 + 600), outline=(150, 160, 160, 255), width=6)
        for k in range(12):
            a = k * math.pi / 6
            x, y = W / 2 + 620 * math.cos(a), H / 2 + 620 * math.sin(a)
            d.ellipse((x - 11, y - 11, x + 11, y + 11), fill=(168, 176, 176, 255))
        d.arc((W / 2 - 560, H / 2 - 560, W / 2 + 560, H / 2 + 560), 200, 250, fill=(230, 240, 244, 70), width=14)   # glass glint
        _C["port"] = im
    return _C["port"]


# ----------------------------------------------------------------------------- fight: squid vs sperm whale
def _rot(sp, ang, key, step=.5):
    """sprite rotated by ang (quantised, cached) - big sprites are too slow to rotate every frame."""
    q = round(ang / step) * step
    k = ("rot", key, q)
    if k not in _C:
        _C[k] = sp.rotate(q, resample=Image.BICUBIC, expand=True) if abs(q) > .01 else sp
    return _C[k], q


def enc_fight(sc, ctx):
    d = ctx.d
    types = set(sc.get("types") or ())
    silh = "silhouette" in types
    L = int(W * .98)
    whale, wm = F.sprite("sperm_whale", L)
    sq_sp, _ = F.sprite("squid", int(W * .52))
    wkey, skey = ("whale", L, silh), ("sq", sq_sp.size, silh)
    if silh:
        whale, sq_sp = _sil(whale), _sil(sq_sp)
    # arms: (u0 along the head, v across, drag direction); each leaves a row of round scars where its tip has slid
    arms = [(.05, -.7, 1), (.13, -.85, 1), (.2, -.3, -1), (.09, .1, 1)]
    drag = .11
    ev = ctx.events
    ev.append((d * .2, "creak"))
    ev.append((d * .55, "impact"))

    def frame(t, im):
        if silh:
            im.alpha_composite(_pool(W * .42, H * .48, 980, (52, 140, 150), 165))
            im.alpha_composite(_pool(W * .6, H * .85, 520, (60, 150, 160), 120))
        ang = 3.5 * math.sin(t * 1.7) + (-3 if silh else 0)
        sp, q = _rot(whale, ang, wkey)
        wx, wy = W * .05 + 26 * math.sin(t * .9), H * .44 + 12 * math.sin(t * 1.3)
        ox, oy = wx - (sp.width - whale.width) / 2, wy - wm["fy"] - (sp.height - whale.height) / 2
        r = math.radians(q)

        def WP(u, v):                                   # whale point: u along the body (0 = snout), v across (-1 top, +1 belly)
            px, py = whale.width * (.02 + u), wm["fy"] + v * whale.height * .3
            dx, dy = px - whale.width / 2, py - whale.height / 2
            return (ox + sp.width / 2 + dx * math.cos(r) + dy * math.sin(r), oy + sp.height / 2 - dx * math.sin(r) + dy * math.cos(r))
        fl = .3 + max(0.0, math.sin(t * 2.3)) ** 6 + .6 * max(0.0, math.sin(t * 3.7 + 1)) ** 8 if silh else 0   # faint rim always
        if fl > .05:                                    # plankton flashes catch the outlines
            rim, pad = _rim(whale, CYAN, 12)
            rr, _ = _rot(rim, ang, ("wrim", L))
            F.blit(im, rr, ox + sp.width / 2 - rr.width / 2, oy + sp.height / 2 - rr.height / 2, min(fl, 1) * .9)
        F.blit(im, sp, ox, oy)
        pr = prog(t, d * .12, d)
        pen = K.Pen(im)
        if not silh:
            for u0, v, dr in arms:                      # round sucker scars left behind as the arm tips drag across the skin
                for f in (.12, .34, .56, .78, 1.0):
                    q_ = prog(pr, f - .12, f)
                    if q_ > 0:
                        x, y = WP(u0 + dr * drag * f, v)
                        rr_ = 22 * ease(q_)
                        pen.ell(x, y, rr_, outline=(236, 222, 212, int(235 * q_)), width=5)
                        pen.ell(x, y, rr_ * .42, fill=(214, 190, 180, int(220 * q_)))
        pen.flush()
        sang = 16 + 5 * math.sin(t * 2)
        ss, _ = _rot(sq_sp, sang, skey, 1)
        sx, sy = W * .62 + 22 * math.sin(t * 2.1), H * .8 + 16 * math.sin(t * 1.6)
        if fl > .05:
            srim, spad = _rim(sq_sp, CYAN, 10)
            sr, _ = _rot(srim, sang, ("srim", sq_sp.size), 1)
            F.blit(im, sr, sx - sr.width / 2, sy - sr.height / 2, min(fl, 1) * .9)
        F.blit(im, ss, sx - ss.width / 2, sy - ss.height / 2)
        rs = math.radians(sang)
        hx, hy = -.12 * sq_sp.width, 0                  # arm crown, rotated with the body
        base = (sx + hx * math.cos(rs) + hy * math.sin(rs), sy - hx * math.sin(rs) + hy * math.cos(rs))
        pen = K.Pen(im)
        g = ease(prog(t, 0, d * .3))
        col = DARK if silh else K.SQ
        for k, (u0, v, dr) in enumerate(arms):
            tip = WP(u0 + dr * drag * pr, v + .06 * math.sin(t * 3 + k))
            c1 = (base[0] - 120 - 50 * k, base[1] - 60 - 30 * k)
            c2 = (tip[0] + 60, tip[1] + 140 + 40 * k)
            pts = K.grow(K.cubic(base, c1, c2, tip, 30), g)
            if silh:                                    # cyan edge so the dark arms read against the dark whale
                K.tentacle(pen, pts, 38, 18, col=CYAN + (int(110 * min(fl, 1)),), suck=False)
            K.tentacle(pen, pts, 30, 12, col=col, suck=not silh, side=1)
            if g > .95:
                pen.ell(tip[0], tip[1], 16, fill=col)   # the club gripping the skin
        if silh:
            _flashes(pen, t, 90, (W * .1, H * .1, W * .9, H * .95), ctx.idx, rate=1.4)
            _flashes(pen, t, 40, (base[0] - 300, base[1] - 380, base[0] + 200, base[1] + 80), ctx.idx + 3, rate=2.2)
        pen.flush()
        if not silh and t > d * .4:                    # stirred water where they thrash
            pen = K.Pen(im)
            for j in range(18):
                ph = (t * .8 + j * .07) % 1
                pen.ell(W * .4 + (j - 9) * 26 + math.sin(j * 3) * 30, H * .62 - ph * 300, 4 + j % 3,
                        outline=(190, 225, 235, int(160 * (1 - ph))), width=2)
            pen.flush()
    return sc.get("depth", .75), ctx.idx, frame


# ----------------------------------------------------------------------------- shy: backs out of our light into the dark
def enc_shy(sc, ctx):
    d = ctx.d
    top = sc.get("light_from") == "top"
    ctx.events.append((d * .3, "bubbles"))
    ctx.events.append((.05, "ping"))

    def frame(t, im):
        if top:
            lx, ly, ang = W * .2, -40.0, 52.0
        else:
            lx, ly, ang = W * .02, H * .44, 4.0
        K._paste_cone(im, "white", lx, ly, ang, 1.0, True)
        go = ease(prog(t, d * .22, d)) * float(sc.get("go_max", 1))   # go_max < 1: cut while it is still half in the light
        if top:
            cx0, cy0, cx1, cy1 = W * .44, H * .56, W * 1.02, H * .98
        else:
            cx0, cy0, cx1, cy1 = W * .48, H * .5, W * 1.05, H * .44
        cx, cy = cx0 + (cx1 - cx0) * go, cy0 + (cy1 - cy0) * go + 8 * math.sin(t * 1.2)
        k = 1.0 - .35 * go
        lit = max(.08, 1 - 1.15 * go)
        rot = -22 * go if top else 0
        K._squid_draw(im, W * .5, k, cx, cy, lit, 1.0, False, rot)
        if go > .02:                                     # little jet bubbles from the arms as it pushes off backwards
            pen = K.Pen(im)
            for j in range(10):
                ph = (t * 1.1 + j * .1) % 1
                bx = cx - W * .25 * k - 40 - ph * 120
                pen.ell(bx + math.sin(j * 2) * 30, cy + (j - 5) * 8 - ph * 60, 3 + j % 3, outline=(200, 230, 240, int(170 * (1 - ph))), width=2)
            pen.flush()
        dark = _right_dark(top)
        F.blit(im, dark, 0, 0, .35 + .5 * go)
        if sc.get("glow", True) and go > .3:
            sp, meta = F.sprite("squid", int(W * .5 * k))
            ex = cx - sp.width / 2 + meta["eye"][0]
            ey = cy - sp.height / 2 + meta["eye"][1]
            if rot:
                r = math.radians(rot)
                dx, dy = ex - cx, ey - cy
                ex, ey = cx + dx * math.cos(r) + dy * math.sin(r), cy - dx * math.sin(r) + dy * math.cos(r)
            soft_glow(im, ex, ey, 11, (150, 214, 236), min(1, (go - .3) * 2.5))
    return sc.get("depth", .7), ctx.idx, frame


def _right_dark(top):
    k = ("rdark", top)
    if k not in _C:
        g = Image.linear_gradient("L").resize((H, W)).rotate(90, expand=True)     # 255 at the right edge
        if top:
            g2 = Image.linear_gradient("L").resize((W, H))                       # + the bottom
            from PIL import ImageChops
            g = ImageChops.lighter(g, g2)
        g = g.point(lambda v: int(max(0, v - 90) * 1.45))
        im = Image.new("RGBA", (W, H), (2, 6, 10, 255))
        im.putalpha(g.resize((W, H)))
        _C[k] = im
    return _C[k]


# ----------------------------------------------------------------------------- glow scenes
def s_glow(sc, ctx):
    what = sc.get("what") or ("pov" if sc.get("pov") else "trail" if sc.get("actor") else "far_light")
    d = ctx.d
    ev = ctx.events
    rnd = random.Random(ctx.idx * 11 + 7)
    n = int(sc.get("flashes", 50))
    if what in ("trail", "pov"):
        pov = what == "pov"
        Lw = int(W * (.26 if pov else .46))
        wh, wmeta = F.sprite("sperm_whale", Lw, True)                  # head on the right
        wr = wh.rotate(-30, resample=Image.BICUBIC, expand=True)        # nose down: diving
        wd = _sil(wr, (16, 24, 28)) if pov else wr
        p0, p1 = ((W * .3, H * .12), (W * .62, H * .6)) if pov else ((W * -.12, H * -.1), (W * .78, H * .86))
        dl = math.hypot(p1[0] - p0[0], p1[1] - p0[1])
        dv = ((p1[0] - p0[0]) / dl, (p1[1] - p0[1]) / dl)
        trail = [(rnd.uniform(-1, 1), rnd.uniform(-1, 1), rnd.uniform(0, 1) ** .8) for _ in range(260)]
        sc_ = .8 if pov else 1.0
        ev.append((.1, "whoosh"))
        if pov:
            ev.append((d * .6, "ping"))

        def path(u):
            return p0[0] + (p1[0] - p0[0]) * u, p0[1] + (p1[1] - p0[1]) * u

        def frame(t, im):
            u = .42 + .5 * ease(prog(t, 0, d))
            tx, ty = path(u)                             # the tail; the wake streams out behind it
            lay = Image.new("RGBA", (W, H), (0, 0, 0, 0)) if pov else im
            lay.alpha_composite(_pool(W * .5, H * .45, 780 if pov else 1000, (44, 120, 132), 205 if pov else 120))
            pen = K.Pen(lay)
            for a_, b_, ph in trail:                     # plankton set alight along the dive line, fading with age
                age = ph
                uu = u - .02 - age * .42
                if uu < -.2:
                    continue
                x, y = path(uu)
                spread = (24 + 150 * age) * sc_
                x += a_ * spread - dv[1] * b_ * spread * .4
                y += b_ * spread * .4 + dv[0] * a_ * spread * .2
                tw = .6 + .4 * math.sin(t * 7 + ph * 40)
                br = (1 - age) ** .7 * tw
                pen.ell(x, y, (16 + 12 * age) * sc_ + 2, fill=CYAN + (int(70 * br),))
                pen.ell(x, y, (4 + 2.5 * (1 - age)) * sc_ + 1, fill=CYAN + (int(255 * br),))
            if not pov:
                _flashes(pen, t, n // 3, (0, 0, W, H), ctx.idx, rate=.7)
            pen.flush()
            cxw, cyw = tx + dv[0] * Lw * .5, ty + dv[1] * Lw * .5
            F.blit(lay, wd, cxw - wd.width / 2, cyw - wd.height / 2)
            if not pov:
                return
            focus = ease(prog(t, d * .1, d * .65))
            blur = 18 * (1 - focus)
            if blur > .6:
                lay = lay.filter(ImageFilter.GaussianBlur(blur))
            im.alpha_composite(lay)
            if focus > .9:                               # the eye locks on: a soft ring tightens round the glowing trail
                q = prog(t, d * .65, d * .65 + .5)
                rr = 230 - 70 * ease(q)
                mx, my = path(u - .18)
                pen = K.Pen(im)
                pen.ell(mx, my, rr, rr * .75, outline=(170, 226, 240, int(220 * (1 - .3 * q))), width=5)
                pen.flush()
            im.alpha_composite(_eye_vignette())
        return (.8 if pov else .85), ctx.idx, frame

    if what == "alarm":
        fish, fm = F.sprite("fish", int(W * .1), True)
        hunter = _sil(F.sprite("squid", int(W * .9))[0])
        hrim, hpad = _rim(F.sprite("squid", int(W * .9))[0], K.LURE, 12)
        ev.append((.1, "ping"))
        hit = d * .55
        ev.append((hit, "impact"))
        ev.append((d * .3, "whoosh"))
        jx, jy = W * .38, H * .5

        def frame(t, im):
            im.alpha_composite(_pool(jx, jy, 640, (60, 140, 190), 240))
            pen = K.Pen(im)
            rings = 3
            for r_ in range(rings):                     # alarm rings radiating out from the jelly
                ph = (t * .9 + r_ / rings) % 1
                pen.ell(jx, jy, 80 + ph * 520, outline=K.LURE + (int(150 * (1 - ph)),), width=4)
            pen.flush()
            pen = K.Pen(im)
            K._lure(pen, jx, jy, t * 1.6, .7 + .3 * abs(math.sin(t * 8)))
            pen.flush()
            gone = prog(t, hit, hit + .3)
            if gone < 1:                                 # the small attacker nibbling at the jelly, lit by its flashes
                fx = jx - 150 + 16 * math.sin(t * 9) + (1 - ease(prog(t, 0, .5))) * -140
                F.blit(im, fish, fx - fish.width / 2, jy - 40 - fish.height / 2, 1 - gone)
            lunge = ease(prog(t, d * .3, hit))
            if lunge > 0:
                sx = W * 1.3 + (jx + W * .3 - W * 1.3) * lunge
                if t > hit:
                    sx += 10 * math.sin(t * 25) * math.exp(-(t - hit) * 3)
                hy = jy - 20 - hunter.height / 2
                F.blit(im, hrim, sx - hunter.width / 2 - hpad, hy - hpad, .55 + .45 * abs(math.sin(t * 8)))   # lit by the alarm
                F.blit(im, hunter, sx - hunter.width / 2, hy)
            if t > hit:
                pen = K.Pen(im)
                q = prog(t, hit, hit + .6)
                for j in range(14):
                    a_ = j * math.pi / 7
                    pen.ell(jx - 150 + math.cos(a_) * 120 * q, jy - 40 + math.sin(a_) * 80 * q, 4, fill=K.LURE + (int(220 * (1 - q)),))
                pen.flush()
        return .85, ctx.idx, frame

    # far_light: dark water, one red light far off, plankton flashes, a giant eye opens briefly
    ev.append((d * .35, "ping"))
    ex, ey = W * .7, H * .46

    def frame(t, im):
        im.alpha_composite(_pool(W * .5, H * .5, 900, (40, 96, 112), 200))
        pen = K.Pen(im)
        _flashes(pen, t, n, (0, H * .05, W, H * .95), ctx.idx, rate=.8)
        rl = (W * .2 + 6 * math.sin(t * .6), H * .38 + 4 * math.sin(t * .9))
        pen.line([(rl[0], 0), (rl[0], rl[1] - 18)], (120, 130, 132, 120), 2)
        pen.ell(rl[0], rl[1], 60, fill=(236, 52, 44, 40))
        pen.flush()
        soft_glow(im, rl[0], rl[1], 14, (236, 80, 70), .9 + .1 * math.sin(t * 3))
        o = min(1.0, 1.7 * math.sin(math.pi * prog(t, d * .18, d * .96))) ** .6    # opens, holds, closes again
        if o > .01:
            R = 150
            soft_glow(im, ex, ey, 70, (150, 214, 236), .55 * o)
            pen = K.Pen(im)
            pen.ell(ex, ey, R * 2.3, R * 1.5, fill=K.SQD + (int(90 * o),))
            pen.ell(ex, ey, R * 1.1, R * 1.1 * o, fill=K.SQD)
            pen.ell(ex, ey, R, R * o, fill=SILVER)
            pen.ell(ex, ey, R * .66, R * .66 * o, fill=(8, 10, 14))
            if o > .4:
                pen.ell(ex - R * .3, ey - R * .3 * o, R * .12, fill=(255, 255, 255, int(255 * o)))
                pen.ell(ex + R * .22, ey + R * .1 * o, R * .06, fill=(236, 80, 70, int(230 * o)))   # the red light reflected
            pen.flush()
    return .8, ctx.idx, frame


def _eye_vignette():
    if "eyev" not in _C:
        m = Image.new("L", (W, H), 255)
        ImageDraw.Draw(m).ellipse((W / 2 - 700, H / 2 - 500, W / 2 + 700, H / 2 + 500), fill=0)
        m = m.filter(ImageFilter.GaussianBlur(90))
        im = Image.new("RGBA", (W, H), (2, 6, 10, 255))
        im.putalpha(m.point(lambda v: int(v * .92)))
        _C["eyev"] = im
    return _C["eyev"]


ACTIONS = {"face": enc_face, "fight": enc_fight, "shy": enc_shy}
