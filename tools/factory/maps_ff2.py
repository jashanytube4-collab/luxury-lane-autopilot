"""Full-frame kinds batch 4 for the maps engine (Frontline Atlas hormuz v4 FULL, 2026-12-15, Opus director).
Same look as maps_ff (navy sea + noise, land (44,46,48), gold/cyan/teal/red accents, Montserrat labels, Anton numbers); every
kind moves from frame one and emits SFX events through the Scene.

  road:  {at, morph_at, vehicles, median, start: road|sea}  top-down two-way highway at night, trucks both ways, gold median; at
         morph_at the asphalt ripples into the navy sea (left -> right wipe), the median becomes a red hatched buffer band, trucks
         become tankers that keep moving. start: sea = already water (recap).
         offices: true lines both verges with office blocks (lit window rows); empty_at: from then on their windows go dark
         floor by floor, building after building (Barrel Brief lockdown, 2026-12-17).
  donut: {n, hi, at, build, peel_at, icon: barrel, gap}  ring of n small barrels turning slowly; at peel_at `hi` of them light gold,
         peel out of the ring and run single file through a narrow two-wall gap on the right (the strait); the rest go grey.
  split: {mode, left, right, max, unit, at, dur}  two panels, gold divider.  mode tanks: tall glass tanks, left filled by a stream
         of tankers pouring in, right by two thin dripping pipes, levels = value / max, counters ride the levels, then a dashed
         line carries the left level across to show the shortfall.  mode live_vs_price: left a mini strait map with tankers still
         moving, right a price line that leaps at right.jump_at (red marker, no numbers).
  pipe:  {from, to, km, pumps, at, dur, terrain: desert}  side cross-section through the desert: dune parallax, a cut-away pipe with
         gold oil pulses, pump stations that thump as a pulse passes, km ruler 0 -> km, end names; the camera rides along the pipe.
"""
import math

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from .maps_ff import stage_pool
from .maps_ff import CYAN, GOLD, GREY, H, IN_LANE, LAND, OUT_LANE, W, Kind, _C, backdrop, barrel_tile, footer, lane_pts, \
    lonlat_polys, push_crop, view_xy, vlcc_tile
from .tech import ease, mix, out_back, prog

RED = (214, 64, 52)
TEAL = (40, 170, 160)
WHITE = (236, 238, 242)
COLS = {"gold": GOLD, "cyan": CYAN, "teal": TEAL, "red": RED, "grey": GREY}
KINDS2 = ("road", "donut", "split", "pipe")


def make(scene, k):
    return {"road": Road, "donut": Donut, "split": Split, "pipe": Pipe}[k](scene, scene.sc[k])


def _col(c, default=GOLD):
    if isinstance(c, (list, tuple)):
        return tuple(int(v) for v in c[:3])
    return COLS.get(str(c or "").lower(), default)


def _layer():
    return Image.new("RGBA", (W, H), (0, 0, 0, 0))


def _fonts():
    from .maps import ANTON, MONT
    from .tech import font
    return font, ANTON, MONT


# ----------------------------------------------------------------------------- road (highway -> sea lanes)
def truck_tile(L=176, B=50):
    """top-down articulated truck heading +x: white box trailer with ribs, gold cab, dark windscreen (2x supersampled)."""
    S = 2
    tile = Image.new("RGBA", ((L + 16) * S, (B + 16) * S), (0, 0, 0, 0))
    d = ImageDraw.Draw(tile)
    o = 8 * S

    def P(x, y):
        return (o + x * S, o + (y + B / 2) * S)
    d.rounded_rectangle([P(0, -B / 2), P(L - 46, B / 2)], radius=4 * S, fill=(214, 218, 224, 255), outline=(16, 18, 22, 255), width=2 * S)
    for x in range(14, L - 54, 15):
        d.line([P(x, -B / 2 + 5), P(x, B / 2 - 5)], fill=(168, 174, 184, 255), width=S)
    d.rectangle([P(L - 46, -6), P(L - 40, 6)], fill=(40, 44, 50, 255))
    d.rounded_rectangle([P(L - 40, -B / 2 + 3), P(L, B / 2 - 3)], radius=9 * S, fill=GOLD + (255,), outline=(16, 18, 22, 255), width=2 * S)
    d.rounded_rectangle([P(L - 15, -B / 2 + 8), P(L - 6, B / 2 - 8)], radius=3 * S, fill=(26, 36, 48, 255))
    return tile.resize((L + 16, B + 16), Image.LANCZOS)


def beam_tile(L=230, B=50):
    """headlight cone ahead of a vehicle heading +x (blurred once)."""
    tile = Image.new("RGBA", (L + 40, B + 120), (0, 0, 0, 0))
    d = ImageDraw.Draw(tile)
    cy = (B + 120) / 2
    d.polygon([(20, cy - 12), (L, cy - 55), (L, cy + 55), (20, cy + 12)], fill=(255, 236, 190, 70))
    return tile.filter(ImageFilter.GaussianBlur(12))


def shadow_tile(L, B, r=12):
    t = Image.new("RGBA", (L + 60, B + 60), (0, 0, 0, 0))
    ImageDraw.Draw(t).rounded_rectangle((30, 30, L + 30, B + 30), 10, fill=(0, 0, 0, 150))
    return t.filter(ImageFilter.GaussianBlur(r))


class Road(Kind):
    TOP, BOT = 205, 875                 # road / channel edges (screen y)
    LANES = (300, 435, 645, 780)        # two lanes each way: top (north, Iran side) pair drives left = inbound (cyan),
    #                                     bottom (south, Oman side) pair drives right = outbound (gold), as in the Hormuz TSS

    def __init__(self, scene, spec):
        super().__init__(scene, spec)
        p = self.p
        self.t0 = float(p.get("at", 0.0))
        self.sea_start = str(p.get("start", "road")).lower() == "sea"
        self.m0 = -9.0 if self.sea_start else float(p.get("morph_at", 1.7))
        self.m1 = self.m0 + 0.9
        self.median = bool(p.get("median", True))
        self.offices = bool(p.get("offices", False))
        self.empty_at = float(p.get("empty_at", 99.0))
        self.cam_v = 150.0
        n = max(int(p.get("vehicles", 8)), 2)
        rng = np.random.default_rng(7)
        self.veh = []
        span = W + 600
        per_lane = [sum(1 for j in range(n) if j % 4 == li) for li in range(4)]
        for i in range(n):
            li = i % 4
            v = -(330 + 60 * (li % 2)) if li < 2 else (300 + 60 * (li % 2))      # one speed per lane: never overlap
            x0 = (i // 4) * span / max(per_lane[li], 1) + li * 330 + rng.random() * 80
            self.veh.append((li, x0, v))
        self.truck = truck_tile()
        self.truck_l = self.truck.transpose(Image.FLIP_LEFT_RIGHT)
        self.ship = vlcc_tile(250, 50)
        self.ship_l = self.ship.transpose(Image.FLIP_LEFT_RIGHT)
        self.beam = beam_tile()
        self.beam_l = self.beam.transpose(Image.FLIP_LEFT_RIGHT)
        self.sh = shadow_tile(250, 50)
        self.X = np.arange(W, dtype=np.float32)[None, :]
        self.Y = np.arange(H, dtype=np.float32)[:, None]
        self.asphalt, self.sea, self.verge = self._bases()
        self.ev(0.05, "m_pan")
        if self.sea_start:
            self.ev(0.45, "m_ping")
        else:
            self.ev(self.m0, "m_draw")
            self.ev(self.m1, "m_ping")

    def _bases(self):
        if "road_bases" in _C:
            return _C["road_bases"]
        from .maps import data
        nz = data()["noise"]
        grain = (nz - 0.5)[:, :, None]
        asp = np.array((30, 34, 40), np.float32)[None, None, :] + grain * 22
        sea = np.asarray(backdrop().convert("RGB"), np.float32) * 1.15 + np.array((0, 6, 10), np.float32)
        land = np.array(LAND, np.float32)[None, None, :] + grain * 14
        out = (Image.fromarray(np.clip(asp, 0, 255).astype(np.uint8)).convert("RGBA"),
               Image.fromarray(np.clip(sea, 0, 255).astype(np.uint8)).convert("RGBA"),
               Image.fromarray(np.clip(land, 0, 255).astype(np.uint8)).convert("RGBA"))
        _C["road_bases"] = out
        return out

    def front(self, t):
        """wipe front x (screen) of the asphalt -> sea morph; -inf = all road, +inf = all sea."""
        if t < self.m0:
            return -1e9
        if t >= self.m1:
            return 1e9
        return -120 + (W + 240) * ease((t - self.m0) / (self.m1 - self.m0))

    def tau(self, t):
        """vehicle clock: ships move at 55 % of truck speed after the morph (integrated, so positions stay continuous)."""
        if t <= self.m0:
            return t
        ts = np.linspace(self.m0, t, 40) if not self.sea_start else np.linspace(0, t, 40)
        f = 1 - 0.45 * np.clip((ts - self.m0) / 0.9, 0, 1) if not self.sea_start else np.full_like(ts, 0.55)
        base = self.m0 if not self.sea_start else 0.0
        return base + float(np.trapz(f, ts))

    def _road_layer(self, t, off):
        im = self.asphalt.copy()
        d = ImageDraw.Draw(im)
        d.line((0, self.TOP + 10, W, self.TOP + 10), fill=WHITE + (255,), width=6)
        d.line((0, self.BOT - 10, W, self.BOT - 10), fill=WHITE + (255,), width=6)
        for y in (367, 712):                                        # lane dashes scroll with the camera
            x = -(off % 140)
            while x < W:
                d.line((x, y, x + 70, y), fill=(220, 222, 226, 255), width=6)
                x += 140
        if self.median:
            d.rectangle((0, 522, W, 558), fill=(40, 40, 38, 255))
            d.line((0, 528, W, 528), fill=GOLD + (255,), width=6)
            d.line((0, 552, W, 552), fill=GOLD + (255,), width=6)
        for li, y in enumerate(self.LANES):                         # painted direction chevrons
            sgn = -1 if li < 2 else 1
            x = -(off % 520) + 160
            while x < W + 40:
                pts = [(x - 18 * sgn, y - 20), (x + 12 * sgn, y), (x - 18 * sgn, y + 20)]
                d.line(pts, fill=(150, 154, 160, 255), width=6)
                x += 520
        return im

    def _sea_layer(self, t, off):
        im = self.sea.copy()
        lay = _layer()
        d = ImageDraw.Draw(lay)
        rng = np.random.default_rng(3)
        for cx_, cy_, cb in rng.random((70, 3)):                    # white-caps drift with the camera
            x = (cx_ * W * 1.4 - off) % (W + 200) - 100
            y = self.TOP + 30 + cy_ * (self.BOT - self.TOP - 60)
            d.line((x, y, x + 22 + 26 * cb, y), fill=(150, 190, 210, int(30 + 50 * cb)), width=2)
        for li, y in enumerate(self.LANES):                         # lane chevrons: gold = out, cyan = in
            sgn = -1 if li < 2 else 1
            c = CYAN if li < 2 else GOLD
            x = -(off % 400) + 120
            while x < W + 40:
                d.line([(x - 16 * sgn, y - 18), (x + 10 * sgn, y), (x - 16 * sgn, y + 18)], fill=c + (120,), width=5)
                x += 400
        if self.median:                                             # red hatched separation band
            grow = prog(t, self.m1 - 0.2, self.m1 + 0.4) if not self.sea_start else 1.0
            pulse = 0.5 + 0.5 * math.sin(t * 5)
            hh = 22 + 26 * grow
            d.rectangle((0, 540 - hh, W, 540 + hh), fill=RED + (int(70 + 30 * pulse),))
            x = -(off % 44) - 60
            while x < W + 60:
                d.line((x, 540 + hh, x + 2 * hh, 540 - hh), fill=RED + (200,), width=4)
                x += 44
            d.line((0, 540 - hh, W, 540 - hh), fill=RED + (230,), width=3)
            d.line((0, 540 + hh, W, 540 + hh), fill=RED + (230,), width=3)
        im.alpha_composite(lay)
        return im

    def _verges(self, im, t, off, fx):
        lay = _layer()
        d = ImageDraw.Draw(lay)
        rng = np.random.default_rng(21)
        for cx_, cy_, cb in rng.random((150, 3)):                    # town lights on the coasts (only where it is sea)
            x = (cx_ * W * 1.5 - off) % (W + 100) - 50
            y = 30 + cy_ * (self.TOP - 60) if cb < 0.5 else self.BOT + 30 + cy_ * (H - self.BOT - 60)
            if x < fx:
                r = 2 + 2 * cb
                d.ellipse((x - r, y - r, x + r, y + r), fill=(255, 214, 140, int(110 + 120 * cb)))
        if self.offices and fx < 1e8:
            self._offices(d, t, off)
        x = -(off % 380) + 60                                       # street lamps (only where it is still road)
        while x < W + 80:
            if x > fx:
                for y, yl in ((self.TOP - 26, self.TOP + 40), (self.BOT + 26, self.BOT - 40)):
                    d.ellipse((x - 120, yl - 70, x + 120, yl + 70), fill=(255, 210, 140, 36))
                    d.line((x, y, x, yl - (10 if y < yl else -10)), fill=(120, 124, 130, 255), width=5)
                    d.ellipse((x - 9, y - 9, x + 9, y + 9), fill=(255, 226, 170, 255))
            x += 380
        im.alpha_composite(lay)
        if fx > -1e8:
            from .maps import pill
            a = 1.0 if fx > 1e8 else prog(t, self.m0 + 0.3, self.m1 + 0.2)
            if a > 0:
                pill(im, (W // 2, self.TOP - 70), "IRAN", 30, anchor="m", alpha=a)
                pill(im, (W // 2, self.BOT + 70), "OMAN", 30, anchor="m", alpha=a)

    def _offices(self, d, t, off):
        """office blocks on both verges; after empty_at their window rows go dark floor by floor."""
        sp = 330
        b0 = int(off // sp) - 1
        for b in range(b0, b0 + W // sp + 3):
            x = b * sp - off + 30
            for side, (y0, y1) in enumerate(((16, self.TOP - 54), (self.BOT + 54, H - 16))):
                bw = 210 + 60 * ((b * 7 + side * 3) % 3) / 2
                d.rectangle((x, y0, x + bw, y1), fill=(62, 66, 74, 255))
                d.rectangle((x, y0, x + bw, y0 + 14), fill=(84, 88, 98, 255))
                rows = 4
                for r in range(rows):
                    fl = r if side == 0 else rows - 1 - r                   # the floor nearest the road goes first
                    dark_t = self.empty_at + 0.18 * fl + 0.22 * ((b + side * 2) % 4)
                    k = prog(t, dark_t, dark_t + 0.12)
                    yy = y0 + 26 + r * (y1 - y0 - 34) / rows
                    for c in range(int(bw // 30)):
                        lit = (b * 13 + r * 5 + c * 3 + side) % 9 != 0
                        col = mix((255, 214, 140), (38, 42, 50), k) if lit else (38, 42, 50)
                        d.rectangle((x + 12 + c * 30, yy, x + 30 + c * 30, yy + 18), fill=col + (255,))

    def frame(self, t):
        off = self.cam_v * t
        fx = self.front(t)
        if fx < -1e8:
            body = self._road_layer(t, off)
        elif fx > 1e8:
            body = self._sea_layer(t, off)
        else:
            body = self._road_layer(t, off)
            sea = self._sea_layer(t, off)
            edge = fx + 22 * np.sin(self.Y / 37.0 + t * 9) + 10 * np.sin(self.Y / 11.0 - t * 13)
            m = (self.X < edge).astype(np.uint8) * 255
            body.paste(sea, (0, 0), Image.fromarray(m, "L"))
        im = self.verge.copy()
        self._verges(im, t, off, fx)
        band = Image.new("L", (W, H), 0)
        ImageDraw.Draw(band).rectangle((0, self.TOP, W, self.BOT), fill=255)
        im.paste(body, (0, 0), band)
        d = ImageDraw.Draw(im)
        if fx > -1e8:                                               # gold coastline where it is already sea
            xe = W if fx > 1e8 else max(min(fx, W), 0)
            if xe > 0:
                for y0, ph, fr in ((self.TOP, 1.3, 140), (self.BOT, 0.4, 160)):  # noqa: B007
                    pts = [(x, y0 + 5 * math.sin(x / fr + ph + t * 2)) for x in range(0, int(xe) + 20, 20)]
                    if len(pts) > 1:
                        d.line(pts, fill=GOLD + (255,), width=4)
        if -1e8 < fx < 1e8:                                         # glowing ripple front
            gl = _layer()
            gd = ImageDraw.Draw(gl)
            ys = np.arange(self.TOP - 30, self.BOT + 30, 8, dtype=np.float32)
            xs = fx + 22 * np.sin(ys / 37.0 + t * 9) + 10 * np.sin(ys / 11.0 - t * 13)
            gd.line(list(zip(xs.tolist(), ys.tolist())), fill=CYAN + (230,), width=8)
            im.alpha_composite(gl.filter(ImageFilter.GaussianBlur(9)))
            im.alpha_composite(gl)
        tau = self.tau(t)
        night = 1.0 if fx < 1e8 else 0.0
        for li, x0, v in self.veh:
            span = W + 600
            x = (x0 + v * tau) % span - 300
            y = self.LANES[li]
            right = v > 0
            mk = 1.0 if fx > 1e8 else 0.0
            if -1e8 < fx < 1e8:
                mk = float(np.clip(((fx - x) / 80 + 0.5), 0, 1))
            if mk < 1 and night:
                bt = self.beam if right else self.beam_l
                bx = x + 70 if right else x - 70 - bt.width
                im.alpha_composite(bt, (int(bx), int(y - bt.height / 2)))
            im.alpha_composite(self.sh, (int(x - self.sh.width / 2), int(y - self.sh.height / 2 + 10)))
            tr = self.truck if right else self.truck_l
            sp = self.ship if right else self.ship_l
            if mk <= 0:
                im.alpha_composite(tr, (int(x - tr.width / 2), int(y - tr.height / 2)))
            elif mk >= 1:
                im.alpha_composite(sp, (int(x - sp.width / 2), int(y - sp.height / 2)))
            else:
                a = tr.copy()
                a.putalpha(a.getchannel("A").point(lambda q, k=1 - mk: int(q * k)))
                b = sp.copy()
                b.putalpha(b.getchannel("A").point(lambda q, k=mk: int(q * k)))
                im.alpha_composite(a, (int(x - tr.width / 2), int(y - tr.height / 2)))
                im.alpha_composite(b, (int(x - sp.width / 2), int(y - sp.height / 2)))
        im = push_crop(im, 1.0 + 0.035 * ease(t / self.d))
        footer(im, self.src)
        return im


# ----------------------------------------------------------------------------- donut (ring of world barrels, a share peels off)
class Donut(Kind):
    def __init__(self, scene, spec):
        super().__init__(scene, spec)
        p = self.p
        self.n, self.hi = max(int(p.get("n", 100)), 4), int(p.get("hi", 20))
        self.t0, self.build = float(p.get("at", 0.05)), float(p.get("build", 1.0))
        self.peel = float(p.get("peel_at", 1.5))
        self.gap = bool(p.get("gap", True))
        self.c, self.R = (790.0, 540.0), 365.0
        self.rot = 0.16                                             # rad / s
        self.a0 = -self.rot * self.peel - 2 * math.pi * (self.hi - 1) / 2 / self.n
        bw, bh = 24, 34
        self.bw, self.bh = bw, bh
        self.base = barrel_tile(bw, bh, (150, 128, 70), (92, 76, 34), 0.6)
        self.gold = barrel_tile(bw, bh, (214, 166, 34), (120, 86, 10), 1.0)
        self.grey = barrel_tile(bw, bh, (84, 88, 96), (52, 54, 58), 0.3)
        self.entry = (1430.0, 540.0)
        self.v = 640.0
        self.go = {}
        order = sorted(range(self.hi), key=lambda i: -math.cos(self.ang(i, self.peel)))
        for r, i in enumerate(order):
            self.go[i] = self.peel + 0.4 + 0.06 * r
        self.paths = {}
        # stage light: soft teal-navy pool behind the ring so the shot is not crushed dark by the channel grade
        # (2026-12-15 full v4: m008_1 graded YAVG 19.8 < shot_ok's 22)
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
        r2 = ((xx - self.c[0]) / 760.0) ** 2 + ((yy - self.c[1]) / 560.0) ** 2
        a = np.exp(-1.6 * r2)
        st = np.zeros((H, W, 4), np.uint8)
        st[..., 0], st[..., 1], st[..., 2] = 46, 92, 118
        st[..., 3] = np.clip(a * 150, 0, 255).astype(np.uint8)
        self.stage = Image.fromarray(st, "RGBA")
        self.ev(self.t0, "m_draw")
        self.ev(self.peel, "m_ping")
        self.ev(self.peel + 0.4, "m_pan")
        first = min(self.go.values()) if self.go else 9
        self.ev(first + 0.45, "m_thud")

    def ang(self, i, t):
        return self.a0 + 2 * math.pi * i / self.n + self.rot * t

    def pos(self, i, t):
        a = self.ang(i, t)
        return self.c[0] + self.R * math.cos(a), self.c[1] + self.R * math.sin(a)

    def path(self, i):
        if i not in self.paths:
            from .maps import cum_len
            x0, y0 = self.pos(i, self.go[i])
            ex, ey = self.entry
            cx_, cy_ = (x0 + ex) / 2 + 160, (y0 + ey) / 2
            u = np.linspace(0, 1, 32)[:, None]
            bez = (1 - u) ** 2 * np.array([x0, y0]) + 2 * (1 - u) * u * np.array([cx_, cy_]) + u ** 2 * np.array([ex, ey])
            pl = np.vstack([bez, [[W + 400, ey]]])
            self.paths[i] = (pl, cum_len(pl))
        return self.paths[i]

    def frame(self, t):
        from .maps_ff import Share
        im = backdrop().copy()
        im.alpha_composite(self.stage)
        im.alpha_composite(push_crop(Share.world(None), 1.02 + 0.04 * ease(t / self.d)))
        lit = prog(t, self.peel, self.peel + 0.35)
        if self.gap:                                                # the strait: two walls with a narrow gap on the right
            gl = _layer()
            gd = ImageDraw.Draw(gl)
            gx0, gx1, g0, g1 = 1540, 1690, 497, 583
            gd.rectangle((gx0, -10, gx1, g0), fill=LAND + (255,))
            gd.rectangle((gx0, g1, gx1, H + 10), fill=LAND + (255,))
            gd.line((gx0, g0, gx1, g0), fill=GOLD + (255,), width=5)
            gd.line((gx0, g1, gx1, g1), fill=GOLD + (255,), width=5)
            gd.line((gx0, -10, gx0, g0), fill=GOLD + (150,), width=3)
            gd.line((gx0, g1, gx0, H + 10), fill=GOLD + (150,), width=3)
            gk = 0.4 + 0.6 * lit
            glow = _layer()
            ImageDraw.Draw(glow).rectangle((gx0 - 40, g0 + 6, gx1 + 60, g1 - 6), fill=CYAN + (int(90 * gk),))
            im.alpha_composite(glow.filter(ImageFilter.GaussianBlur(16)))
            im.alpha_composite(gl)
        glow = _layer()                                             # gold glow behind the lit arc
        if lit > 0:
            gd = ImageDraw.Draw(glow)
            for i in range(self.hi):
                if t >= self.go.get(i, 99):
                    continue
                x, y = self.pos(i, t)
                gd.ellipse((x - 26, y - 30, x + 26, y + 30), fill=GOLD + (int(120 * lit),))
            im.alpha_composite(glow.filter(ImageFilter.GaussianBlur(14)))
        for i in range(self.n):
            t_in = self.t0 - 0.3 + self.build * i / self.n               # ring already forming on frame one
            el = t - t_in
            if el < 0:
                continue
            k = out_back(el / 0.3)
            is_hi = i < self.hi
            if is_hi and t >= self.go[i]:
                pl, cl = self.path(i)
                dt = t - self.go[i]
                s_ = self.v * (dt * dt / 0.4 if dt < 0.2 else dt - 0.1)
                if s_ >= cl[-1]:
                    continue
                kk = int(min(max(np.searchsorted(cl, s_), 1), len(pl) - 1))
                u = (s_ - cl[kk - 1]) / max(cl[kk] - cl[kk - 1], 1e-6)
                x, y = (pl[kk - 1] + (pl[kk] - pl[kk - 1]) * u).tolist()
                tile = self.gold
                tilt = 0.0
            else:
                x, y = self.pos(i, t)
                r = self.R * (0.55 + 0.45 * min(k, 1.1))
                a = self.ang(i, t)
                x, y = self.c[0] + r * math.cos(a), self.c[1] + r * math.sin(a)
                tile = self.base if lit <= 0 else Image.blend(self.base, self.gold if is_hi else self.grey, lit)
                tilt = 0.0
            if k < 1:
                sz = max(int(self.bw * k), 2), max(int(self.bh * k), 2)
                tile = tile.resize(sz, Image.BILINEAR)
            im.alpha_composite(tile, (int(x - tile.width / 2), int(y - tile.height / 2)))
        im = push_crop(im, 1.0 + 0.05 * ease(t / self.d))
        footer(im, self.src)
        return im


# ----------------------------------------------------------------------------- split (two panels)
class Split(Kind):
    def __init__(self, scene, spec):
        super().__init__(scene, spec)
        p = self.p
        self.mode = str(p.get("mode", "tanks"))
        self.t0, self.dur = float(p.get("at", 0.0)), float(p.get("dur", self.d * 0.8))
        self.L, self.R = dict(p.get("left") or {}), dict(p.get("right") or {})
        self.ev(0.05, "m_draw")
        if self.mode == "live_vs_price":
            v = self.S.sc.get("view") or {}
            self.lat, self.lon, self.span = float(v.get("lat", 26.55)), float(v.get("lon", 56.3)), float(v.get("span", 2.4))
            self.jump = float(self.R.get("jump_at", self.t0 + 0.9))
            self.ev(self.jump, "m_thud")
            self.ev(self.jump + 0.5, "m_ping")
            self.f = view_xy(self.lat, self.lon, self.span, 480, 560, 1100)
            self.lanes = [lane_pts(self.f, OUT_LANE), lane_pts(self.f, IN_LANE)]
            rng = np.random.default_rng(5)
            self.jit = rng.normal(0, 1, 400).cumsum()
            self.jit = (self.jit - np.linspace(self.jit[0], self.jit[-1], 400)) * 3.2
        else:
            self.max = float(p.get("max", 20)) or 1.0
            self.unit = str(p.get("unit", "") or "")
            self.lv = min(float(self.L.get("value", 20)) / self.max, 1.0)
            self.rv = min(float(self.R.get("value", 2.6)) / self.max, 1.0)
            self.fill0 = self.t0 + 0.3
            self.ev(self.fill0 + self.dur * 0.55, "m_ping")
            self.ev(self.t0 + self.dur, "m_thud")

    # --- shared
    def divider(self, im, t):
        k = ease(t / 0.45)
        d = ImageDraw.Draw(im)
        h = 420 * k
        d.line((960, 540 - h, 960, 540 + h), fill=GOLD + (255,), width=4)

    # --- tanks
    def tank(self, im, t, cx, frac, col, label, value, source):
        x0, x1, y0, y1 = cx - 150, cx + 150, 250, 850
        lay = _layer()
        d = ImageDraw.Draw(lay)
        d.rounded_rectangle((x0, y0, x1, y1), 34, fill=(30, 46, 60, 120))
        hgt = (y1 - y0 - 16) * frac
        top = y1 - 8 - hgt
        if hgt > 1:
            xs = np.arange(x0 + 8, x1 - 7, 6, dtype=np.float32)
            wave = 5 * np.sin(xs / 26 + t * 7) * min(hgt / 30, 1)
            pts = [(float(x), float(top + w)) for x, w in zip(xs, wave)] + [(x1 - 8, y1 - 8), (x0 + 8, y1 - 8)]
            liq = _layer()
            ld = ImageDraw.Draw(liq)
            ld.polygon(pts, fill=col + (235,))
            for k in range(3):                                       # soft darker depth bands (opaque, no alpha holes)
                yb = top + (y1 - top) * (0.3 + 0.25 * k)
                if yb > top + 14:
                    ld.line((x0 + 10, yb, x1 - 10, yb), fill=mix(col, (0, 0, 0), 0.12) + (235,), width=8)
            m = Image.new("L", (W, H), 0)
            ImageDraw.Draw(m).rounded_rectangle((x0 + 8, y0 + 8, x1 - 8, y1 - 8), 28, fill=255)
            liq.putalpha(Image.fromarray(np.minimum(np.asarray(liq.getchannel("A")), np.asarray(m))))
            lay.alpha_composite(liq)
        im.alpha_composite(lay)
        gl = _layer()                                                # glass: outline, highlight, notches on their own layer
        d = ImageDraw.Draw(gl)
        d.rounded_rectangle((x0, y0, x1, y1), 34, outline=(190, 210, 225, 210), width=5)
        d.rectangle((x0 + 26, y0 + 30, x0 + 40, y1 - 40), fill=(255, 255, 255, 40))
        for k in range(1, 10):                                       # notches every 10 %
            yy = y1 - 8 - (y1 - y0 - 16) * k / 10
            d.line((x1 - (40 if k % 5 == 0 else 24), yy, x1 - 6, yy), fill=(200, 215, 228, 170), width=3)
        im.alpha_composite(gl)
        font, ANTON, MONT = _fonts()
        d = ImageDraw.Draw(im)
        if value is not None and frac > 0.005:                       # counter rides the level
            txt = f"{value:.1f}".rstrip("0").rstrip(".") if value < 10 else f"{value:.0f}"
            ty = max(top - 6, y0 + 50)
            d.text((x1 + 26, ty), txt, font=font(ANTON, 86), fill=col, anchor="lm")
            if self.unit:
                tw = d.textlength(txt, font=font(ANTON, 86))
                d.text((x1 + 34 + tw, ty + 18), self.unit, font=font(MONT, 26), fill=(220, 224, 230), anchor="lm")
        if label:
            from .maps import pill
            pill(im, (cx, 905), str(label).upper(), 34, anchor="m")
        return top

    def pour(self, im, t, cx, top):
        """left source: a column of tankers sails in along the top and tips into a gold pour stream."""
        lay = _layer()
        d = ImageDraw.Draw(lay)
        on = prog(t, self.fill0 - 0.25, self.fill0) * (1 - prog(t, self.fill0 + self.dur * 0.75, self.fill0 + self.dur * 0.95))
        if on > 0:
            sx = cx - 22
            d.rectangle((sx, 205, sx + 44, top), fill=GOLD + (int(220 * on),))
            for k in range(8):                                       # flowing stripes inside the stream
                yy = 205 + ((t * 600 + k * 80) % max(top - 205, 1))
                d.line((sx + 8, yy, sx + 36, yy + 18), fill=(255, 226, 140, int(150 * on)), width=4)
        d.polygon([(cx - 70, 200), (cx + 70, 200), (cx + 26, 236), (cx - 26, 236)], fill=(60, 66, 74, 255), outline=GOLD + (255,))
        im.alpha_composite(lay)
        tile = _C.setdefault("split_tk", vlcc_tile(150, 32))
        for k in range(4):                                           # tankers sail in from the left and tip into the funnel
            ph = (t * 0.9 + k / 4) % 1
            x = -120 + (cx + 120) * ph
            y = 160 + 60 * max(ph - 0.82, 0) / 0.18
            if ph > 0.94 or on <= 0 and ph > 0.8:
                continue
            im.alpha_composite(tile, (int(x - tile.width), int(y - tile.height / 2)))

    def drip(self, im, t, cx, top):
        """right source: two thin pipes from the right edge bend down into the tank; drops fall."""
        lay = _layer()
        d = ImageDraw.Draw(lay)
        for k, px in enumerate((cx - 40, cx + 40)):
            yb = 150 + 30 * k
            d.line((W + 10, yb, px + 16, yb), fill=(150, 160, 172, 255), width=14)
            d.line((px, yb - 7, px, 232), fill=(150, 160, 172, 255), width=14)
            d.line((W + 10, yb, px + 16, yb), fill=CYAN + (255,), width=4)
            for j in range(3):
                ph = (t * 1.6 + j / 3 + k * 0.17) % 1
                yy = 240 + (top - 240) * ph ** 2
                if yy < top - 4:
                    d.ellipse((px - 7, yy - 9, px + 7, yy + 9), fill=CYAN + (230,))
        im.alpha_composite(lay)

    def frame_tanks(self, t):
        im = backdrop().copy()
        self.divider(im, t)
        fk = ease(prog(t, self.fill0, self.fill0 + self.dur * 0.9) ** 0.8)
        lc, rc = _col(self.L.get("color"), GOLD), _col(self.R.get("color"), CYAN)
        lf, rf = self.lv * fk, self.rv * prog(t, self.fill0, self.fill0 + self.dur * 0.55)
        lval = float(self.L.get("value", 20)) * (lf / self.lv if self.lv else 0)
        rval = float(self.R.get("value", 2.6)) * (rf / self.rv if self.rv else 0)
        ltop = self.tank(im, t, 480, lf, lc, self.L.get("label", ""), lval, "strait")
        rtop = self.tank(im, t, 1440, rf, rc, self.R.get("label", ""), rval, "pipes")
        self.pour(im, t, 480, ltop)
        self.drip(im, t, 1440, rtop)
        sk = prog(t, self.t0 + self.dur - 0.1, self.t0 + self.dur + 0.5)
        if sk > 0:                                                    # left level carried across = the shortfall
            from .maps import dash_line
            d = ImageDraw.Draw(im)
            xe = 640 + (1262 - 640) * sk
            dash_line(d, [(640, ltop), (xe, ltop)], GOLD + (255,), 4, 20, 12)
            if sk > 0.8:
                a = int(255 * prog(t, self.t0 + self.dur + 0.35, self.t0 + self.dur + 0.6))
                br = _layer()
                bd = ImageDraw.Draw(br)
                bd.line((1286, ltop, 1262, ltop, 1262, rtop, 1286, rtop), fill=RED + (a,), width=6)
                im.alpha_composite(br)
        im = push_crop(im, 1.0 + 0.03 * ease(t / self.d))
        footer(im, self.src)
        return im

    # --- live vs price
    def _mini_map(self):
        key = f"split_map_{self.lat}_{self.lon}_{self.span}"
        if key in _C:
            return _C[key]
        lay = Image.new("RGBA", (960, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(lay)
        for ring in lonlat_polys(1):
            if abs(ring[:, 0].mean() - self.lon) > 25 or abs(ring[:, 1].mean() - self.lat) > 25:
                continue
            x, y = self.f(ring[:, 1], ring[:, 0])
            if x.max() < 0 or x.min() > 960 or y.max() < 0 or y.min() > H:
                continue
            pts = list(zip(x.tolist(), y.tolist()))
            if len(pts) > 2:
                d.polygon(pts, fill=LAND + (255,))
                d.line(pts + pts[:1], fill=GOLD + (255,), width=3)
        from .maps import dash_line
        for i, ln in enumerate(self.lanes):
            dash_line(d, [tuple(q) for q in ln.tolist()], (GOLD if i == 0 else CYAN) + (160,), 3, 18, 12)
        _C[key] = lay
        return lay

    def frame_live(self, t):
        from .maps import cum_len
        im = backdrop().copy()
        left = backdrop().crop((0, 0, 960, H)).copy()
        left.alpha_composite(self._mini_map())
        for li, ln in enumerate(self.lanes):                         # tankers keep gliding (nothing has stopped)
            cl = cum_len(ln)
            for k in range(3):
                s_ = ((k / 3 + 0.05 * t + 0.13 * li) % 1) * cl[-1]
                kk = int(min(max(np.searchsorted(cl, s_), 1), len(ln) - 1))
                u = (s_ - cl[kk - 1]) / max(cl[kk] - cl[kk - 1], 1e-6)
                q = ln[kk - 1] + (ln[kk] - ln[kk - 1]) * u
                dv = ln[kk] - ln[kk - 1]
                tile, r = self.S._mover_tile("tanker", GOLD if li == 0 else CYAN, math.atan2(dv[1], dv[0]), 1.0, 1.5)
                left.alpha_composite(tile, (int(q[0] - r), int(q[1] - r)))
        im.paste(push_crop_part(left, 1.0 + 0.05 * ease(t / self.d)), (0, 0))
        rp = Image.new("RGBA", (960, H), (6, 12, 18, 255))           # right panel: trading screen
        rp.alpha_composite(stage_pool(480, 520, 640, 560, 175, size=(960, H)))   # stage light (graded YAVG >= 22)
        d = ImageDraw.Draw(rp)
        for x in range(40, 960, 80):
            d.line((x, 140, x, 940), fill=(30, 48, 60, 255), width=1)
        for y in range(140, 941, 80):
            d.line((40, y, 920, y), fill=(30, 48, 60, 255), width=1)
        x0, x1 = 70, 900
        prog_k = 0.35 + 0.65 * min(t / max(self.dur, 0.5), 1.0)
        xe = x0 + (x1 - x0) * prog_k
        jx = x0 + (x1 - x0) * (0.35 + 0.65 * min(self.jump / max(self.dur, 0.5), 1.0))
        xs = np.arange(x0, xe, 6, dtype=np.float32)
        lo, hi = 700.0, 330.0
        step = np.clip((xs - jx) / 26.0, 0, 1)
        ys = lo + (hi - lo) * step + self.jit[np.clip(((xs - x0) / 2.2).astype(int), 0, 399)]
        pts = list(zip(xs.tolist(), ys.tolist()))
        for i in range(0, len(pts) - 6, 7):                           # small candles under the line
            xa, ya = pts[i]
            yb = pts[i + 6][1]
            c = (60, 190, 120) if yb <= ya else RED
            d.rectangle((xa + 10, min(ya, yb) - 4, xa + 26, max(ya, yb) + 4), fill=c + (255,))
        if len(pts) > 1:
            pre = [p for p in pts if p[0] <= jx + 2]
            post = [p for p in pts if p[0] >= jx - 2]
            if len(pre) > 1:
                d.line(pre, fill=CYAN + (255,), width=6, joint="curve")
            if len(post) > 1:
                d.line(post, fill=RED + (255,), width=7, joint="curve")
            hx, hy = pts[-1]
            d.ellipse((hx - 10, hy - 10, hx + 10, hy + 10), fill=(255, 255, 255, 255))
        if t >= self.jump:                                            # red marker ring pulses at the jump
            k = (t - self.jump) % 0.8 / 0.8
            jy = lo + (hi - lo) * 0.5
            r = 18 + 50 * k
            d.ellipse((jx - r, jy - r, jx + r, jy + r), outline=RED + (int(255 * (1 - k)),), width=5)
        live = 0.5 + 0.5 * math.sin(t * 6)
        d.ellipse((60, 90, 82, 112), fill=mix((60, 20, 20), RED, live) + (255,))
        im.paste(rp, (960, 0))
        self.divider(im, t)
        footer(im, self.src)
        return im

    def frame(self, t):
        return self.frame_live(t) if self.mode == "live_vs_price" else self.frame_tanks(t)


def push_crop_part(im, k):
    if k <= 1.0005:
        return im
    w, h = im.size
    cw, ch = int(w / k), int(h / k)
    x0, y0 = (w - cw) // 2, (h - ch) // 2
    return im.crop((x0, y0, x0 + cw, y0 + ch)).resize((w, h), Image.BILINEAR)


# ----------------------------------------------------------------------------- pipe (desert cross-section)
SAND = ((58, 50, 40), (86, 70, 50), (118, 96, 66))


def dunes(x0, x1, base, amp, seed, step=24):
    xs = np.arange(x0 - step, x1 + 2 * step, step, dtype=np.float64)
    y = base - amp * (0.55 * np.sin(xs / 310 + seed) + 0.3 * np.sin(xs / 133 + 2 * seed) + 0.15 * np.sin(xs / 57 + 3 * seed))
    return xs, y


class Pipe(Kind):
    GROUND, PY, PR = 600, 770, 48

    def __init__(self, scene, spec):
        super().__init__(scene, spec)
        p = self.p
        self.t0, self.dur = float(p.get("at", 0.0)), float(p.get("dur", self.d * 0.85))
        self.km = float(p.get("km", 1200))
        self.np_ = max(int(p.get("pumps", 4)), 0)
        self.a, self.b = str(p.get("from", "") or ""), str(p.get("to", "") or "")
        self.Lw = 4300.0
        self.pumps = [self.Lw * (j + 1) / (self.np_ + 1) for j in range(self.np_)]
        self.vp, self.gap = 1700.0, 760.0                           # big oil pulses: speed + spacing (world px)
        fa = p.get("full_at")                                        # Barrel Brief: the line is full - pulses stop, pumps stall
        self.full_at = None if fa is None else float(fa)
        self.ev(0.05, "m_pan")
        if self.full_at is not None:
            self.ev(self.full_at, "m_thud")
        last, n = -9.0, 0
        for ts in np.arange(0.0, self.d if self.full_at is None else min(self.d, self.full_at), 0.02):                      # m_thud when a big pulse passes an on-screen pump
            cam = self.cam(ts)
            for px in self.pumps:
                sx = px - cam
                if 300 < sx < W - 300 and self.near(px, ts) and ts - last > 0.6 and n < 3:
                    self.ev(float(ts), "m_thud")
                    last, n = ts, n + 1
        self.ev(max(self.d - 0.6, 0.1), "m_ping")

    def cam(self, t):
        k = min(max(t / self.d, 0), 1)
        return -300 + (self.Lw - W + 620) * (0.5 * k + 0.5 * ease(k))

    def mt(self, t):
        """motion clock: after full_at the flow decelerates to a stop (~0.3 s)."""
        if self.full_at is None or t <= self.full_at:
            return t
        q = t - self.full_at
        return self.full_at + .3 * (1 - math.exp(-q / .3))

    def near(self, px, t):
        ph = (px - self.vp * t) % self.gap
        return ph < 40 or ph > self.gap - 40

    def frame(self, t):
        font, ANTON, MONT = _fonts()
        cam = self.cam(t)
        im = backdrop().copy()
        d = ImageDraw.Draw(im)
        sky = _layer()                                               # warm horizon glow
        ImageDraw.Draw(sky).rectangle((0, 420, W, 640), fill=(120, 80, 40, 60))
        im.alpha_composite(sky.filter(ImageFilter.GaussianBlur(50)))
        rng = np.random.default_rng(9)
        for sx_, sy_, sb in rng.random((60, 3)):                     # stars, slow parallax
            x = (sx_ * W * 1.5 - cam * 0.05) % W
            d.ellipse((x, sy_ * 360 + 20, x + 2 + 2 * sb, sy_ * 360 + 22 + 2 * sb), fill=(200, 210, 230))
        for par, base, amp, col, seed in ((0.18, 470, 60, SAND[0], 0.7), (0.45, 540, 55, SAND[1], 2.1)):
            xs, ys = dunes(cam * par, cam * par + W, base, amp, seed)
            pts = list(zip((xs - cam * par).tolist(), ys.tolist())) + [(W + 60, H), (-60, H)]
            d.polygon(pts, fill=col)
        xs, ys = dunes(cam, cam + W, self.GROUND, 18, 4.3, 20)       # ground surface + cross-section
        surf = list(zip((xs - cam).tolist(), ys.tolist()))
        d.polygon(surf + [(W + 60, H), (-60, H)], fill=SAND[2])
        d.line(surf, fill=(170, 140, 92), width=4)
        for k, yy in enumerate((660, 700, 850, 900, 960)):           # strata
            pts = [(x - cam, yy + 6 * math.sin((x) / (90 + 20 * k) + k)) for x in xs]
            d.line(pts, fill=mix(SAND[2], (40, 30, 20), 0.25 + 0.06 * k), width=3)
        cut = _layer()                                               # trench cut-away around the pipe
        cd = ImageDraw.Draw(cut)
        cd.rectangle((0, self.PY - self.PR - 22, W, self.PY + self.PR + 22), fill=(30, 26, 22, 200))
        im.alpha_composite(cut)
        e0, e1 = 140 - cam, self.Lw - 300 - cam                      # pipe ends (screen x)
        pa, pb = max(e0, -20), min(e1, W + 20)
        if pb > pa:
            d.rounded_rectangle((pa, self.PY - self.PR, pb, self.PY + self.PR), 18, fill=(96, 102, 112))
            d.rectangle((pa, self.PY - self.PR + 12, pb, self.PY + self.PR - 12), fill=(70, 48, 12))
            d.line((pa, self.PY - self.PR + 4, pb, self.PY - self.PR + 4), fill=(160, 168, 180), width=3)
            for seam in np.arange(math.ceil((cam + pa) / 220) * 220, cam + pb, 220):
                d.line((seam - cam, self.PY - self.PR, seam - cam, self.PY + self.PR), fill=(60, 64, 70), width=4)
            gl = _layer()
            gd = ImageDraw.Draw(gl)
            for j in range(-2, int(self.Lw / 110) + 3):              # small particles + big pulses flowing right
                x = (j * 110 + self.vp * 0.6 * self.mt(t)) % (self.Lw + 110) - cam
                if pa < x < pb:
                    gd.ellipse((x - 10, self.PY - 6, x + 10, self.PY + 6), fill=(230, 180, 60, 200))
            for j in range(-1, int(self.Lw / self.gap) + 3):
                x = (j * self.gap + self.vp * self.mt(t)) % (self.Lw + self.gap) - cam
                if pa - 60 < x < pb + 60:
                    gd.rounded_rectangle((x - 70, self.PY - 26, x + 70, self.PY + 26), 24, fill=GOLD + (255,))
                    gd.rounded_rectangle((x - 40, self.PY - 14, x + 40, self.PY + 2), 10, fill=(255, 232, 150, 255))
            if self.full_at is not None and t > self.full_at:          # packed solid: the whole bore glows gold
                fk = prog(t, self.full_at, self.full_at + .35)
                gd.rectangle((pa, self.PY - self.PR + 12, pb, self.PY + self.PR - 12), fill=GOLD + (int(255 * fk),))
                gd.rectangle((pa, self.PY - 16, pb, self.PY - 2), fill=(255, 232, 150, int(220 * fk)))
            m = Image.new("L", (W, H), 0)
            ImageDraw.Draw(m).rectangle((pa, self.PY - self.PR + 12, pb, self.PY + self.PR - 12), fill=255)
            gl.putalpha(Image.fromarray(np.minimum(np.asarray(gl.getchannel("A")), np.asarray(m))))
            halo = gl.filter(ImageFilter.GaussianBlur(10))
            im.alpha_composite(halo)
            im.alpha_composite(gl)
        for px in self.pumps:                                         # pump stations
            sx = px - cam
            if sx < -200 or sx > W + 200:
                continue
            hit = self.near(px, self.mt(t)) and (self.full_at is None or t < self.full_at)
            s = 1.08 if hit else 1.0
            d.line((sx, self.GROUND - 10, sx, self.PY - self.PR), fill=(96, 102, 112), width=16)
            bw, bh = 120 * s, 80 * s
            d.rectangle((sx - bw / 2, self.GROUND - 18 - bh, sx + bw / 2, self.GROUND - 18), fill=(38, 44, 54), outline=GOLD, width=4)
            d.polygon([(sx - bw / 2 - 10, self.GROUND - 18 - bh), (sx, self.GROUND - 18 - bh - 34 * s),
                       (sx + bw / 2 + 10, self.GROUND - 18 - bh)], fill=(50, 56, 66), outline=GOLD)
            wr = 34 * s                                               # pump wheel on the pipe, turning
            d.ellipse((sx - wr, self.PY - wr, sx + wr, self.PY + wr), fill=(40, 44, 50), outline=GOLD if not hit else (255, 236, 160), width=5)
            for k in range(4):
                a = self.mt(t) * 7 + k * math.pi / 2
                d.line((sx, self.PY, sx + wr * 0.8 * math.cos(a), self.PY + wr * 0.8 * math.sin(a)), fill=GOLD, width=4)
            if hit:
                fl = _layer()
                ImageDraw.Draw(fl).ellipse((sx - 90, self.PY - 90, sx + 90, self.PY + 90), fill=GOLD + (110,))
                im.alpha_composite(fl.filter(ImageFilter.GaussianBlur(24)))
                d = ImageDraw.Draw(im)
        d = ImageDraw.Draw(im)
        sx = 140 - cam                                                # Abqaiq plant (start)
        if sx > -400:
            for j, (ox, w_, h_) in enumerate(((-260, 70, 150), (-170, 50, 210), (-90, 90, 120))):
                d.rectangle((sx + ox, self.GROUND - h_, sx + ox + w_, self.GROUND), fill=(36, 42, 52), outline=GOLD, width=3)
            fx = sx - 150
            fl = 26 + 8 * math.sin(t * 17)
            d.polygon([(fx - 8, self.GROUND - 210), (fx + 2, self.GROUND - 210 - fl), (fx + 12, self.GROUND - 210)], fill=(240, 150, 40))
            d.line((sx, self.GROUND - 10, sx, self.PY - self.PR), fill=(96, 102, 112), width=18)
        ex = self.Lw - 300 - cam                                      # Yanbu terminal + the Red Sea at the far end
        if ex < W + 600:
            sea = [(ex + 80, self.GROUND + 4), (W + 2000, self.GROUND + 4), (W + 2000, 960), (ex + 420, 960), (ex + 80, 700)]
            d.polygon(sea, fill=(16, 44, 62))                         # the Red Sea in section: water over a sloping shelf
            for k in range(5):
                yy = self.GROUND + 40 + k * 60
                d.line((ex + 80 + (yy - self.GROUND) * 0.9, yy, W + 2000, yy), fill=(34, 86, 108), width=2)
            wv = [(x, self.GROUND + 4 + 4 * math.sin(x / 30 + t * 4)) for x in range(int(ex + 80), W + 40, 16)]
            if len(wv) > 1:
                d.line(wv, fill=CYAN, width=4)
            for j, ox in enumerate((-220, -100)):
                d.rectangle((ex + ox, self.GROUND - 110, ex + ox + 90, self.GROUND), fill=(36, 42, 52), outline=GOLD, width=3)
                d.ellipse((ex + ox, self.GROUND - 124, ex + ox + 90, self.GROUND - 96), fill=(44, 50, 60), outline=GOLD, width=3)
            d.line((ex - 10, self.PY, ex + 40, self.PY), fill=(96, 102, 112), width=30)
            d.line((ex + 40, self.PY + 15, ex + 40, self.GROUND - 40), fill=(96, 102, 112), width=20)
            bob = 4 * math.sin(t * 2.2)                               # tanker waiting at the end
            hx = ex + 240
            d.polygon([(hx, self.GROUND - 40 + bob), (hx + 360, self.GROUND - 40 + bob), (hx + 330, self.GROUND + 4 + bob),
                       (hx + 18, self.GROUND + 4 + bob)], fill=(58, 62, 70), outline=GOLD)
            d.rectangle((hx + 20, self.GROUND - 96 + bob, hx + 80, self.GROUND - 40 + bob), fill=(230, 232, 236))
        from .maps import pill                                        # end names + km ruler
        for name, wx in ((self.a, 140), (self.b, self.Lw - 300)):
            sx = wx - cam                                             # names fade out before they reach a frame edge (never cut)
            al = min(max((sx - 140) / 120, 0), max((W - 140 - sx) / 120, 0), 1)
            if name and al > 0:
                pill(im, (int(sx), 330), name.upper(), 34, anchor="m", alpha=al)
        d = ImageDraw.Draw(im)
        ry = 1000
        r0, r1 = 140, self.Lw - 300
        d.line((r0 - cam, ry, r1 - cam, ry), fill=(230, 230, 230), width=3)
        n_t = int(self.km // 100)
        for k in range(n_t + 1):
            x = r0 + (r1 - r0) * k / max(n_t, 1) - cam
            big = k % 3 == 0
            d.line((x, ry - (18 if big else 9), x, ry), fill=(230, 230, 230), width=3)
            if big and -100 < x < W + 100:
                lab = f"{int(k * 100):,} KM" if k in (0, n_t) else f"{int(k * 100):,}"
                d.text((x, ry - 30), lab, font=font(MONT, 24), fill=(230, 230, 230), anchor="mb")
        im = push_crop(im, 1.02)
        footer(im, self.src)
        return im
