"""Full-frame animated kinds for the maps engine (Frontline Atlas v4, owner 2026-12-14 20:35: 'more and more animations').
A map scene that carries one of these keys is drawn by the kind instead of the flat map, in the same Frontline look (navy sea +
noise, land (44,46,48), gold borders, cyan/teal/red accents, Montserrat labels). Every kind animates from frame one (no bare
opening) and returns SFX events through the Scene (m_ping / m_thud / m_pan / m_draw).

  globe: {lat, from_lon, to_lon, at, dur, zoom_end, pulse:{lat, lon, at, n}}  orthographic globe spins from_lon -> to_lon, then pushes in
  share: {icon: barrel, n, hi, at, build, hi_at}   n big barrels slide in one by one on a dark floor; at hi_at the last `hi` glow gold,
         the rest dim to grey (world outline faint behind). No text.
  fleet: {ships, at, dur, gate, bar}   top-down night sea tracking a fleet: `ships` supertankers in two columns cross a glowing gate,
         each crossing lights one gold segment of a bar (m_ping). No numbers.
"""
import math

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from .tech import ease, mix, out_back, prog

W, H = 1920, 1080
KINDS = ("globe", "share", "fleet")
NAVY_A, NAVY_B = (6, 11, 19), (14, 27, 41)
LAND = (44, 46, 48)
GOLD = (214, 170, 40)
CYAN = (70, 205, 230)
GREY = (110, 114, 120)
_C = {}


def kind_of(sc):
    return next((k for k in KINDS if sc.get(k)), None)


def make(scene):
    k = kind_of(scene.sc)
    if not k:
        return None
    return {"globe": Globe, "share": Share, "fleet": Fleet}[k](scene, scene.sc[k])


# ----------------------------------------------------------------------------- shared look
def backdrop():
    """navy vertical gradient + the map noise + soft vignette (same sea as the map)."""
    if "bg" in _C:
        return _C["bg"]
    from .maps import data
    noise = data()["noise"]
    yy = np.linspace(0, 1, H, dtype=np.float32)[:, None, None]
    base = np.array(NAVY_A, np.float32) * (1 - yy) + np.array(NAVY_B, np.float32) * yy
    base = np.broadcast_to(base, (H, W, 3)) + (noise[:, :, None] - 0.5) * 7
    xx = np.linspace(-1, 1, W, dtype=np.float32)[None, :]
    yv = np.linspace(-1, 1, H, dtype=np.float32)[:, None]
    vig = np.clip(1 - 0.38 * (xx ** 2 + yv ** 2), 0.45, 1)[:, :, None]
    _C["bg"] = Image.fromarray(np.clip(base * vig, 0, 255).astype(np.uint8)).convert("RGBA")
    return _C["bg"]


def lonlat_polys(step=2):
    """country rings as (lon, lat) degree arrays, decimated (cached)."""
    key = f"ll{step}"
    if key in _C:
        return _C[key]
    from .maps import data
    out = []
    for c in data()["c"]:
        for p in c["polys"]:
            p = p[::step] if len(p) > 24 else p
            lon = p[:, 0].astype(np.float64) * 360 - 180
            lat = np.degrees(2 * np.arctan(np.exp((0.5 - p[:, 1].astype(np.float64)) * 2 * np.pi)) - np.pi / 2)
            out.append(np.stack([lon, lat], 1))
    _C[key] = out
    return out


def push_crop(im, k):
    """camera push: scale the finished frame by k (>= 1) about the centre."""
    if k <= 1.0005:
        return im
    w, h = int(W / k), int(H / k)
    x0, y0 = (W - w) // 2, (H - h) // 2
    return im.crop((x0, y0, x0 + w, y0 + h)).resize((W, H), Image.BILINEAR)


def footer(im, text):
    if text:
        from .maps import pill
        pill(im, (40, 1048), "SOURCE: " + str(text).upper(), 20, fill=(8, 10, 14, 200), under=None, fg=(190, 195, 205))


class Kind:
    def __init__(self, scene, spec):
        self.S, self.p, self.d = scene, dict(spec), scene.d
        self.src = scene.sc.get("src", "")

    def ev(self, t, k):
        if 0 <= t < self.d:
            self.S.events.append((float(t), k))


# ----------------------------------------------------------------------------- globe
class Globe(Kind):
    def __init__(self, scene, spec):
        super().__init__(scene, spec)
        p = self.p
        self.lat0 = math.radians(float(p.get("lat", 20)))
        self.lon_a, self.lon_b = float(p.get("from_lon", -30)), float(p.get("to_lon", 50))
        self.t0, self.dur = float(p.get("at", 0)), float(p.get("dur", self.d * 0.85))
        self.zoom_end = float(p.get("zoom_end", 1.8))
        self.pl = p.get("pulse") or {}
        self.R0 = 400
        self.ev(self.t0 + 0.05, "m_pan")
        if self.pl:
            self.ev(float(self.pl.get("at", 1.5)), "m_ping")
        self.stars = np.random.default_rng(7).random((140, 3))

    def proj(self, lon, lat, lon0, R, cx, cy):
        lam, phi = np.radians(lon - lon0), np.radians(lat)
        cs = math.sin(self.lat0) * np.sin(phi) + math.cos(self.lat0) * np.cos(phi) * np.cos(lam)
        x = R * np.cos(phi) * np.sin(lam)
        y = R * (math.cos(self.lat0) * np.sin(phi) - math.sin(self.lat0) * np.cos(phi) * np.cos(lam))
        return x + cx, cy - y, cs

    def frame(self, t):
        e = ease((t - self.t0) / max(self.dur, 0.1))
        lon0 = self.lon_a + (self.lon_b - self.lon_a) * e
        zk = ease((t - (self.t0 + self.dur * 0.55)) / max(self.d - (self.t0 + self.dur * 0.55), 0.1))
        R = self.R0 * (1 + (self.zoom_end - 1) * zk)
        cx, cy = W / 2, 500 + 60 * zk
        im = backdrop().copy()
        d = ImageDraw.Draw(im)
        for sx, sy, sb in self.stars:                       # faint stars drifting against the spin
            x = (sx * W - 120 * e) % W
            r = 1 + sb * 1.4
            d.ellipse((x - r, sy * H - r, x + r, sy * H + r), fill=(150, 170, 200, int(70 + 90 * sb)))
        rim = Image.new("RGBA", (W, H), (0, 0, 0, 0))       # cyan atmosphere rim
        ImageDraw.Draw(rim).ellipse((cx - R - 26, cy - R - 26, cx + R + 26, cy + R + 26), fill=CYAN + (90,))
        im.alpha_composite(rim.filter(ImageFilter.GaussianBlur(22)))
        ocean = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        od = ImageDraw.Draw(ocean)
        for i in range(14):                                 # lit from the upper left
            k = i / 13
            rr = R * (1 - 0.55 * k)
            ox, oy = cx - R * 0.28 * k, cy - R * 0.28 * k
            od.ellipse((ox - rr, oy - rr, ox + rr, oy + rr), fill=mix((12, 30, 48), (26, 62, 88), k) + (255,))
        im.alpha_composite(ocean)
        disc = Image.new("L", (W, H), 0)
        ImageDraw.Draw(disc).ellipse((cx - R, cy - R, cx + R, cy + R), fill=255)
        gl = Image.new("RGBA", (W, H), (0, 0, 0, 0))        # graticule every 30 deg
        gd = ImageDraw.Draw(gl)
        for lo in range(-180, 180, 30):
            la = np.linspace(-85, 85, 60)
            x, y, cs = self.proj(np.full_like(la, lo), la, lon0, R, cx, cy)
            pts = [(a, b) for a, b, c in zip(x, y, cs) if c > 0]
            if len(pts) > 1:
                gd.line(pts, fill=(90, 150, 190, 46), width=1)
        for la in range(-60, 90, 30):
            lo = np.linspace(-180, 180, 120)
            x, y, cs = self.proj(lo, np.full_like(lo, la), lon0, R, cx, cy)
            pts = [(a, b) for a, b, c in zip(x, y, cs) if c > 0]
            if len(pts) > 1:
                gd.line(pts, fill=(90, 150, 190, 46), width=1)
        im.alpha_composite(gl)
        land = Image.new("L", (W, H), 0)
        ld = ImageDraw.Draw(land)
        border = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        bd = ImageDraw.Draw(border)
        step = 3 if R < 600 else 2
        for ring in lonlat_polys(step):
            x, y, cs = self.proj(ring[:, 0], ring[:, 1], lon0, R, cx, cy)
            vis = cs > 0
            if not vis.any():
                continue
            if not vis.all():                               # hidden points slide to the horizon
                dx, dy = x - cx, cy - y
                n = np.hypot(dx, dy) + 1e-6
                x = np.where(vis, x, cx + dx / n * R)
                y = np.where(vis, y, cy - dy / n * R)
            pts = list(zip(x.tolist(), y.tolist()))
            if len(pts) > 2:
                ld.polygon(pts, fill=255)
                seg = []
                for q, v in zip(pts, vis):
                    if v:
                        seg.append(q)
                    else:
                        if len(seg) > 1:
                            bd.line(seg, fill=GOLD + (200,), width=2)
                        seg = []
                if len(seg) > 1:
                    bd.line(seg, fill=GOLD + (200,), width=2)
        from PIL import ImageChops
        land = ImageChops.multiply(land.filter(ImageFilter.GaussianBlur(0.7)), disc)
        shade = Image.new("RGBA", (W, H), LAND + (255,))
        im.paste(shade, (0, 0), land)
        im.alpha_composite(border)
        if self.pl:                                         # gold rings on the target when it faces us
            px, py, cs = self.proj(np.array([float(self.pl["lon"])]), np.array([float(self.pl["lat"])]), lon0, R, cx, cy)
            if cs[0] > 0.2:
                rl = Image.new("RGBA", (W, H), (0, 0, 0, 0))
                rd = ImageDraw.Draw(rl)
                t_p = float(self.pl.get("at", 1.5))
                for j in range(int(self.pl.get("n", 2))):
                    el = t - t_p - j * 0.45
                    if el < 0:
                        continue
                    k = (el % 1.2) / 1.2
                    rr = 8 + 70 * k
                    rd.ellipse((px[0] - rr, py[0] - rr, px[0] + rr, py[0] + rr), outline=GOLD + (int(255 * (1 - k)),), width=4)
                rd.ellipse((px[0] - 7, py[0] - 7, px[0] + 7, py[0] + 7), fill=GOLD + (255,))
                im.alpha_composite(rl.filter(ImageFilter.GaussianBlur(0.6)))
        footer(im, self.src)
        return im


# ----------------------------------------------------------------------------- share (icon array, big)
def barrel_tile(w, h, body, rim, shine=0.0):
    """solid upright oil drum: cylinder-shaded body (numpy gradient), lit top ellipse, two raised ribs, rim lines."""
    W2, H2 = w * 2, h * 2
    e = int(H2 * 0.13)
    u = np.linspace(-1, 1, W2, dtype=np.float32)
    lum = 0.55 + 0.55 * np.clip(1 - (u + 0.35) ** 2, 0, 1) + 0.5 * shine * np.exp(-((u + 0.45) / 0.09) ** 2)
    col = np.clip(np.array(body, np.float32)[None, :] * lum[:, None], 0, 255)
    img = np.broadcast_to(col[None, :, :], (H2, W2, 3)).astype(np.uint8)
    tex = Image.fromarray(np.ascontiguousarray(img)).convert("RGBA")
    mask = Image.new("L", (W2, H2), 0)
    md = ImageDraw.Draw(mask)
    md.rectangle((0, e // 2, W2 - 1, H2 - e // 2), fill=255)
    md.ellipse((0, H2 - e - 1, W2 - 1, H2 - 1), fill=255)
    tile = Image.new("RGBA", (W2, H2), (0, 0, 0, 0))
    tile.paste(tex, (0, 0), mask)
    d = ImageDraw.Draw(tile)
    for fy in (0.36, 0.66):                                 # raised ribs: dark line + light line under it
        y = int(H2 * fy)
        d.arc((0, y - e // 2, W2 - 1, y + e // 2), 0, 180, fill=rim + (255,), width=9)
        d.arc((0, y - e // 2 + 9, W2 - 1, y + e // 2 + 9), 0, 180, fill=mix(body, (255, 255, 255), 0.35) + (170,), width=4)
    d.arc((0, H2 - e - 2, W2 - 1, H2 - 2), 0, 180, fill=rim + (255,), width=8)
    d.ellipse((0, 0, W2 - 1, e), fill=mix(body, (255, 255, 255), 0.22) + (255,), outline=rim + (255,), width=7)
    d.ellipse((W2 * 0.62, e * 0.3, W2 * 0.74, e * 0.65), fill=rim + (255,))      # bung on the lid
    return tile.resize((w, h), Image.LANCZOS)


class Share(Kind):
    def __init__(self, scene, spec):
        super().__init__(scene, spec)
        p = self.p
        self.n, self.hi = int(p.get("n", 5)), int(p.get("hi", 1))
        self.t0, self.build = float(p.get("at", 0.05)), float(p.get("build", 1.0))
        self.hi_at = float(p.get("hi_at", self.t0 + self.build + 0.4))
        self.bw, self.bh = 210, 290
        gap = 70
        tot = self.n * self.bw + (self.n - 1) * gap
        self.xs = [W / 2 - tot / 2 + i * (self.bw + gap) for i in range(self.n)]
        self.floor = 760
        self.lands = [self.t0 + self.build * i / max(self.n, 1) for i in range(self.n)]
        for tl in self.lands:
            self.ev(tl + 0.22, "m_thud" if tl == self.lands[0] else "m_draw")
        self.ev(self.hi_at, "m_ping")
        self.gold = barrel_tile(self.bw, self.bh, (196, 150, 30), (120, 86, 10), 1.0)
        self.grey = barrel_tile(self.bw, self.bh, (92, 96, 102), (56, 58, 62), 0.3)
        self.base = barrel_tile(self.bw, self.bh, (150, 128, 70), (92, 76, 34), 0.6)

    def world(self):
        if "world" in _C:
            return _C["world"]
        lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(lay)
        for ring in lonlat_polys(3):
            if np.ptp(ring[:, 0]) > 300:
                continue
            x = (ring[:, 0] + 180) / 360 * W
            y = (90 - np.clip(ring[:, 1], -60, 85)) / 150 * H * 0.9 + 20
            pts = list(zip(x.tolist(), y.tolist()))
            if len(pts) > 2:
                d.polygon(pts, fill=(60, 70, 84, 46), outline=(201, 162, 39, 40))
        _C["world"] = lay
        return lay

    def frame(self, t):
        im = backdrop().copy()
        wk = 1.0 + 0.04 * ease(t / self.d)                  # world outline drifts slowly behind
        wl = self.world()
        im.alpha_composite(push_crop(wl, wk))
        fl = Image.new("RGBA", (W, H), (0, 0, 0, 0))        # floor glow line
        fd = ImageDraw.Draw(fl)
        fd.rectangle((0, self.floor + 2, W, H), fill=(4, 8, 14, 150))
        fd.line((180, self.floor + 2, W - 180, self.floor + 2), fill=(201, 162, 39, 90), width=2)
        im.alpha_composite(fl)
        lit = prog(t, self.hi_at, self.hi_at + 0.35)
        for i, x0 in enumerate(self.xs):
            el = t - (self.lands[i] - 0.3)
            if el < 0:
                continue
            k = out_back(el / 0.42)
            x = x0 + (1 - min(el / 0.42, 1)) * 260              # slides in from the right with a small overshoot
            y = self.floor - self.bh + (1 - k) * -40
            is_hi = i >= self.n - self.hi
            sh = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            ImageDraw.Draw(sh).ellipse((x - 10, self.floor - 16, x + self.bw + 10, self.floor + 18), fill=(0, 0, 0, 150))
            im.alpha_composite(sh.filter(ImageFilter.GaussianBlur(8)))
            if is_hi and lit > 0:
                g = Image.new("RGBA", (W, H), (0, 0, 0, 0))
                ImageDraw.Draw(g).ellipse((x - 90, y - 70, x + self.bw + 90, y + self.bh + 60), fill=GOLD + (int(120 * lit),))
                im.alpha_composite(g.filter(ImageFilter.GaussianBlur(50)))
            if lit <= 0:
                tile = self.base
            else:
                tile = Image.blend(self.base, self.gold if is_hi else self.grey, lit)
            tilt = 0 if el > 0.42 else (1 - el / 0.42) * -7
            tl = tile.rotate(tilt, resample=Image.BICUBIC, expand=True) if abs(tilt) > 0.2 else tile
            im.alpha_composite(tl, (int(x - (tl.width - self.bw) / 2), int(y - (tl.height - self.bh) / 2)))
        im = push_crop(im, 1.05 - 0.05 * ease(t / self.d))   # pull: slow camera pull-back
        footer(im, self.src)
        return im


# ----------------------------------------------------------------------------- fleet (top-down supertankers through a gate)
def vlcc_tile(L=300, B=60, deck=GOLD):
    """top-down VLCC heading +x: hull, gold deck line + tank seams, white bridge at the stern (2x supersampled)."""
    S = 2
    tile = Image.new("RGBA", ((L + 20) * S, (B + 20) * S), (0, 0, 0, 0))
    d = ImageDraw.Draw(tile)
    o = 10 * S

    def P(x, y):
        return (o + x * S, o + (y + B / 2) * S)
    hull = [P(L, 0), P(L - 34, -B / 2), P(6, -B / 2), P(0, -B / 2 + 8), P(0, B / 2 - 8), P(6, B / 2), P(L - 34, B / 2)]
    d.polygon(hull, fill=(58, 62, 70, 255))
    d.line(hull + hull[:1], fill=(16, 18, 22, 255), width=3 * S)
    d.line([P(56, 0), P(L - 40, 0)], fill=deck + (255,), width=3 * S)
    for x in range(70, L - 40, 34):
        d.line([P(x, -B / 2 + 7), P(x, B / 2 - 7)], fill=deck + (150,), width=S)
    d.rectangle([P(10, -B / 2 + 8), P(44, B / 2 - 8)], fill=(236, 236, 236, 255))
    d.line([P(16, -B / 2 + 12), P(16, B / 2 - 12)], fill=(150, 156, 164, 255), width=2 * S)
    d.ellipse([P(30, -5), P(40, 5)], fill=(40, 44, 50, 255))
    return tile.resize((L + 20, B + 20), Image.LANCZOS)


class Fleet(Kind):
    def __init__(self, scene, spec):
        super().__init__(scene, spec)
        p = self.p
        self.n = int(p.get("ships", 10))
        self.t0, self.dur = float(p.get("at", 0.0)), float(p.get("dur", 2.6))
        self.gate = 900
        self.v = 900.0
        self.rows = (395, 640)
        self.L = 350
        self.cross = [self.t0 + 0.1 + self.dur * i / self.n for i in range(self.n)]
        for tc in self.cross:
            self.ev(tc, "m_ping")
        self.ev(0.05, "m_pan")
        self.tile = vlcc_tile(self.L)
        rng = np.random.default_rng(11)
        self.caps = rng.random((90, 3))

    def frame(self, t):
        im = backdrop().copy()
        from .maps import data
        drift = int((t * 260) % W)                          # camera tracks the fleet: the sea slides left
        nz = np.roll(data()["noise"], -drift, axis=1)
        sea = Image.fromarray(np.clip(nz * 60, 0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(3))
        tint = Image.new("RGBA", (W, H), (30, 70, 96, 255))
        im.paste(tint, (0, 0), sea.point(lambda v: int(v * 0.55)))
        d = ImageDraw.Draw(im)
        for cx_, cy_, cb in self.caps:                      # white-cap streaks drifting with the camera
            x = (cx_ * W * 1.3 - t * 260) % (W + 200) - 100
            y = cy_ * H
            d.line((x, y, x + 26 + 30 * cb, y), fill=(150, 190, 210, int(40 + 60 * cb)), width=2)
        gl = Image.new("RGBA", (W, H), (0, 0, 0, 0))        # glowing gate line
        gd = ImageDraw.Draw(gl)
        flash = max((1 - (t - tc) / 0.3) for tc in self.cross if t >= tc) if any(t >= tc for tc in self.cross) else 0
        flash = max(flash, 0)
        for y in range(150, 860, 34):
            gd.line((self.gate, y, self.gate, y + 20), fill=CYAN + (int(150 + 100 * flash),), width=7)
        im.alpha_composite(gl.filter(ImageFilter.GaussianBlur(5)))
        im.alpha_composite(gl)
        wk = Image.new("RGBA", (W, H), (0, 0, 0, 0))        # wakes behind every ship
        wd = ImageDraw.Draw(wk)
        boats = []
        for i, tc in enumerate(self.cross):
            bow = self.gate + self.v * (t - tc)
            stern = bow - self.L
            if stern > W + 40 or bow < -40:
                continue
            y = self.rows[i % 2] + (i // 2 % 2) * 26 - 13
            for k in range(6):
                a = int(190 * (1 - k / 6))
                wd.line((stern - 40 - k * 60, y - 6 - k * 9, stern - k * 60, y - k * 5), fill=(220, 235, 245, a), width=3)
                wd.line((stern - 40 - k * 60, y + 6 + k * 9, stern - k * 60, y + k * 5), fill=(220, 235, 245, a), width=3)
            wd.line((stern - 260, y, stern, y), fill=(220, 235, 245, 110), width=18)
            boats.append((stern, y, bow >= self.gate))
        im.alpha_composite(wk.filter(ImageFilter.GaussianBlur(3)))
        for stern, y, crossed in boats:
            sh = Image.new("RGBA", (self.L + 60, 120), (0, 0, 0, 0))
            ImageDraw.Draw(sh).rounded_rectangle((20, 30, self.L + 30, 90), 20, fill=(0, 0, 0, 120))
            im.alpha_composite(sh.filter(ImageFilter.GaussianBlur(10)), (int(stern - 14), int(y - 52)))
            im.alpha_composite(self.tile, (int(stern - 10), int(y - self.tile.height // 2)))
        if self.p.get("bar", True):                         # ten segments light as ships cross
            bx0, bx1, by = 560, 1360, 928
            seg = (bx1 - bx0) / self.n
            bl = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            bd = ImageDraw.Draw(bl)
            bd.rounded_rectangle((bx0 - 14, by - 14, bx1 + 6, by + 40), 12, fill=(6, 10, 16, 200))
            for i, tc in enumerate(self.cross):
                x = bx0 + i * seg
                k = out_back((t - tc) / 0.25) if t >= tc else 0
                c = mix((40, 46, 56), GOLD, min(k, 1))
                hh = 26 * (0.6 + 0.4 * min(k, 1.2))
                bd.rounded_rectangle((x, by + 13 - hh / 2, x + seg - 8, by + 13 + hh / 2), 6, fill=c + (255,))
            im.alpha_composite(bl)
        im = push_crop(im, 1.0 + 0.03 * ease(t / self.d))
        footer(im, self.src)
        return im
