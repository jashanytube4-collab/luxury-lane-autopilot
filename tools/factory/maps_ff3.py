"""Full-frame kinds batch 5 for the maps engine (Frontline Atlas hormuz v4 FULL, 2026-12-15, Opus director).
Same look as maps_ff / maps_ff2 (navy sea + noise, land (44,46,48), gold/cyan/teal/red accents, Montserrat labels, Anton
numbers); every kind moves from frame one, keeps a bright element on screen from frame one (blackdetect under the channel
grade) and emits SFX events through the Scene.

  ticker: {name, at, jump_at, dur, cities, illustrative}  trading-terminal wall: three screens (side screens scroll dim
          sparklines), the main screen builds a glowing price line with candles left -> right; it jumps at jump_at (red marker
          ring + m_thud); `cities` tiles flash red one after another after the jump (m_ping each). Footer ILLUSTRATIVE.
          No price numbers.
  gauge:  {from, to, at, dur, ship, coins}  side-view tanker on a dark sea under a translucent shimmering shield dome; big
          semicircle dial green -> amber -> red, needle swings from -> to (out_back + damped wobble); gold coins stack beside
          the dial as the needle rises. No text.
  scroll: {decades, at, dur, ships_per, stop_at}  horizontal timeline ribbon scrolling left; each decade = a panel with its
          label (Anton), a gold gate with `ships_per` tiny tankers sailing through, an equally full bar under each; the
          scroll eases to a stop with the stop_at panel centred.
  funnel: {sources, at, jam_at}  abstract hourglass: `sources` glowing particle streams (gold/cyan) from the top edge converge
          into one narrow neck and fan out below; at jam_at a dark block drops into the neck (m_thud), particles pile up
          above it, the streams shake and redden, the lower bulb drains empty.
"""
import math

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from .maps_ff import CYAN, GOLD, H, LAND, W, Kind, backdrop, footer, push_crop, side_hull, stage_pool, vlcc_tile
from .tech import ease, mix, out_back, prog

RED = (214, 64, 52)
AMBER = (232, 150, 40)
GREEN = (60, 190, 120)
WHITE = (236, 238, 242)
KINDS3 = ("ticker", "gauge", "scroll", "funnel")


def make(scene, k):
    return {"ticker": Ticker, "gauge": Gauge, "scroll": Scroll, "funnel": Funnel}[k](scene, scene.sc[k])


def _layer():
    return Image.new("RGBA", (W, H), (0, 0, 0, 0))


def _fonts():
    from .maps import ANTON, MONT
    from .tech import font
    return font, ANTON, MONT


def _glow(im, layer, r=14):
    im.alpha_composite(layer.filter(ImageFilter.GaussianBlur(r)))


# ----------------------------------------------------------------------------- ticker (trading-terminal wall)
class Ticker(Kind):
    def __init__(self, scene, spec):
        super().__init__(scene, spec)
        p = self.p
        self.name = str(p.get("name", "") or "").upper()
        self.t0 = float(p.get("at", 0.0))
        self.jump = float(p.get("jump_at", 1.2))
        self.dur = float(p.get("dur", self.d * 0.9))
        self.cities = [str(c) for c in (p.get("cities") or [])][:6]
        self.illu = bool(p.get("illustrative", True))
        rng = np.random.default_rng(14)
        self.jit = np.cumsum(rng.normal(0, 3.2, 600)).astype(np.float32)
        self.jit -= np.linspace(0, self.jit[-1], 600, dtype=np.float32)          # wander without drift
        self.side = [np.cumsum(rng.normal(0, 2.5, 400)).astype(np.float32) for _ in range(4)]
        self.flash = [self.jump + 0.35 + 0.28 * i for i in range(len(self.cities))]
        self.ev(self.t0 + 0.02, "m_draw")
        self.ev(self.jump, "m_thud")
        for f in self.flash:
            self.ev(f, "m_ping")

    def _screen(self, w, h, lit=1.0):
        s = Image.new("RGBA", (w, h), (10, 20, 30, 255))
        s.alpha_composite(stage_pool(w / 2, h * 0.45, w * 0.8, h * 0.8, int(110 + 60 * lit), size=(w, h)))   # lit glass
        d = ImageDraw.Draw(s)
        for x in range(30, w, 70):
            d.line((x, 30, x, h - 30), fill=(26, 44, 58, 255), width=1)
        for y in range(30, h - 29, 70):
            d.line((30, y, w - 30, y), fill=(26, 44, 58, 255), width=1)
        d.rectangle((0, 0, w - 1, h - 1), outline=mix((40, 60, 76), GOLD, 0.25 * lit) + (255,), width=4)
        return s

    def _side(self, w, h, t, idx):
        s = self._screen(w, h, 0.4)
        d = ImageDraw.Draw(s)
        for r in range(2):
            ser = self.side[idx * 2 + r]
            off = int(t * 40) % 200
            y0 = h * (0.32 + 0.4 * r)
            xs = np.arange(30, w - 30, 8)
            ys = y0 + ser[(np.arange(len(xs)) + off) % len(ser)] * 0.8
            ys = np.clip(ys, 40, h - 40)
            col = CYAN if r == 0 else TEAL_DIM
            d.line(list(zip(xs.tolist(), ys.tolist())), fill=col + (200,), width=3)
        return s

    def frame(self, t):
        font, ANTON, MONT = _fonts()
        im = backdrop().copy()
        im.alpha_composite(stage_pool(W / 2, 520, 1150, 640, 170))          # stage light (graded YAVG >= 22)
        ox = -60 * ease(t / self.d)                                    # slow dolly along the wall
        wall = _layer()
        im.alpha_composite(self._side(420, 560, t, 0), (int(20 + ox * 0.6), 250))
        im.alpha_composite(self._side(420, 560, t + 1.7, 1), (int(1500 + ox * 0.6), 250))
        mw, mh = 1040, 760
        mx, my = int(440 + ox), 130
        ms = self._screen(mw, mh)
        d = ImageDraw.Draw(ms)
        x0, x1 = 60, mw - 60
        k = 0.4 + 0.6 * min(max((t - self.t0) / max(self.dur, 0.5), 0), 1.0)
        xe = x0 + (x1 - x0) * k
        jx = x0 + (x1 - x0) * (0.4 + 0.6 * min(max((self.jump - self.t0) / max(self.dur, 0.5), 0), 1.0))
        xs = np.arange(x0, xe, 6, dtype=np.float32)
        lo, hi = 470.0, 190.0
        step = np.clip((xs - jx) / 30.0, 0, 1)
        ys = lo + (hi - lo) * step + self.jit[np.clip(((xs - x0) / 1.8).astype(int), 0, 599)]
        pts = list(zip(xs.tolist(), ys.tolist()))
        for i in range(0, len(pts) - 6, 7):                             # candles under the line
            xa, ya = pts[i]
            yb = pts[i + 6][1]
            c = GREEN if yb <= ya else RED
            d.line((xa + 18, min(ya, yb) - 14, xa + 18, max(ya, yb) + 14), fill=c + (200,), width=2)
            d.rectangle((xa + 12, min(ya, yb) - 4, xa + 24, max(ya, yb) + 4), fill=c + (255,))
        gl = Image.new("RGBA", (mw, mh), (0, 0, 0, 0))
        gd = ImageDraw.Draw(gl)
        if len(pts) > 1:
            pre = [q for q in pts if q[0] <= jx + 2]
            post = [q for q in pts if q[0] >= jx - 2]
            for dd, wd in ((gd, 16), (d, 6)):
                if len(pre) > 1:
                    dd.line(pre, fill=CYAN + (255,), width=wd, joint="curve")
                if len(post) > 1:
                    dd.line(post, fill=RED + (255,), width=wd + 1, joint="curve")
            hx, hy = pts[-1]
            d.ellipse((hx - 11, hy - 11, hx + 11, hy + 11), fill=WHITE + (255,))
        ms.alpha_composite(gl.filter(ImageFilter.GaussianBlur(10)))
        d = ImageDraw.Draw(ms)
        if t >= self.jump:                                              # red marker at the jump
            kk = (t - self.jump) % 0.8 / 0.8
            jy = (lo + hi) / 2
            r = 20 + 60 * kk
            d.ellipse((jx - r, jy - r, jx + r, jy + r), outline=RED + (int(255 * (1 - kk)),), width=6)
            d.line((jx, 60, jx, mh - 60), fill=RED + (150,), width=3)
        live = 0.5 + 0.5 * math.sin(t * 6)
        d.ellipse((40, 34, 62, 56), fill=mix((60, 20, 20), RED, live) + (255,))
        if self.name:
            d.text((80, 26), self.name, font=font(MONT, 30), fill=(200, 210, 220, 255))
        wall.alpha_composite(ms, (mx, my))
        im.alpha_composite(wall)
        n = len(self.cities)                                           # city tiles under the screens
        if n:
            tw, gap = int(self.p.get("tile_w", 300)), int(self.p.get("tile_gap", 26))   # narrower keeps a presenter corner free
            tx0 = int(960 - (n * tw + (n - 1) * gap) / 2 + ox * 0.9)
            tl = _layer()
            td = ImageDraw.Draw(tl)
            glw = _layer()
            gwd = ImageDraw.Draw(glw)
            for i, c in enumerate(self.cities):
                x = tx0 + i * (tw + gap)
                fk = prog(t, self.flash[i], self.flash[i] + 0.18)
                pulse = fk * (0.75 + 0.25 * math.sin((t - self.flash[i]) * 11)) if fk > 0 else 0
                fill = mix((16, 30, 42), (150, 34, 30), pulse)
                pop = 1 + 0.08 * (out_back(min((t - self.flash[i]) / 0.25, 1)) - 1) if fk > 0 else 1
                y0, y1 = 920, 1010
                cy = (y0 + y1) / 2
                hh = (y1 - y0) / 2 * pop
                td.rounded_rectangle((x, cy - hh, x + tw, cy + hh), 10, fill=fill + (255,),
                                     outline=mix((60, 80, 96), RED, fk) + (255,), width=3)
                f = font(MONT, 34)
                ww = td.textlength(c.upper(), font=f)
                td.text((x + tw / 2 - ww / 2, cy - 20), c.upper(), font=f, fill=WHITE + (255,))
                if fk > 0:
                    gwd.rounded_rectangle((x - 6, cy - hh - 6, x + tw + 6, cy + hh + 6), 12, fill=RED + (int(110 * pulse),))
            _glow(im, glw, 14)
            im.alpha_composite(tl)
        im = push_crop(im, 1.0 + 0.03 * ease(t / self.d))
        footer(im, "ILLUSTRATIVE" if self.illu else self.src)
        return im


TEAL_DIM = (40, 150, 140)


# ----------------------------------------------------------------------------- gauge (shield dome + risk dial + coins)
class Gauge(Kind):
    def __init__(self, scene, spec):
        super().__init__(scene, spec)
        p = self.p
        self.a, self.b = float(p.get("from", 0.15)), float(p.get("to", 0.8))
        self.t0, self.dur = float(p.get("at", 0.2)), float(p.get("dur", 2.0))
        self.ship, self.coins = bool(p.get("ship", True)), bool(p.get("coins", True))
        self.nc = 12
        self.ev(0.05, "m_pan")
        self.ev(self.t0 + 0.1, "m_draw")
        self.ev(self.t0 + self.dur * 0.6, "m_thud")

    def val(self, t):
        u = (t - self.t0) / max(self.dur * 0.6, 0.3)
        if u <= 0:
            return self.a
        v = self.a + (self.b - self.a) * out_back(u)
        if u > 1:                                                     # damped wobble once it lands
            v += 0.03 * math.sin((u - 1) * 14) * math.exp(-(u - 1) * 2.5)
        return v

    def frame(self, t):
        im = backdrop().copy()
        if not self.ship:                                             # dial alone: stage light so the grade keeps YAVG >= 22
            im.alpha_composite(stage_pool(W / 2, 470, 1100, 620, 190))
        v = self.val(t)
        wl = 760                                                      # sea + ship (left)
        sea = _layer() if self.ship else None
        if sea is not None:                                           # dial alone (a demand meter): centred, bigger, no sea
            self._sea(im, sea, wl, t)
        bob = 5 * math.sin(t * 2.2)
        if self.ship:
            self._ship(im, wl, bob, t)
        gx, gy, R = (1390, 640, 330) if self.ship else (960, 760, 440)
        self._dial(im, v, gx, gy, R, t)
        return self._end(im, v, t)

    def _sea(self, im, sea, wl, t):
        sd = ImageDraw.Draw(sea)
        sd.rectangle((0, wl, W, H), fill=(10, 26, 40, 255))
        for i in range(7):
            y = wl + 18 + i * 42
            ph = t * 1.6 + i
            xs = np.arange(-40, 1000, 30)
            sd.line([(x, y + 4 * math.sin(x / 70 + ph)) for x in xs.tolist()], fill=(30, 70, 96, 180), width=2)
        im.alpha_composite(sea)

    def _ship(self, im, wl, bob, t):
        if True:
            hl = _layer()
            hd = ImageDraw.Draw(hl)
            x0, x1 = 130, 860
            deck, keel = wl - 70 + bob, wl + 60 + bob
            hull = side_hull(x0, x1, deck, keel)
            hd.polygon(hull, fill=(62, 66, 74, 255))
            hd.polygon([(x0 + 10, wl + bob), (x1 - 30, wl + bob), (x1 - 70, keel - 20), (x1 - 120, keel), (x0 + 30, keel),
                        (x0, keel - 30)], fill=(150, 44, 38, 255))
            hd.line(hull + hull[:1], fill=(16, 18, 22, 255), width=3)
            hd.line((x0 + 20, deck + 8, x1 - 40, deck + 8), fill=GOLD + (255,), width=3)
            for kx in range(x0 + 170, x1 - 90, 62):                           # tank lids + catwalk + midship manifold
                hd.ellipse((kx, deck - 12, kx + 34, deck + 4), fill=(84, 90, 100, 255), outline=(30, 32, 36, 255), width=2)
            hd.line((x0 + 150, deck - 18, x1 - 70, deck - 18), fill=(190, 196, 206, 255), width=3)
            mxp = (x0 + x1) // 2
            hd.rectangle((mxp - 6, deck - 46, mxp + 6, deck), fill=(214, 170, 40, 255))
            hd.line((mxp - 40, deck - 40, mxp + 40, deck - 40), fill=(214, 170, 40, 255), width=6)
            hd.line((x1 - 60, deck - 60, x1 - 60, deck), fill=(190, 196, 206, 255), width=4)
            hd.rectangle((x0 + 30, deck - 80, x0 + 120, deck), fill=(232, 232, 232, 255), outline=(16, 18, 22, 255), width=2)
            hd.rectangle((x0 + 60, deck - 120, x0 + 86, deck - 80), fill=(214, 64, 52, 255))
            for wx in range(x0 + 40, x0 + 116, 18):
                hd.rectangle((wx, deck - 64, wx + 10, deck - 54), fill=(40, 60, 80, 255))
            im.alpha_composite(hl)
            dome = _layer()                                            # translucent shield dome with a moving shimmer
            dd = ImageDraw.Draw(dome)
            cx, cy, rx, ry = 495, wl + 10, 430, 330
            dd.pieslice((cx - rx, cy - ry, cx + rx, cy + ry), 180, 360, fill=CYAN + (34,))
            dd.arc((cx - rx, cy - ry, cx + rx, cy + ry), 180, 360, fill=CYAN + (230,), width=5)
            sh = (t * 0.55) % 1.0
            a0 = 180 + 180 * sh
            dd.arc((cx - rx + 18, cy - ry + 18, cx + rx - 18, cy + ry - 18), a0, min(a0 + 34, 360), fill=WHITE + (200,), width=7)
            hexr = 46
            for row in range(-8, 1):
                for col in range(-6, 7):
                    hx = cx + col * hexr * 1.5 + (hexr * 0.75 if row % 2 else 0)
                    hy = cy + row * hexr * 0.85
                    if ((hx - cx) / rx) ** 2 + ((hy - cy) / ry) ** 2 < 0.9 and hy < cy - 10:
                        dd.regular_polygon((hx, hy, hexr * 0.45), 6, outline=CYAN + (46,))
            im.alpha_composite(dome)
            glw = _layer()
            ImageDraw.Draw(glw).arc((cx - rx, cy - ry, cx + rx, cy + ry), 180, 360, fill=CYAN + (160,), width=14)
            _glow(im, glw, 12)

    def _dial(self, im, v, gx, gy, R, t):
        dl = _layer()
        d = ImageDraw.Draw(dl)
        d.pieslice((gx - R - 26, gy - R - 26, gx + R + 26, gy + R + 26), 180, 360, fill=(14, 22, 32, 255))
        segs = 40
        for i in range(segs):
            f0, f1 = i / segs, (i + 1) / segs
            c = (mix(GREEN, AMBER, f0 * 2) if f0 < 0.5 else mix(AMBER, RED, (f0 - 0.5) * 2)) if self.ship else mix((150, 96, 30), GOLD, f0)
            lit = 1.0 if f0 <= v else 0.35
            d.arc((gx - R, gy - R, gx + R, gy + R), 180 + 180 * f0, 180 + 180 * f1 + 0.6, fill=mix((20, 26, 34), c, lit) + (255,),
                  width=58)
        for i in range(11):
            a = math.pi * (1 + i / 10)
            r0, r1 = R - 80, R - 64 if i % 5 else R - 98
            d.line((gx + r0 * math.cos(a), gy + r0 * math.sin(a), gx + r1 * math.cos(a), gy + r1 * math.sin(a)),
                   fill=(200, 205, 214, 255), width=4 if i % 5 == 0 else 2)
        a = math.pi * (1 + min(max(v, 0), 1))
        nl = R - 40
        tip = (gx + nl * math.cos(a), gy + nl * math.sin(a))
        perp = (math.cos(a + math.pi / 2) * 14, math.sin(a + math.pi / 2) * 14)
        d.polygon([(gx + perp[0], gy + perp[1]), tip, (gx - perp[0], gy - perp[1])], fill=WHITE + (255,))
        d.ellipse((gx - 30, gy - 30, gx + 30, gy + 30), fill=(40, 46, 56, 255), outline=GOLD + (255,), width=5)
        d.rectangle((gx - R - 30, gy, gx + R + 30, gy + 8), fill=GOLD + (200,))
        im.alpha_composite(dl)
        nc = (mix(AMBER, RED, max(0, (v - 0.5) * 2)) if v > 0.5 else mix(GREEN, AMBER, v * 2)) if self.ship else GOLD
        glw = _layer()
        ImageDraw.Draw(glw).line((gx, gy, tip[0], tip[1]), fill=nc + (230,), width=18)
        _glow(im, glw, 12)

    def _end(self, im, v, t):
        if self.coins:                                                # coins stack as the needle rises
            n = int(round(self.nc * min(max((v - self.a) / max(self.b - self.a, 1e-3), 0), 1.08)))
            cl = _layer()
            cd = ImageDraw.Draw(cl)
            for i in range(min(n, self.nc + 1)):
                bx, by = (1150, 930) if i % 2 == 0 else (1630, 930)          # two stacks either side of the dial foot
                j = i // 2
                drop = 0.0
                ti = self.t0 + self.dur * 0.6 * (i + 1) / (self.nc + 1)
                if t - ti < 0.16:
                    drop = -70 * (1 - max(t - ti, 0) / 0.16)
                y = by - j * 30 + drop + (4 if i % 4 == 1 else 0)
                xo = 6 * math.sin(i * 2.3)
                cd.rectangle((bx - 58 + xo, y - 12, bx + 58 + xo, y + 6), fill=(140, 100, 16, 255))
                cd.ellipse((bx - 58 + xo, y - 6, bx + 58 + xo, y + 14), fill=(140, 100, 16, 255), outline=(90, 62, 8, 255), width=2)
                for k in range(-50, 51, 10):
                    cd.line((bx + k + xo, y - 2, bx + k + xo, y + 10), fill=(110, 78, 10, 255), width=1)
                cd.ellipse((bx - 58 + xo, y - 26, bx + 58 + xo, y + 2), fill=(230, 184, 52, 255), outline=(255, 230, 130, 255), width=2)
                cd.ellipse((bx - 32 + xo, y - 19, bx + 32 + xo, y - 5), outline=(176, 132, 26, 255), width=3)
            im.alpha_composite(cl)
        im = push_crop(im, 1.0 + 0.05 * ease(t / self.d))
        footer(im, self.src)
        return im


# ----------------------------------------------------------------------------- scroll (decade timeline ribbon)
class Scroll(Kind):
    def __init__(self, scene, spec):
        super().__init__(scene, spec)
        p = self.p
        self.dec = [str(x) for x in (p.get("decades") or ["1980s", "1990s", "2000s", "2010s", "2020s"])]
        self.t0, self.dur = float(p.get("at", 0.0)), float(p.get("dur", self.d * 0.9))
        self.sp = max(int(p.get("ships_per", 3)), 1)
        stop = str(p.get("stop_at", self.dec[-1]))
        self.stop = self.dec.index(stop) if stop in self.dec else len(self.dec) - 1
        self.pw = 640
        self.ev(self.t0 + 0.02, "m_pan")
        for i in range(len(self.dec)):
            tc = self._t_centre(i)
            if tc is not None:
                self.ev(tc, "m_ping")
        self.tile = vlcc_tile(190, 38)

    def _pos(self, t):
        """scroll position in panels: centre panel index (float). Starts one panel before the first."""
        u = 1 - (1 - min(max((t - self.t0) / max(self.dur, 0.3), 0), 1)) ** 2.2   # fast then easing to a stop
        return 0.85 + (self.stop - 0.85) * u

    def _t_centre(self, i):
        for k in range(200):
            tt = self.t0 + self.dur * k / 199
            if self._pos(tt) >= i:
                return tt if 0.05 < tt < self.d - 0.1 else None
        return None

    def frame(self, t):
        font, ANTON, MONT = _fonts()
        im = backdrop().copy()
        c = self._pos(t)
        L = _layer()
        d = ImageDraw.Draw(L)
        gl = _layer()
        gd = ImageDraw.Draw(gl)
        ry = 655
        d.rectangle((0, ry - 4, W, ry + 4), fill=GOLD + (200,))               # the ribbon spine
        for i, lab in enumerate(self.dec):
            px = 960 + (i - c) * self.pw
            if px < -self.pw or px > W + self.pw:
                continue
            near = max(0.0, 1 - abs(i - c))
            x0, x1 = px - self.pw / 2 + 26, px + self.pw / 2 - 26
            d.rounded_rectangle((x0, 210, x1, 860), 18, fill=mix((14, 26, 38), (20, 40, 56), near) + (255,),
                                outline=mix((50, 66, 80), GOLD, near) + (255,), width=3)
            f = font(ANTON, int(86 + 22 * near))
            tw = d.textlength(lab, font=f)
            d.text((px - tw / 2, 236), lab, font=f, fill=mix((150, 156, 166), WHITE, near) + (255,))
            d.ellipse((px - 14, ry - 14, px + 14, ry + 14), fill=GOLD + (255,), outline=WHITE + (255,), width=3)
            wy0, wy1 = 410, 580                                            # gold gate (two walls, water between)
            d.rectangle((x0 + 20, wy0, x1 - 20, wy1), fill=(12, 34, 52, 255))
            d.rectangle((px - 44, wy0 - 34, px + 44, wy0 + 30), fill=LAND + (255,), outline=GOLD + (255,), width=4)
            d.rectangle((px - 44, wy1 - 30, px + 44, wy1 + 34), fill=LAND + (255,), outline=GOLD + (255,), width=4)
            gd.rectangle((px - 60, wy0 + 30, px + 60, wy1 - 30), fill=CYAN + (int(80 + 70 * near),))
            span = x1 - x0 - 40
            for s in range(self.sp):                                       # calm parade of tankers through the gate
                u = ((t * 0.32 + s / self.sp + i * 0.17) % 1.0)
                sx = x0 + 20 + span * u
                sy = (wy0 + wy1) / 2 + (s % 2 - 0.5) * 34
                a = min(1.0, 6 * u, 6 * (1 - u))
                tl = self.tile if a >= 1 else Image.blend(Image.new("RGBA", self.tile.size, (0, 0, 0, 0)), self.tile, a)
                L.alpha_composite(tl, (int(sx - tl.width / 2), int(sy - tl.height / 2)))
            by0, by1 = 700, 750                                            # equal full bar
            d.rounded_rectangle((x0 + 40, by0, x1 - 40, by1), 10, fill=(24, 34, 44, 255))
            fk = min(max((t - self.t0 + 0.6 - 0.15 * i) / 0.5, 0), 1)
            if fk > 0:
                d.rounded_rectangle((x0 + 40, by0, x0 + 40 + (x1 - x0 - 80) * ease(fk), by1), 10, fill=GOLD + (255,))
                gd.rounded_rectangle((x0 + 40, by0, x0 + 40 + (x1 - x0 - 80) * ease(fk), by1), 10, fill=GOLD + (90,))
            for k in range(5):
                tx = x0 + 40 + (x1 - x0 - 80) * k / 4
                d.line((tx, by1 + 8, tx, by1 + 22), fill=(120, 126, 136, 255), width=2)
        _glow(im, gl, 12)
        im.alpha_composite(L)
        blur = abs(self._pos(min(t + 0.04, self.d)) - c) * self.pw              # motion streaks while fast
        if blur > 6:
            st = _layer()
            sd = ImageDraw.Draw(st)
            for y in range(240, 860, 46):
                sd.line((0, y, W, y), fill=(255, 255, 255, int(min(blur, 40) * 0.6)), width=1)
            im.alpha_composite(st)
        im = push_crop(im, 1.0 + 0.04 * ease(t / self.d))
        footer(im, self.src)
        return im


# ----------------------------------------------------------------------------- funnel (hourglass, jam in the neck)
class Funnel(Kind):
    def __init__(self, scene, spec):
        super().__init__(scene, spec)
        p = self.p
        self.ns = max(int(p.get("sources", 6)), 2)
        self.t0 = float(p.get("at", 0.0))
        self.jam = float(p.get("jam_at", self.d * 0.6))
        self.neck = (960.0, 560.0)
        self.top = 60.0
        self.per = 9
        rng = np.random.default_rng(19)
        self.ph = rng.random((self.ns, self.per))
        self.spread = np.clip(rng.normal(0, 1, (self.ns, self.per)), -1.4, 1.4)
        self.ev(self.t0 + 0.02, "m_draw")
        self.ev(self.jam, "m_pan")
        self.ev(self.jam + 0.22, "m_thud")

    def src_x(self, i):
        return 260 + (W - 520) * i / (self.ns - 1)

    def upper(self, i, u, shake):
        """point at fraction u (0 top edge -> 1 neck) of stream i (quadratic bezier)."""
        x0, y0 = self.src_x(i) + shake, self.top
        cx_, cy_ = self.src_x(i) * 0.55 + self.neck[0] * 0.45 + shake, 400.0
        ex, ey = self.neck[0], self.neck[1] - 20
        return ((1 - u) ** 2 * x0 + 2 * (1 - u) * u * cx_ + u * u * ex, (1 - u) ** 2 * y0 + 2 * (1 - u) * u * cy_ + u * u * ey)

    def frame(self, t):
        im = backdrop().copy()
        nx, ny = self.neck
        im.alpha_composite(stage_pool(nx, ny, 1100, 760, 160))             # stage light (graded YAVG >= 22, full v4 m019_1)
        jk = prog(t, self.jam, self.jam + 0.22)
        shake = 7 * math.sin(t * 47) * min(max(t - self.jam - 0.2, 0) * 3, 1) * math.exp(-max(t - self.jam - 0.2, 0) * 0.6)
        glass = _layer()                                                    # hourglass glass + gold frame
        g = ImageDraw.Draw(glass)
        pts_l = [(160 + (nx - 22 - 160) * (u ** 1.6), 40 + (ny - 16 - 40) * u) for u in np.linspace(0, 1, 30)]
        pts_r = [(W - x, y) for x, y in pts_l]
        low_l = [(nx - 22 - (nx - 22 - 420) * (u ** 0.7), ny + 16 + (1030 - ny - 16) * u) for u in np.linspace(0, 1, 30)]
        low_r = [(W - x, y) for x, y in low_l]
        g.polygon(pts_l + pts_r[::-1], fill=(20, 40, 58, 110))
        g.polygon(low_l + low_r[::-1], fill=(20, 40, 58, 110))
        for ln in (pts_l, pts_r, low_l, low_r):
            g.line(ln, fill=GOLD + (230,), width=5, joint="curve")
        g.rectangle((nx - 40, ny - 18, nx + 40, ny + 18), outline=GOLD + (255,), width=4)
        im.alpha_composite(glass)
        gl = _layer()
        gd = ImageDraw.Draw(gl)
        pl = _layer()
        pd = ImageDraw.Draw(pl)
        speed = 0.55
        piled = 0
        red = prog(t, self.jam + 0.2, self.jam + 0.9)
        for i in range(self.ns):
            col = GOLD if i % 2 == 0 else CYAN
            col = mix(col, RED, red * 0.7)
            path = [self.upper(i, u, shake) for u in np.linspace(0, 1, 24)]
            a = int(110 + 60 * (1 - red))
            gd.line(path, fill=col + (a,), width=16, joint="curve")
            pd.line(path, fill=col + (150,), width=3, joint="curve")
            for j in range(self.per):
                birth = self.t0 - 2.0 + self.ph[i, j] * 2.0 + (j % 3) * 0.0
                age = (t - birth) * speed
                cyc = age % 1.4                                              # 0..1 upper, 1..1.4 lower bulb
                start_t = t - cyc / speed                                    # when this particle left the top edge
                reach_t = start_t + 1.0 / speed                              # when it reaches the neck
                if reach_t >= self.jam + 0.22 and t >= self.jam + 0.22:
                    if cyc >= 0.86 or start_t < self.jam + 0.22 - 1.0 / speed:
                        # piles up behind the block: stack outward from the neck
                        q = piled
                        piled += 1
                        row = int(math.sqrt(q * 1.2))
                        ang = math.pi * (0.5 + (self.spread[i, j] * 0.25))
                        r_ = 34 + row * 20
                        x = nx + r_ * math.cos(ang) * 1.6 + shake * 0.5
                        y = ny - 40 - r_ * math.sin(ang) * 0.75
                        pd.ellipse((x - 12, y - 12, x + 12, y + 12), fill=mix(col, RED, 0.5) + (255,))
                        gd.ellipse((x - 18, y - 18, x + 18, y + 18), fill=RED + (120,))
                        continue
                if cyc < 1.0:
                    x, y = self.upper(i, cyc ** 1.25, shake)
                else:
                    if reach_t >= self.jam + 0.22 and t >= self.jam + 0.22:
                        continue
                    v = (cyc - 1.0) / 0.4
                    x = nx + self.spread[i, j] * 170 * v
                    y = ny + 20 + 470 * v ** 0.9
                pd.ellipse((x - 8, y - 8, x + 8, y + 8), fill=WHITE + (255,))
                gd.ellipse((x - 16, y - 16, x + 16, y + 16), fill=col + (170,))
        _glow(im, gl, 10)
        im.alpha_composite(pl)
        if t >= self.jam - 0.05:                                             # the dark block drops into the neck
            bl = _layer()
            bd = ImageDraw.Draw(bl)
            k = out_back(min(max((t - self.jam) / 0.22, 0), 1))
            by = -60 + (ny + 60) * k
            bd.rectangle((nx - 46, by - 34, nx + 46, by + 34), fill=(18, 20, 24, 255), outline=RED + (255,), width=5)
            im.alpha_composite(bl)
            if jk >= 1:
                ring = (t - self.jam - 0.22) % 0.7 / 0.7
                rl = _layer()
                r = 50 + 120 * ring
                ImageDraw.Draw(rl).ellipse((nx - r, ny - r, nx + r, ny + r), outline=RED + (int(230 * (1 - ring)),), width=6)
                im.alpha_composite(rl)
        im = push_crop(im, 1.0 + 0.04 * ease(t / self.d))
        footer(im, self.src)
        return im
