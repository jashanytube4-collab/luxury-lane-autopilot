"""Full-frame animated kinds for the maps engine (Frontline Atlas v4, owner 2026-12-14 20:35: 'more and more animations').
A map scene that carries one of these keys is drawn by the kind instead of the flat map, in the same Frontline look (navy sea +
noise, land (44,46,48), gold borders, cyan/teal/red accents, Montserrat labels). Every kind animates from frame one (no bare
opening) and returns SFX events through the Scene (m_ping / m_thud / m_pan / m_draw).

  globe: {lat, from_lon, to_lon, at, dur, zoom_end, pulse:{lat, lon, at, n}}  orthographic globe spins from_lon -> to_lon, then pushes in
  share: {icon: barrel, n, hi, at, build, hi_at}   n big barrels slide in one by one on a dark floor; at hi_at the last `hi` glow gold,
         the rest dim to grey (world outline faint behind). No text.
  fleet: {ships, at, dur, gate, bar}   top-down night sea tracking a fleet: `ships` supertankers in two columns cross a glowing gate,
         each crossing lights one gold segment of a bar (m_ping). No numbers.
  radar: {lat, lon, span, blips, sweep, at, lanes}   chart-plotter scope: cyan coastline of that view in a round screen, range
         rings + bearing ticks, rotating beam with afterglow, tanker blips with heading vectors on the two lanes (brighten as the
         beam passes, m_ping on three), dashed gold (out) / cyan (in) lanes, scanlines, slow 6 deg screen rotation.
  unfold: {lat, lon, span, panels, at, dur, rose, lanes}   the normal map of that view printed on a chart sheet on a dark desk;
         it opens panel by panel (perspective warp, crease shading, m_thud per panel), then a compass rose draws itself and the
         outbound (gold) / inbound (cyan) lanes ink in. Slow push-in.
"""
import math

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter

from .tech import ease, mix, out_back, prog

W, H = 1920, 1080
KINDS = ("globe", "share", "fleet", "radar", "unfold")
NAVY_A, NAVY_B = (6, 11, 19), (14, 27, 41)
LAND = (44, 46, 48)
GOLD = (214, 170, 40)
CYAN = (70, 205, 230)
GREY = (110, 114, 120)
OUT_LANE = [[26.1, 54.8], [26.4, 55.5], [26.55, 56.0], [26.5, 56.5], [26.2, 56.9], [25.7, 57.3]]    # Hormuz TSS outbound (lat, lon)
IN_LANE = [[25.8, 57.4], [26.3, 57.0], [26.62, 56.55], [26.68, 56.0], [26.5, 55.4], [26.2, 54.7]]   # inbound
_C = {}


def kind_of(sc):
    return next((k for k in KINDS if sc.get(k)), None)


def make(scene):
    k = kind_of(scene.sc)
    if not k:
        return None
    return {"globe": Globe, "share": Share, "fleet": Fleet, "radar": Radar, "unfold": Unfold}[k](scene, scene.sc[k])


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


# ----------------------------------------------------------------------------- shared: map view -> screen
def view_xy(lat, lon, span, cx, cy, scale):
    """function (lat, lon) arrays -> screen x, y for a mercator view centred at lat/lon, `span` deg wide drawn `scale` px wide."""
    def merc_v(la, lo):
        la = np.radians(np.clip(np.asarray(la, float), -84, 84))
        return (np.asarray(lo, float) + 180.0) / 360.0, 0.5 - np.log(np.tan(np.pi / 4 + la / 2)) / (2 * np.pi)
    mx, my = merc_v(lat, lon)
    k = scale / (float(span) / 360.0)

    def f(la, lo):
        x, y = merc_v(la, lo)
        return (x - mx) * k + cx, (y - my) * k + cy
    return f


def lane_pts(f, lane, per=10):
    from .maps import smooth, wpts
    wp = smooth(wpts(lane), per)
    lat = np.degrees(2 * np.arctan(np.exp((0.5 - wp[:, 1]) * 2 * np.pi)) - np.pi / 2)
    lon = wp[:, 0] * 360 - 180
    x, y = f(lat, lon)
    return np.stack([x, y], 1)


# ----------------------------------------------------------------------------- radar scope
class Radar(Kind):
    def __init__(self, scene, spec):
        super().__init__(scene, spec)
        p = self.p
        self.lat, self.lon, self.span = float(p.get("lat", 26.5)), float(p.get("lon", 56.3)), float(p.get("span", 2.6))
        self.t0, self.per = float(p.get("at", 0.0)), max(float(p.get("sweep", 2.2)), 0.6)
        self.R, self.c = 455, (W / 2, 515)
        self.f = view_xy(self.lat, self.lon, self.span, 0, 0, 2 * self.R)      # scope-local coords (centre 0, 0)
        yy, xx = np.mgrid[0:2 * self.R, 0:2 * self.R].astype(np.float32) - self.R
        self.theta = np.arctan2(yy, xx)
        self.inside = (np.hypot(xx, yy) < self.R - 2)
        self.static = self._static()
        lanes = [lane_pts(self.f, OUT_LANE), lane_pts(self.f, IN_LANE)]
        self.lanes = lanes
        n = int(p.get("blips", 9))
        self.blips = []
        for i in range(n):
            ln = lanes[i % 2]
            frac = ((i // 2) + 0.35 * (i % 2)) / max((n + 1) // 2, 1) * 0.86 + 0.07
            self.blips.append((i % 2, frac))
        passes = []                                                          # beam reaches each blip (first turn)
        for li, frac in self.blips:
            q = self.blip_xy(li, frac, 0.0)
            a = math.atan2(q[1], q[0])
            passes.append(self.t0 + (a - self.beam0()) % (2 * math.pi) / (2 * math.pi) * self.per)
        last = -9.0
        for tb in sorted(passes):                                            # m_ping on up to 3, at least 0.45 s apart
            if tb - last >= 0.45 and sum(1 for _, k in self.S.events if k == "m_ping") < 3:
                self.ev(tb, "m_ping")
                last = tb
        self.ev(0.05, "m_pan")

    def beam0(self):
        return -math.pi / 2                                                  # beam starts pointing north

    def blip_xy(self, li, frac, t):
        from .maps import cum_len
        pl = self.lanes[li]
        cl = cum_len(pl)
        s_ = ((frac + 0.012 * t) % 1.0) * cl[-1]
        k = int(min(max(np.searchsorted(cl, s_), 1), len(pl) - 1))
        u = (s_ - cl[k - 1]) / max(cl[k] - cl[k - 1], 1e-6)
        q = pl[k - 1] + (pl[k] - pl[k - 1]) * u
        dv = pl[k] - pl[k - 1]
        return float(q[0]), float(q[1]), math.atan2(dv[1], dv[0])

    def _static(self):
        R = self.R
        S = Image.new("RGBA", (2 * R, 2 * R), (0, 0, 0, 0))
        d = ImageDraw.Draw(S)
        d.ellipse((0, 0, 2 * R - 1, 2 * R - 1), fill=(5, 16, 22, 255))
        land = Image.new("RGBA", (2 * R, 2 * R), (0, 0, 0, 0))
        ldr = ImageDraw.Draw(land)
        for ring in lonlat_polys(1):
            if abs(ring[:, 0].mean() - self.lon) > 25 or abs(ring[:, 1].mean() - self.lat) > 25:
                continue
            x, y = self.f(ring[:, 1], ring[:, 0])
            x, y = x + R, y + R
            if x.max() < 0 or x.min() > 2 * R or y.max() < 0 or y.min() > 2 * R:
                continue
            pts = list(zip(x.tolist(), y.tolist()))
            if len(pts) > 2:
                ldr.polygon(pts, fill=(14, 44, 52, 255))
                ldr.line(pts + pts[:1], fill=CYAN + (230,), width=2)
        S.alpha_composite(land)
        for k in (0.25, 0.5, 0.75):                                          # range rings
            r = R * k
            d.ellipse((R - r, R - r, R + r, R + r), outline=(70, 205, 230, 70), width=2)
        d.line((R, 8, R, 2 * R - 8), fill=(70, 205, 230, 45), width=1)
        d.line((8, R, 2 * R - 8, R), fill=(70, 205, 230, 45), width=1)
        for deg in range(0, 360, 5):                                         # bearing ticks
            a = math.radians(deg)
            r0 = R - (26 if deg % 30 == 0 else 14 if deg % 10 == 0 else 8)
            d.line((R + r0 * math.cos(a), R + r0 * math.sin(a), R + (R - 3) * math.cos(a), R + (R - 3) * math.sin(a)),
                   fill=(70, 205, 230, 200 if deg % 30 == 0 else 110), width=2)
        for i, ln in enumerate(self.lanes if hasattr(self, "lanes") else [lane_pts(self.f, OUT_LANE), lane_pts(self.f, IN_LANE)]):
            from .maps import dash_line
            pts = [(x + R, y + R) for x, y in ln.tolist()]
            dash_line(d, pts, (GOLD if i == 0 else CYAN) + (170,), 3, 16, 12)
        for y in range(0, 2 * R, 4):                                         # scanlines
            d.line((0, y, 2 * R, y), fill=(0, 0, 0, 38), width=1)
        mask = Image.new("L", (2 * R, 2 * R), 0)
        ImageDraw.Draw(mask).ellipse((0, 0, 2 * R - 1, 2 * R - 1), fill=255)
        S.putalpha(ImageChops.multiply(S.getchannel("A"), mask))
        return S

    def frame(self, t):
        R = self.R
        im = backdrop().copy()
        cxs, cys = self.c
        bez = Image.new("RGBA", (W, H), (0, 0, 0, 0))                        # bezel + glow
        bd = ImageDraw.Draw(bez)
        bd.ellipse((cxs - R - 40, cys - R - 40, cxs + R + 40, cys + R + 40), fill=(20, 26, 34, 255), outline=(60, 70, 82, 255), width=3)
        bd.ellipse((cxs - R - 8, cys - R - 8, cxs + R + 8, cys + R + 8), fill=(8, 12, 16, 255))
        g = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ImageDraw.Draw(g).ellipse((cxs - R - 30, cys - R - 30, cxs + R + 30, cys + R + 30), fill=CYAN + (60,))
        im.alpha_composite(g.filter(ImageFilter.GaussianBlur(40)))
        im.alpha_composite(bez)
        beam = self.beam0() + 2 * math.pi * max(t - self.t0, 0) / self.per
        lag = (beam - self.theta) % (2 * math.pi)                           # afterglow wedge behind the beam
        trail = np.clip(1 - lag / 1.6, 0, 1) ** 2 * self.inside
        A = (trail * 150).astype(np.uint8)
        sweep = Image.new("RGBA", (2 * R, 2 * R), CYAN + (0,))
        sweep.putalpha(Image.fromarray(A))
        scope = self.static.copy()
        scope.alpha_composite(sweep)
        sd = ImageDraw.Draw(scope)
        sd.line((R, R, R + (R - 4) * math.cos(beam), R + (R - 4) * math.sin(beam)), fill=(190, 245, 255, 255), width=4)
        for li, frac in self.blips:                                          # blips: bright when the beam has just passed
            x, y, hd = self.blip_xy(li, frac, t)
            if x * x + y * y > (R - 20) ** 2:
                continue
            a = math.atan2(y, x)
            since = ((beam - a) % (2 * math.pi)) / (2 * math.pi) * self.per
            b = 0.35 + 0.65 * math.exp(-since * 1.6)
            cc = GOLD if li == 0 else CYAN
            px, py = x + R, y + R
            ca, sa = math.cos(hd), math.sin(hd)
            tri = [(px + 16 * ca, py + 16 * sa), (px - 10 * ca - 9 * sa, py - 10 * sa + 9 * ca), (px - 10 * ca + 9 * sa, py - 10 * sa - 9 * ca)]
            if b > 0.6:
                sd.ellipse((px - 22, py - 22, px + 22, py + 22), fill=cc + (int(70 * b),))
            sd.polygon(tri, fill=cc + (int(255 * b),), outline=(230, 250, 255, int(200 * b)))
            sd.line((px + 16 * ca, py + 16 * sa, px + 58 * ca, py + 58 * sa), fill=cc + (int(220 * b),), width=2)
        rot = 6 * ease(t / self.d) - 3                                       # slow screen rotation
        scope = scope.rotate(rot, resample=Image.BICUBIC)
        im.alpha_composite(scope, (int(cxs - R), int(cys - R)))
        hl = Image.new("RGBA", (W, H), (0, 0, 0, 0))                          # glass highlight
        ImageDraw.Draw(hl).ellipse((cxs - R * 0.8, cys - R * 0.95, cxs + R * 0.2, cys - R * 0.35), fill=(255, 255, 255, 16))
        im.alpha_composite(hl.filter(ImageFilter.GaussianBlur(30)))
        im = push_crop(im, 1.0 + 0.04 * ease(t / self.d))
        footer(im, self.src)
        return im


# ----------------------------------------------------------------------------- unfolding nautical chart
def persp_coeffs(dst, src):
    """PIL PERSPECTIVE coefficients mapping output (dst quad) back to input (src quad)."""
    A, B = [], []
    for (x, y), (u, v) in zip(dst, src):
        A.append([x, y, 1, 0, 0, 0, -u * x, -u * y]); B.append(u)
        A.append([0, 0, 0, x, y, 1, -v * x, -v * y]); B.append(v)
    return np.linalg.solve(np.array(A, float), np.array(B, float)).tolist()


def warp(tex, quad):
    """paste-ready full-frame RGBA of `tex` warped onto the screen quad (tl, tr, br, bl)."""
    w, h = tex.size
    co = persp_coeffs(quad, [(0, 0), (w, 0), (w, h), (0, h)])
    return tex.transform((W, H), Image.PERSPECTIVE, co, Image.BILINEAR)


class Unfold(Kind):
    def __init__(self, scene, spec):
        super().__init__(scene, spec)
        p = self.p
        self.n = max(int(p.get("panels", 3)), 2)
        self.t0, self.dur = float(p.get("at", 0.0)), float(p.get("dur", 1.4))
        self.SW, self.SH = 1500, 844
        self.x0, self.y0 = (W - self.SW) / 2, 70
        self.pw = self.SW / self.n
        self.seg = self.dur / (self.n - 1)
        self.sheet = self._sheet()
        self.panels = [self.sheet.crop((int(i * self.pw), 0, int((i + 1) * self.pw), self.SH)) for i in range(self.n)]
        self.back = self._back()
        for i in range(1, self.n):
            self.ev(self.t0 + self.seg * i - 0.05, "m_thud")
        self.t_ink = self.t0 + self.dur + 0.05
        if p.get("lanes", True):
            self.ev(self.t_ink, "m_draw")
        from .maps import Scene
        S = Scene({"view": {"lat": float(p.get("lat", 26.6)), "lon": float(p.get("lon", 55.2)), "span": float(p.get("span", 9))}},
                  scene.prof, 1.0, None, 0)
        cx, cy, z, sx, sy = S.camera(0.0)
        from .maps import merc
        kx, ky = self.SW / W, self.SH / H

        def to_sheet(lane):
            from .maps import smooth, wpts
            wp = smooth(wpts(lane), 10)
            return np.column_stack([((wp[:, 0] - cx) * z + sx) * kx, ((wp[:, 1] - cy) * z + sy) * ky])
        self.lanes = [to_sheet(OUT_LANE), to_sheet(IN_LANE)]

    def _sheet(self):
        key = ("unfold", self.p.get("lat"), self.p.get("lon"), self.p.get("span"))
        if key in _C:
            return _C[key]
        from .maps import Scene
        S = Scene({"view": {"lat": float(self.p.get("lat", 26.6)), "lon": float(self.p.get("lon", 55.2)),
                            "span": float(self.p.get("span", 9))}}, self.S.prof, 1.0, None, 0)
        m = S.frame(0.0).convert("RGBA").resize((self.SW, self.SH), Image.LANCZOS)
        d = ImageDraw.Draw(m)
        d.rectangle((0, 0, self.SW - 1, self.SH - 1), outline=(226, 214, 180, 255), width=14)          # chart margin
        d.rectangle((14, 14, self.SW - 15, self.SH - 15), outline=(30, 34, 40, 255), width=2)
        for x in range(30, self.SW - 20, 25):                                                          # graduated border
            L = 10 if (x // 25) % 4 == 0 else 5
            d.line((x, 0, x, L), fill=(30, 34, 40, 255), width=2)
            d.line((x, self.SH - 1 - L, x, self.SH - 1), fill=(30, 34, 40, 255), width=2)
        for y in range(30, self.SH - 20, 25):
            L = 10 if (y // 25) % 4 == 0 else 5
            d.line((0, y, L, y), fill=(30, 34, 40, 255), width=2)
            d.line((self.SW - 1 - L, y, self.SW - 1, y), fill=(30, 34, 40, 255), width=2)
        _C[key] = m
        return m

    def _back(self):
        b = Image.new("RGBA", (int(self.pw), self.SH), (206, 196, 166, 255))
        d = ImageDraw.Draw(b)
        for x in range(0, int(self.pw), 40):
            d.line((x, 0, x, self.SH), fill=(186, 176, 146, 255), width=1)
        for y in range(0, self.SH, 40):
            d.line((0, y, self.pw, y), fill=(186, 176, 146, 255), width=1)
        d.rectangle((40, self.SH - 150, self.pw - 40, self.SH - 60), outline=(120, 110, 86, 255), width=3)
        for i in range(3):
            d.line((60, self.SH - 130 + i * 22, self.pw - 60 - i * 70, self.SH - 130 + i * 22), fill=(120, 110, 86, 255), width=5)
        return b

    def panel_quad(self, i, phi):
        """panel i hinged at its left edge, opened by angle phi (0 = flat, pi = folded back over panel i-1)."""
        hx = self.x0 + i * self.pw
        x2 = hx + self.pw * math.cos(phi)
        lift = 0.10 * math.sin(phi)                                          # far edge comes toward camera
        y0, y1 = self.y0 - self.SH * lift / 2, self.y0 + self.SH * (1 + lift / 2)
        return [(hx, self.y0), (x2, y0), (x2, y1), (hx, self.y0 + self.SH)]

    def frame(self, t):
        im = backdrop().copy()
        desk = Image.new("RGBA", (W, H), (0, 0, 0, 120))
        im.alpha_composite(desk)
        opened = [0.0] * self.n                                              # angle per panel (0 = flat)
        for i in range(1, self.n):
            k = ease((t - self.t0 - self.seg * (i - 1)) / self.seg)
            opened[i] = math.pi * (1 - k)
        flat_n = 1 + sum(1 for i in range(1, self.n) if opened[i] < 1e-3)
        ext = self.pw * flat_n + (self.pw * max(math.cos(opened[flat_n]), 0) if flat_n < self.n else 0)
        self.x0 = (W - ext) / 2                                              # the visible sheet stays centred while it opens
        sh = Image.new("RGBA", (W, H), (0, 0, 0, 0))                          # sheet shadow on the desk
        right = self.x0 + self.pw * flat_n
        ImageDraw.Draw(sh).rectangle((self.x0 + 18, self.y0 + 26, right + 22, self.y0 + self.SH + 30), fill=(0, 0, 0, 170))
        im.alpha_composite(sh.filter(ImageFilter.GaussianBlur(18)))
        for i in range(flat_n):
            im.alpha_composite(self.panels[i], (int(self.x0 + i * self.pw), int(self.y0)))
            if i:                                                            # crease shade at the fold
                cr = Image.new("RGBA", (40, self.SH), (0, 0, 0, 0))
                cd = ImageDraw.Draw(cr)
                for j in range(40):
                    cd.line((j, 0, j, self.SH), fill=(0, 0, 0, int(70 * (1 - j / 40) ** 2)))
                im.alpha_composite(cr, (int(self.x0 + i * self.pw), int(self.y0)))
        if flat_n < self.n:                                                  # the panel turning now
            i = flat_n
            phi = opened[i]
            front = math.cos(phi) > 0
            tex = self.panels[i] if front else self.back.transpose(Image.FLIP_LEFT_RIGHT)
            shade = 0.5 + 0.5 * abs(math.cos(phi))
            if shade < 0.999:
                tex = Image.blend(Image.new("RGBA", tex.size, (0, 0, 0, 255)), tex, shade)
                tex.putalpha(255)
            q = self.panel_quad(i, phi)
            if abs(q[1][0] - q[0][0]) > 2:
                cs = Image.new("RGBA", (W, H), (0, 0, 0, 0))                  # cast shadow under the lifted panel
                ImageDraw.Draw(cs).polygon([(x + 30 * math.sin(phi), y + 30) for x, y in q], fill=(0, 0, 0, int(110 * math.sin(phi) + 40)))
                im.alpha_composite(cs.filter(ImageFilter.GaussianBlur(16)))
                im.alpha_composite(warp(tex, q))
        if t >= self.t_ink:                                                   # inks after the sheet lies flat
            ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            od = ImageDraw.Draw(ov)
            from .maps import cum_len, upto
            if self.p.get("lanes", True):
                for li, ln in enumerate(self.lanes):
                    k = ease((t - self.t_ink - 0.25 * li) / 0.9)
                    if k <= 0:
                        continue
                    pl = ln + [self.x0, self.y0]
                    pts = upto(pl, cum_len(pl), k)
                    if len(pts) > 1:
                        cc = GOLD if li == 0 else CYAN
                        od.line(pts, fill=(10, 12, 16, 200), width=11, joint="curve")
                        od.line(pts, fill=cc + (255,), width=6, joint="curve")
                        x, y = pts[-1]
                        od.ellipse((x - 9, y - 9, x + 9, y + 9), fill=cc + (255,), outline=(10, 12, 16, 255), width=2)
            if self.p.get("rose", True):
                self.rose(od, t - self.t_ink)
            im.alpha_composite(ov)
        ko = ease((t - self.t0) / max(self.dur, 0.1))                       # starts close on the folded sheet, pulls out as it opens,
        im = push_crop(im, 1.45 - 0.45 * ko + 0.07 * ease((t - self.t_ink) / max(self.d - self.t_ink, 0.1)))   # then a slow push-in
        footer(im, self.src)
        return im

    def rose(self, d, el):
        """compass rose bottom-left of the sheet: ring draws round, then the 8 points pop out, slight spin settles."""
        k = ease(el / 0.6)
        if k <= 0:
            return
        cx, cy, R = self.x0 + 150, self.y0 + self.SH - 150, 95
        d.arc((cx - R, cy - R, cx + R, cy + R), -90, -90 + 360 * k, fill=(226, 214, 180, 255), width=4)
        d.arc((cx - R + 12, cy - R + 12, cx + R - 12, cy + R - 12), -90, -90 + 360 * k, fill=(226, 214, 180, 160), width=2)
        pk = out_back((el - 0.3) / 0.5)
        if pk <= 0:
            return
        spin = (1 - min(pk, 1)) * 0.8
        for j in range(8):
            a = -math.pi / 2 + j * math.pi / 4 + spin
            L = (R - 6 if j % 2 == 0 else R * 0.6) * pk
            wv = 15 if j % 2 == 0 else 10
            tip = (cx + L * math.cos(a), cy + L * math.sin(a))
            l_ = (cx + wv * math.cos(a - math.pi / 2), cy + wv * math.sin(a - math.pi / 2))
            r_ = (cx + wv * math.cos(a + math.pi / 2), cy + wv * math.sin(a + math.pi / 2))
            d.polygon([tip, l_, (cx, cy)], fill=(GOLD if j == 0 else (226, 214, 180)) + (255,))
            d.polygon([tip, r_, (cx, cy)], fill=(120, 96, 30, 255) if j == 0 else (150, 140, 116, 255))
        d.ellipse((cx - 7, cy - 7, cx + 7, cy + 7), fill=(30, 34, 40, 255))
