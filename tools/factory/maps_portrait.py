"""Portrait + street kinds for the maps engine (Boardroom Wars, 2026-12-16, Opus director). Full-frame, channel palette.

  portrait: {file, q, name, role, side: l|r, frame: oval|rect, must, at}
      A public-domain photo from factory/stock/boardroomwars/portraits/ (sources.json records title, page, licence, crop) is toned
      to the umber/ivory palette and revealed inside a gold frame by an ink wash that bleeds out from the face. The frame slides
      in from `side` (out_back), the photo drifts against the frame (2-layer parallax), a light glint runs round the gold,
      dust floats in the lamp glow. Only `role` is printed (a chip under the frame) - the name is spoken, so it is never echoed.
      The renderer REFUSES a file that is missing, not in sources.json or not public domain (never a silent stand-in).
  street:   {area: midtown, pins: [{name, loc: [lat, lon], at}], mover: cab, motion: [snow, gaslamps], light: night, at}
      A stylised Manhattan street grid in true metres (avenues + numbered streets + the Broadway diagonal), blocks as faint
      lit rectangles, gas lamps flickering at the corners, two layers of snow, a hansom cab driving up Madison Avenue to the
      pinned building, which glows and pulses. Slight 3-D tilt + push + slow turn, so the frame always moves.

Unknown areas / movers / motions raise. Every frame is lit from frame one.
"""
import json
import math
import re
import zlib
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageOps

from .maps_ff import H, W, Kind, stage_pool
from .maps_stage import GOLD, GOLD_D, IVORY, MUTED, Pen, finish, vgrad
from .maps_explain import cam, chip, warp
from .tech import ease, out_back, prog

ROOT = Path(__file__).resolve().parents[2]
PORTRAITS = ROOT / "factory" / "stock" / "boardroomwars" / "portraits"
PD_LIC = re.compile(r"public domain|^pd\b|pd-|cc0|no known copyright", re.I)
AREAS = ("midtown",)
MOVERS = ("cab", None)
MOTIONS = ("snow", "gaslamps", "night")
_C = {}


# ----------------------------------------------------------------------------- registry
def sources():
    f = PORTRAITS / "sources.json"
    return json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}


def portrait_ok(p):
    """None when the portrait spec may render, else the reason it must not."""
    name = str((p or {}).get("file") or "")
    if not name:
        return "portrait has no `file` (pick a PD photo into factory/stock/boardroomwars/portraits + sources.json)"
    src = sources().get(name)
    if not src:
        return f"portrait {name!r} is not recorded in portraits/sources.json"
    if not PD_LIC.search(str(src.get("lic", ""))):
        return f"portrait {name!r} licence {src.get('lic')!r} is not public domain"
    if not (PORTRAITS / name).exists():
        return f"portrait file missing: {PORTRAITS / name}"
    return None


def street_ok(p):
    p = p or {}
    if p.get("area", "midtown") not in AREAS:
        return f"street area not built: {p.get('area')!r}"
    if p.get("mover") not in MOVERS:
        return f"street mover not built: {p.get('mover')!r}"
    bad = [m for m in p.get("motion", []) if m not in MOTIONS]
    return f"street motion not built: {bad}" if bad else None


def supported(sc):
    if sc.get("portrait"):
        return portrait_ok(sc["portrait"]) is None
    if sc.get("street"):
        return street_ok(sc["street"]) is None
    return False


def make(scene, k):
    return {"portrait": Portrait, "street": Street}[k](scene, scene.sc[k])


# ----------------------------------------------------------------------------- portrait
def tone(im, lift=0.0):
    """grey photo -> the channel's umber/ivory duotone (shadows umber, highlights warm ivory)."""
    g = ImageOps.autocontrast(im.convert("L"), cutoff=1)
    a = np.asarray(g, np.float32) / 255.0
    a = np.clip(lift + (1 - lift) * a, 0, 1) ** 0.86
    stops = np.array([(26, 19, 13), (96, 72, 44), (178, 146, 102), (240, 228, 200)], np.float32)
    x = a * (len(stops) - 1)
    i = np.clip(x.astype(int), 0, len(stops) - 2)
    f = (x - i)[..., None]
    rgb = stops[i] * (1 - f) + stops[i + 1] * f
    return Image.fromarray(rgb.clip(0, 255).astype(np.uint8), "RGB")


def wall():
    """dark wall with a faint gold damask lattice (cached RGBA)."""
    if "wall" not in _C:
        im = finish(vgrad((52, 38, 26), (30, 22, 15)), seed=17, vig=.36)
        p = Pen()
        for j in range(-1, 10):
            for i in range(-1, 16):
                cx, cy = i * 132 + (66 if j % 2 else 0), j * 124
                p.poly([(cx, cy - 34), (cx + 20, cy), (cx, cy + 34), (cx - 20, cy)], GOLD_D, a=26)
                p.ell(cx, cy, 5, fill=GOLD_D, a=34)
        p.rect(0, H * .86, W, H, fill=(22, 16, 11), a=200)                         # wainscot rail
        p.line([(0, H * .86), (W, H * .86)], GOLD_D, 4, a=120)
        im.alpha_composite(p.image())
        _C["wall"] = im
    return _C["wall"]


class Portrait(Kind):
    RX, RY = 272, 336                                                       # inner oval radii (px)

    def __init__(self, scene, spec):
        super().__init__(scene, spec)
        why = portrait_ok(self.p)
        if why:
            raise ValueError(why + " (render with plan_apply --without portrait)")
        self.file = str(self.p["file"])
        src = sources()[self.file]
        self.t0 = float(self.p.get("at", 0.0))
        self.side = -1 if str(self.p.get("side", "l")).lower().startswith("l") else 1
        self.oval = str(self.p.get("frame", "oval")) != "rect"
        self.role = str(self.p.get("role", "") or "").upper()
        self.cam = str(scene.sc.get("cam", "push"))
        self.cx = W / 2 + (-150 if self.side < 0 else 150)                  # frame sits off-centre on its own side
        self.cy = H * .49
        im = Image.open(PORTRAITS / self.file)
        c = src.get("crop") or [0, 0, 1, 1]
        im = im.crop((int(c[0] * im.width), int(c[1] * im.height), int(c[2] * im.width), int(c[3] * im.height)))
        pw, ph = int(self.RX * 2 * 1.12), int(self.RY * 2 * 1.12)          # 12 % bigger than the window: room to drift
        im = ImageOps.fit(tone(im, lift=.1), (pw, ph), Image.LANCZOS)
        self.photo = im.convert("RGBA")
        rng = np.random.default_rng(zlib.crc32(self.file.encode()))
        n = rng.normal(0, 1, (ph // 34 + 2, pw // 34 + 2)).astype(np.float32)
        n = np.asarray(Image.fromarray(((n + 3) * 40).clip(0, 255).astype(np.uint8)).resize((pw, ph), Image.BICUBIC)
                       .filter(ImageFilter.GaussianBlur(16)), np.float32) / 255
        yy, xx = np.mgrid[0:ph, 0:pw].astype(np.float32)
        r = np.sqrt(((xx - pw * .5) / (pw * .5)) ** 2 + ((yy - ph * .36) / (ph * .5)) ** 2)    # wash starts at the face
        self.wash = (r * .78 + n * .42).astype(np.float32)
        self.wash = (self.wash - self.wash.min()) / (self.wash.max() - self.wash.min())
        self.mask = Image.new("L", (pw, ph), 0)
        d = ImageDraw.Draw(self.mask)
        bx, by = (pw - 2 * self.RX) // 2, (ph - 2 * self.RY) // 2
        (d.ellipse if self.oval else d.rectangle)((bx, by, bx + 2 * self.RX, by + 2 * self.RY), fill=255)
        rng2 = np.random.default_rng(5)
        self.dust = rng2.random((26, 4))
        self.ev(0.02, "m_pan")
        self.ev(self.t0 + .12, "m_draw")
        self.ev(self.t0 + .5, "m_thud")
        self.ev(self.t0 + 1.35, "m_ping")

    def window(self, t):
        """the toned photo inside the frame window at time t (RGBA, photo-sized), ink wash + inner drift."""
        pw, ph = self.photo.size
        th = .34 + .74 * prog(t, self.t0, self.t0 + .95)                    # the face is there on frame one
        w = self.wash
        a = np.clip((th - w) / .09, 0, 1)
        rim = np.clip(1 - np.abs(th - w - .03) / .06, 0, 1) ** 2 * (th < 1.05)   # soft ink bleed at the wash front
        z = 1.0 + .05 * ease(t / max(self.d, .1))
        dx = -self.side * 26 * (1 - ease(t / .7)) + 8 * math.sin(t * .7)    # photo lags the frame = parallax
        ph_ = warp_local(self.photo, z, dx, 0)
        base = Image.new("RGBA", (pw, ph), (70, 54, 36, 255))               # unrevealed paper
        pa = np.asarray(ph_, np.float32).copy()
        ba = np.asarray(base, np.float32)
        out = ba * (1 - a[..., None]) + pa * a[..., None]
        out[..., :3] *= (1 - .32 * rim[..., None])
        im = Image.fromarray(out.clip(0, 255).astype(np.uint8), "RGBA")
        im.putalpha(self.mask)
        return im

    def frame(self, t):
        k, cdx = cam(self.cam, t, self.d)
        s = out_back(prog(t, 0.0, .55)) if t < .55 else 1.0
        off = self.side * 360 * (1 - s)                                     # slide in from its side (on screen from frame 1)
        rot = self.side * -3.0 * (1 - s)
        im = warp(wall(), 1.06 + (k - 1) * .4, cdx * .4 + off * .12 + math.sin(t * .5) * 5).copy()   # 6 % margin: no bare edge
        glow_x = self.cx + off
        im.alpha_composite(stage_pool(int(glow_x), int(self.cy), 560, 520, 120, (255, 196, 120)))
        lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        sh = Pen()                                                          # drop shadow on the wall (own layer)
        sh.ell(glow_x + 26, self.cy + 34, self.RX + 44, self.RY + 44, fill=(8, 5, 3), a=150)
        lay.alpha_composite(sh.image().filter(ImageFilter.GaussianBlur(18)))
        win = self.window(t)
        lay.alpha_composite(win, (int(glow_x - win.width / 2), int(self.cy - win.height / 2)))
        fr = Pen()
        self.draw_frame(fr, glow_x, self.cy, t)
        lay.alpha_composite(fr.image())
        gl = Pen()                                                          # glint runs round the gold (own layer)
        g = prog(t, self.t0 + 1.25, self.t0 + 2.2)
        if 0 < g < 1:
            a0 = -120 + 300 * g
            for wdt, al in ((40, 90), (16, 230)):
                self.ring_arc(gl, glow_x, self.cy, self.RX + 26, self.RY + 26, a0, a0 + 28, (255, 236, 170), wdt, al * math.sin(math.pi * g))
        lay.alpha_composite(gl.image())
        if abs(rot) > .01:
            lay = lay.rotate(rot, resample=Image.BILINEAR, center=(glow_x, self.cy))
        im.alpha_composite(warp(lay, k, cdx))
        du = Pen()                                                          # dust in the lamp light
        for i, (x, y, sp, ph) in enumerate(self.dust):
            xx = (glow_x - 520 + x * 1040 + math.sin(t * .6 + ph * 6) * 30) % W
            yy = (self.cy + 420 - ((y * 840 + t * (14 + 22 * sp)) % 840))
            du.ell(xx, yy, 1.6 + 2.2 * sp, fill=(255, 226, 170), a=60 + 80 * sp)
        im.alpha_composite(du.image())
        if self.role:
            ca = prog(t, self.t0 + .8, self.t0 + 1.2)
            chip(im, ((glow_x - W / 2) * k + W / 2 + cdx, (self.cy + self.RY + 74 - H / 2) * k + H / 2), self.role, ca)
        return im

    @staticmethod
    def ring_arc(pen, cx, cy, rx, ry, a0, a1, col, width, a):
        pts = [(cx + rx * math.cos(math.radians(v)), cy + ry * math.sin(math.radians(v))) for v in np.linspace(a0, a1, 16)]
        pen.line(pts, col, width, a=a)

    def draw_frame(self, p, cx, cy, t):
        rx, ry = self.RX, self.RY
        if self.oval:
            p.ell(cx, cy, rx + 40, ry + 40, outline=(70, 50, 20), width=22)
            p.ell(cx, cy, rx + 30, ry + 30, outline=GOLD_D, width=26)
            p.ell(cx, cy, rx + 26, ry + 26, outline=GOLD, width=10)
            p.ell(cx, cy, rx + 6, ry + 6, outline=(240, 210, 130), width=3, a=200)
            p.ell(cx, cy, rx + 44, ry + 44, outline=(240, 210, 130), width=2, a=150)
            for i in range(44):                                             # bead chain
                v = math.radians(i * 360 / 44)
                p.ell(cx + (rx + 16) * math.cos(v), cy + (ry + 16) * math.sin(v), 4.2, fill=(236, 200, 110), a=230)
            tx, ty = cx, cy - ry - 52                                       # crest on top
            p.poly([(tx - 56, ty + 18), (tx, ty - 34), (tx + 56, ty + 18), (tx, ty + 6)], GOLD)
            p.ell(tx, ty - 6, 12, fill=(240, 210, 130))
            for sgn in (-1, 1):
                p.line([(tx + sgn * 20, ty + 14), (tx + sgn * 84, ty + 4), (tx + sgn * 110, ty + 22)], GOLD_D, 8)
        else:
            for pad, col, w in ((40, (70, 50, 20), 22), (30, GOLD_D, 24), (24, GOLD, 9)):
                p.rect(cx - rx - pad, cy - ry - pad, cx + rx + pad, cy + ry + pad, outline=col, width=w)


def warp_local(im, k, dx, dy):
    w, h = im.size
    a = 1.0 / k
    c = w / 2 - (w / 2 + dx) / k
    f = h / 2 - (h / 2 + dy) / k
    return im.transform((w, h), Image.AFFINE, (a, 0, c, 0, a, f), resample=Image.BILINEAR)


# ----------------------------------------------------------------------------- street (Manhattan grid in true metres)
# local frame: x = metres east of Madison Avenue across the avenues, y = metres uptown from East 36th Street (grid north up)
AVES = {"7TH AV": -688, "6TH AV": -408, "5TH AV": -128, "MADISON": 0, "PARK AV": 128, "LEXINGTON": 256, "3RD AV": 446}
STREET_M = 80.0                                                            # one numbered block uptown ~ 80 m
GRID_DEG = 29.0                                                            # Manhattan grid is turned ~29 deg east of true north
ANCHOR = (40.7492, -73.9815)                                               # Morgan Library, 225 Madison Ave (east side, 36th-37th)
ANCHOR_XY = (24.0, 40.0)


def ll_to_xy(lat, lon):
    """lat/lon -> local grid metres (equirectangular around the library, rotated into the grid)."""
    e = (lon - ANCHOR[1]) * 111320 * math.cos(math.radians(ANCHOR[0]))
    n = (lat - ANCHOR[0]) * 110540
    g = math.radians(GRID_DEG)
    return (ANCHOR_XY[0] + e * math.cos(g) - n * math.sin(g), ANCHOR_XY[1] + e * math.sin(g) + n * math.cos(g))


def street_y(n):
    return (n - 36) * STREET_M


def broadway_x(y):
    """Broadway: 5th Av at 23rd St -> 6th Av at 34th St, carrying on north-west."""
    y0, x0 = street_y(23), AVES["5TH AV"]
    y1, x1 = street_y(34), AVES["6TH AV"]
    return x0 + (x1 - x0) * (y - y0) / (y1 - y0)


class Street(Kind):
    MW, MH = 2600, 1700                                                    # map canvas (px) before tilt
    PPM = 1.55                                                             # px per metre on the canvas

    def __init__(self, scene, spec):
        super().__init__(scene, spec)
        why = street_ok(self.p)
        if why:
            raise ValueError(why + " (render with plan_apply --without street)")
        self.t0 = float(self.p.get("at", 0.0))
        self.cam = str(scene.sc.get("cam", "push"))
        self.motion = set(self.p.get("motion") or [])
        self.pins = []
        for i, pn in enumerate(self.p.get("pins") or []):
            la, lo = pn.get("loc") or (pn.get("lat"), pn.get("lon"))
            self.pins.append(dict(name=str(pn.get("name", "")).upper(), xy=ll_to_xy(float(la), float(lo)), at=float(pn.get("at", .05))))
        self.focus = self.pins[0]["xy"] if self.pins else ANCHOR_XY
        self.mover = self.p.get("mover")
        rng = np.random.default_rng(7)
        self.snow = [rng.random((120, 3)), rng.random((60, 3))]               # far / near layer
        self.win_seed = rng.random(4000)
        self.ev(0.02, "m_pan")
        if self.pins:
            self.ev(self.pins[0]["at"] + .05, "m_ping")
            self.ev(self.t0 + 1.0, "m_ping")
        if self.mover == "cab":
            for i in range(int(min(self.d, 2.6) / .26)):
                self.ev(.1 + i * .26, "m_hoof")
        self.ev(max(self.d - .45, .1), "m_thud")

    # canvas coordinates
    def c(self, x, y):
        fx, fy = self.focus
        return self.MW / 2 + (x - fx) * self.PPM, self.MH * .58 - (y - fy) * self.PPM

    def base(self):
        if "street_base" in _C:
            return _C["street_base"]
        arr = np.zeros((self.MH, self.MW, 3), np.float32) + np.array((34, 26, 18), np.float32)
        im = Image.fromarray(arr.astype(np.uint8)).convert("RGBA")
        p = Pen(self.MW, self.MH)
        xs = sorted(AVES.values())
        xs = [xs[0] - 280] + xs + [xs[-1] + 190]
        sw, aw = 9, 15                                                     # half street / avenue width (m)
        k = 0
        for xa, xb in zip(xs[:-1], xs[1:]):
            for n in range(24, 50):
                ya, yb = street_y(n), street_y(n + 1)
                x0, y0 = self.c(xa + aw, ya + sw)
                x1, y1 = self.c(xb - aw, yb - sw)
                p.rect(x0, y0, x1, y1, fill=(62, 48, 32), a=255)
                p.rect(x0, y0, x1, y1, outline=(84, 64, 40), width=2, a=200)
                for j in range(5):                                         # lit windows (stable per block)
                    r1, r2 = self.win_seed[(k * 7 + j) % 4000], self.win_seed[(k * 13 + j * 3) % 4000]
                    wx, wy = x0 + 10 + r1 * max(x1 - x0 - 20, 1), min(y0, y1) + 8 + r2 * max(abs(y1 - y0) - 16, 1)
                    p.rect(wx - 3, wy - 2, wx + 3, wy + 2, fill=(255, 200, 120), a=150)
                k += 1
        for name, x in AVES.items():                                       # avenues: fine gold lines
            p.line([self.c(x, street_y(23)), self.c(x, street_y(51))], GOLD_D, 2.6, a=150)
        for n in range(24, 51):
            p.line([self.c(xs[0], street_y(n)), self.c(xs[-1], street_y(n))], GOLD_D, 1.2, a=90)
        bw = [self.c(broadway_x(y), y) for y in (street_y(23), street_y(51))]
        p.line(bw, (34, 26, 18), 30)                                       # Broadway cuts the blocks
        p.line(bw, GOLD, 3, a=170)
        im.alpha_composite(p.image())
        d = ImageDraw.Draw(im)
        from .tech import font
        from .maps import MONT
        f = font(MONT, 22)
        for name in ("5TH AV", "PARK AV", "LEXINGTON"):
            x, y = self.c(AVES[name] + 6, street_y(38.4))
            lab = Image.new("RGBA", (220, 40), (0, 0, 0, 0))
            ImageDraw.Draw(lab).text((4, 4), name, font=f, fill=MUTED + (210,))
            lab = lab.rotate(90, expand=True)
            im.alpha_composite(lab, (int(x), int(y - lab.height)))
        x, y = self.c(broadway_x(street_y(30)) - 20, street_y(30))
        lab = Image.new("RGBA", (260, 40), (0, 0, 0, 0))
        ImageDraw.Draw(lab).text((4, 4), "BROADWAY", font=f, fill=MUTED + (210,))
        im.alpha_composite(lab.rotate(math.degrees(math.atan2(street_y(34) - street_y(23), AVES["5TH AV"] - AVES["6TH AV"])) - 180, expand=True),
                           (int(x - 60), int(y - 120)))
        _C["street_base"] = im
        return im

    def cab_xy(self, t):
        """the cab drives up Madison (east lane) and pulls in at the library kerb."""
        s = ease(prog(t, 0, min(self.d * .72, 2.4)) ** .85)
        y = street_y(33.2) + (self.focus[1] - 22 - street_y(33.2)) * s
        return 6.0, y, s

    def frame(self, t):
        im = self.base().copy()
        p = Pen(self.MW, self.MH)
        if "gaslamps" in self.motion:
            for x in (AVES["5TH AV"], AVES["MADISON"], AVES["PARK AV"]):
                for n in range(27, 46):
                    cx, cy = self.c(x + 11, street_y(n) + 11)
                    fl = .75 + .25 * math.sin(t * 9 + n * 1.7 + x * .01) * math.sin(t * 4.3 + n)
                    p.ell(cx, cy, 26 * fl, fill=(255, 190, 100), a=34)
                    p.ell(cx, cy, 11 * fl, fill=(255, 206, 130), a=90)
                    p.ell(cx, cy, 3.5, fill=(255, 236, 190), a=255)
        fx, fy = self.focus                                                # the library: lit footprint on its block
        x0, y0 = self.c(fx - 8, fy - 30)
        x1, y1 = self.c(fx + 92, fy + 30)
        for r_, al in ((170, 10), (145, 12), (120, 14), (97, 16), (76, 18), (56, 20)):   # warm light pool round the library
            p.ell((x0 + x1) / 2, (y0 + y1) / 2, r_ * 1.5 * (.6 + .4 * prog(t, self.t0 + .3, self.t0 + 1.2)), fill=(255, 200, 120), a=al)
        lit = .55 + .45 * prog(t, self.t0 + .3, self.t0 + 1.2)
        p.rect(x0, y0, x1, y1, fill=(150, 118, 64), a=int(255 * lit))
        p.rect(x0, y0, x1, y1, outline=GOLD, width=4)
        for i in range(5):                                                 # colonnade marks on the Madison side
            yy = y0 + (y1 - y0) * (.15 + i * .175)
            p.ell(x0 + 8, yy, 4, fill=IVORY, a=220)
        if self.mover == "cab":
            cx_, cy_, s = self.cab_xy(t)
            for k_ in range(1, 9):                                         # wheel tracks in the snow behind it
                _, ty, _ = self.cab_xy(max(t - k_ * .18, 0))
                for dx in (-5, 5):
                    a_, b_ = self.c(cx_ + dx, ty), self.c(cx_ + dx, ty - 10)
                    p.line([a_, b_], IVORY, 2, a=max(0, 90 - k_ * 10))
            bx, by = self.c(cx_, cy_)
            trot = math.sin(t * 22) * 2.5 * (1 - s)                        # the horse's head bobs while it trots
            for r_, al in ((46, 18), (30, 30), (18, 46)):                  # lamp light on the snow ahead
                p.ell(bx, by - 70, r_, r_ * 1.4, fill=(255, 214, 150), a=al)
            p.ell(bx, by - 52, 13, 23, fill=(176, 132, 84))                # horse body (bay, lit by the lamps)
            p.ell(bx, by - 52, 13, 23, outline=(60, 40, 24), width=2)
            p.ell(bx, by - 80 + trot, 7, 11, fill=(176, 132, 84))          # head
            p.line([(bx, by - 90 + trot), (bx, by - 70 + trot)], (60, 40, 24), 3)   # mane
            p.line([(bx - 10, by - 38), (bx - 10, by - 24)], GOLD_D, 2)   # shafts
            p.line([(bx + 10, by - 38), (bx + 10, by - 24)], GOLD_D, 2)
            p.rect(bx - 15, by - 26, bx + 15, by + 22, fill=(16, 11, 8))   # cab body + roof
            p.rect(bx - 15, by - 26, bx + 15, by + 22, outline=GOLD, width=3)
            p.rect(bx - 19, by - 14, bx - 15, by + 12, fill=(70, 50, 30))  # wheels
            p.rect(bx + 15, by - 14, bx + 19, by + 12, fill=(70, 50, 30))
            p.ell(bx - 13, by - 28, 4, fill=(255, 230, 170))               # two lamps
            p.ell(bx + 13, by - 28, 4, fill=(255, 230, 170))
        im.alpha_composite(p.image())
        q = Pen(self.MW, self.MH)                                          # pulses on their own layer
        for pn in self.pins:
            for r in range(2):
                g = (t - self.t0 - 1.0 - r * .45) / 1.2
                if 0 < g < 1:
                    px, py = self.c(*pn["xy"])
                    q.ell(px, py, 40 + 220 * g, outline=GOLD, width=5, a=230 * (1 - g))
        im.alpha_composite(q.image())
        # camera: tilt (3-D-ish) + push + slow turn about the library
        k, _ = cam(self.cam, t, self.d)
        e = ease(t / max(self.d, .1))
        ang = -7 + 5 * e
        fx_, fy_ = self.c(*self.focus)
        im = im.rotate(ang, resample=Image.BILINEAR, center=(fx_, fy_))
        z = (1.0 + .22 * e) * (k / 1.02)
        cw, ch = W / z * 1.18, H / z * 1.18
        box = (fx_ - cw / 2, fy_ - ch * .6, fx_ + cw / 2, fy_ + ch * .4)
        crop = im.transform((int(W * 1.18), int(H * 1.18)), Image.EXTENT, box, resample=Image.BILINEAR)
        sk = .16                                                           # top edge narrower = the street leans away
        ww, hh = crop.size
        coeffs = _persp([(ww * sk, 0), (ww * (1 - sk), 0), (ww, hh), (0, hh)], [(0, 0), (ww, 0), (ww, hh), (0, hh)])
        crop = crop.transform((ww, hh), Image.PERSPECTIVE, coeffs, resample=Image.BILINEAR)
        out = crop.crop(((ww - W) // 2, (hh - H) // 2, (ww - W) // 2 + W, (hh - H) // 2 + H))
        sky = Image.fromarray(vgrad((24, 20, 22), (34, 26, 18), W, int(H * .12)).astype(np.uint8)).convert("RGBA")
        fade = Image.linear_gradient("L").resize((W, sky.height)).point(lambda v: 255 - v)
        out.paste(sky, (0, 0), fade)                                       # night haze on the far edge
        fin = finish(np.asarray(out.convert("RGB"), np.float32), seed=29, vig=.3)
        sn = Pen()
        if "snow" in self.motion:
            for li, (layer, size, sp) in enumerate(((self.snow[0], 2.2, 60), (self.snow[1], 4.2, 130))):
                for x, y, ph in layer:
                    xx = (x * W + t * sp * .35 + math.sin(t * 1.3 + ph * 9) * 14) % W
                    yy = (y * H + t * sp) % H
                    sn.ell(xx, yy, size * (.8 + .4 * ph), fill=(240, 236, 228), a=120 + 70 * li)
        fin.alpha_composite(sn.image())
        for pn in self.pins:                                               # the pin + its place name follow the camera
            a_ = prog(t, pn["at"], pn["at"] + .35)
            if a_ > 0:
                px, py = self._screen(pn["xy"], ang, z, box, ww, hh, coeffs)
                pp = Pen()
                pp.ell(px, py - 34, 16, fill=GOLD, a=255 * a_)
                pp.poly([(px - 13, py - 26), (px + 13, py - 26), (px, py)], GOLD, a=255 * a_)
                pp.ell(px, py - 34, 6, fill=(34, 26, 18), a=255 * a_)
                fin.alpha_composite(pp.image())
                chip(fin, (px, py - 82), pn["name"], a_)
        return fin

    def _screen(self, xy, ang, z, box, ww, hh, coeffs):
        """local metres -> final screen px (same rotate / crop / perspective chain as the frame)."""
        fx_, fy_ = self.c(*self.focus)
        x, y = self.c(*xy)
        r = math.radians(ang)                                               # PIL rotate: counter-clockwise for +angle
        dx, dy = x - fx_, y - fy_
        x, y = fx_ + dx * math.cos(r) + dy * math.sin(r), fy_ - dx * math.sin(r) + dy * math.cos(r)
        u = (x - box[0]) / (box[2] - box[0]) * ww
        v = (y - box[1]) / (box[3] - box[1]) * hh
        u, v = _inv_persp(coeffs, u, v)
        return u - (ww - W) // 2, v - (hh - H) // 2


def _persp(src, dst):
    """PIL PERSPECTIVE coeffs mapping output pixel (dst quad) -> input pixel (src quad)."""
    A, B = [], []
    for (x, y), (u, v) in zip(dst, src):
        A.append([x, y, 1, 0, 0, 0, -u * x, -u * y]); B.append(u)
        A.append([0, 0, 0, x, y, 1, -v * x, -v * y]); B.append(v)
    return [float(c) for c in np.linalg.solve(np.array(A, float), np.array(B, float))]


def _inv_persp(c, u, v):
    """input pixel (u, v) -> output pixel for PIL PERSPECTIVE coeffs c (u = (a x + b y + c) / (g x + h y + 1), same for v)."""
    a, b, cc, d, e, f, g, h = c
    M = np.array([[a - u * g, b - u * h], [d - v * g, e - v * h]])
    x, y = np.linalg.solve(M, np.array([u - cc, v - f]))
    return float(x), float(y)
