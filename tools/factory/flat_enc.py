"""Abyss Archive engine batch 6 (director 2026-12-16, plan factory/plans/abyssarchive/giant-squid.yaml): the remaining
encounter moves. Same look as flat_kinds / flat_sea (channel water, flat red squid with suckers, dark silhouette people,
gold accents, cyan plankton light). No words on screen: numbers only where they carry unspoken info (depth ticks, counter).

  swim        squid glides past, a fish school scatters ahead of it            surface   squid floats by a sailing ship's hull
  haul        rope noose round the tail, sailors heave, the body lifts           tear      from below: the noose tears the body,
  wrap        arms wrap a Victorian submarine, sparks at the plates                        pieces sink, only the tail rises
  chop        rowboat at water level: the boy's hatchet cuts the arm, spray       flee      jets away under the boat, ink cloud
  glide       the whole animal glides from the dark into a light pool            pair      big female + small male (gold symbols)
  grab        a club wraps a struggling fish (toothed sucker rings)              bite      the beak snaps a fish in two halves
  eat         fish into the beak, inset: the toothed tongue rasps it to crumbs   loom      whale silhouette looms, eye flares, jets
  sonar       click arcs from a whale's head light up a far squid               shake     whale shakes the squid in its jaw
  noise       sub's lamp + engine rings reach the squid, it flinches and goes    strobe    camera POV: flash, new pose, counter
  tear_free   it rips free, a tentacle stays on the hook, ink                    come_alive a photo's frame falls away, it moves
  alarm       a fish bites a jellyfish, it flashes a spinning ring of light       turn      blue flashes in the eye, it turns to us
  rise        a young squid rises out of the black into dim red light            guide_out diver steers it toward deeper water
  many        many silhouettes drift together, joined by a gold thread          vanish    fades out, only the eye, then nothing
  handful     a field of grey silhouettes, only a few light up alive             sink      sinks past depth ticks to a tiny glow
"""
import math
import random

from PIL import Image, ImageDraw, ImageEnhance, ImageFilter

from . import flat as F
from . import flat_kinds as K
from . import flat_sea as S
from .tech import ease, prog

W, H = F.W, F.H
CYAN, GOLD, DARK = S.CYAN, K.GOLD, S.DARK
INKCOL = (14, 6, 10)
_C = {}


# ----------------------------------------------------------------------------- shared helpers
def _rotp(dx, dy, ang):
    """offset (dx, dy) from a sprite centre after PIL's CCW rotate(ang, expand=True)."""
    r = math.radians(ang)
    return dx * math.cos(r) + dy * math.sin(r), -dx * math.sin(r) + dy * math.cos(r)


def _squid(L, flip=False, rot=0, mode="lit"):
    """cached squid sprite: mode lit | dark (shaded .32) | sil (blurred dark) | grey (silhouette for 'known only as a body')."""
    q = round(rot)
    k = ("sq", int(L), flip, q, mode)
    if k not in _C:
        sp, _ = F.sprite("squid", int(L), flip)
        if mode == "dark":
            sp = K._shade(sp, .32)
        elif mode == "sil":
            dk = Image.new("RGBA", sp.size, DARK + (255,))
            dk.putalpha(sp.getchannel("A"))
            sp = dk.filter(ImageFilter.GaussianBlur(max(2, L / 160)))
        elif mode == "grey":
            g = Image.new("RGBA", sp.size, (74, 88, 96, 255))
            g.putalpha(sp.getchannel("A"))
            sp = g
        _C[k] = sp.rotate(q, resample=Image.BICUBIC, expand=True) if q else sp
    return _C[k]


def squid(im, L, cx, cy, lit=1.0, a=1.0, flip=False, rot=0, sil=False):
    """side-view squid centred on (cx, cy). Returns (eye, arm_base) in screen coords. lit 0..1 blends dark -> full colour."""
    w0, h0 = int(L * 1.05), int(L * .34)
    if sil:
        sp = _squid(L, flip, rot, "sil")
        F.blit(im, sp, cx - sp.width / 2, cy - sp.height / 2, a * .9)
    else:
        dk = _squid(L, flip, rot, "dark")
        F.blit(im, dk, cx - dk.width / 2, cy - dk.height / 2, a)
        if lit > .02:
            sp = _squid(L, flip, rot, "lit")
            F.blit(im, sp, cx - sp.width / 2, cy - sp.height / 2, a * min(lit, 1))
    ex, hx = (.53 * L, .44 * L)
    if flip:
        ex, hx = w0 - ex, w0 - hx
    e = _rotp(ex - w0 / 2, .15 * L - h0 / 2, round(rot))
    b = _rotp(hx - w0 / 2, .17 * L - h0 / 2, round(rot))
    return (cx + e[0], cy + e[1]), (cx + b[0], cy + b[1])


def _spr(name, L, flip=False, rot=0, mode=None):
    q = round(rot * 2) / 2
    k = ("spr", name, int(L), flip, q, mode)
    if k not in _C:
        sp, _ = F.sprite(name, int(L), flip)
        if mode == "sil":
            sp = S._sil(sp)
        elif mode == "dim":
            sp = K._shade(sp, .55)
        _C[k] = sp.rotate(q, resample=Image.BICUBIC, expand=True) if q else sp
    return _C[k]


def _ink(pen, x, y, s_, blobs, a0=235):
    for ox, oy, sz in blobs:
        r = (20 + 110 * ease(min(s_ / 1.1, 1))) * sz
        pen.ell(x + ox * (1 + s_), y + oy * (1 + s_), r, fill=INKCOL + (int(a0 * max(0, 1 - s_ / 3.5)),))


def _blobs(seed, n=9):
    rnd = random.Random(seed)
    return [(rnd.uniform(-70, 70), rnd.uniform(-45, 45), rnd.uniform(.6, 1.25)) for _ in range(n)]


def _bubbles(pen, t, x, y, n=10, spread=40, rise=260, seed=0, a=1.0):
    for j in range(n):
        ph = (t * .9 + j * .137 + seed * .31) % 1
        pen.ell(x + math.sin(t * 3 + j * 1.7) * spread * .3 + (j - n / 2) * spread / n, y - ph * rise, 3 + j % 3,
                outline=(190, 225, 235, int(170 * (1 - ph) * a)), width=2)


def _fish(im, L, x, y, flip=False, rot=0, a=1.0):
    sp = _spr("fish", L, flip, rot)
    F.blit(im, sp, x - sp.width / 2, y - sp.height / 2, a)


def _veil(im, col, a):
    if a > 0:
        lay = Image.new("RGBA", (W, H), col + (int(min(a, 255)),))
        im.alpha_composite(lay)


def _hgrad(key, a0, a1, col):
    """horizontal alpha gradient overlay (left a0 -> right a1), cached."""
    k = ("hg", key)
    if k not in _C:
        row = Image.new("L", (W, 1))
        row.putdata([int(a0 + (a1 - a0) * ease(x / W)) for x in range(W)])
        lay = Image.new("RGBA", (W, H), col + (0,))
        lay.putalpha(row.resize((W, H)))
        _C[k] = lay
    return _C[k]


def _tint(im, ys, col=(8, 40, 56), a=96):
    """water below the surface line, blended (K._tint draws with ImageDraw RGBA and REPLACES the pixels under it)."""
    ys = int(max(ys, 0))
    if ys < H:
        lay = Image.new("RGBA", (W, H - ys), col + (a,))
        im.alpha_composite(lay, (0, ys))


def _bright_band(im, y1, t):
    """seen from below: the bright sky-lit surface with a wavy lower edge."""
    pen = K.Pen(im, (0, 0, W, y1 + 40))
    pts = [(x, y1 + 10 * math.sin(x / 90 + t * 2)) for x in range(-20, W + 60, 40)]
    pen.poly([(-20, 0), (W + 60, 0)] + pts[::-1], (120, 190, 206, 200))
    pen.line(pts, (210, 240, 246, 230), 5)
    pen.flush()


# ----------------------------------------------------------------------------- swim: glides past, the school scatters
def enc_swim(sc, ctx):
    d = ctx.d
    L = W * .6
    rnd = random.Random(ctx.idx * 5 + 1)
    school = [(W * (.22 + rnd.uniform(-.13, .13)), H * (.5 + rnd.uniform(-.22, .22)), rnd.uniform(46, 74), rnd.uniform(0, 6)) for _ in range(26)]
    ctx.events += [(.05, "whoosh"), (d * .42, "bubbles")]

    def frame(t, im):
        p = ease(prog(t, 0, d))
        cx = W * 1.08 - W * .74 * p
        cy = H * .5 + 24 * math.sin(t * 1.1)
        im.alpha_composite(S._pool(W * .45, H * .5, 760, (60, 130, 150), 60))
        eye, base = squid(im, L, cx, cy, .95)
        hx = base[0] - L * .42                                    # arm tips lead the squid
        for j, (bx, by, fl, ph) in enumerate(school):
            x, y = bx + 16 * math.sin(t * 1.4 + ph) - t * 22, by + 10 * math.sin(t * 1.9 + ph)
            dx, dy = x - hx, y - cy
            dist = math.hypot(dx, dy) + 1
            go = 0.0
            trig = min(max((W * 1.08 - (bx + 640)) / (W * .74), 0), 1)   # when the arm tips get near this fish
            go = ease(prog(t, d * trig - .1, d * trig + .8))
            ux, uy = (dx / dist, dy / dist) if dist > 2 else (-1, 0)
            uy += (1 if dy >= 0 else -1) * .8
            n_ = math.hypot(ux, uy)
            x += ux / n_ * 620 * go
            y += uy / n_ * 620 * go
            _fish(im, fl, x, y, flip=ux > .2 and go > .05, rot=-math.degrees(math.atan2(uy, abs(ux) + .01)) * .5 * go * (1 if ux <= .2 else -1))
    return sc.get("depth", .55), ctx.idx, frame


# ----------------------------------------------------------------------------- surface / haul: at the ship's side
def _deck_crowd(pen, sx, deck_y, sl, t, poses, flip=False):
    for k, (u, pose) in enumerate(poses):
        K.figure(pen, sx + u * sl, deck_y + 2, sl * .085, pose, t, flip, k=k)


def enc_surface(sc, ctx):
    d = ctx.d
    haul = sc.get("action") == "haul"
    SL = W * (.5 if not haul else .56)
    ship, sm = F.sprite("sailship", int(SL))
    L = W * (.5 if not haul else .46)
    ys = H * (.5 if not haul else .54)
    ctx.events += [(.05, "splash"), (d * .5, "wave")] if not haul else [(.1, "creak"), (d * .35, "creak"), (d * .62, "splash")]
    rnd = random.Random(ctx.idx)
    drips = [(rnd.uniform(-.4, .4), rnd.uniform(0, 1)) for _ in range(14)]

    def frame(t, im):
        K._sky_to(im, ys, "fog")
        pen = K.Pen(im)
        pen.ell(W * .82, H * .14, 120, fill=(236, 236, 226, 26))
        pen.ell(W * .82, H * .14, 46, fill=(240, 238, 226, 200))
        pen.flush()
        sx = W * (.3 if not haul else .24)
        roll = 1.6 * math.sin(t * 1.2) - (2.5 * ease(prog(t, d * .3, d)) if haul else 0)
        img, x, y = K._place(ship, sx, ys + 3 * math.sin(t * 1.3), sm, roll)
        F.blit(im, img, x, y)
        deck_y = ys - (sm["wl"] - sm["deck"]) + 3 * math.sin(t * 1.3)
        pen = K.Pen(im)
        if haul:
            _deck_crowd(pen, sx, deck_y, SL, t, [(.06, "heave"), (.15, "heave"), (.24, "heave"), (-.1, "point")])
        else:
            _deck_crowd(pen, sx, deck_y, SL, t, [(.08, "point"), (.18, "look"), (.27, "look"), (-.05, "look"), (-.18, "point")])
        pen.flush()
        im.alpha_composite(S._pool(W * .62, ys + H * .3, 700, (60, 140, 160), 70))
        lift = ease(prog(t, d * .25, d * .9)) if haul else 0
        rot = 24 * lift
        cx = W * (.72 if not haul else .7) + (0 if haul else 14 * math.sin(t * .5))
        cy = ys + L * .075 + 3 * math.sin(t * 1.1) - L * .1 * lift
        eye, base = squid(im, L, cx, cy, .95, rot=rot)
        tail = (cx + _rotp(L * .44, 0, rot)[0], cy + _rotp(L * .44, 0, rot)[1])
        _tint(im, ys)
        pen = K.Pen(im)
        K._surface(pen, ys, t)
        for r_ in range(3):                                             # rings round the floating body
            ph = (t * .45 + r_ * .33) % 1
            pen.ell(cx + L * .1, ys + 2, L * (.36 + .3 * ph), 10 + 26 * ph, outline=(200, 232, 238, int(130 * (1 - ph))), width=3)
        if haul:
            rail = (sx + SL * .3, deck_y - SL * .05)
            sag = 40 * (1 - lift)
            pts = K.cubic(rail, (rail[0] + (tail[0] - rail[0]) * .3, rail[1] + sag), (tail[0] - 60, tail[1] - 40 + sag), tail, 20)
            pen.line(pts, (196, 170, 120), 6)
            pen.ell(tail[0], tail[1], 22, 30, outline=(196, 170, 120), width=7)          # the noose
            if lift > .1:
                for ux, ph0 in drips:
                    ph = (t * 1.1 + ph0) % 1
                    pen.ell(cx + ux * L * .6, cy + L * .03 + ph * (ys - cy + 10), 4, fill=(200, 232, 238, int(200 * (1 - ph))))
        pen.flush()
    return .1, ctx.idx, frame


# ----------------------------------------------------------------------------- tear: from below, the body tears in the noose
def enc_tear(sc, ctx):
    d = ctx.d
    L = int(W * .5)
    T = d * .42
    sp, _ = F.sprite("squid", L)
    cut = int(sp.width * .8)
    k = ("tearparts", L)
    if k not in _C:
        tail = sp.crop((cut, 0, sp.width, sp.height)).rotate(90, expand=True)
        body = sp.crop((0, 0, cut, sp.height)).rotate(90, expand=True)
        _C[k] = tail, body
    tail, body = _C[k]
    rnd = random.Random(ctx.idx)
    bits = [(rnd.uniform(-80, 80), rnd.uniform(0, 1), rnd.uniform(8, 20), rnd.uniform(-1, 1)) for _ in range(16)]
    ctx.events += [(.1, "creak"), (T, "scratch"), (T + .3, "bubbles")]

    def frame(t, im):
        _bright_band(im, H * .1, t)
        pen = K.Pen(im)
        hull = [(W * .22, -10), (W * .7, -10), (W * .66, H * .14), (W * .32, H * .15), (W * .26, H * .08)]
        pen.poly(hull, (10, 18, 24, 245))                                 # the hull above us, a dark shape on the bright surface
        pen.line([(W * .32, H * .15), (W * .66, H * .14)], (40, 70, 80), 3)
        pen.flush()
        X0 = W * .5 - tail.width / 2
        stretch = ease(prog(t, 0, T))
        up = ease(prog(t, T, d)) * H * .22
        Y0 = H * .27 - 30 * stretch - up
        rope_x = W * .5
        pen = K.Pen(im)
        pen.line([(W * .46, H * .13), (rope_x + 6 * math.sin(t * 2), Y0 + tail.height * .45)], (196, 170, 120), 6)
        pen.flush()
        F.blit(im, tail, X0, Y0)
        pen = K.Pen(im)
        pen.ell(rope_x, Y0 + tail.height * .55, tail.width * .32, 16, outline=(196, 170, 120), width=8)   # noose bites the mantle
        pen.flush()
        by = H * .27 + tail.height - 30 * stretch
        if t < T:                                                          # sagging, stretching under its own weight
            sw = math.sin(t * 2.2) * 3
            b2 = body.resize((body.width, int(body.height * (1 + .1 * stretch))), Image.BILINEAR)
            if abs(sw) > .3:
                b2 = b2.rotate(sw, resample=Image.BICUBIC, expand=False, center=(b2.width / 2, 0))
            F.blit(im, b2, X0 + (tail.width - b2.width) / 2, by)
            pen = K.Pen(im)
            for j in range(5):                                             # strain marks under the noose
                pen.line([(X0 + 20 + j * (tail.width - 40) / 4, by - 6), (X0 + 26 + j * (tail.width - 40) / 4, by + 10 + 8 * stretch)],
                         (236, 200, 190, int(200 * stretch)), 3)
            pen.flush()
            return
        s_ = t - T
        drop = 120 * s_ + 170 * s_ * s_
        rb = body.rotate(10 * s_, resample=Image.BICUBIC, expand=True)
        F.blit(im, rb, X0 + (tail.width - rb.width) / 2 + 40 * s_, by + drop, max(.25, 1 - s_ / (d - T + .4) * .6))
        pen = K.Pen(im)
        for ox, ph, r, sp_ in bits:                                        # torn pieces and bubbles
            yy = by + ph * 60 + drop * (.5 + ph * .6)
            pen.ell(W * .5 + ox + sp_ * 60 * s_, yy, r * (1 - .3 * ph), fill=K.SQD)
        _bubbles(pen, t, W * .5, by + 40, 14, 160, 300, a=min(1, s_ * 2))
        rag = [(X0 + j * tail.width / 8, Y0 + tail.height + (8 if j % 2 else -6)) for j in range(9)]
        pen.line(rag, (120, 30, 34), 7)                                     # torn edge of the tail piece
        pen.flush()
    return sc.get("depth", .35), ctx.idx, frame


# ----------------------------------------------------------------------------- wrap: arms round Captain Nemo's submarine
def _nautilus(pen, cx, cy, Ls, t):
    iron, dk, rv = (64, 74, 80), (40, 48, 54), (110, 122, 126)
    top = [(cx - Ls * .5 + Ls * u, cy - Ls * .085 * math.sin(math.pi * min(max(u, 0), 1)) ** .6) for u in [i / 30 for i in range(31)]]
    bot = [(x, 2 * cy - y) for x, y in top[::-1]]
    pen.poly(top + bot, iron)
    pen.poly([(x, y) for x, y in bot] + [(cx - Ls * .5, cy)], dk)
    pen.poly([(cx + Ls * .5, cy), (cx + Ls * .62, cy - 6), (cx + Ls * .5, cy + 14)], (150, 156, 158))    # ram spur
    pen.poly([(cx + Ls * .02, cy - Ls * .08), (cx + Ls * .17, cy - Ls * .08), (cx + Ls * .14, cy - Ls * .13), (cx + Ls * .05, cy - Ls * .13)], dk)
    pen.ell(cx + Ls * .13, cy - Ls * .105, 9, fill=(250, 214, 120))                                     # wheelhouse lamp
    for k in range(9):
        x = cx - Ls * .36 + k * Ls * .09
        pen.ell(x, cy - Ls * .01, Ls * .016, fill=(30, 26, 20))
        pen.ell(x, cy - Ls * .01, Ls * .012, fill=(250, 210, 120, 220))
    for k in range(24):
        x = cx - Ls * .44 + k * Ls * .038
        pen.ell(x, cy + Ls * .04, 3, fill=rv)
    hx, hy = cx - Ls * .53, cy                                                                            # propeller
    for k in range(4):
        a = t * 9 + k * math.pi / 2
        pen.line([(hx, hy), (hx - 10 + 8 * math.cos(a), hy + 46 * math.sin(a))], (150, 156, 158), 9)


def enc_wrap(sc, ctx):
    d = ctx.d
    Ls = W * .7
    rnd = random.Random(ctx.idx)
    sparks = [(rnd.uniform(-.38, .4), rnd.uniform(.3, .95), rnd.choice((-1, 1))) for _ in range(9)]
    arms = [(-.36, -1), (-.2, 1), (-.02, -1), (.16, 1), (.32, -1)]
    ctx.events += [(.1, "creak"), (d * .45, "impact"), (d * .75, "impact")]

    def frame(t, im):
        im.alpha_composite(S._pool(W * .5, H * .45, 820, (60, 120, 140), 70))
        g = ease(prog(t, 0, d * .55))
        sh = 6 * math.sin(t * 13) * prog(t, d * .3, d * .5)
        cx, cy = W * .54 + sh, H * .4 + 4 * math.sin(t * 1.2)
        eye, base0 = squid(im, W * .7, W * .1, H * .93, .75, flip=True, rot=32)
        pen = K.Pen(im)
        _nautilus(pen, cx, cy, Ls, t)
        pen.flush()
        base = base0
        pen = K.Pen(im)
        for k, (u, side) in enumerate(arms):                               # arms rise from below and wrap over the hull
            hx = cx + u * Ls
            top_y = cy - Ls * .085 * math.sin(math.pi * (u + .5)) ** .6
            pts = K.cubic((base[0] + k * 14, base[1] + k * 6), (hx - 260 + k * 40, H * .9), (hx - 40 * side, top_y - 90),
                          (hx + 70 * side + 18 * math.sin(t * 2 + k), top_y + 40), 30)
            K.tentacle(pen, K.grow(pts, ease(prog(g, k * .08, .6 + k * .08))), 40, 12, side=side)
        pen.flush()
        pen = K.Pen(im)
        for k, (u, ph, sd) in enumerate(sparks):                             # sparks where the plates strain
            q = ((t - d * ph * .9) * 2.2) % 3
            if t > d * .35 and q < 1:
                x, y = cx + u * Ls, cy + (Ls * .06 if k % 2 else -Ls * .03)
                for j in range(7):
                    a = j * .9 + k
                    r0, r1 = 10 + 40 * q, 30 + 90 * q
                    pen.line([(x + r0 * math.cos(a), y + r0 * math.sin(a)), (x + r1 * math.cos(a), y + r1 * math.sin(a))],
                             (255, 220, 140, int(255 * (1 - q))), 7)
                pen.ell(x, y, 26 * (1 - q) + 6, fill=(255, 246, 210, int(255 * (1 - q))))
        _bubbles(pen, t, cx - Ls * .2, cy - 20, 12, 300, 260)
        pen.flush()
    return sc.get("depth", .5), ctx.idx, frame


# ----------------------------------------------------------------------------- chop: the boy's hatchet at water level
def _rowboat(pen, cx, wl, L, ang):
    r = math.radians(ang)
    P = lambda x, y: (cx + x * math.cos(r) - y * math.sin(r), wl + x * math.sin(r) + y * math.cos(r))
    hull = [P(-L * .5, -L * .1), P(L * .5, -L * .12), P(L * .4, L * .05), P(-L * .38, L * .05)]
    pen.poly(hull, (96, 64, 40))
    pen.poly([P(-L * .44, -L * .03), P(L * .46, -L * .04), P(L * .4, L * .05), P(-L * .38, L * .05)], (70, 46, 30))
    pen.line([P(-L * .5, -L * .1), P(L * .5, -L * .12)], (150, 112, 72), 8)
    return P


def enc_chop(sc, ctx):
    d = ctx.d
    ys = H * .58
    L = W * .46
    Tc = d * .5
    rnd = random.Random(ctx.idx)
    spray = [(rnd.uniform(-1, 1), rnd.uniform(.4, 1), rnd.uniform(4, 9)) for _ in range(26)]
    ctx.events += [(.05, "wave"), (Tc, "impact"), (Tc + .15, "splash")]

    def frame(t, im):
        K._sky_to(im, ys, "fog")
        pen = K.Pen(im)
        for hx, hw, hh, col in ((W * .86, W * .16, 52, (84, 100, 106)), (W * .74, W * .08, 30, (96, 110, 114))):   # far shore hills
            pen.poly([(hx + hw * math.cos(math.radians(a)), ys - hh * math.sin(math.radians(a))) for a in range(0, 181, 12)], col)
        pen.flush()
        im.alpha_composite(S._pool(W * .5, ys + H * .28, 700, (60, 140, 160), 60))
        cx = W * .42
        ang = 2.5 * math.sin(t * 1.5) + (3 if t > Tc else 0) * math.exp(-max(t - Tc, 0) * 2) * math.sin((t - Tc) * 14)
        im_wl = ys + 4 * math.sin(t * 1.3)
        sq_y = ys + H * .22
        squid(im, W * .62, W * .56, sq_y, .45, flip=True, rot=-8)                   # the bulk under the boat
        pen = K.Pen(im)
        P = _rowboat(pen, cx, im_wl, L, ang)
        g_y = P(L * .3, -L * .115)
        K.figure(pen, *P(-L * .3, -L * .06), H * .2, "look", t, False, k=1)
        K.figure(pen, *P(-L * .1, -L * .06), H * .2, "point", t, False, k=2)
        swing = ease(prog(t, Tc - .45, Tc)) if t < Tc + .5 else 1 - ease(prog(t, Tc + .5, Tc + 1.2)) * .7
        bx, by = P(L * .17, -L * .06)
        K.figure(pen, bx, by, H * .16, "chop", t, False, k=3, swing=swing)
        pen.flush()
        cut_x = g_y[0] + 30
        pen = K.Pen(im)
        rise = ease(prog(t, 0, d * .3))
        root = (W * .86, ys + 160)
        tip_on = (g_y[0] - 120, g_y[1] + 4)
        if t < Tc:                                                           # the arm reaches over the gunwale
            pts = K.cubic(root, (W * .9, ys - 120 * rise), (cut_x + 120, g_y[1] - 160 * rise), tip_on, 30)
            K.tentacle(pen, K.grow(pts, .5 + .5 * rise), 46, 14, side=-1)
        else:
            s_ = t - Tc
            K.tentacle(pen, [(cut_x - 10, g_y[1] - 2), (tip_on[0], tip_on[1] + 10 * min(s_ * 3, 1))], 30, 14, side=-1)   # cut piece in the boat
            back = ease(min(s_ / .6, 1))
            stub = (cut_x + 60 + 240 * back, g_y[1] + 40 + 260 * back)
            pts = K.cubic(root, (W * .9, ys - 80 * (1 - back)), (stub[0] + 60, stub[1] - 80), stub, 24)
            K.tentacle(pen, pts, 46, 30, side=-1)
            pen.ell(stub[0], stub[1], 18, fill=(120, 30, 34))
            for ux, uy, r in spray:
                q = min(s_ / .9, 1)
                x = cut_x + 40 + ux * 220 * q
                y = g_y[1] - uy * 300 * q * (1 - q) * 2 + 120 * q
                pen.ell(x, y, r, fill=(220, 238, 242, int(230 * (1 - q))))
        pen.flush()
        _tint(im, ys + 6)
        pen = K.Pen(im)
        K._surface(pen, ys + 6, t)
        pen.flush()
    return .2, ctx.idx, frame


# ----------------------------------------------------------------------------- flee: jets away below the boat
def enc_flee(sc, ctx):
    d = ctx.d
    L = W * .48
    T = d * .22
    blobs = _blobs(ctx.idx)
    ctx.events += [(T, "whoosh"), (T + .1, "bubbles")]

    def frame(t, im):
        _bright_band(im, H * .1, t)
        pen = K.Pen(im)
        pen.poly([(W * .3, H * .02), (W * .52, H * .02), (W * .5, H * .12), (W * .33, H * .12)], (16, 22, 26, 240))   # boat from below
        pen.line([(W * .41, H * .12), (W * .41 + 30 * math.sin(t), H * .3)], (60, 80, 86, 200), 3)                  # oar
        pen.flush()
        s_ = max(t - T, 0)
        go = ease(min(s_ / (d - T), 1)) if t > T else 0
        k = 1 - .55 * go
        cx = W * .4 + W * .62 * go ** 1.3
        cy = H * .4 + H * .4 * go + 10 * math.sin(t * 2)
        if t > T:
            pen = K.Pen(im)
            _ink(pen, W * .42, H * .42, s_, blobs)
            pen.flush()
        squid(im, L * k, cx, cy, .9 - .5 * go, rot=-14 * go)
        if go > .02:
            pen = K.Pen(im)
            for j in range(6):                                                  # jet streaks behind the mantle
                pen.line([(cx - L * k * .6 - j * 30, cy - 30 + j * 12), (cx - L * k * .3 - j * 30, cy - 30 + j * 12 - 40 * go)],
                         (190, 225, 235, int(120 * (1 - go))), 3)
            pen.flush()
    return sc.get("depth", .4), ctx.idx, frame


# ----------------------------------------------------------------------------- glide: the whole animal into the light
def enc_glide(sc, ctx):
    d = ctx.d
    L = W * .8
    ctx.events += [(.05, "whoosh")]

    def frame(t, im):
        p = ease(prog(t, 0, d * .85))
        im.alpha_composite(S._pool(W * .48, H * .5, 900, (90, 170, 186), int(40 + 60 * p)))
        cx = W * 1.08 - W * .6 * p
        eye, base = squid(im, L, cx, H * .52 + 14 * math.sin(t * 1.1), .15 + .85 * p)
        if p > .7:
            S.soft_glow(im, eye[0], eye[1], 26, (160, 220, 240), .5 * (p - .7) / .3)
    return sc.get("depth", .5), ctx.idx, frame


# ----------------------------------------------------------------------------- pair: female + male, gold symbols
def _sex(pen, x, y, female, a):
    pen.ell(x, y, 46, fill=(8, 18, 26, int(170 * a)))
    pen.ell(x, y - (6 if female else -6), 20, outline=GOLD + (int(255 * a),), width=6)
    if female:
        pen.line([(x, y + 14), (x, y + 38)], GOLD + (int(255 * a),), 6)
        pen.line([(x - 11, y + 27), (x + 11, y + 27)], GOLD + (int(255 * a),), 6)
    else:
        pen.line([(x + 14, y - 8), (x + 30, y - 24)], GOLD + (int(255 * a),), 6)
        pen.poly([(x + 36, y - 30), (x + 18, y - 28), (x + 34, y - 12)], GOLD + (int(255 * a),))


def enc_pair(sc, ctx):
    d = ctx.d
    ctx.events += [(.1, "whoosh"), (d * .35, "ping"), (d * .55, "ping")]

    def frame(t, im):
        im.alpha_composite(S._pool(W * .5, H * .5, 860, (60, 140, 160), 60))
        drift = -60 * prog(t, 0, d)
        Lf, Lm = W * .62, W * .34
        fx, fy = W * .52 + drift, H * .34 + 10 * math.sin(t * 1.1)
        mx, my = W * .44 + drift * 1.2, H * .74 + 8 * math.sin(t * 1.4 + 1)
        squid(im, Lf, fx, fy, .95)
        squid(im, Lm, mx, my, .95)
        pen = K.Pen(im)
        for (x, y, Lx, k) in ((fx, fy, Lf, 0), (mx, my, Lm, 1)):
            q = ease(prog(t, d * (.25 + .2 * k), d * (.5 + .2 * k)))
            if q > 0:                                                     # gold length bracket draws under each body
                y0 = y + Lx * .19
                x0, x1 = x - Lx * .52, x - Lx * .52 + Lx * 1.04 * q
                pen.line([(x0, y0), (x1, y0)], GOLD, 5)
                pen.line([(x0, y0 - 14), (x0, y0 + 14)], GOLD, 5)
                if q > .98:
                    pen.line([(x1, y0 - 14), (x1, y0 + 14)], GOLD, 5)
            _sex(pen, x + Lx * .6 + 40, y, k == 0, ease(prog(t, d * (.2 + .2 * k), d * (.35 + .2 * k))))
        pen.flush()
    return sc.get("depth", .55), ctx.idx, frame


# ----------------------------------------------------------------------------- grab: a club wraps a struggling fish
def _toothed_ring(pen, x, y, r, a, glint):
    pen.ell(x, y, r, fill=(232, 160, 150, int(255 * a)))
    pen.ell(x, y, r * .62, fill=(150, 40, 44, int(255 * a)))
    for j in range(10):
        an = j * math.pi / 5
        tx, ty = x + r * .62 * math.cos(an), y + r * .62 * math.sin(an)
        pen.ell(tx, ty, r * .12, fill=(255, 255, 255, int(255 * a * (.55 + .45 * glint))))


def enc_grab(sc, ctx):
    d = ctx.d
    Tg = d * .35
    ctx.events += [(.1, "whoosh"), (Tg, "impact"), (Tg + .4, "splash")]

    def frame(t, im):
        im.alpha_composite(S._pool(W * .55, H * .5, 760, (60, 140, 160), 70))
        reach = ease(prog(t, 0, Tg))
        held = t > Tg
        tug = math.sin(t * 9) * (1 if held else 0)
        fx = W * .62 + (24 * tug + 40 * math.sin(t * 3) if held else 60 * (1 - reach))
        fy = H * .48 + (14 * math.sin(t * 7) if held else 0)
        _fish(im, W * .2, fx, fy, flip=True, rot=12 * tug)
        pen = K.Pen(im)
        base = (-60, H * .78)
        tip = (fx - 40, fy + 6)
        pts = K.cubic(base, (W * .2, H * .92), (W * .36, fy + 120), tip, 34)
        K.tentacle(pen, K.grow(pts, reach), 70, 40, side=1)
        if held:
            w = ease(prog(t, Tg, Tg + .5))
            for j in range(3):                                            # the club coils round the fish
                ox = -70 + j * 70
                pen.ell(fx + ox, fy + 4, 46 * w + 4, 86 * w + 6, outline=K.SQ, width=26)
            for j in range(3):
                _toothed_ring(pen, fx - 70 + j * 70, fy + 70 * w, 15, w, max(0.0, math.sin(t * 6 + j)))
        for j in range(4):                                                # suckers along the visible arm, each ringed with teeth
            q = .55 + j * .1
            if q < reach:
                i = int(q * (len(pts) - 1))
                _toothed_ring(pen, pts[i][0], pts[i][1] - 22, 17, 1, max(0.0, math.sin(t * 5 + j)))
        if held:
            _bubbles(pen, t, fx + 60, fy - 40, 10, 120, 240)
        pen.flush()
    return sc.get("depth", .6), ctx.idx, frame


# ----------------------------------------------------------------------------- bite / eat: the beak at the centre of the arms
def _beak(pen, x, y, s, open_):
    """parrot beak seen from the front: upper hook + lower jaw, opening by open_ (0..1)."""
    o = 26 * s * open_
    up = [(x - 40 * s, y - o * .4), (x, y - 44 * s - o), (x + 40 * s, y - o * .4), (x + 6 * s, y + 8 * s - o * .6), (x - 6 * s, y + 8 * s - o * .6)]
    lo = [(x - 36 * s, y + o * .4), (x + 36 * s, y + o * .4), (x + 4 * s, y + 40 * s + o), (x - 4 * s, y + 40 * s + o)]
    pen.poly(lo, (40, 26, 20))
    pen.poly(up, (58, 38, 28))
    pen.line([(x - 22 * s, y - 20 * s - o), (x - 4 * s, y - 34 * s - o)], (120, 92, 70), 4 * s)


def _fish_halves(L):
    k = ("halves", int(L))
    if k not in _C:
        sp, _ = F.sprite("fish", int(L))
        c = int(sp.width * .45)
        _C[k] = sp.crop((0, 0, c, sp.height)), sp.crop((c, 0, sp.width, sp.height))
    return _C[k]


def enc_bite(sc, ctx):
    d = ctx.d
    eat = sc.get("action") == "eat"
    Ts = d * (.42 if not eat else .3)
    ctx.events += [(.1, "whoosh"), (Ts, "impact" if not eat else "scratch")] + ([(Ts + .6, "scratch")] if eat else [(Ts + .2, "bubbles")])
    fl = W * (.2 if not eat else .16)

    def frame(t, im):
        im.alpha_composite(S._pool(W * .5, H * .4, 820, (60, 130, 150), 70))
        s = 1.25 if not eat else 1.6
        cx, cy = W * (.5 if not eat else .36), H * (.3 if not eat else .26)
        S.front_squid(im, cx, cy, s, t, spread=.95, eye=1.0)
        bx, by = cx, cy + 70 * s
        pull = ease(prog(t, .1, Ts))
        open_ = (1 - ease(prog(t, Ts - .15, Ts))) if t < Ts + .3 else .25 + .2 * math.sin(t * 7)
        pen = K.Pen(im)
        if not eat:
            if t < Ts:
                fx, fy = bx, H * 1.05 - (H * 1.05 - by - 30) * pull
                _fish(im, fl, fx, fy, rot=90)
            else:                                                       # two halves drift apart, spinning
                s_ = t - Ts
                hd, tl = _fish_halves(fl)
                a1 = hd.rotate(90 + 40 * s_, expand=True)
                a2 = tl.rotate(90 - 50 * s_, expand=True)
                F.blit(im, a1, bx - 60 - 170 * s_ - a1.width / 2, by + 60 + 80 * s_ - a1.height / 2)
                F.blit(im, a2, bx + 60 + 190 * s_ - a2.width / 2, by + 90 + 60 * s_ - a2.height / 2)
                pen = K.Pen(im)
                for j in range(8):
                    q = min(s_ / 1.2, 1)
                    pen.ell(bx + (j - 4) * 40 * q, by + 70 + 120 * q + j % 3 * 14, 6, fill=(220, 210, 200, int(220 * (1 - q))))
                _bubbles(pen, t, bx, by + 40, 12, 200, 260)
            _beak(pen, bx, by, s * .9, open_)
            pen.flush()
            return
        # eat: the fish goes into the beak, an inset shows the toothed tongue rasping it into crumbs
        if t < Ts:
            fx, fy = bx + 30, H * 1.08 - (H * 1.08 - by - 20) * pull
            sp = _spr("fish", fl, False, 90)
            F.blit(im, sp, fx - sp.width / 2, fy - sp.height / 2)
        _beak(pen, bx, by, s * .8, open_)
        pen.flush()
        ix, iy, R = W * .72, H * .56, 300
        a = ease(prog(t, Ts - .2, Ts + .3))
        if a <= 0:
            return
        pen = K.Pen(im)
        pen.line([(bx + 50, by + 10), (ix - R * .72, iy - R * .7)], GOLD + (int(200 * a),), 4)
        pen.ell(ix, iy, R + 10, fill=(8, 16, 22, int(235 * a)))
        rows = 4
        for r_ in range(rows):                                         # the radula: rows of hooked teeth sliding left
            y0 = iy - 110 + r_ * 70
            off = (t * 160) % 60
            for j in range(12):
                x = ix - R + j * 60 - off + 30 * (r_ % 2)
                if (x - ix) ** 2 + (y0 - iy) ** 2 < (R - 30) ** 2:
                    pen.poly([(x - 18, y0 + 16), (x + 18, y0 + 16), (x - 10, y0 - 26)], (236, 226, 204, int(255 * a)))
        q = prog(t, Ts + .1, d)
        if q > 0:                                                         # the bite shrinks, crumbs fly off
            pen.flush()
            hd, _tl = _fish_halves(int(300 * (1 - q) + 60))
            F.blit(im, hd, ix + 60 - 120 * q, iy - 150 - hd.height / 2, a)
            pen = K.Pen(im)
            for j in range(14):
                ph = (t * 1.6 + j * .09) % 1
                pen.ell(ix + 40 - ph * 280 + (j % 4) * 12, iy - 140 + (j % 5 - 2) * 30 + ph * 60, 7 - j % 3, fill=(176, 190, 196, int(220 * a * (1 - ph))))
        pen.ell(ix, iy, R + 10, outline=GOLD + (int(255 * a),), width=10)
        pen.flush()
    return sc.get("depth", .6), ctx.idx, frame


# ----------------------------------------------------------------------------- loom: the hunter looms, the eye flares, it jets
def enc_loom(sc, ctx):
    d = ctx.d
    T1, T2 = d * .38, d * .62
    blobs = _blobs(ctx.idx + 3)
    ctx.events += [(.1, "whoosh"), (T1, "ping"), (T2, "whoosh")]

    def frame(t, im):
        im.alpha_composite(S._pool(W * .55, H * .52, 900, (60, 140, 160), 110))
        p = ease(prog(t, 0, d * .9))
        k = .6 + .45 * p
        wl = W * 1.0 * k
        wsp = _spr("sperm_whale", int(wl / 20) * 20, True, 0, "sil")
        rim, pad = S._rim(wsp, CYAN, 12)
        wx, wy = -W * .55 + W * .5 * p - wsp.width * (k - .6) * .1, H * .5 - wsp.height / 2 + 20 * math.sin(t * .7)
        F.blit(im, rim, wx - pad, wy - pad, .35 + .3 * p)
        F.blit(im, wsp, wx, wy, .55 + .4 * p)
        go = prog(t, T2, d)
        cx = W * .7 + 900 * go ** 2
        cy = H * .52 - 200 * go ** 2 + 10 * math.sin(t * 1.4)
        if go > 0:
            pen = K.Pen(im)
            _ink(pen, W * .66, H * .52, t - T2, blobs)
            pen.flush()
        eye, base = squid(im, W * .42, cx, cy, .9)
        flare = ease(prog(t, T1 - .2, T1 + .2)) * (1 - .5 * go)
        if flare > 0:
            S.soft_glow(im, eye[0], eye[1], 30 + 30 * flare, (170, 230, 250), flare)
    return sc.get("depth", .75), ctx.idx, frame


# ----------------------------------------------------------------------------- sonar: click arcs find a far squid
def enc_sonar(sc, ctx):
    d = ctx.d
    wl = int(W * .7)
    per = .42
    sx, sy = W * .82, H * .56
    hx = W * .02 + wl * .02 + 10
    ctx.events += [(.1, "ping"), (d * .4, "ping"), (d * .7, "ping")]

    def frame(t, im):
        im.alpha_composite(S._pool(W * .3, H * .5, 640, (60, 120, 140), 70))
        wsp = _spr("sperm_whale", wl, True)
        wx, wy = -W * .3 + 40 * prog(t, 0, d), H * .5 - wsp.height * .62
        F.blit(im, wsp, wx, wy)
        head = (wx + wsp.width * .97, wy + wsp.height * .6)
        dist = sx - head[0]
        hit_l = 0.0
        pen = K.Pen(im)
        n = int(t / per) + 1
        for i in range(max(0, n - 6), n):                                 # out-going clicks
            r = (t - i * per) * 900
            if 0 < r < dist + 80:
                a = 1 - r / (dist + 80)
                arc = [(head[0] + r * math.cos(math.radians(v)), head[1] + r * math.sin(math.radians(v))) for v in range(-28, 29, 4)]
                pen.line(arc, (200, 236, 244, int(230 * a + 25)), 5)
            if r >= dist:                                                   # echo coming back, gold
                hit_l = max(hit_l, math.exp(-(r - dist) / 300))
                rb = r - dist
                if rb < dist:
                    arc = [(sx - rb * math.cos(math.radians(v)), sy + rb * math.sin(math.radians(v))) for v in range(-22, 23, 4)]
                    pen.line(arc, GOLD + (int(220 * (1 - rb / dist)),), 4)
        pen.flush()
        sq = _squid(W * .3, False, 0, "sil")
        rim, pad = S._rim(sq, CYAN, 10)
        F.blit(im, rim, sx - sq.width / 2 - pad, sy - sq.height / 2 - pad, min(1, .15 + hit_l))
        F.blit(im, sq, sx - sq.width / 2, sy - sq.height / 2)
        if hit_l > .05:
            lit = _squid(W * .3, False, 0, "lit")
            F.blit(im, lit, sx - lit.width / 2, sy - lit.height / 2, hit_l * .8)
    return sc.get("depth", .8), ctx.idx, frame


# ----------------------------------------------------------------------------- shake: not a fair fight
def enc_shake(sc, ctx):
    d = ctx.d
    wl = int(W * .8)
    Ls = W * .3
    ctx.events += [(d * .2, "impact"), (d * .5, "impact"), (d * .8, "impact")]

    def frame(t, im):
        im.alpha_composite(S._pool(W * .45, H * .5, 900, (60, 130, 150), 80))
        ang = 6 * math.sin(t * 5.2)
        base = _spr("sperm_whale", wl)
        wsp, q = S._rot(base, ang, ("shk", wl), 1)
        cx, cy = W * .6 + 24 * math.sin(t * 2.6), H * .36
        F.blit(im, wsp, cx - wsp.width / 2, cy - wsp.height / 2)
        jaw = _rotp(-base.width * .44, base.height * .2, q)              # the mouth, under the snout
        jx, jy = cx + jaw[0], cy + jaw[1]
        sang = 90 + 28 * math.sin(t * 5.2 - .9)                          # mantle in the jaw, the body swings below
        tip = _rotp(Ls * .42, 0, sang)
        sq_c = (jx - tip[0], jy - tip[1])
        eye, arm0 = squid(im, Ls, sq_c[0], sq_c[1], .95, rot=sang)
        pen = K.Pen(im)
        pen.ell(jx, jy, 30, 16, fill=(96, 100, 100))                     # the jaw closed on the mantle
        for k in range(5):                                                # flailing arms
            a = math.radians(sang + 180 + (k - 2) * 16)
            tp = (arm0[0] + 230 * math.cos(a) + 60 * math.sin(t * 7 + k), arm0[1] - 230 * math.sin(a) + 50 * math.cos(t * 6 + k))
            pts = K.cubic(arm0, (arm0[0] + 70 * math.cos(a), arm0[1] - 70 * math.sin(a)), (tp[0] - 50, tp[1] - 40), tp, 18)
            K.tentacle(pen, pts, 13, 4, suck=False)
        for j in range(16):
            ph = (t * 1.2 + j * .07) % 1
            pen.ell(jx + (j - 8) * 34, jy + 120 - ph * 300, 4 + j % 3, outline=(190, 225, 235, int(160 * (1 - ph))), width=2)
        pen.flush()
    return sc.get("depth", .7), ctx.idx, frame


# ----------------------------------------------------------------------------- noise: lamp + engine rings scare it off
def enc_noise(sc, ctx):
    d = ctx.d
    T1, T2 = d * .35, d * .62
    rx, ry, Sr = W * .2, H * .42, 1.5
    blobs = _blobs(ctx.idx + 5)
    ctx.events += [(.05, "bubbles"), (T1, "ping"), (T2, "whoosh")]

    def frame(t, im):
        _veil(im, (2, 8, 14), 70)
        pen0 = K.Pen(im, (0, 0, W * .6, H))
        pen = K._Scaled(pen0, rx, ry, Sr)
        lens, _ = K._rig_sub(pen, rx, ry, t * 1.6)
        pen0.flush()
        lens = pen._p(*lens)
        K._paste_cone(im, "white", lens[0], lens[1], 3, .8)
        pen = K.Pen(im)
        px, py = K._Scaled(None, rx, ry, Sr)._p(rx - 196, ry)
        for i in range(7):                                                # engine noise: rings out from the propeller
            r = ((t * 1.3 + i / 7) % 1) * W * .95
            pen.ell(px, py, r, outline=(200, 230, 240, int(150 * (1 - r / (W * .95)))), width=4)
        pen.flush()
        go = prog(t, T2, d)
        cx = W * .8 + 700 * go ** 2
        cy = H * .55 + 160 * go ** 2 + 8 * math.sin(t * 1.3)
        if go > 0:
            pen = K.Pen(im)
            _ink(pen, W * .78, H * .55, t - T2, blobs)
            pen.flush()
        eye, base = squid(im, W * .38, cx, cy, .3 + .4 * prog(t, 0, T1))
        fl = ease(prog(t, T1 - .15, T1 + .15)) * (1 - go)
        if fl > 0:
            S.soft_glow(im, eye[0], eye[1], 28 + 26 * fl, (170, 230, 250), fl)
    return sc.get("depth", .75), ctx.idx, frame


# ----------------------------------------------------------------------------- strobe: the camera's own view, flash by flash
def enc_strobe(sc, ctx):
    d = ctx.d
    per = .3
    rnd = random.Random(ctx.idx)
    poses = [(rnd.uniform(.48, .72), rnd.uniform(.4, .62), rnd.uniform(-24, 24), rnd.uniform(.85, 1.15), rnd.random() < .3)
             for _ in range(int(d / per) + 3)]
    bait = (W * .38, H * .5)
    for i in range(int(d / per) + 1):
        if i % 2 == 0:
            ctx.events.append((i * per + .01, "ping"))

    def frame(t, im):
        i = int(t / per)
        ph = t - i * per
        fl = math.exp(-ph / .05)
        sh = (8 * math.sin(i * 7.1) * fl, 6 * math.cos(i * 5.3) * fl)
        im.alpha_composite(S._pool(W * .5, H * .5, 900, (50, 120, 140), 100))
        pen = K.Pen(im)
        pen.line([(bait[0] + sh[0], 0), (bait[0] + sh[0], bait[1] - 20 + sh[1])], (200, 206, 206), 3)
        pen.flush()
        _fish(im, W * .1, bait[0] + sh[0], bait[1] + sh[1], rot=-80)
        x, y, rot, k, flip = poses[i]
        cx, cy = W * x + sh[0], H * y + sh[1]
        eye, base = squid(im, W * .5 * k, cx, cy, .4 + .6 * fl, a=.7 + .3 * fl, flip=flip, rot=rot)
        pen = K.Pen(im)
        K._grab_arms(pen, base, (bait[0] + sh[0], bait[1] + sh[1]), 1.0, k * 1.2, t, True)
        pen.flush()
        if fl > .05:
            _veil(im, (214, 240, 244), 70 * fl)
        F.T(im, f"{471 + i:04d}", W * .93, H * .92, 40, F.INK, .85, "r", F.MONT, 4)
        pen = K.Pen(im, (W * .93 - 250, H * .92 - 30, W * .93 - 160, H * .92 + 30))
        pen.ell(W * .93 - 200, H * .92, 13, fill=(236, 60, 50, int(255 * (.4 + .6 * fl))))
        pen.flush()
    return sc.get("depth", .85), ctx.idx, frame


# ----------------------------------------------------------------------------- tear_free: a tentacle stays on the hook
def enc_tear_free(sc, ctx):
    d = ctx.d
    T = d * .5
    hook = (W * .42, H * .38)
    L = W * .46
    blobs = _blobs(ctx.idx + 7)
    ctx.events += [(.1, "creak"), (T, "scratch"), (T + .1, "whoosh")]

    def frame(t, im):
        im.alpha_composite(S._pool(W * .55, H * .5, 900, (60, 130, 150), 100))
        pen = K.Pen(im)
        pen.line([(hook[0] + 4 * math.sin(t * 9) * (t < T), 0), hook], (210, 214, 210), 4)
        pen.line([(hook[0], hook[1]), (hook[0], hook[1] + 26), (hook[0] + 18, hook[1] + 20)], (200, 204, 206), 6)
        pen.flush()
        if t < T:
            pull = math.sin(t * 4.5)
            cx, cy = W * .72 + 40 * pull, H * .62 + 30 * math.sin(t * 3.1)
            eye, base = squid(im, L, cx, cy, .9, rot=-12 + 6 * pull)
            pen = K.Pen(im)
            pts = K.cubic(base, (base[0] - 120, base[1] - 60), (hook[0] + 60, hook[1] + 120), (hook[0], hook[1] + 22), 26)
            K.tentacle(pen, pts, 16, 9, suck=False)
            pen.ell(hook[0], hook[1] + 26, 24, 16, fill=K.SQ)
            pen.flush()
            return
        s_ = t - T
        go = ease(min(s_ / (d - T), 1))
        pen = K.Pen(im)
        _ink(pen, W * .66, H * .6, s_, blobs)
        sway = 18 * math.sin(t * 2.4)
        piece = K.cubic((hook[0], hook[1] + 22), (hook[0] + 10 + sway, hook[1] + 120), (hook[0] - 20 + sway * 1.5, hook[1] + 220),
                        (hook[0] + sway * 2, hook[1] + 330), 20)
        K.tentacle(pen, piece, 16, 12, suck=False)
        pen.ell(hook[0], hook[1] + 26, 24, 16, fill=K.SQ)
        pen.ell(piece[-1][0], piece[-1][1], 12, fill=(120, 30, 34))
        for j in range(8):
            q = min(s_ / .8, 1)
            pen.ell(piece[-1][0] + (j - 4) * 22 * q, piece[-1][1] + 40 * q + j % 3 * 10, 5, fill=(150, 40, 44, int(220 * (1 - q))))
        pen.flush()
        squid(im, L * (1 - .45 * go), W * .74 + 700 * go ** 1.4, H * .62 + 260 * go, .9 - .4 * go, rot=-20 * go)
    return sc.get("depth", .85), ctx.idx, frame


# ----------------------------------------------------------------------------- come_alive: the photo's frame falls away
def enc_come_alive(sc, ctx):
    d = ctx.d
    T = d * .28
    box = (W * .2, H * .16, W * .8, H * .84)
    ctx.events += [(T, "whoosh"), (T + .4, "bubbles")]

    def frame(t, im):
        im.alpha_composite(S._pool(W * .5, H * .5, 900, (60, 130, 150), 70))
        live = ease(prog(t, T, T + 1.0))
        mv = max(t - T, 0)
        cx = W * .55 - 160 * ease(min(mv / (d - T + .01), 1))
        cy = H * .52 + 14 * math.sin(mv * 2.2)
        eye, base = squid(im, W * .5, cx, cy, .95, rot=4 * math.sin(mv * 1.6))
        if mv > 0:
            pen = K.Pen(im)
            for k in range(3):                                            # arms start to curl as it comes alive
                tip = (base[0] - 220 - 30 * k, base[1] - 60 + 60 * k + 40 * math.sin(mv * 3 + k))
                K.tentacle(pen, K.cubic(base, (base[0] - 80, base[1] - 20 + 20 * k), (tip[0] + 60, tip[1]), tip, 18), 14 * live, 5, suck=False)
            pen.flush()
        x0, y0, x1, y1 = [int(v) for v in box]
        if live < 1:                                                       # the still: desaturated teal print + dark outside
            reg = im.crop((x0, y0, x1, y1))
            g = ImageEnhance.Color(reg.convert("RGB")).enhance(.15).convert("RGBA")
            g = Image.blend(g, Image.new("RGBA", g.size, (70, 110, 110, 255)), .25)
            _veil(im, (2, 6, 10), 150 * (1 - live))
            im.paste(Image.blend(g, reg, live), (x0, y0))
        fall = prog(t, T - .1, T + 1.0)
        pen = K.Pen(im)
        bw = 26
        strips = [((x0 - bw, y0 - bw), (x1 + bw, y0)), ((x0 - bw, y1), (x1 + bw, y1 + bw)), ((x0 - bw, y0), (x0, y1)), ((x1, y0), (x1 + bw, y1))]
        for k, ((ax, ay), (bx, by)) in enumerate(strips):
            dy = 1500 * fall * fall * (1 + .2 * k)
            dx = (k - 1.5) * 120 * fall
            sp = .12 * fall * (1 if k % 2 else -1)
            cxs, cys = (ax + bx) / 2, (ay + by) / 2
            pts = [(ax, ay), (bx, ay), (bx, by), (ax, by)]
            rot = [(cxs + (px - cxs) * math.cos(sp) - (py - cys) * math.sin(sp) + dx, cys + (px - cxs) * math.sin(sp) + (py - cys) * math.cos(sp) + dy) for px, py in pts]
            if fall < 1:
                pen.poly(rot, (236, 232, 220, int(255 * (1 - fall))))
        pen.flush()
    return sc.get("depth", .8), ctx.idx, frame


# ----------------------------------------------------------------------------- alarm: a jellyfish flashes when bitten
def _jelly(pen, x, y, r, t, glow):
    bell = [(x + r * math.cos(math.radians(a)), y - r * .8 * math.sin(math.radians(a))) for a in range(0, 181, 10)]
    pen.poly(bell + [(x - r, y + 8), (x + r, y + 8)], (150, 200, 220, int(90 + 80 * glow)))
    pen.line(bell, (200, 236, 246, 220), 4)
    for j in range(7):
        x0 = x - r * .8 + j * r * .27
        pts = [(x0 + 10 * math.sin(t * 2 + j + u * 4), y + 10 + u * r * 1.6) for u in [i / 10 for i in range(11)]]
        pen.line(pts, (170, 216, 232, 170), 3)


def enc_alarm(sc, ctx):
    d = ctx.d
    Tb = d * .3
    jx, jy = W * .44, H * .46
    ctx.events += [(.1, "bubbles"), (Tb, "ping"), (Tb + .5, "ping"), (Tb + 1.0, "ping")]

    def frame(t, im):
        im.alpha_composite(S._pool(W * .5, H * .5, 900, (50, 110, 140), 100))
        on = ease(prog(t, Tb, Tb + .25))
        pulse = on * (.6 + .4 * abs(math.sin(t * 7)))
        if on > 0:
            S.soft_glow(im, jx, jy - 40, 210, K.LURE, .6 * pulse)
        pen = K.Pen(im)
        _jelly(pen, jx, jy - 40 + 8 * math.sin(t * 1.6), 130, t, on)
        if on > 0:                                                         # the spinning ring of light: the burglar alarm
            for i in range(18):
                a = i * 2 * math.pi / 18 + t * 4
                b = .2 + .8 * max(0.0, math.cos(i * 2 * math.pi / 18 - t * 11)) ** 4
                px, py = jx + 230 * math.cos(a), jy - 40 + 190 * math.sin(a)
                pen.ell(px, py, (8 + 10 * b) * on, fill=K.LURE + (int(255 * on * b),))
        pen.flush()
        p = ease(prog(t, 0, Tb))
        if t < Tb + .2:
            fx, fy = W * 1.05 - (W * 1.05 - jx - 170) * p, jy + 20
        else:
            s_ = t - Tb - .2
            fx, fy = jx + 170 + 600 * ease(min(s_ / 1.4, 1)), jy + 20 - 200 * ease(min(s_ / 1.4, 1))
        _fish(im, W * .13, fx, fy, flip=t > Tb + .2, rot=(-20 if t > Tb + .2 else 0))
    return sc.get("depth", .8), ctx.idx, frame


# ----------------------------------------------------------------------------- turn: flashes in the eye, it turns toward them
def enc_turn(sc, ctx):
    d = ctx.d
    T = d * .5
    L = W * 2.0
    ctx.events += [(.1, "ping"), (T, "whoosh")]

    def frame(t, im):
        im.alpha_composite(S._pool(W * .9, H * .45, 700, (40, 90, 150), 90))
        turn = ease(prog(t, T, T + .9))
        fl = .5 + .5 * max(0.0, math.sin(t * 6)) ** 3
        S.soft_glow(im, W * 1.0, H * .42, 160, K.LURE, .5 * fl)
        if turn < 1:
            lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            ex, ey = W * .42, H * .48
            eye, _ = squid(lay, L, ex - .53 * L + L * 1.05 / 2, ey - .15 * L + L * .34 / 2, .95)
            pen = K.Pen(lay, (eye[0] - 140, eye[1] - 140, eye[0] + 140, eye[1] + 140))
            pen.ell(eye[0], eye[1], 96, fill=(18, 14, 16))
            pen.ell(eye[0], eye[1], 100, outline=(214, 222, 228), width=12)
            for i in range(10):                                            # the blue pinwheel reflected in the eye
                a = i * 2 * math.pi / 10 + t * 3.5
                b = .3 + .7 * max(0.0, math.cos(i * 2 * math.pi / 10 - t * 9)) ** 4
                pen.ell(eye[0] + 20 + 44 * math.cos(a), eye[1] - 10 + 44 * math.sin(a), 6 + 6 * b, fill=K.LURE + (int(255 * b * fl),))
            pen.ell(eye[0] - 34, eye[1] - 36, 12, fill=(255, 255, 255, 230))
            pen.flush()
            F.blit(im, S._layer_squash(lay, max(1 - turn, .05), W * .42), 0, 0, 1 - turn)
        if turn > 0:
            lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            S.front_squid(lay, W / 2, H * .4, 1.15, t, spread=.4 + .6 * ease(prog(t, T + .4, d)), eye=1.0, glow=.6 * fl)
            F.blit(im, S._layer_squash(lay, .25 + .75 * turn, W / 2), 0, 0, turn)
    return sc.get("depth", .7), ctx.idx, frame


# ----------------------------------------------------------------------------- rise: out of the black into dim red light
def enc_rise(sc, ctx):
    d = ctx.d
    L = W * .4
    ctx.events += [(.1, "whoosh")]

    def frame(t, im):
        im.alpha_composite(S._pool(W * .5, H * .4, 900, (170, 40, 36), 140))
        p = ease(prog(t, 0, d * .95))
        cy = H + L * .2 - (H + L * .2 - H * .48) * p
        squid(im, L, W * .52 + 20 * math.sin(t * 1.2), cy, .3 + .5 * p, rot=90)
        _veil(im, (80, 6, 10), 40)
        pen = K.Pen(im)
        S._flashes(pen, t, 24, (W * .1, H * .1, W * .9, H * .9), ctx.idx, col=(240, 120, 110))
        pen.flush()
    return sc.get("depth", .85), ctx.idx, frame


# ----------------------------------------------------------------------------- guide_out: the diver steers it to the deep
def enc_guide_out(sc, ctx):
    d = ctx.d
    L = W * .42
    ctx.events += [(.1, "bubbles"), (d * .5, "bubbles")]

    def frame(t, im):
        pen = K.Pen(im)
        pen.poly([(0, H * .82), (W * .35, H * .86), (W * .7, H * .97), (W * .7, H), (0, H)], (176, 164, 128))    # harbour floor
        for k in range(5):
            pen.ell(W * .05 + k * 150, H * .83, 70 - k * 6, 34, fill=(120, 128, 116))
            pen.ell(W * .05 + k * 150 - 14, H * .815, 40 - k * 4, 14, fill=(146, 152, 138))
        pen.flush()
        im.alpha_composite(_hgrad("deep", 0, 200, (2, 10, 22)))
        p = ease(prog(t, 0, d))
        cx = W * .34 + W * .3 * p
        cy = H * .56 + 10 * math.sin(t * 1.2)
        squid(im, L, cx, cy, 1.0, rot=-4)
        dv = _spr("diver", int(W * .4), True, 4)
        dx, dy = cx + L * .12, cy - L * .3
        F.blit(im, dv, dx - dv.width / 2, dy - dv.height / 2)
        pen = K.Pen(im)
        sh_ = (dx + dv.width * .26, dy + 6)
        hand = (cx + L * .3, cy - L * .08)
        el = ((sh_[0] + hand[0]) / 2 + 20, (sh_[1] + hand[1]) / 2 - 10)
        pen.line([sh_, el, hand], (26, 34, 44), 18)                       # the diver's arm, hand flat on the mantle
        pen.ell(hand[0], hand[1], 16, 11, fill=(26, 34, 44))
        _bubbles(pen, t, dx + dv.width * .46, dy - 30, 9, 50, 300)
        pen.flush()
    return sc.get("depth", .3), ctx.idx, frame


# ----------------------------------------------------------------------------- many / handful: a population, a few seen alive
def _field(seed, n, depth_rng=(.1, .32)):
    rnd = random.Random(seed)
    out = []
    for _ in range(n):
        out.append((rnd.uniform(-.05, 1.05), rnd.uniform(.08, .92), rnd.uniform(*depth_rng), rnd.uniform(0, 6)))
    return sorted(out, key=lambda q: q[2])


def enc_many(sc, ctx):
    d = ctx.d
    rnd = random.Random(ctx.idx)
    fld = []
    for r_ in range(3):                                                  # a loose grid (no overlaps), three depth rows
        for c_ in range(4):
            fld.append(((c_ + .5) / 4 + rnd.uniform(-.06, .06), (r_ + .5) / 3 + rnd.uniform(-.06, .06), rnd.uniform(.14, .22), rnd.uniform(0, 6)))
    ctx.events += [(.1, "bubbles"), (d * .4, "ping")]

    def frame(t, im):
        im.alpha_composite(S._pool(W * .5, H * .5, 900, (50, 120, 140), 90))
        pts = []
        for j, (u, v, s_, ph) in enumerate(fld):
            x = (u * W + W * .2 - t * 70) % (W * 1.4) - W * .2
            y = v * H + 12 * math.sin(t * .9 + ph)
            eye, _ = squid(im, int(W * s_ / 8) * 8, x, y, .5, a=.85)
            pts.append(eye)
        q = ease(prog(t, d * .15, d * .75))
        order = sorted(range(len(pts)), key=lambda i: (round(fld[i][1] * 3), pts[i][0] * (1 if round(fld[i][1] * 3) % 2 else -1)))
        n = q * (len(order) - 1)
        pen = K.Pen(im)
        for k_, (a, b) in enumerate(zip(order, order[1:])):              # one thread runs through every animal: one population
            f = min(max(n - k_, 0), 1)
            if f > 0:
                pa, pb = pts[a], pts[b]
                pen.line([pa, (pa[0] + (pb[0] - pa[0]) * f, pa[1] + (pb[1] - pa[1]) * f)], GOLD + (200,), 4)
        for k_, i in enumerate(order):
            if k_ <= n + .5:
                pen.ell(pts[i][0], pts[i][1], 9, fill=GOLD)
        pen.flush()
    return sc.get("depth", .7), ctx.idx, frame


def enc_handful(sc, ctx):
    d = ctx.d
    fld = _field(ctx.idx + 11, 26, (.08, .2))
    lucky = [3, 11, 19, 23]
    times = [d * .25, d * .42, d * .58, d * .72]
    ctx.events += [(tm, "ping") for tm in times]

    def frame(t, im):
        im.alpha_composite(S._pool(W * .5, H * .5, 900, (50, 110, 130), 70))
        for j, (u, v, s, ph) in enumerate(fld):
            x = u * W + 20 * math.sin(t * .4 + ph)
            y = v * H + 10 * math.sin(t * .7 + ph)
            L = int(W * s / 8) * 8
            if j in lucky:
                k = lucky.index(j)
                on = ease(prog(t, times[k], times[k] + .4))
                F.blit(im, _squid(L, False, 0, "grey"), x - L * .525, y - L * .17, 1 - on)
                if on > 0:
                    eye, _ = squid(im, L, x, y, on, a=on)
                    S.soft_glow(im, eye[0], eye[1], 12 + 14 * on, (170, 230, 250), on)
            else:
                F.blit(im, _squid(L, False, 0, "grey"), x - L * .525, y - L * .17, .55)
    return sc.get("depth", .8), ctx.idx, frame


# ----------------------------------------------------------------------------- vanish / sink: into the dark
def enc_vanish(sc, ctx):
    d = ctx.d
    L = W * .56
    ctx.events += [(d * .6, "ping")]

    def frame(t, im):
        im.alpha_composite(S._pool(W * .45, H * .5, 900, (50, 120, 140), 100))
        fade = ease(prog(t, d * .1, d * .55)) * float(sc.get("fade_max", 1))   # fade_max < 1: body stays visible (r5: no one-dot ends)
        eyef = 1 - .85 * ease(prog(t, d * .62, d * .95)) * float(sc.get("fade_max", 1))
        cx = W * .52 - 40 * prog(t, 0, d)
        eye, _ = squid(im, L, cx, H * .52 + 8 * math.sin(t), .9 * (1 - fade), a=1 - fade * .97)
        S.soft_glow(im, eye[0], eye[1], 22, (170, 230, 250), eyef * (.3 + .7 * fade))
        pen = K.Pen(im, (eye[0] - 20, eye[1] - 20, eye[0] + 20, eye[1] + 20))
        pen.ell(eye[0], eye[1], 7, fill=(220, 244, 250, int(255 * eyef)))
        pen.flush()
    return sc.get("depth", .8), ctx.idx, frame


def enc_sink(sc, ctx):
    d = ctx.d
    L = W * .5
    ppm = 1.6
    ctx.events += [(.1, "bubbles"), (d * .6, "ping")]

    def frame(t, im):
        p = ease(prog(t, 0, d)) * float(sc.get("sink_max", 1))      # sink_max < 1: still in sight at the cut
        im.alpha_composite(S._pool(W * .45, H * .3 + H * .4 * p, 900, (50, 120, 140), int(110 - 20 * p)))
        k = 1 - .78 * p
        eye, _ = squid(im, L * k, W * .45, H * .3 + H * .45 * p, .9 * (1 - p), a=1 - .75 * p, rot=-10)
        S.soft_glow(im, eye[0], eye[1], 10 + 10 * p, (170, 230, 250), .2 + .8 * p)
        cur = 300 + 900 * p
        gx = W * .9
        pen = K.Pen(im)
        pen.line([(gx, 0), (gx, H)], (90, 120, 132), 2)
        for m in range(int((cur - 400) // 50) * 50, int(cur + 400), 50):
            yy = H * .5 + (m - cur) * ppm
            if m >= 0 and -20 < yy < H + 20:
                pen.line([(gx - (30 if m % 100 == 0 else 14), yy), (gx, yy)], (150, 176, 186), 3)
        pen.flush()
        for m in range(int((cur - 400) // 100) * 100, int(cur + 400), 100):
            yy = H * .5 + (m - cur) * ppm
            if m >= 0 and -20 < yy < H + 20:
                F.T(im, f"{m:,} M", gx - 44, yy, 26, F.MUTED, 1, "r", F.MONT, 2)
    return sc.get("depth", .8), ctx.idx, frame


ACTIONS = {"swim": enc_swim, "surface": enc_surface, "haul": enc_surface, "tear": enc_tear, "wrap": enc_wrap, "chop": enc_chop,
           "flee": enc_flee, "glide": enc_glide, "pair": enc_pair, "grab": enc_grab, "bite": enc_bite, "eat": enc_bite,
           "loom": enc_loom, "sonar": enc_sonar, "shake": enc_shake, "noise": enc_noise, "strobe": enc_strobe,
           "tear_free": enc_tear_free, "come_alive": enc_come_alive, "alarm": enc_alarm, "turn": enc_turn, "rise": enc_rise,
           "guide_out": enc_guide_out, "many": enc_many, "handful": enc_handful, "vanish": enc_vanish, "sink": enc_sink}
