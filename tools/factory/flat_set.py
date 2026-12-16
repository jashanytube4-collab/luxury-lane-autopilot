"""Abyss Archive engine batch 7 (director 2026-12-16, plan factory/plans/abyssarchive/giant-squid.yaml): the last stage sets.
Same look as flat_kinds / flat_lab: dark silhouette people, flat red squid with suckers, gold accent, warm lamp pools.

  new bgs    academy (arched windows, lectern, benches)   boat (rowboat on open sea, rocks, oars)   bathtub (wallpaper room)
             kitchen (tiles, shelf, table)   photo (dark light-table wall)   sub_interior (red cockpit + dome)   harbour (cut-away)
  new poses  shoot throw kneel lecture row boy photo photo_cap taste measure arms_crossed lower film cheer
  new props  deck: squid_surface harpoon muzzle_flash tail_piece tape monitor net line camera_box bait
             page: ledger handwriting nautilus_engraving arms_engraving page     shore: squid_beached flash
             sets: report easel_sketch bathtub squid_draped tripod_camera exposure plate grimace photo_grid photo_frame squid_at_bait
                   newspaper porthole squid_outside instruments squid_red boat tentacle arm (boat)
No prop writes words that repeat the narration (owner 2026-12-14); the tape's metre marks and the photo counter are the only digits."""
import math
import os
import random

from PIL import Image, ImageDraw, ImageFilter, ImageFont

from . import flat as F
from . import flat_kinds as K
from .tech import FONTS, ease, prog

W, H = F.W, F.H
GOLD, SQ, SQD, SQL, SIL = K.GOLD, K.SQ, K.SQD, K.SQL, K.SIL
INK, PARCH = K.INKC, K.PARCH
TAPE = (236, 196, 64)
BGS = ("academy", "boat", "bathtub", "kitchen", "photo", "sub_interior", "harbour")
POSES = ("shoot", "throw", "kneel", "lecture", "row", "boy", "photo", "photo_cap", "taste", "measure", "arms_crossed", "lower", "film", "cheer")
PROPS = ("squid_surface", "harpoon", "muzzle_flash", "tail_piece", "tape", "monitor", "net", "line", "camera_box", "bait", "ledger",
         "handwriting", "nautilus_engraving", "arms_engraving", "page", "squid_beached", "flash", "report", "easel_sketch", "bathtub",
         "squid_draped", "tripod_camera", "exposure", "plate", "grimace", "photo_grid", "photo_frame", "squid_at_bait", "newspaper",
         "porthole", "squid_outside", "instruments", "squid_red", "boat", "tentacle")
BACK = ("squid_surface", "camera_box", "bait", "squid_beached", "net", "porthole", "squid_outside", "squid_red", "boat", "easel_sketch")
# figure height / feet (fractions of H) per new bg
FIG = {"academy": (.5, .98), "boat": (.34, .8), "bathtub": (.58, 1.0), "kitchen": (.66, 1.04), "sub_interior": (.6, 1.06), "photo": (.5, 1.0),
       "harbour": (.3, .9)}
GUN = .68                                                       # boat gunwale (fraction of H)
_C = {}


def P(pen_or_im, box=None):
    return K.Pen(pen_or_im, box or (0, 0, W, H))


def _rot(px, py, cx, cy, a):
    c, s = math.cos(a), math.sin(a)
    return cx + (px - cx) * c - (py - cy) * s, cy + (px - cx) * s + (py - cy) * c


# ----------------------------------------------------------------------------- people
def figure(pen, x, fy, h, pose, t, flip=False, col=SIL, hat=None, k=0, swing=0.0):
    """silhouette like K.figure, with the batch-7 poses (kneel / row lower the body, boy is smaller, tools in hand)."""
    if pose == "boy":
        h *= .74
    s = -1 if flip else 1
    bob = math.sin(t * 2.1 + k) * h * .006
    if pose == "cheer":
        bob -= abs(math.sin(t * 6 + k)) * h * .03
    drop = {"kneel": .2 * h, "row": .16 * h}.get(pose, 0)
    lean = 0.0
    if pose == "row":
        lean = s * .06 * h * math.sin(t * 2.4 + k)
    elif pose == "taste" and t > 1.55:
        lean = -s * .05 * h * ease(prog(t, 1.55, 1.9))
    elif pose == "shoot":
        lean = -s * .015 * h * math.exp(-max(t - .3, 0) * 9) * (t > .3)
    hip = (x, fy - .47 * h + bob + drop)
    sh = (x + s * .012 * h + lean, fy - .775 * h + bob + drop)
    shake = .012 * h * math.sin(t * 30) * prog(t, 1.6, 1.7) * (1 - prog(t, 2.3, 2.5)) if pose == "taste" else 0
    head = (x + s * .022 * h + lean * 1.15 + shake, fy - .885 * h + bob + drop)
    if pose == "arms_crossed":
        head = (head[0] + s * .03 * h, head[1] + .035 * h + .01 * h * math.sin(t * 1.5 + k))
    step = math.sin(t * 1.3 + k) * .006 * h
    if pose == "kneel":
        kn = (x + s * .15 * h, fy - .2 * h)
        pen.line([hip, kn, (kn[0] + s * .01 * h, fy)], col, .078 * h)
        pen.ell(kn[0] + s * .04 * h, fy - .012 * h, .045 * h, .022 * h, fill=col)
        bk = (x - s * .04 * h, fy - .03 * h)
        pen.line([hip, bk, (x - s * .24 * h, fy - .01 * h)], col, .074 * h)
    elif pose == "row":
        for o in (-.012, .02):
            kn = (x + s * .2 * h, hip[1] + o * h - .04 * h)
            pen.line([(hip[0], hip[1] + o * h), kn, (kn[0] + s * .04 * h, fy)], col, .074 * h)
    else:
        pen.line([hip, (x - .05 * h + step, fy)], col, .078 * h)
        pen.line([hip, (x + .055 * h - step, fy)], col, .078 * h)
        pen.ell(x - .05 * h + step + s * .02 * h, fy - .012 * h, .045 * h, .022 * h, fill=col)
        pen.ell(x + .055 * h - step + s * .02 * h, fy - .012 * h, .045 * h, .022 * h, fill=col)
    pen.poly([(sh[0] - .078 * h, sh[1] - .01 * h), (sh[0] + .078 * h, sh[1] - .01 * h), (hip[0] + .088 * h, hip[1] + .07 * h),
              (hip[0] - .088 * h, hip[1] + .07 * h)], col)
    pen.ell(head[0], head[1], .072 * h, fill=col)
    if hat == "cap":
        pen.ell(head[0] - s * .005 * h, head[1] - .05 * h, .078 * h, .03 * h, fill=col)
        pen.poly([(head[0], head[1] - .04 * h), (head[0] + s * .11 * h, head[1] - .035 * h), (head[0] + s * .1 * h, head[1] - .022 * h),
                  (head[0], head[1] - .025 * h)], col)
    elif hat == "top":
        pen.poly([(head[0] - .055 * h, head[1] - .05 * h), (head[0] + .055 * h, head[1] - .05 * h), (head[0] + .05 * h, head[1] - .17 * h),
                  (head[0] - .05 * h, head[1] - .17 * h)], col)
        pen.poly([(head[0] - .1 * h, head[1] - .045 * h), (head[0] + .1 * h, head[1] - .045 * h), (head[0] + .1 * h, head[1] - .065 * h),
                  (head[0] - .1 * h, head[1] - .065 * h)], col)
    w8 = math.sin(t * 3 + k)
    front, back, tool = (12, 6), (-8, 2), None
    if pose == "shoot":
        kick = 10 * math.exp(-max(t - .3, 0) * 9) * (t > .3) + 10 * math.exp(-max(t - 1.7, 0) * 9) * (t > 1.7)
        front, back, tool = (92 - kick, -6 + kick * .4), (78 - kick, 12), "rifle"
    elif pose == "throw":
        tr = swing or .9
        if t < tr - .55:
            a_ = 205 + 6 * math.sin(t * 3 + k)
        elif t < tr:
            a_ = 205 - 95 * ease(prog(t, tr - .55, tr))
        else:
            a_ = 110 - 50 * ease(prog(t, tr, tr + .5))
        front, back, tool = (a_, 0), (70, 30), ("harpoon" if t < tr else None)
    elif pose == "kneel":
        front, back = (48 + 6 * w8, 8), (20, 40)
    elif pose == "lecture":
        front, back, tool = (100 + 28 * math.sin(t * 2.2 + k), 30 + 10 * w8), (12, 70), "paper"
    elif pose == "row":
        r_ = math.sin(t * 2.4 + k)
        front, back = (66 - 18 * r_, 10), (60 - 18 * r_, 14)
    elif pose == "boy":
        front, back = (64 + 8 * math.sin(t * 5 + k), 60), (40, 50)
    elif pose == "photo":
        front, back, tool = (86, 92), (160 + 4 * w8, 10), "camera"
    elif pose == "photo_cap":
        reach = ease(prog(t, 2.2, 2.6))
        front, back, tool = (70 + 22 * reach, 40 - 30 * reach), (16, 50), "cap"
    elif pose == "taste":
        if t < 1.5:
            lift = ease(prog(t, .2, .8)) * (1 - ease(prog(t, 1.2, 1.5)) * .2)
            front = (40 + 0 * lift, 50 + 105 * lift)
        else:
            front = (40 - 14 * ease(prog(t, 1.5, 1.8)), 150 - 100 * ease(prog(t, 1.5, 1.8)))
        back, tool = (20, 20), "fork"
    elif pose == "measure":
        front, back, tool = (62 + 4 * w8, 22), (52, 30), "tapecase"
    elif pose == "arms_crossed":
        front, back = (6 + 2 * w8, 4), (-5, 6)                    # arms hang, head bowed: found nothing
    elif pose == "lower":
        o = 14 * math.sin(t * 3.2 + k)
        front, back = (68 + o, 18), (62 - o, 26)
    elif pose == "film":
        front, back, tool = (88, 74), (80, 82), "vcam"
    elif pose == "cheer":
        front, back = (168 + 12 * math.sin(t * 6 + k), 6), (158 + 12 * math.sin(t * 6 + k + 1.3), 12)
    for (a, b), wd in ((back, .05), (front, .056)):
        ux, uy = K._dirv(a, s)
        el = (sh[0] + ux * .27 * h, sh[1] + uy * .27 * h)
        fx, fy_ = K._dirv(a + b, s)
        hd = (el[0] + fx * .25 * h, el[1] + fy_ * .25 * h)
        pen.line([sh, el, hd], col, wd * h)
        pen.ell(hd[0], hd[1], .03 * h, fill=col)
        if (a, b) == back and pose == "photo":
            pen.line([hd, (hd[0], hd[1] - .08 * h)], (60, 60, 60), .012 * h)
            pen.poly([(hd[0] - .07 * h, hd[1] - .08 * h), (hd[0] + .07 * h, hd[1] - .08 * h), (hd[0] + .035 * h, hd[1] - .13 * h),
                      (hd[0] - .035 * h, hd[1] - .13 * h)], (196, 198, 200))
        if (a, b) != front or not tool:
            continue
        if tool == "rifle":
            ex, ey = K._dirv(a + b - 4, s)
            pen.line([(hd[0] - ex * .2 * h, hd[1] - ey * .2 * h), (hd[0] + ex * .34 * h, hd[1] + ey * .34 * h)], (40, 32, 26), .026 * h)
            pen.poly([(hd[0] - ex * .2 * h, hd[1] - ey * .2 * h - .02 * h), (hd[0] - ex * .34 * h, hd[1] - ey * .34 * h + .03 * h),
                      (hd[0] - ex * .2 * h, hd[1] - ey * .2 * h + .04 * h)], (70, 50, 34))
        elif tool == "harpoon":
            ex, ey = K._dirv(a + b, s)
            tail, tip = (hd[0] - ex * .45 * h, hd[1] - ey * .45 * h), (hd[0] + ex * .45 * h, hd[1] + ey * .45 * h)
            pen.line([tail, tip], (110, 84, 58), .02 * h)
            harpoon_head(pen, tip, (ex, ey), .09 * h)
        elif tool == "paper":
            pen.poly([(hd[0] - s * .08 * h, hd[1] - .1 * h), (hd[0] + s * .03 * h, hd[1] - .11 * h), (hd[0] + s * .04 * h, hd[1] + .03 * h),
                      (hd[0] - s * .07 * h, hd[1] + .04 * h)], (214, 202, 172))
        elif tool == "camera":
            pen.poly([(hd[0] - .04 * h, hd[1] - .05 * h), (hd[0] + .05 * h, hd[1] - .05 * h), (hd[0] + .05 * h, hd[1] + .03 * h),
                      (hd[0] - .04 * h, hd[1] + .03 * h)], (34, 30, 28))
            pen.ell(hd[0] + s * .055 * h, hd[1] - .01 * h, .022 * h, fill=(90, 96, 104))
        elif tool == "cap":
            if t < 2.6:
                pen.ell(hd[0] + s * .02 * h, hd[1], .022 * h, fill=(20, 18, 18))
        elif tool == "fork":
            ex, ey = K._dirv(a + b + 20, s)
            tip = (hd[0] + ex * .1 * h, hd[1] + ey * .1 * h)
            pen.line([hd, tip], (196, 196, 200), .008 * h)
            if t < 1.0:
                pen.ell(tip[0], tip[1], .016 * h, fill=(236, 226, 214))
        elif tool == "tapecase":
            pen.poly([(hd[0] - .03 * h, hd[1] - .03 * h), (hd[0] + .03 * h, hd[1] - .03 * h), (hd[0] + .03 * h, hd[1] + .03 * h),
                      (hd[0] - .03 * h, hd[1] + .03 * h)], TAPE)
        elif tool == "vcam":
            pen.poly([(hd[0] - .05 * h, hd[1] - .045 * h), (hd[0] + s * .09 * h, hd[1] - .045 * h), (hd[0] + s * .09 * h, hd[1] + .035 * h),
                      (hd[0] - .05 * h, hd[1] + .035 * h)], (38, 36, 34))
            pen.ell(hd[0] + s * .1 * h, hd[1] - .005 * h, .026 * h, fill=(70, 80, 92))
            if math.sin(t * 6) > 0:
                pen.ell(hd[0], hd[1] - .06 * h, .01 * h, fill=(230, 40, 40))


def harpoon_head(pen, tip, d, s, col=(196, 200, 204)):
    ex, ey = d
    nx, ny = -ey, ex
    pen.poly([(tip[0] + ex * s, tip[1] + ey * s), (tip[0] + nx * s * .45, tip[1] + ny * s * .45), (tip[0] - ex * s * .35, tip[1] - ey * s * .35),
              (tip[0] - nx * s * .45, tip[1] - ny * s * .45)], col)


def hands(f, bg):
    """approximate front-hand position of a standing figure (for props that hang from a hand)."""
    hh, fy = FIG.get(bg, ({"page": .62, "shore": .4}.get(bg, .4), {"page": 1.02, "shore": .9}.get(bg, .93)))
    s = -1 if f.get("flip") else 1
    x = f.get("x", .5) * W
    return x + s * .4 * hh * H, (fy - .7 * hh) * H


# ----------------------------------------------------------------------------- squid bits
def squid_img(L, mode="lit", flip=False, rot=0):
    k = ("sq", int(L), mode, flip, round(rot))
    if k not in _C:
        sp, _ = F.sprite("squid", int(L), flip)
        if mode == "pale":                                     # dead on the sand: faded, dull
            from PIL import ImageEnhance
            g = ImageEnhance.Color(sp).enhance(.45)
            g = ImageEnhance.Brightness(g).enhance(1.12)
            g.putalpha(sp.getchannel("A"))
            sp = g
        elif mode == "photo":                                  # deep-blue snapshot look
            g = Image.new("RGBA", sp.size, (226, 120, 110, 255))
            g.putalpha(sp.getchannel("A"))
            sp = Image.blend(sp, g, .35)
        if rot:
            sp = sp.rotate(rot, resample=Image.BICUBIC, expand=True)
        _C[k] = sp
    return _C[k]


def arm_line(x0, y0, x1, y1, bend, t, k, n=26, wav=10):
    pts = K.cubic((x0, y0), (x0 + (x1 - x0) * .3, y0 + bend), (x0 + (x1 - x0) * .7, y1 - bend * .6), (x1, y1), n)
    return [(px + math.sin(t * 2.4 + k + i * .4) * wav * i / n, py) for i, (px, py) in enumerate(pts)]


# ----------------------------------------------------------------------------- backgrounds
def _academy_static():
    if "academy" not in _C:
        im = K.vgrad("academy", (58, 62, 58), (30, 32, 30)).copy().convert("RGBA")
        p = P(im)
        p.poly([(0, .045 * H), (W, .045 * H), (W, .065 * H), (0, .065 * H)], (128, 100, 56))              # gilt cornice
        for cx in (.16, .5, .84):
            x0, x1, top, bot = cx * W - 130, cx * W + 130, .14 * H, .56 * H
            p.poly([(x0 - 18, top + 130), (x1 + 18, top + 130), (x1 + 18, bot + 18), (x0 - 18, bot + 18)], (84, 70, 52))
            p.ell(cx * W, top + 130, 148, 148, fill=(84, 70, 52))
            p.poly([(x0, top + 130), (x1, top + 130), (x1, bot), (x0, bot)], (44, 70, 96))
            p.ell(cx * W, top + 130, 130, 130, fill=(44, 70, 96))
            p.poly([(x0, bot - 4), (x1, bot - 4), (x1, bot + 200), (x0, bot + 200)], (84, 70, 52))
            for j in range(1, 4):
                p.line([(x0 + j * 65, top), (x0 + j * 65, bot)], (84, 70, 52), 7)
            for y in (top + 130, top + 260, bot - 100):
                p.line([(x0, y), (x1, y)], (84, 70, 52), 7)
            p.poly([(x0 + 20, top + 150), (x0 + 60, top + 150), (x0 + 30, bot - 20), (x0 + 10, bot - 20)], (90, 120, 146, 90))   # glass sheen
        for px in (.33, .67):                                                                     # pilasters
            p.poly([(px * W - 34, .07 * H), (px * W + 34, .07 * H), (px * W + 34, .62 * H), (px * W - 34, .62 * H)], (70, 72, 66))
            p.poly([(px * W - 46, .07 * H), (px * W + 46, .07 * H), (px * W + 40, .1 * H), (px * W - 40, .1 * H)], (128, 100, 56))
        p.poly([(0, .62 * H), (W, .62 * H), (W, .86 * H), (0, .86 * H)], (66, 48, 34))              # wainscot
        for x in range(30, W, 240):
            p.poly([(x, .65 * H), (x + 200, .65 * H), (x + 200, .83 * H), (x, .83 * H)], (76, 56, 40))
        p.line([(0, .62 * H), (W, .62 * H)], (128, 100, 56), 5)
        p.poly([(0, .86 * H), (W, .86 * H), (W, H), (0, H)], (52, 38, 28))
        p.flush()
        _C["academy"] = im
    return _C["academy"]


def _bathroom_static():
    if "bathtub" not in _C:
        im = K.vgrad("bathroom", (70, 88, 80), (46, 58, 54)).copy().convert("RGBA")
        p = P(im)
        for x in range(0, W, 64):
            p.poly([(x, 0), (x + 22, 0), (x + 22, .62 * H), (x, .62 * H)], (62, 78, 72))
        for j, y in enumerate(range(40, int(.6 * H), 90)):
            for x in range(32 + (j % 2) * 32, W, 128):
                p.poly([(x, y - 9), (x + 7, y), (x, y + 9), (x - 7, y)], (150, 128, 76, 150))
        p.poly([(0, .6 * H), (W, .6 * H), (W, .63 * H), (0, .63 * H)], (98, 72, 50))                 # dado rail
        p.poly([(0, .63 * H), (W, .63 * H), (W, .86 * H), (0, .86 * H)], (74, 56, 42))
        for x in range(20, W, 200):
            p.poly([(x, .66 * H), (x + 170, .66 * H), (x + 170, .83 * H), (x, .83 * H)], (84, 64, 48))
        p.poly([(0, .86 * H), (W, .86 * H), (W, H), (0, H)], (96, 72, 52))                          # floorboards
        for j in range(6):
            y = .87 * H + j ** 1.3 * 16
            p.line([(0, y), (W, y)], (74, 54, 40), 2)
        sx, sy = .46 * W, .28 * H                                                                   # gas sconce
        p.line([(sx, sy + 40), (sx, sy + 90)], (128, 100, 56), 8)
        p.poly([(sx - 26, sy), (sx + 26, sy), (sx + 18, sy + 44), (sx - 18, sy + 44)], (230, 214, 170))
        p.flush()
        _C["bathtub"] = im
    return _C["bathtub"]


def _kitchen_static():
    if "kitchen" not in _C:
        im = K.vgrad("kitchen", (96, 86, 70), (58, 50, 40)).copy().convert("RGBA")
        p = P(im)
        for y in range(0, int(.66 * H), 70):
            p.line([(0, y), (W, y)], (112, 102, 84), 3)
        for j, y in enumerate(range(0, int(.66 * H), 70)):
            for x in range((j % 2) * 70, W, 140):
                p.line([(x, y), (x, y + 70)], (112, 102, 84), 3)
        p.poly([(.08 * W, .1 * H), (.24 * W, .1 * H), (.24 * W, .42 * H), (.08 * W, .42 * H)], (64, 50, 38))   # window
        p.poly([(.09 * W, .115 * H), (.23 * W, .115 * H), (.23 * W, .405 * H), (.09 * W, .405 * H)], (40, 62, 86))
        p.line([(.16 * W, .115 * H), (.16 * W, .405 * H)], (64, 50, 38), 8)
        p.line([(.09 * W, .26 * H), (.23 * W, .26 * H)], (64, 50, 38), 8)
        p.poly([(.62 * W, .2 * H), (.97 * W, .2 * H), (.97 * W, .22 * H), (.62 * W, .22 * H)], (80, 58, 40))   # shelf
        for j, (px, r, c) in enumerate(((.66, 44, (168, 96, 56)), (.74, 34, (150, 84, 50)), (.82, 50, (176, 104, 60)), (.91, 30, (120, 130, 128)))):
            p.poly([(px * W - r, .2 * H - r * 1.4), (px * W + r, .2 * H - r * 1.4), (px * W + r * .9, .2 * H), (px * W - r * .9, .2 * H)], c)
            p.line([(px * W - r * 1.1, .2 * H - r * 1.4), (px * W + r * 1.1, .2 * H - r * 1.4)], (c[0] + 30, c[1] + 26, c[2] + 20), 6)
        for j in range(3):                                                                           # hanging ladles
            hx = .68 * W + j * 70
            p.line([(hx, .24 * H), (hx, .38 * H)], (150, 150, 146), 6)
            p.ell(hx, .4 * H, 18, 14, fill=(150, 150, 146))
        p.poly([(0, .9 * H), (W, .9 * H), (W, H), (0, H)], (70, 56, 44))
        p.flush()
        _C["kitchen"] = im
    return _C["kitchen"]


def _photo_static():
    if "photo" not in _C:
        im = K.vgrad("photowall", (30, 46, 58), (14, 22, 30)).copy().convert("RGBA")
        p = P(im)
        for x in range(0, W, 120):
            p.line([(x, 0), (x, H)], (40, 58, 70, 120), 2)
        for y in range(0, H, 120):
            p.line([(0, y), (W, y)], (40, 58, 70, 120), 2)
        p.flush()
        glow = K._glow(int(.5 * W), int(.45 * H), 900, (120, 170, 200), "photo")
        im.alpha_composite(glow)
        _C["photo"] = im
    return _C["photo"]


def _sub_static():
    if "sub" not in _C:
        im = K.vgrad("subin", (58, 22, 24), (22, 8, 10)).copy().convert("RGBA")
        p = P(im)
        for j in range(5):                                                                           # hull ribs
            x = .04 * W + j * .1 * W
            p.line(LAB_arc(x + 600, .5 * H, 640 - j * 30, .75 * H, 150, 210), (30, 12, 14), 18)
        for j in range(8):
            p.ell(.06 * W + j * 60, .12 * H, 8, fill=(90, 40, 40))
        p.flush()
        _C["sub"] = im
    return _C["sub"]


def LAB_arc(cx, cy, rx, ry, a0, a1, n=30):
    return [(cx + rx * math.cos(math.radians(a0 + (a1 - a0) * i / n)), cy + ry * math.sin(math.radians(a0 + (a1 - a0) * i / n)))
            for i in range(n + 1)]


def _harbour_static():
    if "harbour" not in _C:
        im = Image.new("RGBA", (W, H))
        sky = K.vgrad("hsky", (120, 168, 190), (196, 214, 214), int(.33 * H))
        im.paste(sky, (0, 0))
        p = P(im)
        rnd = random.Random(5)
        pts = [(0, .2 * H)] + [(x, .2 * H - abs(math.sin(x / 260)) * 90 - rnd.uniform(0, 30)) for x in range(0, W + 80, 80)] + [(W, .33 * H), (0, .33 * H)]
        p.poly(pts, (112, 136, 150))                                                                 # far mountains
        p.poly([(x, y + 40) for x, y in pts[:-2]] + [(W, .33 * H), (0, .33 * H)], (88, 112, 124))
        p.poly([(.62 * W, .26 * H), (W, .26 * H), (W, .33 * H), (.62 * W, .33 * H)], (86, 84, 80))     # quay
        for j in range(5):
            bx = .66 * W + j * 120
            p.poly([(bx, .26 * H - 60 - j % 2 * 30), (bx + 90, .26 * H - 60 - j % 2 * 30), (bx + 90, .26 * H), (bx, .26 * H)],
                   ((150, 140, 126), (128, 120, 110))[j % 2])
        for j in range(4):
            p.ell(.64 * W + j * 90, .255 * H, 10, 8, fill=(40, 40, 40))
        uw = K.vgrad("hwater", (54, 132, 140), (16, 62, 72), H - int(.33 * H))
        p.flush()
        im.paste(uw, (0, int(.33 * H)))
        p = P(im, (0, int(.8 * H), W, H))
        bed = [(0, .88 * H)] + [(x, .87 * H + math.sin(x / 140) * 14) for x in range(0, W + 60, 60)] + [(W, H), (0, H)]
        p.poly(bed, (112, 112, 96))
        for j in range(14):
            rx = rnd.uniform(0, W)
            p.ell(rx, .9 * H + rnd.uniform(0, 40), rnd.uniform(20, 60), rnd.uniform(12, 30), fill=(84, 88, 80))
        p.flush()
        _C["harbour"] = im
    return _C["harbour"]


def background(bg, im, t, motion, light):
    if bg == "academy":
        im.paste(_academy_static(), (0, 0))
        fl = .85 + .15 * math.sin(t * 9) if "lamp" in motion else 1
        F.blit(im, K._glow(int(.5 * W), int(.1 * H), 760, (255, 200, 120), "academy"), 0, 0, fl)
        pen = P(im, (int(.5 * W) - 200, 0, int(.5 * W) + 200, int(.2 * H)))                           # chandelier
        pen.line([(.5 * W, 0), (.5 * W, .08 * H)], (60, 50, 36), 5)
        pen.line(LAB_arc(.5 * W, .08 * H, 150, 40, 0, 180), (150, 118, 60), 6)
        for j in range(5):
            cx = .5 * W - 150 + j * 75
            cy = .08 * H + 40 * math.sin(math.pi * j / 4) - 4
            pen.ell(cx, cy - 16, 8, 14 * (1 + .12 * math.sin(t * 13 + j)), fill=(255, 220, 140))
        pen.flush()
    elif bg == "boat":
        _sea_day(im, t, .5)
    elif bg == "bathtub":
        im.paste(_bathroom_static(), (0, 0))
        fl = .85 + .15 * math.sin(t * 9) if "lamp" in motion or light == "lamp" else 1
        F.blit(im, K._glow(int(.46 * W), int(.3 * H), 620, (255, 200, 120), "sconce"), 0, 0, fl)
    elif bg == "kitchen":
        im.paste(_kitchen_static(), (0, 0))
        fl = .85 + .15 * math.sin(t * 9) if "lamp" in motion or light == "lamp" else 1
        F.blit(im, K._glow(int(.5 * W), int(.2 * H), 700, (255, 196, 120), "kitchen"), 0, 0, fl)
        pen = P(im, (int(.5 * W) - 80, 0, int(.5 * W) + 80, int(.26 * H)))
        pen.line([(.5 * W, 0), (.5 * W, .14 * H)], (40, 32, 26), 4)
        pen.poly([(.5 * W - 60, .2 * H), (.5 * W + 60, .2 * H), (.5 * W + 26, .14 * H), (.5 * W - 26, .14 * H)], (54, 70, 60))
        pen.ell(.5 * W, .205 * H, 22, 10, fill=(255, 226, 160))
        pen.flush()
    elif bg == "photo":
        im.paste(_photo_static(), (0, 0))
    elif bg == "sub_interior":
        im.paste(_sub_static(), (0, 0))
        F.blit(im, K._glow(int(.3 * W), int(.25 * H), 640, (255, 60, 50), "subred"), 0, 0, .75 + .1 * math.sin(t * 2))
    elif bg == "harbour":
        im.paste(_harbour_static(), (0, 0))
        r = F.rays()
        ox = int((t * 14) % W)
        lay = r.crop((ox, 0, ox + W, H - int(.33 * H)))
        im.alpha_composite(lay, (0, int(.33 * H)))
        pen = P(im, (0, int(.3 * H), W, int(.37 * H)))
        pts = [(x, .33 * H + math.sin(x / 80 + t * 2) * 5) for x in range(-20, W + 40, 30)]
        pen.line(pts, (220, 236, 236), 5)
        pen.flush()
        pen = P(im, (0, int(.5 * H), W, H))
        for j in range(9):                                                                           # kelp swaying
            bx = (j * 233 + 90) % W
            pts = [(bx + math.sin(t * 1.3 + j + i * .5) * i * 3, .92 * H - i * 22) for i in range(10 + j % 4)]
            pen.line(pts, (52, 92, 58), 10)
        for i in range(40):                                                                          # floating particles
            h1 = (i * 7919) % 10007
            pen.ell((h1 * 13 % W + t * (6 + i % 5 * 3)) % W, .5 * H + (h1 * 7 % int(.5 * H) - t * 12) % (.5 * H), 2, fill=(200, 230, 230, 90))
        pen.flush()


def _sea_day(im, t, hz):
    im.paste(K.vgrad("skyday", *K.SKY["day"]), (0, 0))
    pen = P(im)
    rnd = random.Random(9)
    pts = [(0, hz * H)] + [(x, hz * H - 40 - abs(math.sin(x / 210)) * 70 - rnd.uniform(0, 14)) for x in range(0, int(.5 * W), 60)] + [(.5 * W, hz * H)]
    pen.poly(pts, (82, 110, 104))                                                                     # far coast (cliffs)
    pen.poly([(0, hz * H), (W, hz * H), (W, H), (0, H)], K.SEA["day"])
    for j in range(12):
        f = j / 12
        yy = hz * H + 12 + f * f * .46 * H
        ox = (t * (16 + j * 6) + j * 97) % 300
        for xx in range(-300, W + 300, 300):
            pen.line([(xx + ox, yy), (xx + ox + 90 + j * 8, yy)], (150, 200, 210, 110), 3)
    pen.flush()


def _boat_geom(t):
    tilt = math.radians(1.6) * math.sin(t * 1.1)
    bob = 6 * math.sin(t * 1.1 + .7)
    return tilt, bob


def _row_hand(f, t, gy):
    """the front hand of a `row` figure in the boat (same maths as figure())."""
    h, k = FIG["boat"][0] * H, 0
    s = -1 if f.get("flip") else 1
    x = f.get("x", .5) * W
    fy = FIG["boat"][1] * H + (gy - GUN * H)
    return x, fy, h, s


def boat_hull(im, t, x0=.2, x1=.8):
    tilt, bob = _boat_geom(t)
    cx, gy = (x0 + x1) / 2 * W, GUN * H + bob
    L = (x1 - x0) * W
    R = lambda px, py: _rot(px, py, cx, gy, tilt)
    hull = [R(cx - L / 2 - 20, gy - 18), R(cx + L / 2 + 40, gy - 40), R(cx + L / 2 + 10, gy + 40), R(cx + L / 3, gy + .12 * H),
            R(cx - L / 3, gy + .12 * H), R(cx - L / 2, gy + 60)]
    pen = P(im, (int(cx - L / 2 - 120), int(gy - 140), int(cx + L / 2 + 120), int(gy + .2 * H)))
    pen.poly(hull, (92, 64, 44))
    for j in range(1, 4):
        f = j / 4
        pen.line([R(cx - L / 2 + 10 * f, gy - 18 + f * 76), R(cx, gy + f * .11 * H), R(cx + L / 2 + 20 - f * 30, gy - 40 + f * 76)], (70, 48, 34), 3)
    pen.line([R(cx - L / 2 - 20, gy - 18), R(cx, gy - 6), R(cx + L / 2 + 40, gy - 40)], (140, 100, 66), 12)          # gunwale
    pen.line([R(cx - L / 2 - 10, gy + 4), R(cx, gy + 14), R(cx + L / 2 + 30, gy - 16)], (54, 110, 118), 8)           # painted strake
    pen.flush()
    return tilt, bob, (cx, gy, L)


def water_front(im, t, y=.75):
    pen = P(im, (0, int(y * H) - 30, W, H))
    pts = [(x, y * H + math.sin(x / 70 + t * 2.2) * 7) for x in range(-20, W + 40, 30)]
    pen.poly(pts + [(W + 40, H), (-20, H)], K.SEA["day"] + (200,))
    pen.line(pts, (210, 232, 236, 220), 5)
    pen.flush()


def front(bg, im, t, motion, figs):
    """drawn after the people: furniture that hides their legs."""
    if bg == "boat":
        tilt, bob, (cx, gy, L) = boat_hull(im, t)
        pen = P(im)
        for f in figs:
            if f.get("pose") != "row":
                continue
            s = -1 if f.get("flip") else 1
            x_, fy_, h, s = _row_hand(f, t, gy)
            kk = figs.index(f) * 1.7 + len(figs)
            r_ = math.sin(t * 2.4 + kk)
            lean = s * .06 * h * r_
            sh = (x_ + s * .012 * h + lean, fy_ - .775 * h + math.sin(t * 2.1 + kk) * h * .006 + .16 * h)
            a_ = 66 - 18 * r_
            ux, uy = K._dirv(a_, s)
            fx, fz = K._dirv(a_ + 10, s)
            hx, hy = sh[0] + ux * .27 * h + fx * .25 * h, sh[1] + uy * .27 * h + fz * .25 * h
            bx, by = hx + s * (160 * r_ - 60), gy + .13 * H - 20 * max(0, -r_)
            pen.line([(hx, hy), (bx, by)], (140, 104, 70), 9)
            pen.poly([(bx - 14, by - 10), (bx + 14, by - 10), (bx + 10, by + 46), (bx - 10, by + 46)], (140, 104, 70))
            if r_ > .6:
                pen.ell(bx, gy + .12 * H, 40, 8, outline=(220, 236, 236, 160), width=3)
        pen.flush()
        water_front(im, t, .76)
    elif bg == "academy":
        pen = P(im, (0, int(.55 * H), W, H))
        lx = .37 * W
        pen.poly([(lx - 90, .66 * H), (lx + 90, .66 * H), (lx + 70, H), (lx - 70, H)], (82, 58, 40))                # lectern
        pen.poly([(lx - 110, .64 * H), (lx + 110, .62 * H), (lx + 110, .67 * H), (lx - 110, .68 * H)], (104, 74, 50))
        pen.line([(lx - 70, .8 * H), (lx + 70, .8 * H)], (128, 100, 56), 4)
        pen.poly([(.47 * W, .84 * H), (.98 * W, .84 * H), (.98 * W, H), (.47 * W, H)], (40, 30, 24))                # bench back
        pen.line([(.47 * W, .84 * H), (.98 * W, .84 * H)], (96, 72, 50), 6)
        pen.flush()
    elif bg == "kitchen":
        pen = P(im, (0, int(.65 * H), W, H))
        pen.poly([(.28 * W, .705 * H), (.95 * W, .705 * H), (.95 * W, .73 * H), (.28 * W, .73 * H)], (128, 94, 62))
        pen.poly([(.3 * W, .73 * H), (.93 * W, .73 * H), (.93 * W, H), (.3 * W, H)], (82, 60, 42))
        for x in (.34, .89):
            pen.poly([(x * W - 20, .73 * H), (x * W + 20, .73 * H), (x * W + 20, H), (x * W - 20, H)], (66, 48, 34))
        pen.flush()
    elif bg == "sub_interior":
        pen = P(im, (0, int(.7 * H), int(.62 * W), H))
        pen.poly([(0, .78 * H), (.6 * W, .74 * H), (.6 * W, H), (0, H)], (34, 26, 28))
        pen.line([(0, .78 * H), (.6 * W, .74 * H)], (90, 60, 60), 6)
        pen.flush()
    elif bg == "harbour":
        pass


# ----------------------------------------------------------------------------- props
def layer(name, bg):
    if name == "arm":
        return "back"
    if name == "tape" and bg == "boat":
        return "front"
    return "back" if name in BACK else "front"


def _script_font(size):
    k = ("sf", size)
    if k not in _C:
        win = os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts", "segoesc.ttf")
        try:
            _C[k] = ImageFont.truetype(win, size)
        except OSError:
            _C[k] = ImageFont.truetype(str(FONTS / "Cinzel-Bold.ttf"), size)
    return _C[k]


def _engr_lines(kind, x0, y0, w, h):
    """polylines (in page space) of the old book illustration: the submarine or the arms around it."""
    out = []
    cy = y0 + h * .5
    if kind == "sub":
        top = [(x0 + w * (.12 + .76 * i / 30), cy - h * .14 * math.sin(math.pi * i / 30) ** .6) for i in range(31)]
        bot = [(x0 + w * (.12 + .76 * i / 30), cy + h * .14 * math.sin(math.pi * i / 30) ** .6) for i in range(31)]
        out += [top, bot[::-1]]
        out.append([(x0 + w * .88, cy), (x0 + w * .97, cy - h * .02), (x0 + w * .88, cy + h * .03)])             # ram
        out.append([(x0 + w * .42, cy - h * .13), (x0 + w * .46, cy - h * .25), (x0 + w * .58, cy - h * .25), (x0 + w * .62, cy - h * .13)])
        for j in range(6):
            out.append(LAB_arc(x0 + w * (.22 + j * .1), cy - h * .02, 9, 9, 0, 360, 12))
        for j in range(14):                                                                         # hatching
            xx = x0 + w * (.16 + j * .05)
            out.append([(xx, cy + h * .06), (xx + w * .03, cy + h * .12)])
        out.append([(x0 + w * .12, cy), (x0 + w * .05, cy - h * .08), (x0 + w * .05, cy + h * .08), (x0 + w * .12, cy)])
        for j in range(8):                                                                           # sea lines
            yy = y0 + h * (.12 + j * .1)
            out.append([(x0 + w * .02, yy), (x0 + w * .1, yy - 3), (x0 + w * .2, yy)])
    else:
        for j in range(7):
            sx = x0 + w * (.2 + j * .1)
            a = j * .9
            out.append([(sx + math.sin(a + i * .5) * 30 + i * 4, y0 + h * .95 - i * h * .06) for i in range(13)])
        out.append(LAB_arc(x0 + w * .55, y0 + h * .86, w * .1, h * .06, 0, 360, 24))
        out.append(LAB_arc(x0 + w * .52, y0 + h * .84, 12, 12, 0, 360, 12))
    return out


def _engr_arms(pen, x0, y0, w, h, g, t):
    """old-book squid arms: rise from under the hull, wrap over it and curl (ink-brown, with sucker dots)."""
    if g <= 0:
        return
    cy = y0 + h * .5
    for j in range(5):
        bx = x0 + w * (.22 + j * .14)
        top = h * (.26 + .1 * ((j * 2) % 3))
        end = (bx + 40 + 18 * (j % 3), cy - h * (.02 + .07 * ((j + 1) % 3)))
        pts = K.cubic((bx - 30 - j * 8, y0 + h * .98), (bx - 80 + j * 10, cy + h * .3), (bx - 50 + j * 12, cy - top), end, 22)
        cx_, cy_ = end                                                   # curled tip
        sgn = 1 if j % 2 else -1
        pts += [(cx_ + sgn * 14 * math.sin(a), cy_ + 14 - 14 * math.cos(a)) for a in (0.6, 1.2, 1.8, 2.4, 3.0)]
        pts = [(px + math.sin(t * 2 + j + i * .4) * 2, py) for i, (px, py) in enumerate(pts)]
        K.tentacle(pen, K.grow(pts, min(g * 1.25 - j * .06, 1)), 16, 4, col=(110, 46, 34), sucker=(214, 190, 150), side=1 if j % 2 else -1)
    pen.ell(x0 + w * .5, y0 + h * .92, w * .12 * min(g * 2, 1), h * .06 * min(g * 2, 1), fill=(110, 46, 34))


def _stroke_all(pen, lines, g, col, w):
    tot = len(lines)
    for i, ln in enumerate(lines):
        gi = g * tot - i
        if gi > 0:
            from . import flat_lab as LAB
            LAB.stroke(pen, ln, min(gi, 1), col, w)


def _book(pen, x, y, bw, bh, tilt=0.0):
    pen.poly([(x - bw / 2 - 14, y - bh / 2 + 10), (x + bw / 2 + 14, y - bh / 2 + 10), (x + bw / 2 + 14, y + bh / 2 + 14),
              (x - bw / 2 - 14, y + bh / 2 + 14)], (96, 44, 36))
    pen.poly([(x - bw / 2, y - bh / 2 + 6), (x - 3, y - bh / 2), (x - 3, y + bh / 2), (x - bw / 2, y + bh / 2 - 4)], PARCH)
    pen.poly([(x + 3, y - bh / 2), (x + bw / 2, y - bh / 2 + 6), (x + bw / 2, y + bh / 2 - 4), (x + 3, y + bh / 2)], (222, 208, 176))
    pen.line([(x, y - bh / 2), (x, y + bh / 2)], (150, 128, 100), 3)


def draw(name, im, p, t, u, x, y, sc_, props, figs, bg, a):
    """one batch-7 prop (x, y in pixels; u = t - its start, a = fade-in)."""
    at, anim = float(p.get("at", 0)), p.get("anim", "")
    pen = P(im)
    if name == "squid_surface":
        hz = .6 * H + 5 * math.sin(t * 1.3)
        pen.ell(x, hz, 170, 46, fill=SQ)
        pen.ell(x + 120, hz - 6, 70, 30, fill=SQD)
        pen.ell(x - 70, hz - 14, 12, 10, fill=(14, 10, 12))
        for j, s_ in enumerate((-1, 1)):
            pts = arm_line(x - 120 - j * 40, hz, x - 200 - j * 120, hz - 170 - j * 40, -80, t * 1.6, j * 2, wav=26)
            K.tentacle(pen, pts, 22, 6, side=s_)
        pen.line([(x - 220, hz + 2), (x + 230, hz + 2)], (190, 220, 226, 200), 5)
        for q in props:                                                                              # harpoons that have hit stay in
            if q.get("name") == "harpoon" and t >= float(q.get("at", 0)) + .45:
                tx, ty = q.get("x", .85) * W - 30 + (float(q.get("at", 0)) * 37) % 60, hz - 16
                pen.line([(tx, ty), (tx - 120, ty - 70)], (110, 84, 58), 7)
    elif name == "harpoon":
        f0 = float(p.get("from", .5))
        fig = min(figs, key=lambda f: abs(f.get("x", .5) - f0)) if figs else {"x": f0}
        sx, sy = hands(fig, bg)
        sy -= .12 * H
        tx, ty = x - 30 + (at * 37) % 60, .6 * H - 16
        g = ease(prog(u, 0, .45))
        if g >= 1:
            pen.flush(a)
            return
        px, py = sx + (tx - sx) * g, sy + (ty - sy) * g - math.sin(math.pi * g) * 150
        g2 = min(g + .04, 1)
        qx, qy = sx + (tx - sx) * g2, sy + (ty - sy) * g2 - math.sin(math.pi * g2) * 150
        dx, dy = qx - px, qy - py
        ln = math.hypot(dx, dy) or 1
        d_ = (dx / ln, dy / ln)
        pen.line([(px - d_[0] * 190, py - d_[1] * 190), (px, py)], (110, 84, 58), 8)
        harpoon_head(pen, (px, py), d_, 30)
        pen.line([(sx, sy + 40), (px - d_[0] * 190, py - d_[1] * 190)], (200, 190, 160, 160), 2)        # rope
    elif name == "muzzle_flash":
        fig = min(figs, key=lambda f: abs(f.get("x", .5) - p.get("x", .5))) if figs else {"x": p.get("x", .5)}
        hh = .4 * H
        mx, my = fig.get("x", .5) * W + .88 * hh, .93 * H - .8 * hh
        for t0 in (at, at + 1.4):
            v = t - t0
            if 0 <= v < .18:
                k = 1 - v / .18
                for j in range(8):
                    an = j * math.pi / 4 + .3
                    r = (40 + 30 * (j % 2)) * k
                    pen.poly([(mx, my - 6), (mx + math.cos(an) * r, my + math.sin(an) * r), (mx, my + 6)], (255, 230, 150))
                pen.ell(mx, my, 26 * k, fill=(255, 250, 220))
            if 0 <= v < 1.4:
                for j in range(4):
                    sv = v * (1 + j * .3)
                    pen.ell(mx - sv * 30 + j * 10, my - sv * 70 - j * 10, 12 + sv * 22, fill=(210, 214, 214, int(120 * max(0, 1 - v / 1.4))))
    elif name == "tail_piece":
        cx, cy = x, max(y, .87 * H)
        L = 420 * sc_
        sk = .8 * L
        pen.ell(cx + 20, cy + 20, L * .62, 18, fill=(30, 22, 16, 140))
        body = [(cx - L * .45, cy - 34), (cx + L * .2, cy - 46), (cx + L * .45, cy - 10), (cx + L * .2, cy + 30), (cx - L * .45, cy + 22)]
        rnd = random.Random(4)
        torn = [(cx - L * .45 - rnd.uniform(0, 30), cy - 34 + i * 7) for i in range(9)]
        pen.poly(body[1:4] + [body[4]] + torn[::-1], SQ)
        pen.poly([(cx + L * .2, cy - 46), (cx + L * .36, cy - 110), (cx + L * .62, cy - 20), (cx + L * .45, cy - 10)], SQD)   # fins
        pen.poly([(cx + L * .2, cy + 30), (cx + L * .36, cy + 62), (cx + L * .62, cy - 6), (cx + L * .45, cy - 10)], SQD)
        for i in range(9):
            pen.ell(torn[i][0] + 6, torn[i][1], 7, 4, fill=(226, 150, 140))
        pen.line([(cx - L * .4, cy - 4), (cx + L * .4, cy - 12)], (204, 90, 86), 4)
        if "drip" in p.get("motion", []) or True:
            ph = (t * .8) % 1
            pen.ell(torn[5][0] - 6, torn[5][1] + 20 + ph * 26, 5, 7, fill=(190, 60, 60, int(220 * (1 - ph))))
    elif name == "tape":
        if bg == "boat":
            _, bob = _boat_geom(t)
            y0 = GUN * H + bob + 24
            m = float(p.get("m", 5.5))
            ppm = .34 * H / 1.8
            x0 = x - m * ppm / 2
            span = m * ppm
        elif bg == "shore":
            y0, x0, span = .8 * H, x - .3 * W, .6 * W
            ppm = None
        else:
            y0, x0, span = max(y, .87 * H) + 46, x - 190 * float(p.get("scale", 1)) - 20, 440 * float(p.get("scale", 1))
            ppm = None
        g = ease(prog(u, 0, .9))
        x1 = x0 + span * g
        pen.poly([(x0, y0 - 11), (x1, y0 - 11), (x1, y0 + 11), (x0, y0 + 11)], TAPE)
        n = 24
        for i in range(n + 1):
            tx = x0 + span * i / n
            if tx <= x1:
                pen.line([(tx, y0 - 11), (tx, y0 - (2 if i % 4 else -6))], (40, 30, 10), 2)
        pen.poly([(x1 - 4, y0 - 24), (x1 + 34, y0 - 24), (x1 + 34, y0 + 24), (x1 - 4, y0 + 24)], (190, 50, 40))      # case
        pen.ell(x1 + 15, y0, 9, fill=(240, 230, 210))
        pen.flush(a)
        if ppm:
            for m_ in range(1, int(float(p.get("m", 5.5))) + 1):
                tx = x0 + m_ * ppm
                if tx < x1 - 10:
                    F.T(im, str(m_), tx, y0 + 1, 18, (40, 30, 10), 1, "mm", F.MONT)
            if g >= 1:
                pc = P(im, (int(x0 - 20), int(y0 - 70), int(x0 + span + 20), int(y0 - 20)))
                kk = ease(prog(u, .9, 1.3))
                pc.line([(x0, y0 - 40), (x0, y0 - 56), (x0 + span * kk, y0 - 56), (x0 + span * kk, y0 - 40)], GOLD, 5)
                pc.flush()
        return
    elif name == "monitor":
        mx, my = x, y
        pen.poly([(mx - 40, my + 120), (mx + 40, my + 120), (mx + 60, .86 * H), (mx - 60, .86 * H)], (54, 50, 46))
        pen.poly([(mx - 200, my - 140), (mx + 200, my - 140), (mx + 200, my + 130), (mx - 200, my + 130)], (44, 46, 50))
        pen.flush(a)
        sw, sh_ = 340, 220
        scr = Image.new("RGBA", (sw, sh_), (10, 26, 40, 255))
        if anim == "static":
            rnd = random.Random(int(t * 12))
            ds = ImageDraw.Draw(scr)
            for _ in range(600):
                px, py = rnd.randrange(sw), rnd.randrange(sh_)
                v = rnd.randrange(40, 150)
                ds.rectangle((px, py, px + 3, py + 2), fill=(v, v + 10, v + 16, 255))
            ds.line([(0, int((t * 160) % sh_)), (sw, int((t * 160) % sh_))], fill=(120, 140, 150, 255), width=3)
        else:
            ds = ImageDraw.Draw(scr)
            for y_ in range(sh_):
                c = int(20 + 10 * y_ / sh_)
                ds.line([(0, y_), (sw, y_)], fill=(6, c, c + 16, 255))
            sq = squid_img(220, "lit", True)
            g = ease(prog(u, .3, 2.4))
            scr.alpha_composite(sq, (int(-200 + 200 * g), int(sh_ / 2 - sq.height / 2 + 10)))
            lx, ly = sw - 70, sh_ / 2 + 10
            for r in range(5):
                rr = 8 + r * 6 + (t * 30) % 6
                ds.ellipse((lx - rr, ly - rr, lx + rr, ly + rr), outline=(140, 210, 255, 160 - r * 30), width=2)
            if u < .6:
                tri = [(sw / 2 - 26, sh_ / 2 - 32), (sw / 2 + 32, sh_ / 2), (sw / 2 - 26, sh_ / 2 + 32)]
                ds.polygon(tri, fill=(255, 255, 255, int(220 * (1 - u / .6))))
        F.blit(im, scr, mx - sw / 2, my - sh_ / 2 - 5, a)
        return
    elif name == "net":
        sw = 14 * math.sin(t * 1.1)
        top_y, bot_y = .1 * H, .72 * H
        cols = 7
        pts = []
        for r in range(9):
            f = r / 8
            wv = (1 - abs(f - .7)) * 160
            row = [(x + (c / (cols - 1) - .5) * wv * 2 + sw * f, top_y + (bot_y - top_y) * f + math.sin(c + t) * 4) for c in range(cols)]
            pts.append(row)
        for row in pts:
            pen.line(row, (180, 170, 140, 200), 3)
        for c in range(cols):
            pen.line([row[c] for row in pts], (180, 170, 140, 200), 3)
        pen.line([(x - 30, top_y), (x, 0)], (60, 50, 40), 6)
    elif name == "line":
        f = figs[0] if figs else {"x": .4}
        hx, hy = hands(f, bg)
        dx = .62 * W
        pen.poly([(.53 * W - 12, .9 * H), (.53 * W + 12, .9 * H), (.53 * W + 10, .26 * H), (.53 * W - 10, .26 * H)], (120, 124, 128))   # davit
        pen.line([(.53 * W, .27 * H), (dx, .27 * H)], (120, 124, 128), 18)
        pen.ell(dx, .28 * H + 10, 16, fill=(90, 92, 96))
        by = _box_y(props, t)
        pen.line([(hx, hy), (.53 * W, .3 * H), (dx - 12, .28 * H + 10)], (220, 214, 190), 3)
        pen.line([(dx + 14, .28 * H + 12), (dx + 14, min(by, .6 * H))], (220, 214, 190), 3)
        pen.ell(.5 * W - 10, .8 * H, 50, fill=(70, 74, 78))                                         # reel
        pen.ell(.5 * W - 10, .8 * H, 50, outline=(150, 154, 158), width=6)
        r = t * 5
        pen.line([(.5 * W - 10, .8 * H), (.5 * W - 10 + math.cos(r) * 46, .8 * H + math.sin(r) * 46)], (150, 154, 158), 6)
    elif name == "camera_box":
        bx, by = .62 * W + 14, _box_y(props, t)
        sea = .6 * H
        pen.line([(bx, by - 60), (bx, by + 80)], (220, 214, 190), 3)
        pen.poly([(bx - 40, by - 60), (bx + 40, by - 60), (bx + 40, by + 40), (bx - 40, by + 40)], (232, 186, 40))
        pen.ell(bx, by - 10, 22, fill=(30, 40, 50))
        pen.ell(bx - 6, by - 16, 7, fill=(150, 200, 230))
        pen.poly([(bx + 40, by - 50), (bx + 66, by - 50), (bx + 66, by - 20), (bx + 40, by - 20)], (200, 200, 196))
        pen.flush(a)
        if by > sea:                                                                                # below the surface: hidden + rings
            cov = P(im, (int(bx - 120), int(sea - 6), int(bx + 120), int(by + 140)))
            cov.poly([(bx - 120, sea - 3), (bx + 120, sea - 3), (bx + 120, by + 140), (bx - 120, by + 140)], K.SEA["day"])
            k = prog(t, _box_t_hit(props), _box_t_hit(props) + 1)
            cov.ell(bx, sea + 4, 40 + 80 * k, 8 + 10 * k, outline=(220, 236, 236, int(220 * (1 - k))), width=4)
            cov.flush()
        return
    elif name == "bait":
        bx, by = .62 * W + 14, _box_y(props, t) + 110
        if by < .6 * H:
            pen.poly([(bx - 22, by - 24), (bx + 22, by - 24), (bx + 16, by + 26), (bx - 16, by + 26)], (196, 140, 130))
            for j in range(4):
                pen.line([(bx - 20 + j * 13, by - 24), (bx - 15 + j * 10, by + 26)], (90, 80, 60), 2)
    elif name == "ledger":
        _book(pen, x, .66 * H, 620, 220)
        for j in range(6):
            pen.line([(x - 290, .58 * H + j * 30), (x - 30, .58 * H + j * 30 - 4)], (150, 128, 100), 3)
        pen.line([(x + 30, .7 * H), (x + 280, .7 * H)], (150, 128, 100), 3)
    elif name == "handwriting":
        txt = p.get("text", "")
        fnt = _script_font(44)
        tw_ = int(fnt.getlength(txt)) + 20
        lay = Image.new("RGBA", (tw_, 90), (0, 0, 0, 0))
        ImageDraw.Draw(lay).text((10, 45), txt, font=fnt, fill=INK + (255,), anchor="lm")
        g = ease(prog(u, 0, 1.8))
        cut = lay.crop((0, 0, max(int(tw_ * g), 1), 90))
        ox, oy = x + 157 - tw_ / 2, .61 * H
        im.paste(cut, (int(ox), int(oy)), cut)
        if g < 1:
            qx = ox + tw_ * g
            pen.line([(qx, oy + 50), (qx + 40, oy - 70)], (230, 226, 210), 6)
            pen.ell(qx, oy + 50, 4, fill=(30, 20, 14))
    elif name in ("nautilus_engraving", "arms_engraving", "page"):
        if name != "nautilus_engraving":
            return
        bw, bh = 1180, 640
        cx, cy = x, y + 40
        turn = next((float(q.get("at", 99)) for q in props if q.get("name") == "page"), 99)
        _book(pen, cx, cy, bw, bh)
        for j in range(15):
            pen.line([(cx - bw / 2 + 50, cy - bh / 2 + 60 + j * 36), (cx - 50, cy - bh / 2 + 56 + j * 36)], (150, 128, 100), 3)
        pen.flush()
        pen = P(im)
        px0, py0, pw, ph = cx + 30, cy - bh / 2 + 40, bw / 2 - 60, bh - 80
        g1 = .2 + .8 * ease(prog(u, 0, 1.2))
        arms_at = next((float(q.get("at", 0)) for q in props if q.get("name") == "arms_engraving"), 99)
        g2 = ease(prog(t - arms_at, 0, 1.2))
        v = t - turn
        if v < 0:
            _stroke_all(pen, _engr_lines("sub", px0, py0, pw, ph), g1, INK, 4)
            _engr_arms(pen, px0, py0, pw, ph, g2, t)
            pen.flush()
            return
        k = ease(prog(v, 0, .55))
        pen.poly([(cx + 3, cy - bh / 2), (cx + bw / 2, cy - bh / 2 + 6), (cx + bw / 2, cy + bh / 2 - 4), (cx + 3, cy + bh / 2)], (222, 208, 176))
        for j in range(13):
            pen.line([(cx + 50, cy - bh / 2 + 70 + j * 36), (cx + bw / 2 - 50, cy - bh / 2 + 66 + j * 36)], (150, 128, 100), 3)
        ex = cx + bw / 2 - bw * k
        pen.poly([(cx, cy - bh / 2), (ex, cy - bh / 2 - 40 * math.sin(math.pi * k)), (ex, cy + bh / 2 - 40 * math.sin(math.pi * k)), (cx, cy + bh / 2)],
                 (236, 224, 196) if k < .5 else PARCH)
        pen.line([(ex, cy - bh / 2 - 40 * math.sin(math.pi * k)), (ex, cy + bh / 2 - 40 * math.sin(math.pi * k))], (170, 150, 120), 3)
        pen.flush()
        return
    elif name == "squid_beached":
        sp = squid_img(int(.56 * W * sc_), "pale")
        sp = sp.resize((sp.width, int(sp.height * .72)), Image.BILINEAR)
        cx, cy = x, y
        pen.ell(cx + 10, cy + sp.height * .4, sp.width * .52, 26, fill=(70, 60, 44, 140))
        pen.flush()
        F.blit(im, sp, cx - sp.width / 2, cy - sp.height / 2, a)
        pen = P(im, (int(cx - sp.width / 2 - 40), int(cy - 160), int(cx + sp.width / 2 + 40), int(cy + 140)))
        ex = cx - sp.width / 2 + .53 * sp.width / 1.05
        pen.ell(ex, cy - 8, 16, 12, fill=(150, 150, 150))
        for j in range(3):                                                                           # flies
            fx = cx + math.sin(t * 4 + j * 2) * 120 + j * 60
            fy = cy - 100 + math.cos(t * 5 + j) * 30
            pen.ell(fx, fy, 4, fill=(20, 20, 20))
        pen.flush()
        return
    elif name == "flash":
        v = u
        if 0 <= v < .5:
            k = 1 - v / .5
            pen.ell(x, y, 30 + 60 * (1 - k), fill=(255, 255, 240, int(240 * k)))
            pen.flush()
            ImageDraw.Draw(im, "RGBA")
            wash = Image.new("RGBA", (W, H), (255, 255, 250, int(90 * k)))
            im.alpha_composite(wash)
            return
        pen.flush()
        return
    elif name == "report":
        lx, ly = .37 * W, .6 * H
        g = ease(prog(u, 0, .9))
        px, py = -.1 * W + (lx - -.1 * W) * g, .25 * H + (ly - .25 * H) * g - math.sin(math.pi * g) * 120
        rot = (1 - g) * 1.4
        pts = [(-80, -55), (80, -55), (80, 55), (-80, 55)]
        q = [_rot(px + a_, py + b_, px, py, rot) for a_, b_ in pts]
        pen.poly(q, (226, 214, 184))
        for j in range(4):
            pen.line([_rot(px - 60, py - 30 + j * 18, px, py, rot), _rot(px + 60, py - 30 + j * 18, px, py, rot)], (150, 128, 100), 3)
        sx_, sy_ = _rot(px + 46, py + 34, px, py, rot)
        pen.ell(sx_, sy_, 16, fill=(170, 30, 30))
        if g >= 1:
            k = prog(u, .9, 1.4)
            pen.ell(sx_, sy_, 16 + 40 * k, outline=GOLD + (int(230 * (1 - k)),), width=4)
    elif name == "easel_sketch":
        ex, ey = x, y
        pen.line([(ex - 130, .86 * H), (ex - 40, ey - 200)], (96, 70, 48), 12)
        pen.line([(ex + 130, .86 * H), (ex + 40, ey - 200)], (96, 70, 48), 12)
        pen.line([(ex, .9 * H), (ex, ey - 210)], (80, 58, 40), 10)
        pen.poly([(ex - 190, ey - 170), (ex + 190, ey - 170), (ex + 190, ey + 150), (ex - 190, ey + 150)], (226, 214, 184))
        pen.line([(ex - 210, ey + 156), (ex + 210, ey + 156)], (96, 70, 48), 12)
        g = ease(prog(u, 0, 2.2))
        pts = []
        body = LAB_arc(ex + 70, ey - 10, 90, 34, 0, 360, 28)
        pts.append(body)
        pts.append([(ex + 140, ey - 30), (ex + 180, ey - 70), (ex + 180, ey + 50), (ex + 140, ey + 10)])
        pts.append(LAB_arc(ex - 40, ey - 10, 30, 26, 0, 360, 18))
        for j in range(5):
            pts.append([(ex - 66, ey - 16 + j * 8), (ex - 120, ey - 40 + j * 22), (ex - 170, ey - 80 + j * 40)])
        _stroke_all(pen, pts, g, INK, 4)
    elif name == "bathtub":
        bx0, bx1, ry, by = x - .21 * W, x + .21 * W, y, .82 * H
        pen.ell((bx0 + bx1) / 2, by + 6, .23 * W, 16, fill=(30, 24, 20, 120))
        pen.poly([(bx0, ry), (bx1, ry), (bx1 - 40, by), (bx0 + 40, by)], (226, 224, 214))
        pen.poly([(bx0 + 20, ry + 10), (bx1 - 20, ry + 10), (bx1 - 50, by - 6), (bx0 + 50, by - 6)], (206, 204, 194))
        pen.ell(bx0 + 10, ry, 26, 18, fill=(240, 238, 230))
        pen.ell(bx1 - 10, ry, 26, 18, fill=(240, 238, 230))
        pen.line([(bx0, ry), (bx1, ry)], (244, 242, 236), 16)
        for fx in (bx0 + 70, bx1 - 70):                                                              # claw feet
            pen.poly([(fx - 18, by - 6), (fx + 18, by - 6), (fx + 26, .875 * H), (fx - 26, .875 * H)], (176, 140, 70))
            pen.ell(fx, .875 * H, 30, 10, fill=(176, 140, 70))
    elif name == "squid_draped":
        tub = next((q for q in props if q.get("name") == "bathtub"), {"x": .62, "y": .6})
        cx, ry = tub.get("x", .62) * W, tub.get("y", .6) * H
        sl = ease(prog(u, 0, 1.6))
        pen.ell(cx + 160, ry - 34, 230, 52, fill=SQ)                                                # mantle along the rim
        pen.poly([(cx + 330, ry - 60), (cx + 420, ry - 120), (cx + 430, ry + 10), (cx + 360, ry - 10)], SQD)
        pen.ell(cx - 90, ry - 30, 90, 56, fill=SQ)                                                  # head
        pen.ell(cx - 112, ry - 40, 22, 18, fill=(14, 10, 12))
        for j in range(8):                                                                           # arms pour over the front
            x0 = cx - 160 - j * 14
            drop = (.2 + .8 * sl) * (.86 * H - ry + 20 + j * 4)
            pts = K.cubic((x0, ry - 10), (x0 - 30, ry + 20), (x0 - 50 - j * 18, ry + drop * .7), (x0 - 90 - j * 40, ry + drop), 22)
            pts = [(px + math.sin(t * 1.2 + j + i * .3) * 3, py) for i, (px, py) in enumerate(pts)]
            K.tentacle(pen, pts, 22, 7, side=1 if j % 2 else -1)
        for j in range(2):                                                                           # the two long tentacles on the floor
            pts = K.cubic((cx - 180, ry), (cx - 260, .7 * H), (cx - 420, .9 * H + j * 20), (cx - 680 - j * 120, .9 * H + j * 24), 30)
            K.tentacle(pen, K.grow(pts, sl), 14, 5, col=SQD)
        ph = (t * .7) % 1
        pen.ell(cx - 300, .8 * H + ph * 60, 5, 7, fill=(200, 220, 230, int(200 * (1 - ph))))
    elif name == "tripod_camera":
        cx, cy = x, y
        for dx in (-80, 0, 80):
            pen.line([(cx, cy + 40), (cx + dx, .99 * H)], (96, 70, 48), 10)
        pen.poly([(cx - 90, cy - 70), (cx + 30, cy - 70), (cx + 30, cy + 50), (cx - 90, cy + 50)], (110, 80, 50))      # box
        pen.poly([(cx + 30, cy - 50), (cx + 110, cy - 34), (cx + 110, cy + 34), (cx + 30, cy + 30)], (40, 34, 32))      # bellows
        for j in range(4):
            pen.line([(cx + 30 + j * 20, cy - 46 + j * 4), (cx + 30 + j * 20, cy + 30 - j * 1)], (70, 60, 56), 3)
        pen.poly([(cx + 110, cy - 40), (cx + 130, cy - 40), (cx + 130, cy + 40), (cx + 110, cy + 40)], (110, 80, 50))
        pen.ell(cx + 140, cy, 28, fill=(176, 140, 70))
        cap_on = not any(q.get("name") == "exposure" and t >= float(q.get("at", 99)) for q in props)
        pen.ell(cx + 146, cy, 20, fill=(20, 18, 18) if cap_on else (60, 90, 120))
        pen.poly([(cx - 140, cy - 90), (cx - 60, cy - 90), (cx - 40, cy + 70), (cx - 150, cy + 80)], (24, 22, 24))        # dark cloth
    elif name == "exposure":
        v = u
        if 0 <= v < .7:
            k = math.sin(math.pi * min(v / .7, 1))
            wash = Image.new("RGBA", (W, H), (255, 246, 220, int(70 * k)))
            im.alpha_composite(wash)
            cam = next((q for q in props if q.get("name") == "tripod_camera"), {"x": .27, "y": .5})
            lx, ly = cam.get("x", .27) * W + 146, cam.get("y", .5) * H
            pen.ell(lx, ly, 20 + 50 * min(v / .7, 1), outline=GOLD + (int(230 * (1 - v / .7)),), width=5)
    elif name == "plate":
        px, py = x, .705 * H
        pen.ell(px, py, 120, 22, fill=(236, 234, 226))
        pen.ell(px, py - 2, 92, 15, fill=(214, 212, 204))
        for j in range(5):
            rx = px - 60 + j * 28
            pen.ell(rx, py - 8 - (j % 2) * 6, 18, 9, outline=(240, 224, 214), width=6)
            pen.ell(rx, py - 8 - (j % 2) * 6, 18, 9, outline=(176, 90, 96), width=2)
        if t > 1.6:                                                                                   # bitter: stink lines
            for j in range(3):
                ph = (t * .8 + j * .33) % 1
                pts = [(px - 40 + j * 40 + math.sin(i * .9 + t * 4) * 12, py - 30 - i * 14 - ph * 30) for i in range(7)]
                pen.line(pts, (150, 190, 70, int(220 * (1 - ph))), 5)
    elif name == "grimace":
        f = figs[0] if figs else {"x": .45}
        hh, fy = FIG.get(bg, (.56, 1.0))
        bx, by = f.get("x", .45) * W + 150, (fy - hh * 1.02) * H
        k = ease(prog(u, 0, .25))
        r = 64 * (k + .15 * math.sin(math.pi * prog(u, 0, .4)))
        if r < 3:
            return
        pen.poly([(bx - 40, by + r * .6), (bx - 80, by + r + 30), (bx - 10, by + r * .8)], (240, 244, 226))
        pen.ell(bx, by, r, fill=(240, 244, 226))
        pen.ell(bx, by, r * .8, fill=(170, 206, 96))
        for s_ in (-1, 1):
            pen.line([(bx + s_ * r * .42, by - r * .3), (bx + s_ * r * .2, by - r * .2), (bx + s_ * r * .42, by - r * .08)], (40, 50, 20), 5)
        pen.line([(bx - r * .45 + i * r * .15, by + r * .32 + (6 if i % 2 else -6)) for i in range(7)], (40, 50, 20), 5)
    elif name == "photo_grid":
        cols, rows = 4, 3
        fw, fh, gap = 380, 230, 34
        gx0, gy0 = W / 2 - (cols * fw + (cols - 1) * gap) / 2, H / 2 - (rows * fh + (rows - 1) * gap) / 2 - 20
        d_ = 3.0
        n_on = int(min(u / (d_ * .85 / 12), 12)) + 1
        pen.flush()
        for i in range(12):
            c, r = i % cols, i // cols
            fx, fy_ = gx0 + c * (fw + gap), gy0 + r * (fh + gap)
            fr = P(im, (int(fx - 8), int(fy_ - 8), int(fx + fw + 8), int(fy_ + fh + 8)))
            fr.poly([(fx - 8, fy_ - 8), (fx + fw + 8, fy_ - 8), (fx + fw + 8, fy_ + fh + 8), (fx - 8, fy_ + fh + 8)], (226, 228, 222))
            fr.poly([(fx, fy_), (fx + fw, fy_), (fx + fw, fy_ + fh), (fx, fy_ + fh)], (12, 30, 46))
            fr.flush()
            if i < n_on:
                snap = _snap(i, fw, fh)
                im.paste(snap, (int(fx), int(fy_)), snap)
        tl = (u % (d_ * .85 / 12)) / (d_ * .85 / 12)
        if n_on <= 12 and tl < .3:
            wash = Image.new("RGBA", (W, H), (240, 250, 255, int(110 * (1 - tl / .3))))
            im.alpha_composite(wash)
        cnt = int(min(u / (d_ * .9), 1) ** 1.6 * 540)
        F.T(im, f"{cnt:04d}", W - 150, H - 80, 56, F.INK, 1, "mm", F.ANTON)
        cp = P(im, (W - 330, H - 120, W - 220, H - 40))
        cp.poly([(W - 320, H - 106), (W - 250, H - 106), (W - 250, H - 56), (W - 320, H - 56)], (60, 66, 72))
        cp.ell(W - 285, H - 81, 18, fill=(150, 200, 230))
        cp.flush()
        return
    elif name == "photo_frame":
        k = ease(prog(u, 0, .5))
        fw, fh = 900, 560
        cx, cy = x - 120, y - 30
        rot = -.04 * k
        fr = Image.new("RGBA", (fw + 60, fh + 90), (236, 234, 226, 255))
        snap = _snap(3, fw, fh, big=True, t=t)
        fr.paste(snap, (30, 30), snap)
        fr = fr.rotate(math.degrees(rot), resample=Image.BICUBIC, expand=True)
        sc2 = .85 + .15 * k
        fr = fr.resize((int(fr.width * sc2), int(fr.height * sc2)), Image.BILINEAR)
        shadow = Image.new("RGBA", fr.size, (0, 0, 0, 90))
        shadow.putalpha(fr.getchannel("A").point(lambda v: int(v * .35)))
        F.blit(im, shadow, cx - fr.width / 2 + 18, cy - fr.height / 2 + 22, a)
        F.blit(im, fr, cx - fr.width / 2, cy - fr.height / 2, a)
        return
    elif name == "squid_at_bait":
        return                                                                                       # drawn inside photo_frame
    elif name == "newspaper":
        k = ease(prog(u, 0, .6))
        nw, nh = 620, 760
        pg = Image.new("RGBA", (nw, nh), (220, 214, 196, 255))
        d = ImageDraw.Draw(pg)
        d.rectangle((30, 28, nw - 30, 92), fill=(40, 36, 32, 255))
        d.line([(30, 108), (nw - 30, 108)], fill=(60, 56, 50, 255), width=3)
        d.rectangle((30, 126, nw - 30, 160), fill=(70, 64, 58, 255))
        snap = _snap(3, 330, 210, big=True, t=0)
        pg.paste(snap, (30, 186), snap)
        for j in range(16):
            d.line([(380, 190 + j * 14), (nw - 30, 190 + j * 14)], fill=(120, 114, 104, 255), width=4)
        for c in range(3):
            for j in range(18):
                d.line([(30 + c * 190, 420 + j * 17), (190 + c * 190, 420 + j * 17)], fill=(120, 114, 104, 255), width=4)
        pg = pg.rotate(8, resample=Image.BICUBIC, expand=True)
        pg = pg.resize((int(pg.width * .8), int(pg.height * .8)), Image.BILINEAR)
        tx = x + (1 - k) * 900
        F.blit(im, pg, tx - pg.width / 2, y - pg.height / 2 - 60, a)
        return
    elif name == "squid_outside":
        return                                                                                       # drawn inside the porthole
    elif name == "porthole":
        cx, cy, r = x, y, .33 * H
        lay = F.backdrop(t, .8, 7).convert("RGBA").crop((int(cx - r), int(cy - r), int(cx + r), int(cy + r)))
        so = next((q for q in props if q.get("name") == "squid_outside"), None)
        u = t - float(so.get("at", 0)) if so else -1
        g = ease(prog(u, 0, 2.0))
        L = 300 + 700 * g
        sq = squid_img(int(L), "lit", True)
        sx = r - L * .55 + 30 * math.sin(t * .8)
        sy = r - sq.height / 2 + 20
        dark = K._shade(sq, .35 + .5 * g)
        if u >= 0:
            lay.alpha_composite(dark, (int(sx), int(sy)))
        sheen = Image.new("RGBA", lay.size, (0, 0, 0, 0))
        sd = ImageDraw.Draw(sheen)
        for j in range(3):
            yy = (t * 120 + j * 90) % (2 * r)
            sd.rectangle((0, yy, 2 * r, yy + 30), fill=(255, 214, 120, 150) if j % 2 else (226, 234, 244, 150))
        sheen = sheen.filter(ImageFilter.GaussianBlur(10))
        m = Image.new("L", lay.size, 0)
        if u >= 0:
            m.paste(sq.getchannel("A"), (int(sx), int(sy)))
        sheen.putalpha(Image.composite(sheen.getchannel("A"), Image.new("L", lay.size, 0), m))
        lay.alpha_composite(sheen)
        red = Image.new("RGBA", lay.size, (90, 10, 14, 50))
        lay.alpha_composite(red)
        circ = Image.new("L", lay.size, 0)
        ImageDraw.Draw(circ).ellipse((0, 0, 2 * r, 2 * r), fill=255)
        lay.putalpha(circ)
        im.paste(lay, (int(cx - r), int(cy - r)), lay)
        pen = P(im, (int(cx - r - 60), int(cy - r - 60), int(cx + r + 60), int(cy + r + 60)))
        pen.ell(cx, cy, r + 22, outline=(84, 70, 66), width=44)
        pen.ell(cx, cy, r + 2, outline=(140, 120, 110), width=5)
        for j in range(12):
            an = j * math.pi / 6
            pen.ell(cx + math.cos(an) * (r + 22), cy + math.sin(an) * (r + 22), 7, fill=(176, 150, 130))
        pen.ell(cx - r * .5, cy - r * .55, r * .25, r * .1, fill=(255, 255, 255, 30))
        pen.flush()
        return
    elif name == "instruments":
        px, py = x, y
        pen.poly([(px - 260, py - 40), (px + 260, py - 60), (px + 260, py + 120), (px - 260, py + 120)], (46, 40, 42))
        for j in range(3):
            dx_ = px - 170 + j * 150
            pen.ell(dx_, py + 30, 44, fill=(20, 18, 20))
            pen.ell(dx_, py + 30, 44, outline=(150, 130, 120), width=4)
            an = t * (1 + j * .7) + j
            pen.line([(dx_, py + 30), (dx_ + math.cos(an) * 36, py + 30 + math.sin(an) * 36)], (255, 180, 120), 4)
        for j in range(8):
            on = math.sin(t * (3 + j) + j * 2) > 0
            pen.ell(px - 210 + j * 60, py + 100, 9, fill=(255, 70, 50) if on else (90, 30, 30))
    elif name == "squid_red":
        L = .52 * W
        g = u / max(float(p.get("dur", 3.4)), 1)
        sq = squid_img(int(L), "lit", False, rot=-4 + 3 * math.sin(t * .9))
        cx, cy = x - 90 * g + 20 * math.sin(t * .7), y + 12 * math.sin(t * 1.1)
        pen.flush()
        F.blit(im, sq, cx - sq.width / 2, cy - sq.height / 2, a)
        pen = P(im, (int(cx - L), int(cy - 220), int(cx + 40), int(cy + 220)))
        hx = cx - sq.width / 2 + .44 * L / 1.05 * 1.0
        for j in range(2):                                                                           # the two long feeding tentacles
            pts = arm_line(hx, cy + 6, hx - 420 - j * 40, cy + 60 - j * 110, 50 - j * 100, t, j * 3, wav=16)
            K.tentacle(pen, pts, 10, 4, col=SQD, suck=False)
        pen.flush()
        diver = next((f for f in figs), {"x": .7})
        _diver(im, diver.get("x", .7) * W + 120, .47 * H, t, cx)
        return
    elif name == "boat":
        bx, sy = x + 40, .33 * H + 6 * math.sin(t * 1.2)
        pen.poly([(bx - 180, sy - 40), (bx + 200, sy - 40), (bx + 160, sy + 50), (bx - 150, sy + 50)], (226, 226, 220))
        pen.poly([(bx - 160, sy + 10), (bx + 180, sy + 10), (bx + 160, sy + 50), (bx - 150, sy + 50)], (54, 110, 130))
        pen.poly([(bx - 60, sy - 120), (bx + 60, sy - 120), (bx + 60, sy - 40), (bx - 60, sy - 40)], (236, 236, 230))
        pen.poly([(bx - 40, sy - 104), (bx + 40, sy - 104), (bx + 40, sy - 76), (bx - 40, sy - 76)], (60, 90, 110))
        pen.line([(bx + 20, sy - 120), (bx + 20, sy - 200)], (90, 90, 90), 5)
        pen.line([(bx + 120, sy + 30), (bx + 260, .7 * H), (bx + 300, .88 * H)], (200, 190, 160, 140), 3)    # mooring line
    elif name == "tentacle":
        _, bob = _boat_geom(t)
        y0 = GUN * H + bob - 14
        m = float(p.get("m", 5.5))
        ppm = .34 * H / 1.8
        x0, x1 = x - m * ppm / 2, x + m * ppm / 2
        pts = [(x0 + (x1 - x0) * i / 40, y0 - 6 * math.sin(i * .5 + t * 2) * (1 - prog(t, 0, 1.2)) - (i / 40) * 4) for i in range(41)]
        poly, l_, r_ = K.taper(pts, 10, 14)
        pen.poly(poly, SQ)
        club = pts[:9]
        poly2, l2, _ = K.taper(club, 26, 18)
        pen.poly(poly2, SQ)
        for i in range(1, 9):
            pen.ell(club[i][0], club[i][1] - 4, 6, fill=SQL)
        for i in range(10, 40, 3):
            pen.ell(pts[i][0], pts[i][1] - 3, 3, fill=SQL)
        ph = (t * .9) % 1
        pen.ell(x1 - 30, y0 + 16 + ph * 40, 5, 7, fill=(200, 220, 230, int(200 * (1 - ph))))
    elif name == "arm":                                                                              # an arm rises out of the sea next to the boat
        g = ease(prog(u, 0, 1.3)) if anim == "rise" else 1
        if g < .12:
            pen.ell(x, .78 * H + 4, 60 * g / .12 + 10, 10, outline=(220, 236, 236, 200), width=4)
            pen.flush()
            return
        base = (x, .78 * H)
        side = 1 if x < .5 else -1
        tip = (base[0] + side * (60 + 30 * math.sin(t * 1.6)), base[1] - (280 + 120 * sc_) * g)
        pts = K.cubic(base, (base[0] - side * 80, base[1] - 120 * g), (tip[0] - side * 140, tip[1] + 140), tip, 30)
        K.tentacle(pen, pts, 54 * (.4 + .6 * g), 10, side=-side)
        pen.ell(base[0], base[1] + 4, 90, 14, outline=(220, 236, 236, 200), width=4)
    pen.flush(a)


def _snap(i, fw, fh, big=False, t=0.0):
    """one deep-sea snapshot: the squid at the baited line, a different pose per frame (cached)."""
    k = ("snap", i, fw, fh, big, round(t * 4) if big else 0)
    if k not in _C:
        im = Image.new("RGBA", (fw, fh))
        im.paste(K.vgrad("snapbg", (20, 52, 74), (6, 18, 30), fh, fw), (0, 0))
        d = ImageDraw.Draw(im, "RGBA")
        rnd = random.Random(i * 7 + 1)
        for _ in range(30):
            x, y = rnd.uniform(0, fw), rnd.uniform(0, fh)
            d.ellipse((x - 1, y - 1, x + 1, y + 1), fill=(200, 230, 240, 120))
        lx = fw * .72
        d.line([(lx, 0), (lx, fh * .55)], fill=(220, 214, 190, 255), width=max(2, fw // 160))
        d.rectangle((lx - fw * .03, fh * .5, lx + fw * .03, fh * .6), fill=(196, 140, 130, 255))
        L = fw * (.9 if big else .7 + rnd.uniform(0, .25))
        rot = rnd.uniform(-35, 35) if not big else -12
        sq = squid_img(int(L), "photo", True, rot=rot)
        sx = lx - sq.width * (.9 if big else rnd.uniform(.7, 1.0))
        sy = fh * .55 - sq.height / 2 + rnd.uniform(-fh * .15, fh * .15)
        im.alpha_composite(sq, (int(sx), int(sy)))
        p = K.Pen(im, (0, 0, fw, fh))
        hx, hy = sx + sq.width * .62, sy + sq.height / 2
        for s_ in (-1, 1):                                                                           # arms reach the bait
            pts = K.cubic((hx, hy), (hx + 40, hy + s_ * 30), (lx - 40, fh * .55 + s_ * 20), (lx, fh * .55), 16)
            K.tentacle(p, pts, max(fw / 60, 4), 2, side=s_)
        p.flush()
        glow = Image.new("RGBA", (fw, fh), (0, 0, 0, 0))
        ImageDraw.Draw(glow).ellipse((-fw * .3, -fh * .3, fw * 1.1, fh * 1.2), fill=(170, 220, 255, 40))
        im.alpha_composite(glow.filter(ImageFilter.GaussianBlur(40)))
        _C[k] = im
    return _C[k]


def _diver(im, x, y, t, squid_x):
    sp, _ = F.sprite("diver", 360, True)
    sp = sp.rotate(8 * math.sin(t * .8), resample=Image.BICUBIC, expand=True)
    dx, dy = x + 10 * math.sin(t * .6), y + 14 * math.sin(t * 1.1)
    F.blit(im, sp, dx - sp.width / 2, dy - sp.height / 2)
    pen = P(im)
    cx, cy = dx - sp.width * .42, dy - 6
    pen.poly([(cx - 30, cy - 20), (cx + 20, cy - 20), (cx + 20, cy + 22), (cx - 30, cy + 22)], (30, 32, 36))     # camera housing
    pen.ell(cx - 34, cy, 16, fill=(240, 240, 220))
    pen.poly([(cx - 40, cy - 10), (cx - 300, cy + 20), (cx - 220, cy + 230), (cx - 40, cy + 10)], (255, 250, 220, 40))   # video light
    for j in range(6):
        ph = (t * .6 + j / 6) % 1
        pen.ell(dx + 60 + math.sin(j + t * 3) * 10, dy - 60 - ph * 300, 6 + j % 3 * 3, outline=(220, 240, 240, int(200 * (1 - ph))), width=2)
    pen.flush()


def _box_y(props, t):
    q = next((q for q in props if q.get("name") == "camera_box"), {"at": .3})
    u = t - float(q.get("at", .3))
    return .36 * H + .3 * H * ease(prog(u, 0, 3.0))


def _box_t_hit(props):
    q = next((q for q in props if q.get("name") == "camera_box"), {"at": .3})
    at = float(q.get("at", .3))
    for i in range(60):                                                                              # first time the box reaches the sea
        if _box_y(props, at + i * .05) > .6 * H:
            return at + i * .05
    return at + 2


def events(props, figs):
    ev = []
    for p in props:
        nm, at, anim = p.get("name"), float(p.get("at", 0)), p.get("anim", "")
        if nm == "harpoon":
            ev += [(at, "whoosh"), (at + .45, "splash")]
        elif nm == "muzzle_flash":
            ev += [(at, "shot"), (at + 1.4, "shot")]
        elif nm == "tape":
            ev.append((at, "scratch"))
        elif nm == "monitor":
            ev.append((max(at, .1), "hum" if anim == "static" else "ping"))
        elif nm == "net":
            ev.append((.2, "creak"))
        elif nm == "line":
            ev.append((max(at, .1), "rope"))
        elif nm == "camera_box":
            ev.append((_box_t_hit(props), "splash"))
        elif nm == "photo_grid":
            step = 3.0 * .85 / 12
            ev += [(at + i * step, "click") for i in range(12)]
        elif nm == "newspaper":
            ev.append((at, "whoosh"))
        elif nm in ("flash", "exposure"):
            ev.append((at, "flash"))
        elif nm == "grimace":
            ev.append((at, "ping"))
        elif nm == "report":
            ev += [(max(at, .1), "whoosh"), (at + .9, "impact")]
        elif nm in ("easel_sketch", "handwriting", "nautilus_engraving", "arms_engraving"):
            ev.append((max(at, .1), "scratch"))
        elif nm == "page":
            ev.append((at, "page"))
        elif nm == "squid_outside":
            ev.append((max(at, .1), "sonar"))
        elif nm == "instruments":
            ev.append((.1, "click"))
        elif nm == "squid_draped":
            ev.append((max(at, .1), "drip"))
        elif nm == "tentacle":
            ev.append((.1, "drip"))
        elif nm == "squid_red":
            ev.append((.1, "bubbles"))
        elif nm == "squid_surface":
            ev.append((.1, "splash"))
        elif nm == "squid_beached":
            ev.append((.1, "wave"))
        elif nm == "photo_frame":
            ev.append((.1, "impact"))
    for f in figs:
        if f.get("pose") == "cheer":
            ev.append((.2, "impact"))
            break
    return [(t, F.SFX_MAP.get(e, e)) for t, e in ev if t > .05]                    # shot/rope/click/... -> bank sounds
