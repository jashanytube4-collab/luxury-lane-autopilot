"""Abyss Archive animation scene kinds (Fable 2026-12-14, plan factory/plans/abyssarchive/giant-squid.yaml, pilot beats 0-7).
Registered into flat.SCENES at import. One look: channel water + flat sets, dark silhouette people, red squid, gold accents.

  stage     {bg: deck|whaler_deck|shore|cabin|page, light: night|fog|day|lamp, figures: [{pose, x, flip, hat}],
             props: [{name, x, y, at, anim, scale, text}], motion: [rock|wave|lamp|ink|drip]}
            poses: stand point look dismiss cut write; props: lantern arm kraken_sketch stamp beak gull boot belly beak_pile
            island_hump fog candle book kraken_engraving tear
  encounter {actors: [squid, ship], action: approach|island|drag|face|fight|shy, depth}   (face/fight/shy + glow: flat_sea.py;
             swim surface haul tear wrap chop flee glide pair grab bite eat loom sonar shake noise strobe tear_free come_alive
             alarm turn rise guide_out many handful vanish sink: flat_enc.py)
  anatomy   {animal: squid, part: eye_plate|reveal}
  cam_drop  {rig: line_camera|sub|medusa|rov, light: none|white|dim|red|flash|white_to_off, lure, squid: none|approach|attack|flee|
             watch|grab|rise|follow|shadow|pass, depth_to, types: [sweep, far, small, rec, subscribe]}
supported(scene) -> False for kinds / variants not built yet (plan_apply then uses the shot's fallback)."""
import math
import random

from PIL import Image, ImageDraw, ImageFilter

from . import flat as F
from . import flat_lab as LAB
from .tech import font, ease, prog

W, H = F.W, F.H
GOLD = (232, 176, 74)
SQ, SQD, SQL = (178, 52, 52), (140, 38, 42), (232, 160, 150)
SIL = (12, 17, 22)
PARCH, INKC = (216, 200, 166), (82, 54, 32)
_C = {}

BGS = ("deck", "whaler_deck", "shore", "cabin", "page", "lab")
POSES = ("stand", "point", "look", "dismiss", "cut", "write", "read", "think", "shrug", "sit", "hold", "stand_f", "chop", "heave")
PROPS = ("lantern", "arm", "kraken_sketch", "stamp", "beak", "gull", "boot", "belly", "beak_pile", "island_hump", "fog", "candle",
         "book", "kraken_engraving", "tear") + LAB.PROPS
ACTIONS = ("approach", "island", "drag", "face", "fight", "shy")
PARTS = ("eye_plate", "reveal")
NEW = ("stage", "encounter", "anatomy", "cam_drop", "split", "timeline", "icon")


def supported(sc):
    k = sc.get("kind")
    if k == "stage":
        return (sc.get("bg") in BGS + FSET.BGS and all(f.get("pose", "stand") in POSES + FSET.POSES for f in sc.get("figures", []))
                and all(p.get("name") in PROPS + FSET.PROPS for p in sc.get("props", [])))
    if k == "encounter":
        return sc.get("action") in ACTIONS or sc.get("action") in FENC.ACTIONS
    if k == "anatomy":
        return sc.get("part") in PARTS or sc.get("part") in FANAT.PARTS
    if k == "cam_drop":
        return sc.get("rig", "line_camera") in RIGS and sc.get("light", "none") in LIGHTS and sc.get("squid", "none") in SQUIDS
    if k in ("split", "icon", "timeline"):
        return FINFO.supported(sc)
    return k in F.SCENES and k not in NEW


# ----------------------------------------------------------------------------- antialiased pen (2x, premultiplied)
class Pen:
    def __init__(self, im, box=(0, 0, W, H)):
        self.im = im
        self.x0, self.y0 = int(max(box[0], 0)), int(max(box[1], 0))
        self.w, self.h = max(int(min(box[2], W)) - self.x0, 2), max(int(min(box[3], H)) - self.y0, 2)
        self.lay = Image.new("RGBA", (self.w * 2, self.h * 2), (0, 0, 0, 0))
        self.d = ImageDraw.Draw(self.lay)

    def P(self, pts):
        return [((x - self.x0) * 2, (y - self.y0) * 2) for x, y in pts]

    def poly(self, pts, fill):
        if len(pts) >= 3:
            self.d.polygon(self.P(pts), fill=_c(fill))

    def line(self, pts, fill, width):
        if len(pts) >= 2:
            self.d.line(self.P(pts), fill=_c(fill), width=max(int(width * 2), 1), joint="curve")

    def ell(self, cx, cy, rx, ry=None, fill=None, outline=None, width=1):
        ry = rx if ry is None else ry
        b = ((cx - rx - self.x0) * 2, (cy - ry - self.y0) * 2, (cx + rx - self.x0) * 2, (cy + ry - self.y0) * 2)
        if b[2] > b[0] and b[3] > b[1]:
            self.d.ellipse(b, fill=_c(fill) if fill else None, outline=_c(outline) if outline else None, width=max(int(width * 2), 1))

    def flush(self, a=1.0):
        lay = self.lay.convert("RGBa").reduce(2).convert("RGBA")
        if a < .99:
            lay.putalpha(lay.getchannel("A").point(lambda v: int(v * a)))
        self.im.paste(lay, (self.x0, self.y0), lay)


def _c(col):
    return tuple(int(v) for v in col) + ((255,) if len(col) == 3 else ())


def vgrad(key, top, bot, h=H, w=W):
    k = ("g", key, h, w)
    if k not in _C:
        col = Image.new("RGB", (1, h))
        for y in range(h):
            col.putpixel((0, y), tuple(int(a + (b - a) * y / max(h - 1, 1)) for a, b in zip(top, bot)))
        _C[k] = col.resize((w, h))
    return _C[k]


def cubic(p0, p1, p2, p3, n=28):
    out = []
    for i in range(n + 1):
        u = i / n
        a, b, c, d = (1 - u) ** 3, 3 * u * (1 - u) ** 2, 3 * u * u * (1 - u), u ** 3
        out.append((a * p0[0] + b * p1[0] + c * p2[0] + d * p3[0], a * p0[1] + b * p1[1] + c * p2[1] + d * p3[1]))
    return out


def taper(pts, w0, w1):
    """polygon around a polyline, width w0 at the start -> w1 at the end; also returns the inner-edge points (for suckers)."""
    left, right = [], []
    n = len(pts)
    for i, (x, y) in enumerate(pts):
        xa, ya = pts[max(i - 1, 0)]
        xb, yb = pts[min(i + 1, n - 1)]
        dx, dy = xb - xa, yb - ya
        ln = math.hypot(dx, dy) or 1
        nx, ny = -dy / ln, dx / ln
        wd = (w0 + (w1 - w0) * i / max(n - 1, 1)) / 2
        left.append((x + nx * wd, y + ny * wd))
        right.append((x - nx * wd, y - ny * wd))
    return left + right[::-1], left, right


def tentacle(pen, pts, w0, w1, col=SQ, suck=True, side=1, sucker=SQL):
    poly, l_, r_ = taper(pts, w0, w1)
    pen.poly(poly, col)
    if suck:
        edge = l_ if side > 0 else r_
        n = len(pts)
        for i in range(2, n - 2, 2):
            wd = (w0 + (w1 - w0) * i / max(n - 1, 1))
            x, y = edge[i]
            cx, cy = pts[i]
            sx, sy = x + (cx - x) * .3, y + (cy - y) * .3
            pen.ell(sx, sy, max(wd * .13, 1.5), fill=sucker)


def grow(pts, g):
    """first fraction g of a polyline (a tentacle growing out)."""
    n = max(2, int(round(len(pts) * max(min(g, 1), 0))))
    return pts[:n]


# ----------------------------------------------------------------------------- people (silhouette, one moving limb per pose)
def _dirv(theta, s):
    r = math.radians(theta)
    return s * math.sin(r), math.cos(r)


def figure(pen, x, fy, h, pose, t, flip=False, col=SIL, hat=None, k=0, swing=0.0):
    if pose in FSET.POSES:                                    # batch 7 poses (flat_set.py)
        return FSET.figure(pen, x, fy, h, pose, t, flip, col, hat, k, swing)
    s = -1 if flip else 1
    bob = math.sin(t * 2.1 + k) * h * .006
    drop = .2 * h if pose == "sit" else 0                     # seated: body lower, thighs forward on a stool
    shr = .025 * h * max(0.0, math.sin(t * 2.6 + k)) ** 3 if pose == "shrug" else 0
    hip = (x, fy - .47 * h + bob + drop)
    sh = (x + s * .012 * h, fy - .775 * h + bob + drop - shr)
    head = (x + s * .022 * h, fy - .885 * h + bob + drop - shr * .5)
    step = math.sin(t * 1.3 + k) * .006 * h
    if pose == "sit":
        pen.poly([(x - .09 * h, hip[1] + .03 * h), (x + .09 * h, hip[1] + .03 * h), (x + .07 * h, hip[1] + .06 * h), (x - .07 * h, hip[1] + .06 * h)], col)
        pen.line([(x, hip[1] + .05 * h), (x - .06 * h, fy), (x, hip[1] + .05 * h), (x + .06 * h, fy)], col, .018 * h)   # stool legs
        for o in (-.012, .02):
            kn = (x + s * .2 * h, hip[1] + o * h)
            pen.line([(hip[0], hip[1] + o * h), kn, (kn[0], fy)], col, .074 * h)
            pen.ell(kn[0] + s * .03 * h, fy - .012 * h, .045 * h, .022 * h, fill=col)
    else:
        pen.line([hip, (x - .05 * h + step, fy)], col, .078 * h)
        pen.line([hip, (x + .055 * h - step, fy)], col, .078 * h)
        pen.ell(x - .05 * h + step + s * .02 * h, fy - .012 * h, .045 * h, .022 * h, fill=col)
        pen.ell(x + .055 * h - step + s * .02 * h, fy - .012 * h, .045 * h, .022 * h, fill=col)
    if pose == "stand_f":                                     # longer hair to the shoulders + a bun
        pen.ell(head[0] - s * .03 * h, head[1] + .035 * h, .07 * h, .1 * h, fill=col)
        pen.ell(head[0] - s * .07 * h, head[1] - .04 * h, .04 * h, fill=col)
    pen.poly([(sh[0] - .078 * h, sh[1] - .01 * h), (sh[0] + .078 * h, sh[1] - .01 * h), (hip[0] + .088 * h, hip[1] + .07 * h),
              (hip[0] - .088 * h, hip[1] + .07 * h)], col)
    pen.ell(head[0], head[1], .072 * h, fill=col)
    if hat == "cap":
        pen.ell(head[0] - s * .005 * h, head[1] - .05 * h, .078 * h, .03 * h, fill=col)
        pen.poly([(head[0], head[1] - .04 * h), (head[0] + s * .11 * h, head[1] - .035 * h), (head[0] + s * .1 * h, head[1] - .022 * h),
                  (head[0], head[1] - .025 * h)], col)
    elif hat == "mitre":
        pen.poly([(head[0] - .06 * h, head[1] - .05 * h), (head[0] + .06 * h, head[1] - .05 * h), (head[0] + .015 * h, head[1] - .2 * h),
                  (head[0] - .02 * h, head[1] - .19 * h)], col)
    w8 = math.sin(t * 3 + k)
    front, back, tool = (12, 6), (-8, 2), None
    if pose == "point":
        front, back = (112 + 3 * w8, 4), (-10, 12)
    elif pose == "look":
        front, back = (70 + 2 * w8, 147), (-6, 4)
    elif pose == "dismiss":
        front, back = (58 + 34 * math.sin(t * 5.5 + k), 38), (-8, 4)
    elif pose == "cut":
        sw = 40 + 34 * (.5 + .5 * math.sin(t * 4.2 + k))
        front, back, tool = (sw, 18), (sw - 14, 26), "spade"
    elif pose == "write":
        front, back, tool = (58, 52 + 8 * math.sin(t * 9 + k)), (-4, 4), "quill"
    elif pose == "read":
        front, back, tool = (48, 72 + 2 * w8), (38, 82), "paper"
    elif pose == "think":                                     # hand to the chin, the other arm across the belly; small taps
        front, back = (26, 148 + 6 * max(0.0, math.sin(t * 4 + k))), (8, 36)
    elif pose == "shrug":
        lift = 28 * max(0.0, math.sin(t * 2.6 + k)) ** 3
        front, back = (34 + lift * .4, 96 + lift), (-34 - lift * .4, -96 - lift)
    elif pose == "sit":
        front, back = (64 + 2 * w8, 34), (52, 40)
    elif pose == "hold":
        front, back = (62 + 3 * w8, 58), (-8, 4)
    elif pose == "chop":                                      # hatchet raised behind the head (swing 0) -> down on the gunwale (1)
        front, back, tool = (168 - 128 * swing, 8 + 14 * swing), (40, 30), "hatchet"
    elif pose == "heave":                                     # both hands forward and low on a rope, leaning back
        front, back = (52 + 4 * w8, 18), (44 + 4 * w8, 22)
    for (a, b), wd in ((back, .05), (front, .056)):
        ux, uy = _dirv(a, s)
        el = (sh[0] + ux * .27 * h, sh[1] + uy * .27 * h)
        fx, fy_ = _dirv(a + b, s)
        hd = (el[0] + fx * .25 * h, el[1] + fy_ * .25 * h)
        pen.line([sh, el, hd], col, wd * h)
        pen.ell(hd[0], hd[1], .03 * h, fill=col)
        if (a, b) == front and tool == "spade":
            ex, ey = _dirv(a + b + 8, s)
            tip = (hd[0] + ex * .55 * h, hd[1] + ey * .55 * h)
            pen.line([(hd[0] - ex * .12 * h, hd[1] - ey * .12 * h), tip], (96, 80, 62), .02 * h)
            pen.poly([tip, (tip[0] + ex * .1 * h + s * .03 * h, tip[1] + ey * .1 * h), (tip[0] + ex * .1 * h - s * .03 * h, tip[1] + ey * .1 * h)],
                     (168, 174, 178))
        if (a, b) == front and tool == "hatchet":
            ex, ey = _dirv(a + b, s)
            tip = (hd[0] + ex * .26 * h, hd[1] + ey * .26 * h)
            pen.line([(hd[0] - ex * .04 * h, hd[1] - ey * .04 * h), tip], (110, 84, 58), .028 * h)
            nx, ny = -ey, ex
            pen.poly([(tip[0] - ex * .09 * h, tip[1] - ey * .09 * h), tip, (tip[0] + nx * .1 * h, tip[1] + ny * .1 * h),
                      (tip[0] - ex * .11 * h + nx * .12 * h, tip[1] - ey * .11 * h + ny * .12 * h)], (190, 196, 200))
        if (a, b) == front and tool == "quill":
            pen.line([hd, (hd[0] + s * .03 * h, hd[1] - .1 * h)], (226, 222, 208), .012 * h)
        if (a, b) == front and tool == "paper":
            pen.poly([(hd[0] - s * .1 * h, hd[1] - .11 * h), (hd[0] + s * .04 * h, hd[1] - .13 * h), (hd[0] + s * .05 * h, hd[1] + .04 * h),
                      (hd[0] - s * .09 * h, hd[1] + .06 * h)], (214, 202, 172))


# ----------------------------------------------------------------------------- sailing ship sprite (period hull, three masts)
def _sailship(L):
    L = int(L)
    S = 2
    cw, ch = int(L * 1.08) * S, int(L * .78) * S
    LL = L * S
    im = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    X = lambda u: .03 * LL + u * LL
    d.line([(X(.92), .58 * LL), (X(1.04), .44 * LL)], fill=(66, 48, 34, 255), width=int(.012 * LL))       # bowsprit
    for mx, top, sw in ((.30, .10, .17), (.52, .03, .21), (.74, .13, .16)):
        d.line([(X(mx), .61 * LL), (X(mx), top * LL)], fill=(64, 46, 34, 255), width=int(.014 * LL))
        for y0, y1, k in ((top + .05, top + .22, .82), (top + .25, .53, 1.0)):
            ww = sw * k * LL
            d.polygon([(X(mx) - ww / 2, y0 * LL), (X(mx) + ww / 2, y0 * LL), (X(mx) + ww / 2 + .012 * LL, y1 * LL),
                       (X(mx) - ww / 2 - .012 * LL, y1 * LL)], fill=(208, 200, 178, 255))
            d.polygon([(X(mx) + ww * .1, y0 * LL), (X(mx) + ww / 2, y0 * LL), (X(mx) + ww / 2 + .012 * LL, y1 * LL),
                       (X(mx) + ww * .1, y1 * LL)], fill=(184, 176, 156, 255))
            d.line([(X(mx) - ww / 2 - .02 * LL, y0 * LL), (X(mx) + ww / 2 + .02 * LL, y0 * LL)], fill=(64, 46, 34, 255), width=int(.008 * LL))
    d.polygon([(X(.52), .03 * LL), (X(.6), .045 * LL), (X(.52), .06 * LL)], fill=(232, 176, 74, 255))
    hull = [(X(-.01), .53 * LL), (X(.1), .6 * LL), (X(.92), .6 * LL), (X(1.0), .5 * LL), (X(.94), .7 * LL), (X(.86), .735 * LL),
            (X(.12), .735 * LL), (X(.03), .68 * LL)]
    d.polygon(hull, fill=(88, 60, 40, 255))
    d.polygon([(X(.03), .665 * LL), (X(.96), .665 * LL), (X(.94), .7 * LL), (X(.86), .735 * LL), (X(.12), .735 * LL)], fill=(46, 34, 28, 255))
    d.line([(X(.06), .625 * LL), (X(.95), .62 * LL)], fill=(130, 94, 60, 255), width=int(.01 * LL))
    for k in range(7):
        d.rectangle((X(.2 + k * .09), .635 * LL, X(.225 + k * .09), .652 * LL), fill=(30, 22, 18, 255))
    out = im.resize((cw // S, ch // S), Image.LANCZOS)
    return out, {"eye": (L * .5, L * .3), "fy": L * .66, "wl": L * .665, "deck": L * .6, "keel": L * .735, "x0": L * .03}


F.MAKERS["sailship"] = _sailship


# ----------------------------------------------------------------------------- engraving (period line art: kraken on a ship)
def engraving(w, ink=INKC, paper=PARCH, edge=True):
    k = ("eng", w, ink, paper, edge)
    if k in _C:
        return _C[k]
    h = int(w * .7)
    S = 2
    im = Image.new("RGBA", (w * S, h * S), paper + (255,) if paper else (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    u = w * S
    ic = ink + (255,)
    lw = max(int(u * .005), 2)
    if paper and edge:
        d.rectangle((u * .03, u * .03, u * .97 - 1, h * S - u * .03), outline=ic, width=lw)
    rnd = random.Random(7)
    for j in range(5):                                         # waves
        y = h * S * (.72 + j * .05)
        pts = [(u * (.06 + i * .02), y + math.sin(i * .9 + j) * u * .008) for i in range(45)]
        d.line(pts, fill=ic, width=lw)
    sx, sy = u * .62, h * S * .62                              # ship
    d.line([(sx - u * .2, sy), (sx - u * .16, sy + u * .07), (sx + u * .16, sy + u * .07), (sx + u * .21, sy - u * .01)], fill=ic, width=lw * 2)
    d.line([(sx - u * .2, sy), (sx + u * .21, sy - u * .01)], fill=ic, width=lw)
    for mx, top in ((-.08, -.3), (.06, -.36)):
        d.line([(sx + u * mx, sy), (sx + u * mx, sy + u * top)], fill=ic, width=lw)
        d.polygon([(sx + u * (mx - .06), sy + u * (top + .06)), (sx + u * (mx + .06), sy + u * (top + .06)), (sx + u * (mx + .07), sy + u * (top + .2)),
                   (sx + u * (mx - .07), sy + u * (top + .2))], outline=ic, width=lw)
    mx_, my_ = u * .24, h * S * .5                             # kraken head
    d.ellipse((mx_ - u * .12, my_ - u * .14, mx_ + u * .12, my_ + u * .1), outline=ic, width=lw * 2)
    for i in range(16):                                        # hatching
        a = rnd.uniform(.2, 2.9)
        r0 = rnd.uniform(.03, .09)
        x0, y0 = mx_ + math.cos(a) * u * r0, my_ - math.sin(a) * u * r0 * .9
        d.line([(x0, y0), (x0 + u * .025, y0 + u * .02)], fill=ic, width=max(lw // 2, 1))
    for ex in (-.04, .04):
        d.ellipse((mx_ + u * ex - u * .018, my_ - u * .02, mx_ + u * ex + u * .018, my_ + u * .016), outline=ic, width=lw)
    for j, (tx, ty, cx, cy) in enumerate(((.5, .3, .38, .16), (.66, .2, .5, .04), (.8, .34, .74, .1), (.42, .56, .34, .4),
                                          (.9, .52, .96, .3), (.1, .3, .02, .16))):
        p = cubic((mx_ + u * (j - 2.5) * .03, my_ + u * .08), (mx_ + u * .05, my_ + u * .22), (u * cx, h * S * cy), (u * tx, h * S * ty), 30)
        d.line(p, fill=ic, width=lw * (3 if j < 3 else 2))
        x, y = p[-1]
        d.arc((x - u * .02, y - u * .02, x + u * .02, y + u * .02), 180, 450, fill=ic, width=lw)
    out = im.resize((w, h), Image.LANCZOS)
    _C[k] = out
    return out


def stamp_img(text, size):
    k = ("stamp", text, size)
    if k not in _C:
        red = (196, 42, 36, 235)
        if text:
            f = font(F.ANTON, int(size * .42))
            tw = int(f.getlength(text)) + int(size * .3)
            im = Image.new("RGBA", (tw + 40, int(size * .7)), (0, 0, 0, 0))
            d = ImageDraw.Draw(im)
            d.rounded_rectangle((10, 10, im.width - 10, im.height - 10), 14, outline=red, width=int(size * .05))
            d.text((im.width / 2, im.height / 2), text, font=f, fill=red, anchor="mm")
            im = im.rotate(12, resample=Image.BICUBIC, expand=True)
        else:
            im = Image.new("RGBA", (size, size), (0, 0, 0, 0))
            d = ImageDraw.Draw(im)
            for a, b in (((.12, .12), (.88, .88)), ((.88, .12), (.12, .88))):
                d.line([(size * a[0], size * a[1]), (size * b[0], size * b[1])], fill=red, width=int(size * .1))
        _C[k] = im
    return _C[k]


def beak(pen, x, y, s, col=(46, 32, 26), rot=0.0):
    c, sn = math.cos(rot), math.sin(rot)
    R = lambda px, py: (x + (px * c - py * sn) * s, y + (px * sn + py * c) * s)
    pen.poly([R(-1, -.3), R(.2, -.9), R(1, -.2), R(.5, -.1), R(.1, -.45), R(-.4, .1)], col)
    pen.poly([R(-.9, .2), R(.1, .9), R(.9, .3), R(.4, .15), R(0, .45), R(-.4, .15)], (col[0] + 20, col[1] + 14, col[2] + 10))


def gull(pen, x, y, s, t, col=(232, 236, 236)):
    f = math.sin(t * 7) * .35
    pen.line([(x - s, y - f * s), (x - s * .4, y - s * .15), (x, y), (x + s * .4, y - s * .15), (x + s, y - f * s)], col, max(s * .12, 2))


def plate(pen, x, y, r, spin, a=1.0):
    """dinner plate seen from above: white rim band + faint well, a glint that turns (spin)."""
    pen.ell(x, y, r, fill=(244, 242, 236, int(80 * a)))
    pen.ell(x, y, r, outline=(246, 244, 238, int(245 * a)), width=max(r * .16, 6))
    pen.ell(x, y, r * .82, outline=(200, 200, 196, int(200 * a)), width=max(r * .02, 2))
    pen.ell(x, y, r * 1.0, outline=(170, 170, 166, int(220 * a)), width=2)
    an = spin
    pen.ell(x + math.cos(an) * r * .92, y + math.sin(an) * r * .92, r * .05, r * .05, fill=(255, 255, 255, int(255 * a)))


# ----------------------------------------------------------------------------- sets
SKY = {"night": ((12, 28, 46), (46, 86, 102)), "lamp": ((12, 28, 46), (46, 86, 102)), "fog": ((72, 90, 98), (122, 138, 142)),
       "day": ((92, 146, 164), (178, 206, 210))}
SEA = {"night": (18, 50, 64), "lamp": (18, 50, 64), "fog": (62, 84, 92), "day": (50, 112, 130)}


def _deck_static(bg):
    k = ("deck", bg)
    if k not in _C:
        im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        p = Pen(im)
        wood, dark = ((74, 54, 38), (52, 38, 28)) if bg == "deck" else ((62, 46, 34), (44, 32, 24))
        p.poly([(0, .79 * H), (W, .79 * H), (W, H), (0, H)], dark)                       # deck
        for j in range(7):
            y = .8 * H + (j ** 1.35) * 14
            p.line([(0, y), (W, y)], (40, 30, 22), 2)
        for x in range(60, W, 150):                                                  # balusters
            p.poly([(x - 9, .675 * H), (x + 9, .675 * H), (x + 11, .795 * H), (x - 11, .795 * H)], wood)
        p.poly([(0, .65 * H), (W, .65 * H), (W, .68 * H), (0, .68 * H)], wood)            # top rail
        p.line([(0, .652 * H), (W, .652 * H)], (118, 88, 60), 3)
        p.poly([(0, .77 * H), (W, .77 * H), (W, .795 * H), (0, .795 * H)], wood)
        mx = .06 * W                                                                  # mast + shrouds + yard
        p.poly([(mx - 20, 0), (mx + 20, 0), (mx + 24, .79 * H), (mx - 24, .79 * H)], (66, 48, 34))
        p.line([(mx - 10, .1 * H), (mx + .42 * W, .1 * H)], (66, 48, 34), 14)
        for j in range(5):
            p.line([(mx, .04 * H + j * 30), (mx + 120 + j * 70, .655 * H)], (40, 32, 26), 3)
        p.flush()
        _C[k] = im
    return _C[k]


def _cabin_static():
    if "cabin" not in _C:
        im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        for i, x in enumerate(range(0, W, 120)):
            c = (60, 44, 33) if i % 2 else (54, 40, 30)
            d.rectangle((x, 0, x + 120, H), fill=c + (255,))
            d.line([(x, 0), (x, H)], fill=(36, 26, 20, 255), width=3)
        px, py, r = int(.13 * W), int(.3 * H), 96
        d.ellipse((px - r, py - r, px + r, py + r), fill=(0, 0, 0, 0))
        p = Pen(im)
        p.ell(px, py, r + 8, outline=(160, 126, 62), width=16)
        for a in range(0, 360, 45):
            p.ell(px + math.cos(math.radians(a)) * (r + 8), py + math.sin(math.radians(a)) * (r + 8), 5, fill=(210, 180, 110))
        p.poly([(0, .8 * H), (W, .8 * H), (W, H), (0, H)], (72, 52, 38))
        p.line([(0, .8 * H), (W, .8 * H)], (120, 90, 62), 5)
        p.flush()
        _C["cabin"] = im
    return _C["cabin"]


def _study_static():
    if "study" not in _C:
        im = vgrad("study", (50, 38, 30), (30, 24, 20)).copy().convert("RGBA")
        p = Pen(im)
        for j in range(4):                                                            # shelf with book spines (left wall)
            y = .14 * H + j * 110
            p.poly([(30, y), (330, y), (330, y + 12), (30, y + 12)], (78, 56, 40))
            for b in range(9):
                hh = 70 + (b * 37 + j * 11) % 26
                col = ((96, 52, 40), (60, 70, 62), (112, 88, 52), (70, 50, 70))[(b + j) % 4]
                p.poly([(40 + b * 32, y - hh), (66 + b * 32, y - hh), (66 + b * 32, y), (40 + b * 32, y)], col)
        p.poly([(0, .72 * H), (W, .72 * H), (W, H), (0, H)], (82, 60, 42))
        p.line([(0, .72 * H), (W, .72 * H)], (128, 96, 64), 5)
        p.flush()
        _C["study"] = im
    return _C["study"]


def _glow(cx, cy, r, col, key):
    k = ("glow", key)
    if k not in _C:
        im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        for i in range(30, 0, -1):
            rr = r * i / 30
            d.ellipse((cx - rr, cy - rr, cx + rr, cy + rr), fill=col + (int(4 + (30 - i) * 1.6),))
        _C[k] = im.filter(ImageFilter.GaussianBlur(30))
    return _C[k]


def sea_tilt(t, motion):
    if "rock" not in motion:
        return .56 * H, 0.0
    return .56 * H + 7 * math.sin(t * .9), math.radians(1.3) * math.sin(t * .9 + .6)


def s_stage(sc, ctx):
    bg, light = sc.get("bg", "deck"), sc.get("light", "night")
    motion = sc.get("motion", [])
    figs = sc.get("figures", [])
    props = sc.get("props", [])
    d = ctx.d
    for p in props:
        at = float(p.get("at", 0))
        ev = {"stamp": "impact", "rise": "splash", "wash": "wave", "pile": "impact", "tear": "scratch", "rise_sink": "splash"}.get(p.get("anim"))
        if ev and at > .05:
            ctx.events.append((at, ev))
    ctx.events.extend(FSET.events(props, figs))
    if bg == "lab":
        ctx.events.extend(LAB.events(props))
        ctx.events.extend((float(f["at"]) + .1, "impact") for f in figs if float(f.get("at", 0)) > .05)
    hat = "cap" if bg in ("deck", "whaler_deck", "shore", "boat") else None
    deck = bg in ("deck", "whaler_deck")

    def P(p):
        return p.get("x", .5) * W, p.get("y", .5) * H

    def draw_prop(im, p, t, layer):
        name, at, anim = p.get("name"), float(p.get("at", 0)), p.get("anim", "")
        u = t - at
        if u < 0 and name not in ("fog",):
            return
        x, y = P(p)
        sc_ = float(p.get("scale", 1))
        a = 1.0 if at <= .05 else ease(prog(u, 0, .35))
        if name in FSET.PROPS or (bg in FSET.BGS and name == "arm"):
            if layer == FSET.layer(name, bg):
                FSET.draw(name, im, p, t, u, x, y, sc_, props, figs, bg, a)
            return
        pen = Pen(im)
        if name in LAB.PROPS:
            if layer == ("back" if name in LAB.WALL else "front"):
                post = LAB.draw(name, pen, im, p, t, u, x, y, sc_, props, figs, Pen, figure)
                pen.flush(a)
                if post:
                    post()
            return
        if name == "arm" and layer == "back":
            if deck:
                g = ease(prog(u, 0, 1.3)) if anim == "rise" else 1
                base = (x + 40, .66 * H)
                tip = (x - 90 + 40 * math.sin(t * 1.6), base[1] - (base[1] - y + 230) * g)
                pts = cubic(base, (base[0] + 110, base[1] - 160 * g), (tip[0] + 170, tip[1] + 90), tip, 34)
                tentacle(pen, pts, 150 * sc_ * (.3 + .7 * g), 18 * (.5 + .5 * g), side=-1)   # thin while it grows: no blob
            else:                                                  # arm lying on the sand (washed up, rotting)
                off = (1 - ease(prog(u, 0, 1.2))) * -160 if anim == "wash" else 0
                L = 520 * sc_
                pts = [(x - L / 2 + i * L / 28, y + off * .4 + math.sin(i * .45 + .5) * 16 * sc_ + (i / 28) ** 2 * -30 * sc_) for i in range(29)]
                tentacle(pen, pts, 74 * sc_, 10 * sc_, col=(150, 66, 60), side=1, sucker=(206, 150, 132))
                for j in range(4):
                    pen.ell(pts[5 + j * 5][0], pts[5 + j * 5][1] - 6 * sc_, 10 * sc_, 6 * sc_, fill=(120, 110, 96))
                if "drip" in motion:
                    for j in range(5):
                        ph = (t * .9 + j * .21) % 1
                        pen.ell(pts[3 + j * 5][0], pts[3 + j * 5][1] + 30 * sc_ + ph * 60, 4, 6, fill=(180, 210, 220, int(200 * (1 - ph))))
        elif name == "island_hump" and layer == "back":
            hz, _ = sea_tilt(t, motion)
            r = 210 * ease(prog(u, 0, 1.0)) if anim.startswith("rise") else 210
            if anim == "rise_sink":
                r *= 1 - .7 * ease(prog(u, 1.9, 3.2))
            if r > 4:
                pen.ell(x, hz + 6, r * 1.7, r * .55, fill=(74, 44, 44))
                pen.ell(x - r * .5, hz - r * .2, r * .5, r * .12, fill=(96, 58, 54))
                pen.line([(x - r * 1.9, hz + 8), (x + r * 1.9, hz + 8)], (150, 176, 180, 170), 4)
        elif name == "gull" and layer == "back":
            gull(pen, x + math.cos(t * 1.1) * 160, y + math.sin(t * 1.1) * 50, 34 * sc_, t)
        elif name == "fog" and layer == "front":
            for j in range(4):
                fx = (t * (30 + j * 12) + j * 500) % (W + 1400) - 700
                pen.ell(fx, H * (.42 + j * .07), 700, 70, fill=(190, 204, 208, 34))
        elif layer == ("mid" if name in ("belly", "beak_pile") else "front"):
            if name == "lantern":
                sw = math.sin(t * 1.8) * .22 if anim == "swing" else 0
                top = (x, 0)
                lx, ly = x + math.sin(sw) * y, math.cos(sw) * y
                pen.line([top, (lx, ly)], (40, 32, 26), 4)
                pen.ell(lx, ly + 40, 120 + 8 * math.sin(t * 9), fill=(255, 196, 110, 28))
                pen.ell(lx, ly + 40, 60, fill=(255, 196, 110, 40))
                pen.poly([(lx - 24, ly + 8), (lx + 24, ly + 8), (lx + 30, ly + 70), (lx - 30, ly + 70)], (54, 44, 34))
                pen.poly([(lx - 17, ly + 16), (lx + 17, ly + 16), (lx + 21, ly + 62), (lx - 21, ly + 62)], (255, 206, 120))
                pen.ell(lx, ly + 42, 7, 12, fill=(255, 246, 210))
            elif name == "kraken_sketch":
                pw, ph = 380, 300
                pen.poly([(x - pw / 2, y - ph / 2), (x + pw / 2, y - ph / 2 + 6), (x + pw / 2 - 4, y + ph / 2), (x - pw / 2 + 4, y + ph / 2 - 4)], PARCH)
                pen.ell(x, y - ph / 2 + 12, 9, fill=(180, 40, 36))
                pen.flush()
                eng = engraving(330, paper=None)
                im.paste(eng, (int(x - eng.width / 2), int(y - eng.height / 2 + 10)), eng)
                return
            elif name == "stamp":
                if any(q.get("name") == "tear" and t >= float(q.get("at", 99)) for q in props):
                    return                                     # the tear pieces carry the stamp from here
                k = 1 + .8 * (1 - ease(prog(u, 0, .16)))
                img = stamp_img(p.get("text", ""), int(300 * sc_))
                if k > 1.01:
                    img = img.resize((int(img.width * k), int(img.height * k)), Image.BILINEAR)
                sh = 6 * math.sin(u * 60) * (1 - prog(u, .16, .4)) if u > .16 else 0
                F.blit(im, img, x - img.width / 2 + sh, y - img.height / 2, a=ease(prog(u, 0, .08)))
                return
            elif name == "beak":
                dy = (1 - ease(prog(u, 0, 1.0))) * -120 if anim == "wash" else 0
                beak(pen, x, y + dy, 84 * sc_, rot=.3 + .1 * math.sin(t))
            elif name == "boot":
                dy = (1 - ease(prog(u, 0, .3))) * -110
                a = ease(prog(u, 0, .08))
                pen.poly([(x - 40, y - 200 + dy), (x + 30, y - 200 + dy), (x + 30, y - 40 + dy), (x + 110, y - 20 + dy), (x + 110, y + dy),
                          (x - 40, y + dy)], (34, 28, 24))
                pen.line([(x - 44, y + dy), (x + 112, y + dy)], (20, 16, 14), 10)
            elif name == "belly" and layer == "mid":           # whale carcass hauled on deck, running off the right edge
                pen.poly([(x - 200, .9 * H), (x - 150, y - 40), (x + 40, y - 150), (W + 40, y - 190), (W + 40, .9 * H)], (92, 100, 104))
                pen.poly([(x - 170, .9 * H), (x - 110, y + 60), (W + 40, y + 20), (W + 40, .9 * H)], (128, 134, 132))
                for j in range(7):
                    pen.line([(x - 60 + j * 100, y + 50), (x - 20 + j * 100, .88 * H)], (106, 112, 112), 6)
                pen.poly([(x - 60, y - 40), (x + 140, y - 90), (x + 190, y + 10), (x - 20, y + 60)], (126, 40, 40))   # open cut
                pen.poly([(x - 30, y - 20), (x + 130, y - 60), (x + 160, y), (x, y + 36)], (92, 24, 28))
            elif name == "beak_pile" and layer == "mid":
                for j in range(6):
                    t0 = j * .35
                    if u < t0:
                        continue
                    k = ease(prog(u, t0, t0 + .25))
                    bx, by = x + (j % 3 - 1) * 70 + (j // 3) * 30, y - (j // 3) * 46 - (1 - k) * 160
                    beak(pen, bx, by, 34, rot=j * 1.1)
            elif name == "candle":
                pen.poly([(x - 16, y), (x + 16, y), (x + 16, y + 140), (x - 16, y + 140)], (226, 214, 186))
                pen.poly([(x - 40, y + 140), (x + 40, y + 140), (x + 30, y + 156), (x - 30, y + 156)], (150, 116, 60))
                fl = 1 + .15 * math.sin(t * 13) + .08 * math.sin(t * 29)
                pen.ell(x, y - 30, 90 * fl, fill=(255, 196, 110, 30))
                pen.ell(x, y - 22, 12, 26 * fl, fill=(255, 210, 120))
                pen.ell(x, y - 16, 6, 12 * fl, fill=(255, 250, 220))
            elif name == "book":
                bw, bh = 620, 380
                pen.poly([(x - 30, y + bh / 2), (x + 30, y + bh / 2), (x + 60, .72 * H), (x - 60, .72 * H)], (70, 50, 36))   # lectern
                pen.poly([(x - bw / 2 - 12, y - bh / 2 + 18), (x + bw / 2 + 12, y - bh / 2 + 18), (x + bw / 2 + 12, y + bh / 2 + 10),
                          (x - bw / 2 - 12, y + bh / 2 + 10)], (96, 44, 36))
                pen.poly([(x - bw / 2, y - bh / 2 + 10), (x - 4, y - bh / 2), (x - 4, y + bh / 2), (x - bw / 2, y + bh / 2 - 6)], PARCH)
                pen.poly([(x + 4, y - bh / 2), (x + bw / 2, y - bh / 2 + 10), (x + bw / 2, y + bh / 2 - 6), (x + 4, y + bh / 2)], (222, 208, 176))
                for j in range(9):
                    pen.line([(x - bw / 2 + 40, y - bh / 2 + 50 + j * 34), (x - 50, y - bh / 2 + 44 + j * 34)], (150, 128, 100), 3)
            elif name == "kraken_engraving":
                book = any(q.get("name") == "book" for q in props)
                eng = engraving(300 if book else 640, paper=None if book else PARCH)
                g = ease(prog(u, 0, 2.2)) if anim == "ink" else 1.0
                tearing = [q for q in props if q.get("name") == "tear"]
                ex0 = x + (20 if book else 0) - (0 if book else eng.width / 2)
                ey0 = y - eng.height / 2
                if tearing and t >= float(tearing[0].get("at", 99)):
                    return
                if g < .999:
                    cut = eng.crop((0, 0, max(int(eng.width * g), 1), eng.height))
                    im.paste(cut, (int(ex0), int(ey0)), cut)
                    pen.ell(ex0 + eng.width * g, ey0 + eng.height * (.45 + .2 * math.sin(t * 7)), 7, fill=(40, 26, 16))
                else:
                    im.paste(eng, (int(ex0), int(ey0)), eng)
            elif name == "tear":
                eng = engraving(640)
                sheet = eng.copy()
                for q in props:
                    if q.get("name") == "stamp":
                        st = stamp_img(q.get("text", ""), int(300 * float(q.get("scale", 1))))
                        sheet.paste(st, (int(sheet.width / 2 - st.width / 2), int(sheet.height / 2 - st.height / 2)), st)
                e = ease(prog(u, 0, .7))
                ex0, ey0 = x - sheet.width / 2, y - sheet.height / 2
                win = F.water(.55).crop((0, 0, sheet.width, sheet.height)).convert("RGB")
                sq, _ = F.sprite("squid", int(sheet.width * .8))
                win.paste(sq, (int(sheet.width * .1), int(sheet.height / 2 - sq.height / 2)), sq)
                wa = ease(prog(u, .1, .6))
                F.blit(im, win.convert("RGBA"), ex0, ey0, wa)
                m = Image.new("L", sheet.size, 0)
                rnd = random.Random(3)
                jag = [(sheet.width / 2 + rnd.uniform(-22, 22), yy) for yy in range(0, sheet.height + 30, 30)]
                ImageDraw.Draw(m).polygon([(0, 0)] + jag + [(0, sheet.height)], fill=255)
                left = Image.new("RGBA", sheet.size, (0, 0, 0, 0))
                left.paste(sheet, (0, 0), m)
                right = sheet.copy()
                right.putalpha(Image.composite(Image.new("L", sheet.size, 0), sheet.getchannel("A"), m))
                for piece, sgn in ((left, -1), (right, 1)):
                    rp = piece.rotate(-sgn * 9 * e, resample=Image.BICUBIC, expand=False)
                    F.blit(im, rp, ex0 + sgn * 360 * e, ey0 + 40 * e, 1 - .5 * prog(u, .5, .8))
                return
        pen.flush(a)

    def frame(t, im):
        hz, tilt = sea_tilt(t, motion)
        if deck or bg == "shore":
            sky = vgrad("sky" + light, *SKY.get(light, SKY["night"]))
            im.paste(sky, (0, 0))
            pen = Pen(im)
            if light in ("night", "lamp") and deck:
                pen.ell(.74 * W, .2 * H, 120, fill=(230, 230, 210, 18))
                pen.ell(.74 * W, .2 * H, 46, fill=(236, 232, 214))
            if bg == "shore":
                hz0 = .3 * H
                pen.poly([(0, hz0), (W, hz0), (W, .58 * H), (0, .58 * H)], SEA["day"])
                for j in range(9):
                    yy = hz0 + 16 + j * 26
                    ox = (t * (20 + j * 6) + j * 140) % 260
                    for xx in range(-260, W + 260, 260):
                        pen.line([(xx + ox, yy), (xx + ox + 90, yy - 3)], (150, 200, 210, 120), 3)
                pen.poly([(0, .56 * H), (W, .56 * H), (W, H), (0, H)], (126, 112, 88))
                pen.poly([(0, .8 * H), (W, .8 * H), (W, H), (0, H)], (108, 96, 76))
                wv = .56 * H + .07 * H * (.5 + .5 * math.sin(t * 1.25)) if "wave" in motion else .6 * H
                pts = [(x, wv + math.sin(x / 90 + t * 2) * 8) for x in range(0, W + 40, 40)]
                pen.poly([(0, .56 * H)] + pts + [(W, .56 * H)], (70, 132, 148, 150))
                pen.line(pts, (226, 236, 236, 200), 6)
            else:
                c, s = math.cos(tilt), math.sin(tilt)
                yl, yr = hz - s * W / 2, hz + s * W / 2
                pen.poly([(0, yl), (W, yr), (W, H), (0, H)], SEA.get(light, SEA["night"]))
                for j in range(10):
                    f = j / 10
                    yy = yl + (yr - yl) * .5 + 14 + f * f * (.12 * H)
                    ox = (t * (16 + j * 5) + j * 97) % 300
                    for xx in range(-300, W + 300, 300):
                        x1 = xx + ox
                        pen.line([(x1, yy + (yr - yl) * (x1 / W - .5)), (x1 + 110, yy + (yr - yl) * ((x1 + 110) / W - .5))], (120, 170, 182, 90), 3)
                if light in ("night", "lamp"):
                    for j in range(6):
                        yy = hz + 20 + j * 22
                        wd = 40 + 30 * math.sin(t * 3 + j)
                        pen.line([(.74 * W - wd, yy), (.74 * W + wd, yy)], (230, 226, 200, 110), 3)
            pen.flush()
            for p in props:
                draw_prop(im, p, t, "back")
            if deck:
                im.paste(_deck_static(bg), (0, 0), _deck_static(bg))
                if bg == "whaler_deck":
                    im.paste(_glow(int(.12 * W), int(.84 * H), 360, (255, 150, 70), "try"), (0, 0), _glow(int(.12 * W), int(.84 * H), 360, (255, 150, 70), "try"))
                for p in props:
                    draw_prop(im, p, t, "mid")
        elif bg in FSET.BGS:
            FSET.background(bg, im, t, motion, light)
            for p in props:
                draw_prop(im, p, t, "back")
        elif bg == "lab":
            im.paste(LAB.lab_static(Pen), (0, 0))
            LAB.lamp(im, Pen, t, .85 + .15 * math.sin(t * 11) if "lamp" in motion else 1)
            for p in props:
                draw_prop(im, p, t, "back")
        elif bg == "cabin":
            st = _cabin_static()
            im.paste(st, (0, 0), st)
            fl = .8 + .2 * math.sin(t * 11) if "lamp" in motion else 1
            g = _glow(int(.5 * W), int(.18 * H), 620, (255, 190, 110), "cabin")
            F.blit(im, g, 0, 0, fl)
            pen = Pen(im, (int(.5 * W) - 60, 0, int(.5 * W) + 60, int(.3 * H)))
            pen.line([(.5 * W, 0), (.5 * W, .12 * H)], (40, 32, 26), 4)
            pen.poly([(.5 * W - 30, .12 * H), (.5 * W + 30, .12 * H), (.5 * W + 40, .22 * H), (.5 * W - 40, .22 * H)], (60, 48, 36))
            pen.poly([(.5 * W - 22, .13 * H), (.5 * W + 22, .13 * H), (.5 * W + 30, .21 * H), (.5 * W - 30, .21 * H)], (255, 210, 130))
            pen.flush()
        else:                                                                      # page = study with desk
            st = _study_static()
            im.paste(st, (0, 0), st)
            fl = .8 + .2 * math.sin(t * 11) if "lamp" in motion or light == "lamp" else 1
            F.blit(im, _glow(int(.3 * W), int(.3 * H), 700, (255, 190, 110), "study"), 0, 0, fl)
        fp = Pen(im)
        n = len(figs)
        late = []
        for k, f in enumerate(figs if bg != "harbour" else []):          # harbour: the diver is drawn with the squid
            hh = {"cabin": .56, "page": .62, "lab": LAB.FIG_H, **{b: v[0] for b, v in FSET.FIG.items()}}.get(bg, .4) * H
            fy = {"cabin": .97 * H, "page": 1.02 * H, "shore": .9 * H, "lab": LAB.FIG_Y * H, **{b: v[1] * H for b, v in FSET.FIG.items()}}.get(bg, .93 * H)
            if bg == "boat":
                fy += 6 * math.sin(t * 1.1 + .7)
            fa = float(f.get("at", 0))
            if fa > .05:                                      # steps in from the side: slide + fade on its own pen
                if t < fa:
                    continue
                e = ease(prog(t - fa, 0, .45))
                late.append((f, k, hh, fy, (1 - e) * 140 * (-1 if f.get("flip") else 1), e))
                continue
            figure(fp, f.get("x", .5) * W, fy + (6 * math.sin(t * .9) if "rock" in motion and bg != "boat" else 0), hh, f.get("pose", "stand"), t,
                   bool(f.get("flip")), hat=f.get("hat", "mitre" if bg == "page" and f.get("pose") == "write" else hat), k=k * 1.7 + n,
                   swing=float(f.get("phase", 0)))
        fp.flush()
        for f, k, hh, fy, dx, e in late:
            lp = Pen(im)
            figure(lp, f.get("x", .5) * W - dx, fy, hh, f.get("pose", "stand"), t, bool(f.get("flip")), hat=f.get("hat", hat), k=k * 1.7 + n)
            lp.flush(e)
        if bg in FSET.BGS:
            FSET.front(bg, im, t, motion, figs)
        if bg == "lab":
            st = LAB.bench_front(Pen)
            im.paste(st, (0, 0), st)
        if bg == "page":
            pen = Pen(im, (0, int(.7 * H), W, H))
            pen.poly([(0, .72 * H), (W, .72 * H), (W, H), (0, H)], (82, 60, 42))
            pen.line([(0, .72 * H), (W, .72 * H)], (128, 96, 64), 5)
            pen.flush()
        for p in props:
            draw_prop(im, p, t, "front")
    return .3 if bg in ("cabin", "page", "lab") else .25, ctx.idx, frame


# ----------------------------------------------------------------------------- encounter (side cross-section at the surface)
def _sky_to(im, ys, light="night"):
    if ys <= 0:
        return
    sky = vgrad("esky" + light, *SKY.get(light, SKY["night"]))
    ys = int(min(ys, H))
    im.paste(sky.crop((0, H - ys, W, H)), (0, 0))


def _surface(pen, ys, t, a=1.0):
    pts = [(x, ys + math.sin(x / 70 + t * 2.2) * 5) for x in range(-20, W + 40, 30)]
    pen.line(pts, (170, 214, 222, int(230 * a)), 4)
    return pts


def _tint(im, ys, col=(8, 40, 56, 84)):
    if ys < H:
        ImageDraw.Draw(im, "RGBA").rectangle((0, max(int(ys), 0), W, H), fill=col)


def _place(sp, cx, wl_y, meta, ang):
    """rotate a ship sprite about its waterline centre -> (image, x, y)."""
    if abs(ang) < .05:
        return sp, cx - sp.width / 2, wl_y - meta["wl"]
    pad = Image.new("RGBA", (sp.width, int(meta["wl"] * 2)), (0, 0, 0, 0))
    pad.paste(sp, (0, 0), sp)
    r = pad.rotate(ang, resample=Image.BICUBIC, expand=True)
    return r, cx - r.width / 2, wl_y - r.height / 2


def s_encounter(sc, ctx):
    act = sc.get("action", "approach")
    if act in FSEA.ACTIONS:
        return FSEA.ACTIONS[act](sc, ctx)
    if act in FENC.ACTIONS:
        return FENC.ACTIONS[act](sc, ctx)
    d = ctx.d
    ship, sm = F.sprite("sailship", int(W * {"approach": .46, "island": .16, "drag": .4}.get(act, .4)))
    rnd = random.Random(ctx.idx)
    if act == "island":
        sq0, _ = F.sprite("squid", int(W * .86))
        sq = sq0.rotate(5, resample=Image.BICUBIC, expand=True)
        a_ = sq.getchannel("A")
        top = a_.crop((int(sq.width * .62), 0, int(sq.width * .86), sq.height)).getbbox()[1]   # top of the mantle, not the fin tip
        ctx.events.append((d * .55, "splash"))
    if act == "drag":
        ctx.events.append((d * .38, "splash"))
        ctx.events.append((d * .2, "creak"))
        sailors = [(rnd.uniform(-.3, .3), rnd.uniform(.3, .7), rnd.uniform(-2, 2)) for _ in range(3)]

    def frame(t, im):
        e = ease(prog(t, 0, d))
        pen = Pen(im)
        if act == "approach":
            ys = H * (.66 - .56 * ease(prog(t, .05, d * .85)))
            _sky_to(im, ys)
            if ys - .5 * H > -60:
                pen.ell(.78 * W, ys - .5 * H, 110, fill=(230, 230, 210, 18))
                pen.ell(.78 * W, ys - .5 * H, 42, fill=(236, 232, 214))
            pen.flush()
            sx = W * .5 + math.sin(t * .6) * 20
            img, x, y = _place(ship, sx, ys + math.sin(t * 1.4) * 4, sm, 2 * math.sin(t * 1.1))
            F.blit(im, img, x, y)
            _tint(im, ys)
            pen = Pen(im)
            _surface(pen, ys, t)
            keel = ys + (sm["keel"] - sm["wl"])
            pen.ell(W * .52, H * 1.18 - .1 * H * e, W * .32, H * .2, fill=(70, 22, 26, 150))
            g = ease(prog(t, .15, d * .9))
            for k, (bx, tx, ph) in enumerate(((.36, .44, 0), (.66, .57, 1.7))):
                base = (W * bx, H * 1.12)
                tip = (W * tx + 30 * math.sin(t * 1.7 + ph), keel + 34 + (H * 1.12 - keel) * (1 - g) * .9)
                pts = cubic(base, (W * bx + (60 if k else -60), H * .9), (tip[0] + (-120 if k else 120), tip[1] + 140), tip, 30)
                tentacle(pen, pts, H * .085, 14, side=1 if k else -1)
            for j in range(16):
                ph = (t * .5 + j * .137) % 1
                bx = W * (.3 + (j * .173) % .45)
                pen.ell(bx + math.sin(t * 3 + j) * 6, H * (1.05 - ph * .9), 3 + j % 3, outline=(190, 225, 235, int(140 * (1 - ph))), width=2)
            pen.flush()
        elif act == "island":
            ys = H * .4
            _sky_to(im, ys, "night")
            pen.ell(.16 * W, .12 * H, 36, fill=(236, 232, 214))
            pen.flush()
            sink = .26 * H * ease(prog(t, d * .52, d))
            sy = ys - 70 - top + sink + math.sin(t * .8) * 4
            F.blit(im, sq, W * .52 - sq.width / 2, sy)
            img, x, y = _place(ship, W * .2, ys, sm, 3 * math.sin(t * 1.3 + (2 if sink > 5 else 0)) * (1 + 2 * prog(t, d * .52, d * .7)))
            F.blit(im, img, x, y)
            _tint(im, ys)
            pen = Pen(im)
            _surface(pen, ys, t)
            for k in range(3):
                figure(pen, W * .2 + (k - 1) * 46 + (20 if k == 1 else 0), ys - (sm["wl"] - sm["deck"]) + 2, H * .055, "point" if k == 1 else "look", t, False, k=k)
            if sink > 4:
                for r_ in range(3):
                    ph = ((t - d * .52) * .8 + r_ * .33) % 1
                    pen.ell(W * .52 + sq.width * .24, ys, 80 + ph * 520, 10 + ph * 40, outline=(190, 225, 235, int(180 * (1 - ph))), width=3)
            pen.flush()
        else:                                                           # drag
            ys = H * .4
            _sky_to(im, ys, "night")
            pen.ell(.82 * W, .14 * H, 40, fill=(236, 232, 214))
            pen.flush()
            pull = ease(prog(t, d * .35, d))
            ang = -22 * pull + 2 * math.sin(t * 2)
            cx, wl = W * .47, ys + .62 * H * pull
            img, x, y = _place(ship, cx, wl, sm, ang)
            F.blit(im, img, x, y)
            _tint(im, ys)
            pen = Pen(im)
            _surface(pen, ys, t)
            g = ease(prog(t, 0, d * .35))
            ca, sa = math.cos(math.radians(-ang)), math.sin(math.radians(-ang))
            R = lambda px, py: (cx + px * ca - py * sa, wl + px * sa + py * ca)
            hw = ship.width / 2
            deck_off = -(sm["wl"] - sm["deck"])
            for k, u in enumerate((-.7, -.3, .15, .6)):
                base = (cx + u * hw * 1.6 + (-160 if u < 0 else 160), H * 1.15)
                tip = R(u * hw * .55 + 40 * math.sin(t * 2 + k), deck_off - 150)
                side = R(u * hw * 1.25 + (150 if u > 0 else -150), deck_off - 260)
                pts = cubic(base, (base[0] + (-200 if u < 0 else 200), H * .9), side, tip, 34)
                tentacle(pen, grow(pts, g), H * .07, 12, side=1 if u > 0 else -1)
            if pull > .05:
                for k, (ux, uy, sp_) in enumerate(sailors):
                    q = prog(t, d * (.42 + k * .08), d * (.42 + k * .08) + 1.4)
                    if 0 < q < 1:
                        fx, fy = R(ux * hw, deck_off)
                        figure(pen, fx + sp_ * 60 * q, fy + q * q * 260, H * .06, "point", t * 3, k % 2 == 0, k=k)
                for j in range(14):
                    ph = (t * 1.3 + j * .11) % 1
                    pen.ell(cx + (j - 7) * 30 + math.sin(j) * 20, ys - ph * 90 * (1 - ph) * 2, 5, fill=(220, 236, 240, int(200 * (1 - ph))))
            pen.flush()
    return sc.get("depth", .3), ctx.idx, frame


# ----------------------------------------------------------------------------- anatomy
def _skin(key, w, h):
    k = ("skin", key, w, h)
    if k not in _C:
        im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        d.ellipse((0, 0, w, h), fill=(150, 44, 44, 255))
        rnd = random.Random(11)
        for _ in range(900):
            x, y = rnd.uniform(0, w), rnd.uniform(0, h)
            if ((x - w / 2) / (w / 2)) ** 2 + ((y - h / 2) / (h / 2)) ** 2 < .92:
                r = rnd.uniform(2, 7)
                d.ellipse((x - r, y - r, x + r, y + r), fill=(112 + rnd.randint(-10, 10), 30, 34, 255))
        _C[k] = im.filter(ImageFilter.GaussianBlur(1.2))
    return _C[k]


def s_anatomy(sc, ctx):
    part = sc.get("part", "eye_plate")
    if part in FANAT.PARTS:                                                  # batch 5 parts (flat_anat.py)
        out = FANAT.PARTS[part](sc, ctx)
        ctx.events[:] = [(te, F.SFX_MAP.get(n, n)) for te, n in ctx.events]  # drip/click/sonar/chop/alarm -> bank sounds
        return out
    d = ctx.d
    if part == "eye_plate":
        ctx.events.append((max(min(1.45, d - .6), .5), "impact"))
        skin = _skin("eye", int(W * 1.1), int(H * .98))
        R = 230

        def frame(t, im):
            F.blit(im, skin, W / 2 - skin.width / 2, H * .51 - skin.height / 2 + math.sin(t * .7) * 6)
            cx, cy = W / 2, H * .5 + math.sin(t * .7) * 6
            op = ease(prog(t, .1, .9))
            eye = Image.new("RGBA", (R * 2 + 8, R * 2 + 8), (0, 0, 0, 0))
            p = Pen(eye, (0, 0, eye.width, eye.height))
            c0 = R + 4
            p.ell(c0, c0, R, fill=(22, 26, 32))
            p.ell(c0, c0, R * .72, outline=(118, 150, 162), width=26)
            look = math.sin(t * 1.3) * R * .08
            p.ell(c0 + look, c0, R * .46, fill=(4, 6, 8))
            p.ell(c0 + look - R * .2, c0 - R * .22, R * .09, fill=(236, 244, 248))
            p.flush()
            m = Image.new("L", eye.size, 0)
            ImageDraw.Draw(m).ellipse((c0 - R, c0 - R * max(op, .02), c0 + R, c0 + R * max(op, .02)), fill=255)
            eye.putalpha(Image.composite(eye.getchannel("A"), Image.new("L", eye.size, 0), m))
            pen = Pen(im)
            pen.ell(cx, cy, R + 24, fill=(120, 34, 36))
            pen.flush()
            im.paste(eye, (int(cx - c0), int(cy - c0)), eye)
            pen = Pen(im)
            if op < .98:
                pen.line([(cx - R, cy), (cx + R, cy)], (60, 14, 16), 6 * (1 - op) + 2)
            q = prog(t, .7, 1.45)
            if q > 0:
                yy = -R + (cy + R) * (1 - (1 - q) ** 3)
                if q >= 1:
                    yy = cy - 14 * math.exp(-(t - 1.45) * 7) * abs(math.sin((t - 1.45) * 18))
                plate(pen, cx, yy, R * (1.2 - .2 * ease(q)), spin=t * (5 if q < 1 else .4))
            m2 = prog(t, 1.6, 2.2)
            if m2 > 0:
                ry = cy + R + 54
                x1 = cx - R + 2 * R * ease(m2)
                for x in range(int(cx - R), int(x1), 26):
                    pen.line([(x, ry), (min(x + 14, x1), ry)], GOLD, 4)
                for xe in (cx - R, x1):
                    pen.line([(xe, ry - 14), (xe, ry + 14)], GOLD, 4)
            pen.flush()
            if m2 > 0:
                F.T(im, "~27 CM ACROSS", cx, cy + R + 104, 40, F.INK, ease(prog(t, 1.9, 2.3)), "mm", F.MONT, 4)
        return .6, ctx.idx, frame

    eng_w = int(W * .62)                                                    # reveal: engraving outline -> the real animal
    ghost = engraving(eng_w, ink=(214, 200, 166), paper=None)
    sq, meta = F.sprite("squid", int(W * .62))
    ctx.events.append((max(d * .45, .6), "ping"))

    def frame(t, im):
        m = ease(prog(t, .25, min(1.8, d * .7)))
        cx, cy = W / 2, H * .47
        F.blit(im, ghost, cx - ghost.width / 2, cy - ghost.height / 2 + math.sin(t) * 4, 1 - .8 * m)
        k = 1.12 - .12 * m
        s2 = sq.resize((int(sq.width * k), int(sq.height * k)), Image.BILINEAR) if abs(k - 1) > .005 else sq
        x, y = cx - s2.width / 2, cy - s2.height / 2 + math.sin(t) * 4
        F.blit(im, s2, x, y, m)
        if m > .2:
            ex, ey = meta["eye"]
            F.glow_dot(im, x + ex * k, y + ey * k, 14 + 4 * math.sin(t * 3), F.RED, m)
        c = prog(t, min(1.9, d * .72), min(2.5, d * .9))
        if c > 0:
            pen = Pen(im)
            ax, ay = x + s2.width * .8, y + s2.height * .2
            lx, ly = ax + 40, ay - 150 * ease(c)
            pen.line([(ax, ay), (lx, ly)], F.MUTED, 3)
            pen.ell(ax, ay, 9, fill=GOLD)
            pen.flush()
            F.T(im, "ARCHITEUTHIS", lx + 14, ly - 18, 40, GOLD, ease(c), "l", F.MONT, 4)
            F.T(im, "THE GIANT SQUID", lx + 14, ly + 26, 30, F.INK, ease(c), "l", F.MONT, 3)
    return .55, ctx.idx, frame


# ----------------------------------------------------------------------------- cam_drop (line camera descending)
def _cam_drop_line(sc, ctx):
    """the pilot's plain line camera (no light, no squid) - kept pixel-identical to the approved pilot."""
    to = float(sc.get("depth_to", 1000))
    d = ctx.d
    ppm = 2.4
    ctx.events.append((.05, "bubbles"))

    def frame(t, im):
        e = ease(prog(t, .1, max(d - .2, .5)))
        cur = to * e
        ImageDraw.Draw(im, "RGBA").rectangle((0, 0, W, H), fill=(2, 8, 14, int(110 * e)))
        pen = Pen(im)
        sy = H * .14 - cur * ppm * 3
        if sy > -40:
            pts = [(x, sy + math.sin(x / 70 + t * 2.2) * 6) for x in range(-20, W + 40, 30)]
            pen.poly([(-20, -10)] + pts + [(W + 40, -10)], (60, 120, 140, 120))
            pen.line(pts, (190, 226, 232), 4)
        rx, ry = W * .46 + math.sin(t * 1.4) * 18, H * .47 + math.sin(t * 2.1) * 6
        pen.line([(rx + math.sin(t * 1.4) * -10, min(sy, 0) if sy > 0 else 0), (rx, ry - 60)], (210, 214, 210), 3)
        pen.poly([(rx - 70, ry - 60), (rx + 70, ry - 60), (rx + 70, ry + 50), (rx - 70, ry + 50)], (232, 176, 40))
        pen.poly([(rx - 58, ry - 48), (rx + 58, ry - 48), (rx + 58, ry + 38), (rx - 58, ry + 38)], (46, 54, 62))
        pen.ell(rx + 72, ry - 5, 34, fill=(30, 36, 42))
        pen.ell(rx + 72, ry - 5, 24, fill=(14, 20, 30))
        pen.ell(rx + 64, ry - 14, 7, fill=(140, 200, 230))
        if int(t * 2) % 2 == 0:
            pen.ell(rx - 40, ry - 30, 7, fill=(230, 60, 50))
        for j in range(12):
            ph = (t * .9 + j * .083) % 1
            pen.ell(rx - 30 + math.sin(t * 4 + j) * 10, ry - 70 - ph * 380, 3 + j % 3, outline=(200, 230, 240, int(150 * (1 - ph))), width=2)
        gx = W * .78
        pen.line([(gx, 0), (gx, H)], (90, 120, 132), 2)
        m0 = int((cur - 300) // 50) * 50
        for m in range(max(m0, 0), int(cur + 320), 50):
            yy = H * .47 + (m - cur) * ppm
            if -20 < yy < H + 20:
                big = m % 100 == 0
                pen.line([(gx - (26 if big else 12), yy), (gx, yy)], (150, 176, 186), 3)
        for j in range(60):                                                    # marine snow streaming up as we sink
            h1 = (j * 7919) % 10007
            x = h1 * 13 % W
            yy = (h1 * 7 % H - cur * ppm * (.6 + j % 4 * .2)) % H
            pen.line([(x, yy), (x, yy + 6 + 10 * min(1, cur / 200))], (190, 225, 235, 60 + j % 4 * 20), 2)
        pen.flush()
        for m in range(max(m0, 0), int(cur + 320), 100):
            yy = H * .47 + (m - cur) * ppm
            if -20 < yy < H + 20:
                F.T(im, f"{m:,} M", gx + 22, yy, 28, F.MUTED, 1, "l", F.MONT, 2)
        F.T(im, f"{int(cur):,}", W * .3, H * .78, 150, F.INK, 1, "r", F.ANTON)
        F.T(im, "M DOWN", W * .3 + 20, H * .8, 40, GOLD, 1, "l", F.MONT, 5)
    return .35, ctx.idx, frame


# ----------------------------------------------------------------------------- cam_drop v5 (rigs, lights, lure, squid moves)
RIGS = ("line_camera", "sub", "medusa", "rov")
LIGHTS = ("none", "white", "dim", "red", "flash", "white_to_off")
SQUIDS = ("none", "approach", "attack", "flee", "watch", "grab", "rise", "follow", "shadow", "pass")
CONE = {"white": ((214, 238, 246), 150, .30), "dim": ((160, 200, 212), 84, .20), "red": ((236, 52, 44), 128, .26),
        "flash": ((240, 248, 252), 176, .36), "white_to_off": ((214, 238, 246), 150, .30)}
LENS = {"line_camera": (104, 61), "sub": (146, 64), "rov": (156, 32), "medusa": (98, 46)}
RIG_S = 1.4                                                    # rigs are drawn 1.4x their design size (fill a 1080p frame)
LURE = (120, 205, 255)


def _cone(light, length, ang_deg):
    """soft light wedge from its origin (0, oy) pointing right, rotated by ang_deg; half resolution, blurred, cached."""
    L = int(length) // 2
    key = ("cone", light, L)
    if key not in _C:
        col, a, ang = CONE[light]
        hh = int(L * math.tan(ang)) + 30
        mg = int(L * .3)
        im = Image.new("RGBA", (L, 2 * (hh + mg)), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        oy = hh + mg
        for i in range(12):                                   # widest + faintest first, narrow bright core last
            f = 1 - i / 12
            h = math.tan(ang * f) * L
            d.polygon([(0, oy), (L, oy - h), (L, oy + h)], fill=col + (int(a * (.12 + .88 * i / 11)),))
        fade = Image.linear_gradient("L").rotate(90, expand=True).resize((L, im.height))   # bright at the lamp, fading out
        fade = fade.point(lambda v: int(255 - v * .62))
        from PIL import ImageChops
        im.putalpha(ImageChops.multiply(im.getchannel("A"), fade))
        _C[key] = (im.filter(ImageFilter.GaussianBlur(9)), oy)
    q = round(ang_deg * 2) / 2
    rk = ("conerot", light, L, q)
    if rk not in _C:
        base, oy = _C[key]
        _C[rk] = base.rotate(-q, resample=Image.BICUBIC, center=(0, oy)) if abs(q) > .01 else base
    return _C[rk], _C[key][1]


def _paste_cone(im, light, lx, ly, ang, m, steady=True):
    if m <= .01:
        return
    half, oy = _cone(light, W * 1.25, ang)
    fk = ("conefull", light, round(ang * 2) / 2)
    if steady and fk in _C:
        full = _C[fk]
    else:
        full = half.resize((half.width * 2, half.height * 2), Image.BILINEAR)
        if steady:
            _C[fk] = full
    F.blit(im, full, lx, ly - oy * 2, min(m, 1.0))
    col = CONE[light][0]
    pen = Pen(im, (lx - 90, ly - 90, lx + 90, ly + 90))                                # hot spot at the lamp
    pen.ell(lx, ly, 80, fill=col + (int(40 * m),))
    pen.ell(lx, ly, 44, fill=col + (int(80 * m),))
    pen.flush()


class _Scaled:
    """Pen proxy that scales every point / radius / width about (ox, oy) - rigs keep their design numbers."""
    def __init__(self, pen, ox, oy, s):
        self.pen, self.ox, self.oy, self.s = pen, ox, oy, s

    def _p(self, x, y):
        return self.ox + (x - self.ox) * self.s, self.oy + (y - self.oy) * self.s

    def poly(self, pts, fill):
        self.pen.poly([self._p(*q) for q in pts], fill)

    def line(self, pts, fill, width):
        self.pen.line([self._p(*q) for q in pts], fill, width * self.s)

    def ell(self, cx, cy, rx, ry=None, fill=None, outline=None, width=1):
        x, y = self._p(cx, cy)
        self.pen.ell(x, y, rx * self.s, None if ry is None else ry * self.s, fill=fill, outline=outline, width=width * self.s)


def _light_level(light, t, d):
    if light == "flash":                                      # strobe: a bright pop every 0.6 s, a faint cone between (never black)
        ph = t % .6
        return max(.16, math.exp(-ph / .07))
    if light == "white_to_off":
        off = d * .5
        if t < off:
            return 1.0
        if t < off + .36:
            return 1.0 if int((t - off) / .07) % 2 == 0 else .12
        return 0.0
    return 1.0


def _rig_line(pen, rx, ry, t):
    pen.line([(rx + math.sin(t * 1.4) * -10, 0), (rx, ry - 60)], (210, 214, 210), 3)
    pen.poly([(rx - 70, ry - 60), (rx + 70, ry - 60), (rx + 70, ry + 50), (rx - 70, ry + 50)], (232, 176, 40))
    pen.poly([(rx - 58, ry - 48), (rx + 58, ry - 48), (rx + 58, ry + 38), (rx - 58, ry + 38)], (46, 54, 62))
    pen.ell(rx + 72, ry - 5, 34, fill=(30, 36, 42))
    pen.ell(rx + 72, ry - 5, 24, fill=(14, 20, 30))
    pen.ell(rx + 64, ry - 14, 7, fill=(140, 200, 230))
    pen.poly([(rx + 40, ry + 50), (rx + 100, ry + 50), (rx + 100, ry + 72), (rx + 40, ry + 72)], (70, 78, 84))   # strobe head
    pen.ell(rx + 102, ry + 61, 10, fill=(236, 244, 246))
    if int(t * 2) % 2 == 0:
        pen.ell(rx - 40, ry - 30, 7, fill=(230, 60, 50))
    return (rx + 104, ry + 61), None


def _rig_sub(pen, rx, ry, t):
    Y = (232, 176, 40)
    pen.ell(rx - 125, ry, 66, fill=Y)
    pen.poly([(rx - 125, ry - 66), (rx + 90, ry - 66), (rx + 90, ry + 66), (rx - 125, ry + 66)], Y)
    pen.poly([(rx - 70, ry - 66), (rx - 40, ry - 112), (rx + 26, ry - 112), (rx + 40, ry - 66)], (222, 228, 226))   # sail
    pen.line([(rx - 180, ry + 8), (rx + 90, ry + 8)], (150, 104, 24), 6)
    pen.ell(rx + 92, ry - 4, 70, fill=(222, 228, 226))
    pen.ell(rx + 98, ry - 4, 56, fill=(20, 34, 44))                                   # viewport
    pen.ell(rx + 80, ry - 26, 12, fill=(150, 210, 232))
    for j, yy in enumerate((ry - 34, ry + 28)):                                       # portholes
        pen.ell(rx - 60 + j * 70, yy if j else ry - 30, 13, fill=(24, 36, 46))
    pen.poly([(rx + 70, ry + 52), (rx + 140, ry + 52), (rx + 140, ry + 76), (rx + 70, ry + 76)], (70, 78, 84))   # lamp bar
    pen.ell(rx + 142, ry + 64, 13, fill=(236, 244, 246))
    hx, hy = rx - 196, ry                                                             # thruster + spinning blades
    pen.ell(hx, hy, 26, fill=(70, 78, 84))
    for k in range(3):
        a = t * 11 + k * 2.09
        pen.line([(hx - 18, hy), (hx - 18 + 6 * math.cos(a), hy + 34 * math.sin(a))], (180, 190, 194), 6)
    if int(t * 2) % 2 == 0:
        pen.ell(rx - 20, ry - 120, 6, fill=(230, 60, 50))
    return (rx + 146, ry + 64), None


def _rig_rov(pen, rx, ry, t):
    pen.line(cubic((rx - 110, ry - 92), (rx - 200, ry - 260), (rx - 330, ry - 320), (rx - 380 + 20 * math.sin(t), -20), 24),
             (230, 196, 70), 5)                                                         # tether to the ship
    pen.poly([(rx - 150, ry - 92), (rx + 110, ry - 92), (rx + 110, ry - 30), (rx - 150, ry - 30)], (232, 176, 40))   # float block
    pen.line([(rx - 150, ry - 61), (rx + 110, ry - 61)], (196, 140, 30), 3)
    for x0, x1, y0, y1 in ((rx - 150, rx - 136, ry - 30, ry + 64), (rx + 96, rx + 110, ry - 30, ry + 64),
                           (rx - 150, rx + 110, ry + 50, ry + 64), (rx - 150, rx + 110, ry + 4, ry + 14)):
        pen.poly([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], (128, 138, 142))           # open frame
    for xx in (rx - 120, rx + 70):
        pen.ell(xx, ry + 76, 18, fill=(50, 58, 64))
        pen.line([(xx - 14, ry + 76), (xx + 14, ry + 76 + 10 * math.sin(t * 13 + xx))], (170, 180, 184), 4)
    pen.ell(rx - 20, ry + 30, 26, fill=(60, 66, 72))                                  # manipulator arm stub
    pen.line([(rx - 4, ry + 40), (rx + 60, ry + 92), (rx + 96, ry + 86)], (150, 160, 164), 8)
    pen.ell(rx + 128, ry - 6, 30, fill=(30, 36, 42))
    pen.ell(rx + 128, ry - 6, 20, fill=(14, 20, 30))
    pen.ell(rx + 121, ry - 13, 6, fill=(140, 200, 230))
    pen.poly([(rx + 100, ry + 22), (rx + 150, ry + 22), (rx + 150, ry + 42), (rx + 100, ry + 42)], (70, 78, 84))
    pen.ell(rx + 152, ry + 32, 11, fill=(236, 244, 246))
    return (rx + 156, ry + 32), None


def _rig_medusa(pen, rx, ry, t, light):
    pen.line([(rx + 6 * math.sin(t * .8), 0), (rx, ry - 186)], (210, 214, 210), 3)
    pen.ell(rx, ry - 150, 38, fill=(232, 176, 40))                                    # buoy
    pen.ell(rx - 12, ry - 162, 10, fill=(250, 214, 120))
    pen.line([(rx, ry - 112), (rx, ry - 30)], (128, 138, 142), 6)
    pen.ell(rx - 110, ry, 30, fill=(196, 204, 206))                                   # camera housing (white cylinder)
    pen.poly([(rx - 110, ry - 30), (rx + 70, ry - 30), (rx + 70, ry + 30), (rx - 110, ry + 30)], (196, 204, 206))
    pen.line([(rx - 60, ry - 30), (rx - 60, ry + 30)], (150, 158, 160), 3)
    pen.ell(rx + 76, ry, 30, fill=(30, 36, 42))
    pen.ell(rx + 80, ry, 20, fill=(14, 20, 30))
    pen.ell(rx + 74, ry - 7, 6, fill=(140, 200, 230))
    pen.ell(rx - 98, ry + 70, 22, fill=(58, 64, 70))                                  # battery
    pen.poly([(rx - 98, ry + 48), (rx + 20, ry + 48), (rx + 20, ry + 92), (rx - 98, ry + 92)], (58, 64, 70))
    pen.poly([(rx + 40, ry + 34), (rx + 92, ry + 34), (rx + 92, ry + 58), (rx + 40, ry + 58)], (70, 78, 84))   # lamp
    pen.ell(rx + 94, ry + 46, 11, fill=(236, 90, 80) if light == "red" else (236, 244, 246))
    lx, ly = rx + 340 + 6 * math.sin(t * .9), ry + 120 + 4 * math.sin(t * 1.3)        # e-jelly on its arm
    pen.line([(rx + 20, ry + 92), (rx + 160, ry + 112), (lx - 30, ly)], (128, 138, 142), 5)
    return (rx + 98, ry + 46), (lx, ly)


def _lure(pen, x, y, t, a=1.0):
    """e-jelly: a pinwheel of blue-white lights chasing round a ring (the alarm of a jellyfish being eaten)."""
    pulse = .7 + .3 * math.sin(t * 6)
    pen.ell(x, y, 118, fill=LURE + (int(16 * a * pulse),))
    pen.ell(x, y, 74, fill=LURE + (int(30 * a * pulse),))
    for i in range(14):
        ang = i * 2 * math.pi / 14 + t * 3.2
        b = .2 + .8 * max(0.0, math.cos(i * 2 * math.pi / 14 - t * 9)) ** 4
        px, py = x + 36 * math.cos(ang), y + 36 * math.sin(ang)
        pen.ell(px, py, 5 + 5 * b, fill=LURE + (int(255 * a * b),))
    pen.ell(x, y, 9, fill=(220, 240, 255, int(220 * a)))


def _shade(sp, f):
    from PIL import ImageEnhance
    out = ImageEnhance.Brightness(sp).enhance(f)
    out.putalpha(sp.getchannel("A"))
    return out


def _squid_draw(im, L, k, cx, cy, lit, a=1.0, flip=False, rot=0, sil=False):
    """squid sprite (base length L, scale k) centred on (cx, cy): dark body + lit body on top; a faint eye glint when dim."""
    sp, meta = F.sprite("squid", int(L), flip)
    if abs(k - 1) > .005:
        sp = sp.resize((max(int(sp.width * k), 4), max(int(sp.height * k), 4)), Image.BILINEAR)
    ex, ey = meta["eye"][0] * k, meta["eye"][1] * k
    if rot:
        w0, h0 = sp.size
        sp = sp.rotate(rot, resample=Image.BICUBIC, expand=True)
        r = math.radians(rot)                                                          # eye position after the CCW turn
        dx, dy = ex - w0 / 2, ey - h0 / 2
        ex, ey = sp.width / 2 + dx * math.cos(r) + dy * math.sin(r), sp.height / 2 - dx * math.sin(r) + dy * math.cos(r)
    x, y = cx - sp.width / 2, cy - sp.height / 2
    if sil:
        dk = Image.new("RGBA", sp.size, (6, 12, 18, 255))
        dk.putalpha(sp.getchannel("A"))
        F.blit(im, dk.filter(ImageFilter.GaussianBlur(9)), x, y, a * .85)
        return x + ex, y + ey
    F.blit(im, _shade(sp, .32), x, y, a)
    if lit > .02:
        F.blit(im, sp, x, y, a * min(lit, 1))
    if lit < .7 and a > .1:
        F.glow_dot(im, x + ex, y + ey, 9 * max(k, .5), (150, 210, 235), a * (1 - lit) * .9)
    return x + ex, y + ey


def _head(L, k, cx, cy, flip=False):
    """arm base (front of the head) of a centred squid sprite."""
    w, h = 1.05 * L * k, .34 * L * k
    hx = .44 * L * k
    return (cx - w / 2 + (w - hx if flip else hx), cy - h / 2 + .17 * L * k)


def _grab_arms(pen, base, target, g, k, t, wrap):
    for s_ in (-1, 1):
        mx = (base[0] + target[0]) / 2
        pts = cubic(base, (mx, base[1] + s_ * 60 * k), (mx, target[1] - s_ * 40 * k), (target[0], target[1] + s_ * 10), 24)
        tentacle(pen, grow(pts, g), 18 * k, 6 * k, side=s_)
    if wrap > 0:
        r = 30 * k + 6 * math.sin(t * 14)
        pen.ell(target[0], target[1], r, outline=SQ, width=10 * k)


def _rec(im, t):
    x0 = W * .64
    pen = Pen(im, (x0 - 10, 30, x0 + 400, 110))
    pen.poly([(x0, 40), (x0 + 380, 40), (x0 + 380, 100), (x0, 100)], (4, 10, 16, 150))
    if int(t * 1.6) % 2 == 0:
        pen.ell(x0 + 32, 70, 12, fill=(230, 50, 46))
    pen.flush()
    F.T(im, "REC", x0 + 56, 70, 32, F.INK, 1, "l", F.MONT, 4)
    s = int(t * 25)
    F.T(im, f"00:{(s // 25) // 60:02d}:{(s // 25) % 60:02d}:{s % 25:02d}", x0 + 160, 70, 26, F.MUTED, 1, "l", F.MONT, 2)


def _subscribe(im, t, t0):
    q = prog(t, t0, t0 + .4)
    if q <= 0:
        return
    s = 1 + .18 * math.sin(math.pi * min(q, 1)) * (1 - q)                              # pop with a little overshoot
    cx, cy, w, h = W / 2, H * .84, 470 * s, 96 * s
    pen = Pen(im, (cx - w / 2 - 20, cy - h / 2 - 20, cx + w / 2 + 20, cy + h / 2 + 20))
    pen.poly([(cx - w / 2 + h / 2, cy - h / 2), (cx + w / 2 - h / 2, cy - h / 2), (cx + w / 2 - h / 2, cy + h / 2), (cx - w / 2 + h / 2, cy + h / 2)],
             (204, 32, 32, int(240 * ease(q))))
    pen.ell(cx - w / 2 + h / 2, cy, h / 2, fill=(204, 32, 32, int(240 * ease(q))))
    pen.ell(cx + w / 2 - h / 2, cy, h / 2, fill=(204, 32, 32, int(240 * ease(q))))
    bx, by = cx + w / 2 - 62 * s, cy                                                   # bell rings after the pop
    sw = 14 * math.sin((t - t0) * 16) * math.exp(-max(t - t0 - .4, 0) * 2) if t > t0 + .4 else 0
    pen.poly([(bx - 20 * s + sw * .3, by + 16 * s), (bx - 14 * s, by - 10 * s), (bx + sw * .2, by - 22 * s), (bx + 14 * s, by - 10 * s),
              (bx + 20 * s + sw * .3, by + 16 * s)], (250, 222, 140, int(255 * ease(q))))
    pen.ell(bx + sw * .4, by + 22 * s, 6 * s, fill=(250, 222, 140, int(255 * ease(q))))
    pen.flush()
    F.T(im, "SUBSCRIBE", cx - 40 * s, cy + 2, int(44 * s), (255, 255, 255), ease(q), "mm", F.MONT, 5)


def s_cam_drop(sc, ctx):
    rig, light, act = sc.get("rig", "line_camera"), sc.get("light", "none"), sc.get("squid", "none")
    if rig == "line_camera" and light == "none" and act == "none":
        return _cam_drop_line(sc, ctx)
    types = set(sc.get("types") or ())
    to = float(sc.get("depth_to", 800))
    d = ctx.d
    ppm = 2.4
    lure_on = bool(sc.get("lure")) or rig == "medusa" and act in ("approach", "grab", "rise", "pass")
    L = W * (.22 if "small" in types or act == "rise" else .26 if "far" in types else .40)
    rx, ry = W * (.2 if rig != "line_camera" else .24), H * (.4 if rig == "medusa" else .45)
    sR = RIG_S
    ev = ctx.events
    ev.append((.05, "bubbles"))
    if light == "flash":
        ev.append((.02, "ping"))
    if light == "white_to_off":
        ev.append((d * .5, "ping"))
    hit = d * .3 + .35
    if act == "attack":
        ev.append((hit, "impact"))
    if act == "grab":
        ev.append((d * .5 + .25, "impact"))
    if act == "flee":
        ev.append((d * .38, "whoosh"))
    if act == "shadow":
        ev.append((d * .25, "whoosh"))
    if "subscribe" in types:
        ev.append((d * .45, "ping"))
    rnd = random.Random(ctx.idx * 7 + 3)
    ink = [(rnd.uniform(-60, 60), rnd.uniform(-40, 40), rnd.uniform(.6, 1.2)) for _ in range(8)]

    def frame(t, im):
        bob = math.sin(t * 1.1) * 6
        _lens0 = (rx + LENS[rig][0] * sR, ry + bob + LENS[rig][1] * sR)                 # same point the rig function returns
        cur = to - 50 + 50 * ease(prog(t, 0, d))
        ImageDraw.Draw(im, "RGBA").rectangle((0, 0, W, H), fill=(2, 8, 14, 118))
        lit_m = _light_level(light, t, d) if light != "none" else 0.0
        ang = (8 * math.sin(t * 1.25) if "sweep" in types else 0) + (4 if rig == "medusa" else 0)
        if act == "shadow":                                                            # something far bigger cuts through our beam
            _paste_cone(im, light, *_lens0, ang, lit_m, True)
            if light == "red":
                ImageDraw.Draw(im, "RGBA").rectangle((0, 0, W, H), fill=(80, 6, 10, 44))
            sx = W * 1.0 - W * 1.0 * prog(t, 0, d)
            _squid_draw(im, W * 1.1, 1.0, sx, H * .7 + math.sin(t * .6) * 20, 0, .95, sil=True)
        pen = ImageDraw.Draw(im, "RGBA")
        sway = math.sin(t * 1.3)
        snow_dx = -260 if act == "follow" else 0
        for j in range(70):                                                            # marine snow: drifting (or streaming past a moving sub)
            h1 = (j * 7919) % 10007
            x = (h1 * 13 % W + snow_dx * t * (.6 + j % 4 * .25)) % W
            yy = (h1 * 7 % H - t * (18 + j % 5 * 6)) % H
            ln = 26 if act == "follow" else 4 + j % 3 * 2
            pen.line([(x, yy), (x + (ln if act == "follow" else 0), yy + (0 if act == "follow" else ln))], fill=(190, 225, 235, 50 + j % 4 * 22), width=2)
        gx = W * .915                                                                  # depth gauge at the right edge (slow, we are already deep)
        pen.line([(gx, 0), (gx, H)], fill=(90, 120, 132), width=2)
        m0 = int((cur - 300) // 50) * 50
        for m in range(max(m0, 0), int(cur + 320), 50):
            yy = H * .47 + (m - cur) * ppm
            if -20 < yy < H + 20:
                pen.line([(gx - (26 if m % 100 == 0 else 12), yy), (gx, yy)], fill=(150, 176, 186), width=3)
        ryb = ry + bob
        pen0 = Pen(im, (max(rx - 480 * sR, 0), 0, min(rx + 560 * sR, W), min(ryb + 240 * sR, H)))
        pen = _Scaled(pen0, rx, ryb, sR)
        if rig == "sub":
            lens, lpos = _rig_sub(pen, rx, ryb, t)
        elif rig == "rov":
            lens, lpos = _rig_rov(pen, rx, ryb, t)
        elif rig == "medusa":
            lens, lpos = _rig_medusa(pen, rx, ryb, t, light)
        else:
            lens, lpos = _rig_line(pen, rx, ryb, t)
        bait = None
        if rig == "line_camera" and act == "attack":                                    # bait hanging under the camera
            bait = (rx + 220 + 6 * sway, ryb + 120)
            pen.line([(rx + 40, ryb + 50), (bait[0] - 30, bait[1])], (190, 196, 196), 3)
            pen.poly([(bait[0] - 34, bait[1]), (bait[0] + 10, bait[1] - 16), (bait[0] + 34, bait[1]), (bait[0] + 10, bait[1] + 16)], (186, 196, 204))
            pen.poly([(bait[0] - 34, bait[1]), (bait[0] - 54, bait[1] - 14), (bait[0] - 54, bait[1] + 14)], (160, 170, 178))
        pen0.flush()
        lens, lpos, bait = [None if q is None else pen._p(*q) for q in (lens, lpos, bait)]
        target = lpos or bait or (lens[0] + 400, lens[1] + 40)
        # ---- squid (behind the light so the beam washes over it)
        if act != "none" and act != "shadow":
            k, cx, cy, lit, a, flip, rot = 1.0, W * .7, H * .5, .9, 1.0, False, 0
            head_t = None
            if act == "approach":
                p = ease(prog(t, .1, d * .85))
                k0, k1 = (.5, .7) if "far" in types else (.6, 1.0)
                k = k0 + (k1 - k0) * p
                stop = 140 if "far" in types else 40
                cx = W * 1.15 + (target[0] + L * k * .5 + stop - W * 1.15) * p
                cy = target[1] + 150 * (1 - p) + 10
                lit = .35 + .6 * p
                if light == "white_to_off":                                            # it only comes in once our lights are off
                    p = ease(prog(t, d * .55, d))
                    cx = W * 1.12 + (target[0] + L * .5 + 60 - W * 1.12) * p
                    cy = target[1] + 120 * (1 - p)
                    lit, a = .18, .4 + .6 * p
            elif act == "attack":
                lunge = ease(prog(t, d * .3, hit))
                k = .55 + .45 * lunge
                cx0, cy0 = W * .8, target[1] - 160
                cx1, cy1 = target[0] + L * k * .5 - 10, target[1] + 6
                cx, cy = cx0 + (cx1 - cx0) * lunge, cy0 + (cy1 - cy0) * lunge
                if t > hit:
                    cx += 8 * math.sin(t * 30) * math.exp(-(t - hit) * 3)
                lit = .45 + .5 * lunge
            elif act == "flee":
                go = prog(t, d * .38, d * .38 + .55)
                cx = W * .66 + 1200 * go ** 2 + math.sin(t * 1.5) * 10
                cy = target[1] - 40 - 260 * go ** 2
                lit = .95
            elif act == "watch":
                fade = ease(prog(t, d * .55, d * .85))
                k = .5
                cx, cy = W * .74 + 160 * fade, lens[1] - 150 + math.sin(t * .9) * 10
                lit, a = .3, 1 - fade
            elif act == "grab":
                p = ease(prog(t, .1, d * .45))
                k = .7 + .3 * p
                cx = W * 1.1 + (target[0] + L * k * .5 + 90 - W * 1.1) * p
                cy = target[1] + 90 * (1 - p)
                lit = .4 + .5 * p
                head_t = prog(t, d * .5, d * .5 + .25)
            elif act == "rise":
                p = ease(prog(t, .05, d * .9))
                rot = 90
                cx = target[0] + 150
                cy = H + L * .6 - (H + L * .6 - (target[1] + 40)) * p
                lit = .55 + .4 * p
            elif act == "follow":
                k = .72
                cx, cy = W * .6 + math.sin(t * .5) * 40, lens[1] + 250 + math.sin(t * .9) * 18
                lit = .4
            elif act == "pass":
                p = prog(t, 0, d)
                k = .85
                cx = W * 1.2 - W * 1.15 * p
                cy = target[1] - 30 + math.sin(t * .8) * 16
                lit = .9
            _squid_draw(im, L, k, cx, cy, lit, a, flip, rot)
            if act == "flee" and t > d * .38:                                          # ink cloud left behind
                s_ = t - d * .38
                pen = Pen(im)
                for ox, oy, sz in ink:
                    r = (20 + 110 * ease(min(s_ / 1.1, 1))) * sz
                    pen.ell(W * .62 + ox * (1 + s_), target[1] - 40 + oy * (1 + s_), r, fill=(14, 6, 10, int(235 * max(0, 1 - s_ / 3.5))))
                pen.flush()
            if act == "attack" and t > d * .3 + .2:
                pen = Pen(im)
                base = _head(L, k, cx, cy)
                _grab_arms(pen, base, bait, ease(prog(t, d * .3 + .2, hit + .1)), k, t, t > hit)
                pen.flush()
            if act == "grab" and head_t and head_t > 0:
                pen = Pen(im)
                base = _head(L, k, cx, cy)
                _grab_arms(pen, base, target, ease(head_t), k, t, head_t >= 1)
                pen.flush()
        if lit_m > 0 and act != "shadow":
            _paste_cone(im, light, lens[0], lens[1], ang, lit_m, "sweep" not in types)
            if light == "flash" and lit_m > .6:                                        # the strobe lifts the whole water for a beat
                ImageDraw.Draw(im, "RGBA").rectangle((0, 0, W, H), fill=(220, 236, 240, int(34 * lit_m)))
        if light == "red" and act != "shadow":
            ImageDraw.Draw(im, "RGBA").rectangle((0, 0, W, H), fill=(80, 6, 10, 44))
        if lpos:
            pen = Pen(im, (lpos[0] - 130, lpos[1] - 130, lpos[0] + 130, lpos[1] + 130))
            grabbed = act == "grab" and prog(t, d * .5, d * .5 + .25) >= 1
            _lure(pen, lpos[0], lpos[1], t * (2.2 if grabbed else 1), (.55 + .45 * abs(math.sin(t * 9)) if grabbed else 1.0) if lure_on else .22)
            pen.flush()
        pen = Pen(im, (lens[0] - 24, lens[1] - 24, lens[0] + 24, lens[1] + 24))
        pen.ell(lens[0], lens[1], 16, fill=(255, 255, 255, int(255 * max(lit_m, .25))))
        pen.flush()
        for m in range(max(m0, 0), int(cur + 320), 100):
            yy = H * .47 + (m - cur) * ppm
            if -20 < yy < H + 20:
                F.T(im, f"{m:,} M", gx + 22, yy, 28, F.MUTED, 1, "l", F.MONT, 2)
        F.T(im, f"{int(cur):,} M", W * .05, H * .9, 72, F.INK, 1, "l", F.ANTON)
        if "rec" in types:
            _rec(im, t)
        if "subscribe" in types:
            _subscribe(im, t, d * .45)
    return .35, ctx.idx, frame


F.SCENES.update(stage=s_stage, encounter=s_encounter, anatomy=s_anatomy, cam_drop=s_cam_drop)

from . import flat_sea as FSEA  # noqa: E402  (batch 3: encounter face/fight/shy + glow; imports this module)
F.SCENES.update(glow=FSEA.s_glow)
from . import flat_info as FINFO  # noqa: E402  (batch 4: split / icon / timeline)
from . import flat_anat as FANAT  # noqa: E402  (batch 5: anatomy parts)
from . import flat_enc as FENC  # noqa: E402  (batch 6: the remaining encounter moves)
from . import flat_set as FSET  # noqa: E402  (batch 7: the last stage sets, poses and props)
