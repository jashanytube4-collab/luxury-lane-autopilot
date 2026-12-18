"""Full-frame animated kinds for the maps engine (Frontline Atlas v4, owner 2026-12-14 20:35: 'more and more animations').
A map scene that carries one of these keys is drawn by the kind instead of the flat map, in the same Frontline look (navy sea +
noise, land (44,46,48), gold borders, cyan/teal/red accents, Montserrat labels). Every kind animates from frame one (no bare
opening) and returns SFX events through the Scene (m_ping / m_thud / m_pan / m_draw).

  globe: {lat, from_lon, to_lon, at, dur, zoom_end, pulse:{lat, lon, at, n}}  orthographic globe spins from_lon -> to_lon, then pushes in
         + zoom_from (radius eases zoom_from -> zoom_end over the whole shot), arcs [{lat, lon, at}] (gold great circles leap from
         the pulse spot with a head glow, lifted off the surface, m_ping on landing, oil dots travel along), lanes: true (world sea
         lanes glow cyan with flowing traffic dots, the Gulf/Hormuz run gold + brightest), pins [{name, lat, lon, at}] (cyan pin
         + name pill pop, fade with the limb so only the visible side shows).
  share: {icon: barrel, n, hi, at, build, hi_at}   n big barrels slide in one by one on a dark floor; at hi_at the last `hi` glow gold,
         the rest dim to grey (world outline faint behind). No text.
  fleet: {ships, at, dur, gate, bar}   top-down night sea tracking a fleet: `ships` supertankers in two columns cross a glowing gate,
         each crossing lights one gold segment of a bar (m_ping). No numbers. fleet_pass: + {pass, recover, recover_at}: only
         `pass` segments light (fraction = half segment), the rest slow to a stop dark behind a red gate (m_thud), the camera slows;
         at recover_at the queue creeps on towards `recover` segments.
  radar: {lat, lon, span, blips, sweep, at, lanes}   chart-plotter scope: cyan coastline of that view in a round screen, range
         rings + bearing ticks, rotating beam with afterglow, tanker blips with heading vectors on the two lanes (brighten as the
         beam passes, m_ping on three), dashed gold (out) / cyan (in) lanes, scanlines, slow 6 deg screen rotation.
         radar_alarm: + alarm_at: blips freeze and turn red, the beam decays to a stop, the rim pulses red twice (m_thud).
  unfold: {lat, lon, span, panels, at, dur, rose, lanes}   the normal map of that view printed on a chart sheet on a dark desk;
         it opens panel by panel (perspective warp, crease shading, m_thud per panel), then a compass rose draws itself and the
         outbound (gold) / inbound (cyan) lanes ink in. Slow push-in.
         unfold_alarm: + alarm_at (+ alarms [[lat, lon], ..], default 5 Gulf / strait spots): once the sheet lies flat, red alarm
         rings flash at the spots one after another and keep beating, the sheet takes a faint red edge glow (m_thud, m_ping).
  tilt: {pitch, yaw_from, yaw_to, relief}   WRAPS the normal map scene (Scene.map_frame): the map lies like a 3D table (pitch deg),
         the view orbits yaw_from -> yaw_to, hazy horizon over the far edge; relief: land gets a dark extrusion edge + a light sweep.
  room: {at, door_at, tankers, floor: gulf}   isometric room in gold line work, the Gulf outline faint on its navy floor, tankers at
         the producers' coasts; the one door in the right wall swings open (m_thud), warm light spills in, the first tanker sails out.
  cutaway: {ship: vlcc, tanks, at, dur, jetty, cap}   side-view supertanker at a jetty, hull cut away; the loading arm swings over,
         gold oil rises tank by tank, the hull settles to its loaded waterline (draft marks). cap = small unit label.
  lineup: {width_km, ship_m, count, at, dur, north, south, cap}   top-down strip of water between two coasts (north on the left,
         N arrow); supertankers drop in bow-to-stern, faster and faster, the camera pulls out until the far coast shows; a counter
         races 1 -> count; cap under the ruler at the end.
  section: {at, ship_at, draft_m, profile: hormuz, cap}   cross-section Iran (left) -> Musandam (right): depth-graded water, seabed
         drawing itself, shallow shelf + 2 islands tinted red, deep channel teal, 0/50/100 m ticks; a loaded VLCC slides in and a
         dashed draft line drops to draft_m.
"""
import math

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter

from .tech import ease, mix, out_back, prog

W, H = 1920, 1080
KINDS = ("globe", "share", "fleet", "radar", "unfold", "tilt", "room", "cutaway", "lineup", "section",
         "road", "donut", "split", "pipe",          # batch 4 lives in maps_ff2
         "ticker", "gauge", "scroll", "funnel",     # batch 5 lives in maps_ff3
         "stage",                                   # Boardroom Wars period sets live in maps_stage
         "explainer", "doc",                        # Boardroom Wars motion graphics + documents live in maps_explain
         "portrait", "street",                      # Boardroom Wars PD portrait cards + Manhattan street grid live in maps_portrait
         "toon",                                    # Boardroom Wars cinematic cartoon scenes (characters + lit sets) live in maps_toon
         "crash", "zero_floor", "handoff", "trio",  # Barrel Brief full-frame kinds live in maps_bb
         "apron", "queue", "station",
         "contract", "tankfarm", "calendar", "well", "power", "broker",   # Barrel Brief batch 2 lives in maps_bb2
         "rate_rail", "rate_split", "rate_board", "fed_dial", "home_letter", "home_tv", "mystery", "mystery_path",
         "fed_ext", "fed_table", "fed_vote", "rate_quarter", "rate_steps",   # Rate Desk kinds live in maps_rd
         "bank_night", "calendar_rd", "short_loan", "coin_jar", "term_ribbon",   # Rate Desk batch 2a lives in maps_rd2
         "rate_stack", "yield_line", "dot_plot", "payment_meter", "outro",      # Rate Desk batch 2b-1 (charts) lives in maps_rd3
         "loan_office", "bond_bundle", "scale", "bond_card", "yield_desk", "surprise",   # Rate Desk batch 2b-2 lives in maps_rd4
         "anchor_strike", "strike_board", "anchorage", "sts")   # Barrel Brief batch 3 lives in maps_bb3
NAVY_A, NAVY_B = (6, 11, 19), (14, 27, 41)
LAND = (44, 46, 48)
GOLD = (214, 170, 40)
CYAN = (70, 205, 230)
GREY = (110, 114, 120)
RED = (205, 52, 48)
OUT_LANE = [[26.1, 54.8], [26.4, 55.5], [26.55, 56.0], [26.5, 56.5], [26.2, 56.9], [25.7, 57.3]]    # Hormuz TSS outbound (lat, lon)
IN_LANE = [[25.8, 57.4], [26.3, 57.0], [26.62, 56.55], [26.68, 56.0], [26.5, 55.4], [26.2, 54.7]]   # inbound
_C = {}
ALARM_SPOTS = [[26.57, 56.25], [26.5, 52.6], [25.0, 57.3], [25.95, 54.4], [27.2, 51.2]]   # strait, mid Gulf, Gulf of Oman, off Dubai, north Gulf (all open water)
ALARM_GAP = 0.18


def wpts_xy(pts, cx, cy, z, sx, sy):
    """[[lat, lon], ..] -> screen xy of the normal map camera (cx, cy, z, sx, sy)."""
    from .maps import merc
    return [((merc(a, b)[0] - cx) * z + sx, (merc(a, b)[1] - cy) * z + sy) for a, b in pts]


def kind_of(sc):
    return next((k for k in KINDS if sc.get(k)), None)


def make(scene):
    k = kind_of(scene.sc)
    if not k:
        return None
    if k in ("road", "donut", "split", "pipe"):
        from . import maps_ff2
        return maps_ff2.make(scene, k)
    if k in ("ticker", "gauge", "scroll", "funnel"):
        from . import maps_ff3
        return maps_ff3.make(scene, k)
    if k == "stage":
        from . import maps_stage
        return maps_stage.make(scene, k)
    if k in ("explainer", "doc"):
        from . import maps_explain
        return maps_explain.make(scene, k)
    if k in ("portrait", "street"):
        from . import maps_portrait
        return maps_portrait.make(scene, k)
    if k == "toon":
        from . import maps_toon
        return maps_toon.make(scene, k)
    if k in ("rate_rail", "rate_split", "rate_board", "fed_dial", "home_letter", "home_tv", "mystery", "mystery_path",
             "fed_ext", "fed_table", "fed_vote", "rate_quarter", "rate_steps"):
        from . import maps_rd
        return maps_rd.make(scene, k)
    if k in ("bank_night", "calendar_rd", "short_loan", "coin_jar", "term_ribbon"):
        from . import maps_rd2
        return maps_rd2.make(scene, k)
    if k in ("rate_stack", "yield_line", "dot_plot", "payment_meter", "outro"):
        from . import maps_rd3
        return maps_rd3.make(scene, k)
    if k in ("loan_office", "bond_bundle", "scale", "bond_card", "yield_desk", "surprise"):
        from . import maps_rd4
        return maps_rd4.make(scene, k)
    if k in ("anchor_strike", "strike_board", "anchorage", "sts"):
        from . import maps_bb3
        return maps_bb3.make(scene, k)
    if k in ("crash", "zero_floor", "handoff", "trio", "apron", "queue", "station",
             "contract", "tankfarm", "calendar", "well", "power", "broker"):
        from . import maps_bb
        return maps_bb.make(scene, k)
    return {"globe": Globe, "share": Share, "fleet": Fleet, "radar": Radar, "unfold": Unfold, "tilt": Tilt, "room": Room,
            "cutaway": Cutaway, "lineup": Lineup, "section": Section}[k](scene, scene.sc[k])


# ----------------------------------------------------------------------------- shared look
def stage_pool(cx, cy, rx, ry, alpha=150, col=(46, 92, 118), size=None):
    """soft teal-navy light pool (RGBA, cached) placed behind dark stages so the channel grade does not crush a shot
    below shot_ok's YAVG 22 (2026-12-15 full v4: donut, radar, ticker wall, live-vs-price split)."""
    w, h = size or (W, H)
    key = ("pool", int(cx), int(cy), int(rx), int(ry), int(alpha), tuple(col), w, h)
    if key not in _C:
        yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
        a = np.exp(-1.6 * (((xx - cx) / rx) ** 2 + ((yy - cy) / ry) ** 2))
        st = np.zeros((h, w, 4), np.uint8)
        st[..., 0], st[..., 1], st[..., 2] = col
        st[..., 3] = np.clip(a * alpha, 0, 255).astype(np.uint8)
        _C[key] = Image.fromarray(st, "RGBA")
    return _C[key]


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


# ----------------------------------------------------------------------------- globe helpers (arcs / lanes)
HORMUZ = (26.57, 56.25)
ARC_GROW = 0.55


def _lin(t, a, dur):
    return min(max((t - a) / max(dur, 1e-6), 0.0), 1.0)


def _vec(lat, lon):
    la, lo = math.radians(lat), math.radians(lon)
    return np.array([math.cos(la) * math.cos(lo), math.cos(la) * math.sin(lo), math.sin(la)])


def gc_pts(a, b, n):
    """n (lat, lon) points on the great circle a -> b (slerp) + the central angle."""
    va, vb = _vec(*a), _vec(*b)
    ang = math.acos(max(-1.0, min(1.0, float(va @ vb))))
    s = np.linspace(0, 1, n)[:, None]
    if ang < 1e-6:
        v = np.repeat(va[None], n, 0)
    else:
        v = (np.sin((1 - s) * ang) * va + np.sin(s * ang) * vb) / math.sin(ang)
    lat = np.degrees(np.arcsin(np.clip(v[:, 2], -1, 1)))
    lon = np.degrees(np.arctan2(v[:, 1], v[:, 0]))
    return np.stack([lat, lon], 1), ang


def dense(wp, step=2.0):
    """densify a waypoint list along great circles (~step deg apart)."""
    out = []
    for a, b in zip(wp[:-1], wp[1:]):
        _, ang = gc_pts(a, b, 2)
        n = max(2, int(math.degrees(ang) / step) + 1)
        pts, _ = gc_pts(a, b, n)
        out.extend(pts[:-1].tolist())
    out.append(list(wp[-1]))
    return np.array(out)


# main world sea lanes (lat, lon waypoints through open water); hot = the Gulf / Hormuz run, drawn brightest
WORLD_LANES = [
    ([(29.4, 48.6), (27.6, 50.6), (26.4, 53.5), (26.3, 55.2), (26.57, 56.25), (25.6, 57.4), (23.6, 59.6), (21.5, 62.0)], True),
    ([(21.5, 62.0), (14.5, 53.0), (12.4, 45.5), (12.6, 43.4), (15.0, 41.8), (20.0, 38.4), (27.0, 34.4), (29.9, 32.6), (31.6, 32.3),
      (33.4, 27.0), (36.0, 16.0), (37.3, 10.5), (37.2, 2.0), (35.95, -5.6), (37.0, -10.5), (44.0, -10.5), (48.6, -6.0),
      (50.2, -1.0), (51.6, 2.6), (53.8, 4.8)], False),
    ([(21.5, 62.0), (16.0, 68.0), (9.0, 75.2), (5.6, 80.6), (5.8, 88.0), (6.2, 95.2), (3.6, 99.6), (1.3, 103.8), (4.5, 107.5),
      (11.5, 111.0), (19.0, 114.8), (25.0, 120.5), (30.5, 123.5), (33.6, 128.5), (34.2, 134.0), (34.8, 139.8)], False),
    ([(23.6, 59.6), (12.0, 56.0), (-5.0, 52.0), (-20.0, 51.0), (-31.0, 33.0), (-35.6, 20.0), (-33.5, 15.5), (-22.0, 7.0),
      (-5.0, -8.0), (14.0, -21.0), (30.0, -16.5), (37.0, -10.5)], False),
    ([(48.6, -6.0), (46.5, -25.0), (43.0, -50.0), (40.3, -71.5)], False),
    ([(36.0, -6.5), (31.0, -40.0), (22.0, -64.0), (17.0, -73.5), (9.4, -79.9)], False),
    ([(8.8, -79.5), (8.0, -88.0), (15.0, -100.0), (23.0, -110.0), (33.5, -118.5)], False),
    ([(34.8, 139.8), (40.0, 158.0), (46.0, 180.0), (47.5, -160.0), (44.0, -138.0), (35.0, -122.0)], False),
]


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
        self.zoom_from = p.get("zoom_from")
        self.ev(self.t0 + 0.05, "m_pan")
        if self.pl:
            self.ev(float(self.pl.get("at", 1.5)), "m_ping")
        self.stars = np.random.default_rng(7).random((140, 3))
        o = (float(self.pl.get("lat", HORMUZ[0])), float(self.pl.get("lon", HORMUZ[1]))) if self.pl else HORMUZ
        self.arcs = []                                      # globe_arcs: lifted great circles leaping from the origin
        for a in p.get("arcs") or []:
            pts, ang = gc_pts(o, (float(a["lat"]), float(a["lon"])), 90)
            at = float(a.get("at", 0.5))
            self.arcs.append({"pts": pts, "at": at, "h": 0.12 + 0.2 * ang / math.pi})
            self.ev(at + ARC_GROW, "m_ping")
        if self.arcs:
            self.ev(self.arcs[0]["at"], "m_draw")
        self.lanes = []                                     # globe_lanes: world shipping lanes (densified great circles)
        if p.get("lanes"):
            for wp, hot in WORLD_LANES:
                self.lanes.append((dense(wp), hot))
            self.lane_at = float(p.get("lanes_at", 0.15)) if not isinstance(p.get("lanes"), dict) else float(p["lanes"].get("at", 0.15))
            self.ev(self.lane_at, "m_draw")
        self.pins = [dict(q) for q in p.get("pins") or []]  # globe_pins: pop only while on the visible side
        for q in self.pins:
            self.ev(float(q.get("at", 0.5)), "m_ping")

    def proj(self, lon, lat, lon0, R, cx, cy, alt=None):
        lam, phi = np.radians(lon - lon0), np.radians(lat)
        cs = math.sin(self.lat0) * np.sin(phi) + math.cos(self.lat0) * np.cos(phi) * np.cos(lam)
        Rr = R if alt is None else R * (1 + alt)
        x = Rr * np.cos(phi) * np.sin(lam)
        y = Rr * (math.cos(self.lat0) * np.sin(phi) - math.sin(self.lat0) * np.cos(phi) * np.cos(lam))
        return x + cx, cy - y, cs

    def radius(self, t):
        if self.zoom_from is not None:                      # pull / push over the whole shot
            k = ease((t - self.t0) / max(self.d - self.t0, 0.1))
            return self.R0 * (float(self.zoom_from) + (self.zoom_end - float(self.zoom_from)) * k), 0.0
        zk = ease((t - (self.t0 + self.dur * 0.55)) / max(self.d - (self.t0 + self.dur * 0.55), 0.1))
        return self.R0 * (1 + (self.zoom_end - 1) * zk), zk

    def _segments(self, pts_ll, lon0, R, cx, cy, alt=None):
        """visible screen runs of a (lat, lon) polyline; a lifted point behind the globe still shows outside the disc."""
        x, y, cs = self.proj(pts_ll[:, 1], pts_ll[:, 0], lon0, R, cx, cy, alt)
        vis = cs > 0
        if alt is not None:
            vis = vis | (np.hypot(x - cx, y - cy) > R + 1)
        runs, cur = [], []
        for a, b, v in zip(x.tolist(), y.tolist(), vis):
            if v:
                cur.append((a, b))
            elif cur:
                runs.append(cur)
                cur = []
        if cur:
            runs.append(cur)
        return runs, x, y, cs, vis

    def draw_lanes(self, im, t, lon0, R, cx, cy):
        k = _lin(t, self.lane_at, 1.1)
        if k <= 0:
            return
        glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        sharp = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        gd, sd = ImageDraw.Draw(glow), ImageDraw.Draw(sharp)
        for pts, hot in self.lanes:
            n = max(2, int(len(pts) * ease(k)))
            runs, x, y, cs, vis = self._segments(pts[:n], lon0, R, cx, cy)
            col = GOLD if hot else CYAN
            for r in runs:
                if len(r) > 1:
                    gd.line(r, fill=col + (190 if hot else 150,), width=12 if hot else 8)
                    sd.line(r, fill=col + (255 if hot else 225,), width=5 if hot else 3)
            m = len(pts)                                    # traffic: bright dots flowing along every lane
            sp = 0.07 if hot else 0.045
            for j in range(6 if hot else 3):
                f = (t * sp + j / (6 if hot else 3) + (0.37 * len(pts) % 1)) % 1.0
                i = int(f * (m - 1))
                if i < n and vis[i]:
                    r0 = 4.5 if hot else 3.2
                    sd.ellipse((x[i] - r0, y[i] - r0, x[i] + r0, y[i] + r0), fill=(255, 240, 200, 255) if hot else (200, 245, 255, 235))
        im.alpha_composite(glow.filter(ImageFilter.GaussianBlur(5)))
        im.alpha_composite(sharp)

    def draw_arcs(self, im, t, lon0, R, cx, cy):
        glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        sharp = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        gd, sd = ImageDraw.Draw(glow), ImageDraw.Draw(sharp)
        for a in self.arcs:
            k = _lin(t, a["at"], ARC_GROW)
            if k <= 0:
                continue
            pts = a["pts"]
            m = len(pts)
            n = max(2, int(m * ease(k)))
            s = np.linspace(0, 1, m)
            alt = a["h"] * np.sin(np.pi * s)
            runs, x, y, cs, vis = self._segments(pts[:n], lon0, R, cx, cy, alt[:n])
            for r in runs:
                if len(r) > 1:
                    gd.line(r, fill=GOLD + (190,), width=12)
                    sd.line(r, fill=GOLD + (255,), width=4)
            hx, hy = x[n - 1], y[n - 1]
            if k < 1 and vis[n - 1]:                        # head glow while it leaps
                gd.ellipse((hx - 16, hy - 16, hx + 16, hy + 16), fill=(255, 230, 150, 230))
                sd.ellipse((hx - 5, hy - 5, hx + 5, hy + 5), fill=(255, 250, 230, 255))
            if k >= 1:
                el = t - a["at"] - ARC_GROW
                if vis[-1] and cs[-1] > 0:                  # landing ring + oil dots travelling along the arc
                    rr = 6 + 34 * min(el / 0.7, 1)
                    sd.ellipse((hx - rr, hy - rr, hx + rr, hy + rr), outline=GOLD + (int(255 * max(0, 1 - el / 0.7)),), width=3)
                    sd.ellipse((hx - 6, hy - 6, hx + 6, hy + 6), fill=GOLD + (255,))
                for j in range(2):
                    f = (el * 0.55 + j * 0.5) % 1.0
                    i = int(f * (m - 1))
                    if vis[i]:
                        sd.ellipse((x[i] - 4, y[i] - 4, x[i] + 4, y[i] + 4), fill=(255, 244, 210, 255))
        im.alpha_composite(glow.filter(ImageFilter.GaussianBlur(6)))
        im.alpha_composite(sharp)

    def draw_pins(self, im, t, lon0, R, cx, cy):
        from .maps import MONT, font
        lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(lay)
        f = font(MONT, 28)
        avoid = None                                        # never cover the gold pulse on the target
        if self.pl:
            ax, ay, acs = self.proj(np.array([float(self.pl["lon"])]), np.array([float(self.pl["lat"])]), lon0, R, cx, cy)
            if acs[0] > 0:
                avoid = (float(ax[0]), float(ay[0]))
        for q in self.pins:
            el = t - float(q.get("at", 0.5))
            if el < 0:
                continue
            x, y, cs = self.proj(np.array([float(q["lon"])]), np.array([float(q["lat"])]), lon0, R, cx, cy)
            a = min(1.0, max(0.0, (cs[0] - 0.12) / 0.18))
            if a <= 0:
                continue
            x, y = float(x[0]), float(y[0])
            sc = out_back(min(el / 0.35, 1))
            r = 9 * sc
            k = min(el / 0.8, 1)
            rr = 10 + 40 * k
            d.ellipse((x - rr, y - rr, x + rr, y + rr), outline=CYAN + (int(230 * a * (1 - k)),), width=3)
            d.ellipse((x - r - 3, y - r - 3, x + r + 3, y + r + 3), fill=(8, 10, 14, int(220 * a)))
            d.ellipse((x - r, y - r, x + r, y + r), fill=CYAN + (int(255 * a),))
            name = str(q.get("name", "")).upper()
            if name and el > 0.12:
                la = a * min((el - 0.12) / 0.25, 1)
                tw = d.textlength(name, font=f)
                right = x + 26 + tw + 28 < W - 20 and q.get("side") != "l"
                if right and avoid and x + 22 - 50 < avoid[0] < x + 22 + tw + 28 + 50 and abs(avoid[1] - y) < 60:
                    right = x - 22 - tw - 28 < 20
                x0 = x + 22 if right else x - 22 - tw - 28
                d.rectangle((x0, y - 22, x0 + tw + 28, y + 18), fill=(8, 10, 14, int(215 * la)))
                d.rectangle((x0, y + 14, x0 + tw + 28, y + 18), fill=CYAN + (int(255 * la),))
                d.text((x0 + 14, y - 3), name, font=f, fill=(245, 245, 245, int(255 * la)), anchor="lm")
        im.alpha_composite(lay)

    def frame(self, t):
        e = ease((t - self.t0) / max(self.dur, 0.1))
        lon0 = self.lon_a + (self.lon_b - self.lon_a) * e
        R, zk = self.radius(t)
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
        if self.lanes:
            self.draw_lanes(im, t, lon0, R, cx, cy)
        if self.arcs:
            self.draw_arcs(im, t, lon0, R, cx, cy)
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
        if self.pins:
            self.draw_pins(im, t, lon0, R, cx, cy)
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
    """fleet_pass (v4 full 18f): keys pass (float), recover, recover_at - only floor(pass) ships cross + a half-lit segment, the
    rest slow to a stop dark behind the gate (gate turns red); at recover_at the queue creeps on until `recover` segments are lit."""
    LE = 140                                                # bow travel past the gate that fills one bar segment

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
        self.pmode = p.get("pass") is not None
        if self.pmode:
            P = float(p["pass"])
            self.stopA = self._stops(P)
            self.ra = float(p["recover_at"]) if p.get("recover_at") is not None else None
            self.stopB = self._stops(float(p.get("recover", P))) if self.ra is not None else self.stopA
            self.t_block = self.cross[min(int(P), self.n - 1)]
            ts = np.arange(0, self.d, 1 / 60)
            self.cross = []
            for i in range(self.n):                         # real crossing times (bow touches the gate) -> flash + ping
                hit = [t for t in ts if self.pos(i, t) >= self.gate + 1]
                self.cross.append(hit[0] if hit else None)
        for tc in self.cross:
            if tc is not None:
                self.ev(tc, "m_ping")
        self.ev(0.05, "m_pan")
        if self.pmode:
            self.ev(self.t_block + 0.1, "m_thud")
        self.tile = vlcc_tile(self.L)
        dark = self.tile.copy()
        rgb_ = dark.convert("RGB").point(lambda v: int(v * 0.42))
        dark = Image.merge("RGBA", (*rgb_.split(), self.tile.getchannel("A")))
        self.dark = dark
        rng = np.random.default_rng(11)
        self.caps = rng.random((90, 3))

    def _stops(self, c):
        st = []
        for i in range(self.n):
            if i < int(c):
                st.append(math.inf)
            elif i == int(c) and c - int(c) > 1e-6:
                st.append(self.gate + self.LE * (c - int(c)))
            else:
                ahead = st[i - 2] if i >= 2 else math.inf
                st.append(ahead - (self.L + 70) if ahead < math.inf else self.gate - 30)
        return st

    @staticmethod
    def _cap(x, stop):
        """smooth stop: x unchanged until 150 px before `stop`, then eases in and never passes it (slope continuous)."""
        if stop == math.inf:
            return x
        d = stop - x
        return x if d > 150 else stop - 150 * math.exp((d - 150) / 150)

    def pos(self, i, t):
        free = self.gate + self.v * (t - self.t0 - 0.1 - self.dur * i / self.n)
        if not self.pmode:
            return free
        pa = self._cap(free, self.stopA[i])
        if self.ra is None or t <= self.ra:
            return pa
        u = t - self.ra
        creep = 720 * (u * u / 0.6 if u < 0.3 else u - 0.15)
        base = self._cap(self.gate + self.v * (self.ra - self.t0 - 0.1 - self.dur * i / self.n), self.stopA[i])
        return max(pa, self._cap(base + creep, self.stopB[i]))

    def speed_k(self, t):
        """camera drift factor: full while the fleet runs, slows when the queue stops, picks up on recovery."""
        if not self.pmode:
            return 1.0
        k = 1.0 - 0.82 * ease((t - self.t_block) / 0.5)
        if self.ra is not None and t > self.ra:
            k += 0.42 * ease((t - self.ra) / 0.4)
        return k

    def drift(self, t):
        if not self.pmode:
            return t * 260
        us = np.linspace(0, max(t, 1e-6), 61)
        r = np.array([self.speed_k(u) for u in us])
        return 260 * float(np.sum((r[1:] + r[:-1]) / 2 * np.diff(us)))

    def frame(self, t):
        im = backdrop().copy()
        im.alpha_composite(stage_pool(W / 2, H * 0.42, 1250, 620, 150))       # stage light (graded YAVG >= 22, full v4 m018_5)
        from .maps import data
        off = self.drift(t)
        drift = int(off % W)                                 # camera tracks the fleet: the sea slides left
        nz = np.roll(data()["noise"], -drift, axis=1)
        sea = Image.fromarray(np.clip(nz * 60, 0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(3))
        tint = Image.new("RGBA", (W, H), (30, 70, 96, 255))
        im.paste(tint, (0, 0), sea.point(lambda v: int(v * 0.55)))
        d = ImageDraw.Draw(im)
        for cx_, cy_, cb in self.caps:                      # white-cap streaks drifting with the camera
            x = (cx_ * W * 1.3 - off) % (W + 200) - 100
            y = cy_ * H
            d.line((x, y, x + 26 + 30 * cb, y), fill=(150, 190, 210, int(40 + 60 * cb)), width=2)
        blk = 0.0
        if self.pmode:                                      # gate turns red while the queue waits
            blk = ease((t - self.t_block) / 0.3)
            if self.ra is not None:
                blk *= 1 - ease((t - self.ra - 0.2) / 0.5)
        gl = Image.new("RGBA", (W, H), (0, 0, 0, 0))        # glowing gate line
        gd = ImageDraw.Draw(gl)
        hits = [tc for tc in self.cross if tc is not None and t >= tc]
        flash = max(0.0, max(1 - (t - tc) / 0.3 for tc in hits)) if hits else 0
        gc = mix(CYAN, RED, blk)
        for y in range(150, 860, 34):
            gd.line((self.gate, y, self.gate, y + 20), fill=gc + (int(150 + 100 * max(flash, blk * 0.8)),), width=7)
        im.alpha_composite(gl.filter(ImageFilter.GaussianBlur(5)))
        im.alpha_composite(gl)
        wk = Image.new("RGBA", (W, H), (0, 0, 0, 0))        # wakes behind every ship (fade when it stops)
        wd = ImageDraw.Draw(wk)
        boats = []
        for i in range(self.n):
            bow = self.pos(i, t)
            stern = bow - self.L
            if stern > W + 40 or bow < -40:
                continue
            spd = min(max((bow - self.pos(i, t - 1 / 30)) * 30 / self.v, 0.0), 1.0) if self.pmode else 1.0
            y = self.rows[i % 2] + (i // 2 % 2) * 26 - 13
            wa = 0.15 + 0.85 * spd
            for k in range(6):
                a = int(190 * (1 - k / 6) * wa)
                wd.line((stern - 40 - k * 60, y - 6 - k * 9, stern - k * 60, y - k * 5), fill=(220, 235, 245, a), width=3)
                wd.line((stern - 40 - k * 60, y + 6 + k * 9, stern - k * 60, y + k * 5), fill=(220, 235, 245, a), width=3)
            wd.line((stern - 260 * wa, y, stern, y), fill=(220, 235, 245, int(110 * wa)), width=18)
            boats.append((stern, y, min(max(1 - spd / 0.35, 0.0), 1.0) if self.pmode else 0.0))
        im.alpha_composite(wk.filter(ImageFilter.GaussianBlur(3)))
        for stern, y, dk in boats:
            sh = Image.new("RGBA", (self.L + 60, 120), (0, 0, 0, 0))
            ImageDraw.Draw(sh).rounded_rectangle((20, 30, self.L + 30, 90), 20, fill=(0, 0, 0, 120))
            im.alpha_composite(sh.filter(ImageFilter.GaussianBlur(10)), (int(stern - 14), int(y - 52)))
            tile = self.tile if dk <= 0 else Image.blend(self.tile, self.dark, dk)
            im.alpha_composite(tile, (int(stern - 10), int(y - self.tile.height // 2)))
        if self.p.get("bar", True):                         # one segment per ship that crosses
            bx0, bx1, by = 560, 1360, 928
            seg = (bx1 - bx0) / self.n
            bl = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            bd = ImageDraw.Draw(bl)
            bd.rounded_rectangle((bx0 - 14, by - 14, bx1 + 6, by + 40), 12, fill=(6, 10, 16, 200))
            for i in range(self.n):
                x = bx0 + i * seg
                if not self.pmode:
                    tc = self.cross[i]
                    k = out_back((t - tc) / 0.25) if t >= tc else 0
                    c = mix((40, 46, 56), GOLD, min(k, 1))
                    hh = 26 * (0.6 + 0.4 * min(k, 1.2))
                    bd.rounded_rectangle((x, by + 13 - hh / 2, x + seg - 8, by + 13 + hh / 2), 6, fill=c + (255,))
                    continue
                fr = min(max((self.pos(i, t) - self.gate) / self.LE, 0.0), 1.0)
                bd.rounded_rectangle((x, by + 13 - 8, x + seg - 8, by + 13 + 8), 6, fill=(40, 46, 56, 255))
                if fr > 0.02:
                    hh = 26 * (0.6 + 0.4 * min(out_back(min(fr * 1.4, 1.0)), 1.2))
                    bd.rounded_rectangle((x, by + 13 - hh / 2, x + max((seg - 8) * fr, 12), by + 13 + hh / 2), 6, fill=GOLD + (255,))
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
        self.ta = float(p["alarm_at"]) if p.get("alarm_at") is not None else None     # radar_alarm: blips freeze red, beam stops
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
            if self.ta is not None and tb >= self.ta - 0.2:
                continue
            if tb - last >= 0.45 and sum(1 for _, k in self.S.events if k == "m_ping") < 3:
                self.ev(tb, "m_ping")
                last = tb
        self.ev(0.05, "m_pan")
        if self.ta is not None:
            self.ev(self.ta, "m_thud")

    def beam_t(self, t):
        """beam clock: after alarm_at the sweep decays to a stop (continuous angle, tau 0.35 s)."""
        if self.ta is None or t <= self.ta:
            return t
        return self.ta + 0.35 * (1 - math.exp(-(t - self.ta) / 0.35))

    def alarm_k(self, t):
        return 0.0 if self.ta is None else min(max((t - self.ta) / 0.25, 0.0), 1.0)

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
        im.alpha_composite(stage_pool(cxs, cys, 980, 700, 170))           # stage light (graded YAVG >= 22)
        bez = Image.new("RGBA", (W, H), (0, 0, 0, 0))                        # bezel + glow
        bd = ImageDraw.Draw(bez)
        bd.ellipse((cxs - R - 40, cys - R - 40, cxs + R + 40, cys + R + 40), fill=(20, 26, 34, 255), outline=(60, 70, 82, 255), width=3)
        bd.ellipse((cxs - R - 8, cys - R - 8, cxs + R + 8, cys + R + 8), fill=(8, 12, 16, 255))
        ak = self.alarm_k(t)
        g = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ImageDraw.Draw(g).ellipse((cxs - R - 30, cys - R - 30, cxs + R + 30, cys + R + 30), fill=mix(CYAN, RED, ak) + (int(60 + 30 * ak),))
        im.alpha_composite(g.filter(ImageFilter.GaussianBlur(40)))
        im.alpha_composite(bez)
        if self.ta is not None and t >= self.ta:                             # rim pulses red twice
            rp = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            rd = ImageDraw.Draw(rp)
            for k0 in (0.0, 0.55):
                u = (t - self.ta - k0) / 0.5
                if 0 <= u <= 1:
                    r = R + 6 + 34 * u
                    rd.ellipse((cxs - r, cys - r, cxs + r, cys + r), outline=RED + (int(255 * (1 - u)),), width=int(16 - 8 * u))
            im.alpha_composite(rp.filter(ImageFilter.GaussianBlur(4)))
            im.alpha_composite(rp)
        tb = self.beam_t(t)
        beam = self.beam0() + 2 * math.pi * max(tb - self.t0, 0) / self.per
        lag = (beam - self.theta) % (2 * math.pi)                           # afterglow wedge behind the beam
        fade = 1.0 if self.ta is None or t <= self.ta else math.exp(-(t - self.ta) / 0.9)
        trail = np.clip(1 - lag / 1.6, 0, 1) ** 2 * self.inside * fade
        A = (trail * 150).astype(np.uint8)
        sweep = Image.new("RGBA", (2 * R, 2 * R), CYAN + (0,))
        sweep.putalpha(Image.fromarray(A))
        scope = self.static.copy()
        scope.alpha_composite(sweep)
        sd = ImageDraw.Draw(scope)
        sd.line((R, R, R + (R - 4) * math.cos(beam), R + (R - 4) * math.sin(beam)), fill=mix((190, 245, 255), (255, 120, 110), ak) + (255,), width=4)
        tq = t if self.ta is None else min(t, self.ta)                       # alarm: blips freeze where they are
        for li, frac in self.blips:                                          # blips: bright when the beam has just passed
            x, y, hd = self.blip_xy(li, frac, tq)
            if x * x + y * y > (R - 20) ** 2:
                continue
            a = math.atan2(y, x)
            since = ((beam - a) % (2 * math.pi)) / (2 * math.pi) * self.per
            b = 0.35 + 0.65 * math.exp(-since * 1.6)
            cc = GOLD if li == 0 else CYAN
            if ak > 0:                                                       # every blip turns red and stays lit
                cc = mix(cc, RED, ak)
                b = b + (1.0 - b) * ak * (0.75 + 0.25 * math.cos((t - self.ta) * 9))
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
        self.ta = float(p["alarm_at"]) if p.get("alarm_at") is not None else None
        if self.ta is not None:
            self.ta = max(self.ta, self.t_ink)                              # rings only on the flat sheet
            spots = p.get("alarms") or ALARM_SPOTS
            self.alarms = np.array(wpts_xy(spots, cx, cy, z, sx, sy), np.float64) * [kx, ky]   # sheet px
            self.ev(self.ta, "m_thud")
            for j in (2, 4):
                if j < len(spots):
                    self.ev(self.ta + ALARM_GAP * j, "m_ping")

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
        if self.ta is not None and t >= self.ta:
            self.alarm(im, t - self.ta)
        ko = ease((t - self.t0) / max(self.dur, 0.1))                       # starts close on the folded sheet, pulls out as it opens,
        im = push_crop(im, 1.45 - 0.45 * ko + 0.07 * ease((t - self.t_ink) / max(self.d - self.t_ink, 0.1)))   # then a slow push-in
        footer(im, self.src)
        return im

    def alarm(self, im, el):
        """red alarm rings: spot j lights at j * ALARM_GAP (dot pops out_back), then beats every 0.7 s with two expanding rings;
        the sheet edge glows faint red, pulsing with the first spot."""
        gl = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        gd = ImageDraw.Draw(gl)
        ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        od = ImageDraw.Draw(ov)
        beat = 0.5 + 0.5 * math.cos(2 * math.pi * el / 0.7)
        ek = ease(el / 0.4)
        gd.rectangle((self.x0 - 6, self.y0 - 6, self.x0 + self.SW + 6, self.y0 + self.SH + 6), outline=RED + (int((90 + 90 * beat) * ek),), width=18)
        for j, (x, y) in enumerate(self.alarms):
            e = el - ALARM_GAP * j
            if e <= 0:
                continue
            x, y = x + self.x0, y + self.y0
            p = out_back(min(e / 0.3, 1.0))
            for k in range(2):                                              # two rings per beat, 0.35 s apart
                ph = ((e - 0.35 * k) % 0.7) / 0.7 if e >= 0.35 * k else None
                if ph is None:
                    continue
                r = 16 + 74 * ease(ph)
                a = int(235 * (1 - ph) ** 1.4)
                od.ellipse((x - r, y - r, x + r, y + r), outline=(240, 70, 60, a), width=5)
            r = 13 * p
            gd.ellipse((x - 34, y - 34, x + 34, y + 34), fill=RED + (int(150 * min(p, 1) * (0.6 + 0.4 * beat)),))
            od.ellipse((x - r, y - r, x + r, y + r), fill=(240, 70, 60, 255), outline=(255, 235, 230, 255), width=3)
        im.alpha_composite(gl.filter(ImageFilter.GaussianBlur(14)))
        im.alpha_composite(ov)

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


# ----------------------------------------------------------------------------- tilt (3D table wrap of a normal map scene)
class Tilt(Kind):
    """The finished map frame is a plane in 3D, pitched back by `pitch` deg about the screen centre line and turned by yaw,
    projected with focal = camera distance (centre keeps scale ~1). The texture is padded (OVER) with a blurred copy of the
    frame so the near edge and the sides always leave the frame; only the far edge shows, with a hazy horizon above it."""
    OVER = 1.32

    def __init__(self, scene, spec):
        super().__init__(scene, spec)
        p = self.p
        self.pitch = math.radians(min(max(float(p.get("pitch", 50)), 5), 70))
        self.ya, self.yb = float(p.get("yaw_from", -6)), float(p.get("yaw_to", 6))
        self.relief = bool(p.get("relief", True))
        self.D = 1500.0
        scene.sc = {**scene.sc, "src": ""}                  # the source footer is drawn flat on top, not warped into the table
        self.ev(0.05, "m_pan")

    def quad(self, yaw):
        """screen corners (tl, tr, br, bl) of the padded map plane."""
        hw, hh = W / 2 * self.OVER, H / 2 * self.OVER
        cy, sy = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
        out = []
        for x, v in ((-hw, hh), (hw, hh), (hw, -hh), (-hw, -hh)):
            xr, vr = x * cy - v * sy, x * sy + v * cy        # yaw = turn the table about its centre
            Y, Z = vr * math.cos(self.pitch), self.D + vr * math.sin(self.pitch)
            out.append((W / 2 + self.D * xr / Z, H * 0.56 - self.D * Y / Z))
        return out

    def sky(self):
        if "tilt_sky" in _C:
            return _C["tilt_sky"]
        yy = np.linspace(0, 1, H, dtype=np.float32)[:, None, None]
        top, hor = np.array((5, 9, 16), np.float32), np.array((30, 58, 78), np.float32)
        g = top * (1 - yy ** 1.4) + hor * yy ** 1.4
        _C["tilt_sky"] = Image.fromarray(np.ascontiguousarray(np.broadcast_to(g, (H, W, 3))).astype(np.uint8)).convert("RGBA")
        return _C["tilt_sky"]

    def frame(self, t):
        flat = self.S.map_frame(t).convert("RGBA")
        k = ease(t / max(self.d, 0.1))
        q = self.quad(self.ya + (self.yb - self.ya) * k)
        ow, oh = int(W * self.OVER), int(H * self.OVER)
        x0, y0 = (ow - W) // 2, (oh - H) // 2
        small = np.asarray(flat.resize((W // 4, H // 4), Image.BILINEAR))   # pad ring = mirrored, blurred continuation (no seam)
        px, py = x0 // 4 + 1, y0 // 4 + 1
        pad = np.pad(small, ((py, py), (px, px), (0, 0)), mode="reflect")
        tex = Image.fromarray(pad).filter(ImageFilter.GaussianBlur(2)).resize((ow, oh), Image.BILINEAR)
        tex = ImageChops.multiply(tex, Image.new("RGBA", (ow, oh), (190, 200, 210, 255)))
        if "tilt_fm" not in _C:                             # sharp frame feathered into the pad
            fm = Image.new("L", (W, H), 0)
            ImageDraw.Draw(fm).rectangle((10, 10, W - 11, H - 11), fill=255)
            _C["tilt_fm"] = fm.filter(ImageFilter.GaussianBlur(8))
        tex.paste(flat, (x0, y0), _C["tilt_fm"])
        if self.relief:
            m = getattr(self.S, "last_mask", None)
            if m is not None:
                lm = Image.new("L", (ow, oh), 0)
                lm.paste(m, (x0, y0))
                xx = np.arange(ow, dtype=np.float32)[None, :]
                yy = np.arange(oh, dtype=np.float32)[:, None]
                c = (-0.35 + 1.5 * k) * ow                   # light band sweeps west -> east over the shot
                band = np.exp(-(((xx + 0.45 * yy) - c) / (0.09 * ow)) ** 2)
                la = np.asarray(lm, np.float32) / 255.0
                lit = Image.fromarray((band * la * 70).astype(np.uint8))
                tex.paste(Image.new("RGBA", (ow, oh), (255, 236, 190, 255)), (0, 0), lit)
                edge = ImageChops.subtract(ImageChops.offset(lm, 0, 7), lm)       # extrusion wall under south-facing coasts
                sh = ImageChops.subtract(ImageChops.offset(lm, 4, 16), lm).filter(ImageFilter.GaussianBlur(5))
                tex.paste(Image.new("RGBA", (ow, oh), (0, 0, 0, 255)), (0, 0), sh.point(lambda v: int(v * 0.5)))
                tex.paste(Image.new("RGBA", (ow, oh), (16, 17, 19, 255)), (0, 0), edge)
        co = persp_coeffs(q, [(0, 0), (ow, 0), (ow, oh), (0, oh)])
        plane = tex.transform((W, H), Image.PERSPECTIVE, co, Image.BICUBIC)
        pm = Image.new("L", (W, H), 0)
        ImageDraw.Draw(pm).polygon(q, fill=255)
        pm = pm.filter(ImageFilter.GaussianBlur(1.2))
        im = self.sky().copy()
        im.paste(plane, (0, 0), pm)
        top = max(q[0][1], q[1][1])                         # horizon haze over the far edge
        hz = np.clip(1 - (np.arange(H, dtype=np.float32) - top) / 320.0, 0, 1) ** 1.6
        A = Image.fromarray(np.ascontiguousarray(np.broadcast_to((hz * 150)[:, None], (H, W))).astype(np.uint8))
        im.paste(Image.new("RGBA", (W, H), (36, 66, 86, 255)), (0, 0), A)
        g = Image.new("RGBA", (W, H), (0, 0, 0, 0))         # glowing far rim of the table
        ImageDraw.Draw(g).line([q[0], q[1]], fill=CYAN + (150,), width=4)
        im.alpha_composite(g.filter(ImageFilter.GaussianBlur(5)))
        footer(im, self.src)
        return im


# ----------------------------------------------------------------------------- room with one door (isometric)
GULF_BOX = (47.5, 56.9, 23.8, 30.6)                         # lon0, lon1, lat0, lat1 drawn on the room floor


class Room(Kind):
    def __init__(self, scene, spec):
        super().__init__(scene, spec)
        p = self.p
        self.t0 = float(p.get("at", 0.0))
        self.door_at = float(p.get("door_at", self.d * 0.5))
        self.n = max(int(p.get("tankers", 4)), 1)
        self.L, self.B, self.F = np.array((330.0, 560.0)), np.array((1080.0, 250.0)), np.array((640.0, 930.0))
        self.Hw = 300.0
        self.dv0, self.dv1 = 0.48, 0.66                     # door span on the east (B -> R) wall, in v units
        self.queue = bool(p.get("queue", False))
        self.bypass_at = float(p.get("bypass_at", -1.0))
        self.nby = int(p.get("bypass", 0)) if self.bypass_at >= 0 else 0
        if self.queue:                                      # 'back in the room': fully drawn on frame one, narrower door
            self.dv0, self.dv1 = 0.535, 0.615
            self.t0 -= 1.0
            if self.door_at <= 0.05:
                self.door_at = -1.0                         # already open
        self.ev(self.t0 + 0.05, "m_draw")
        self.ev(self.door_at, "m_thud")
        self.ev(self.door_at + 0.45, "m_pan")
        ports = [(53.0, 25.0), (50.2, 26.7), (48.9, 29.4), (51.6, 25.95)]   # Ruwais, Ras Tanura, Basra, Ras Laffan (lon, lat)
        self.ports = [self.uv(*ports[i % len(ports)]) for i in range(self.n)]
        self.tile = vlcc_tile(190, 38)
        self.route = [self.uv(*q) for q in ((54.6, 25.75), (55.9, 26.35), (56.45, 26.62))]   # sea route Ruwais -> Hormuz
        self.floor = self._floor()
        if self.queue:
            self.qtile = vlcc_tile(138, 30)
            dc = (self.dv0 + self.dv1) / 2
            way = [(1.30, dc), (0.97, dc)] + [self.uv(*q) for q in ((56.2, 26.62), (55.6, 26.35), (54.6, 26.0), (53.4, 26.35),
                                                                     (52.2, 26.95), (51.1, 27.6), (50.2, 28.4), (49.35, 29.1),
                                                                     (48.9, 29.5))]
            uvp = dense_uv(way, 240)
            self.q_uv = uvp
            self.q_xy = np.array([self.P(*q) for q in uvp])
            seg = np.hypot(*np.diff(self.q_xy, axis=0).T)
            self.q_s = np.concatenate([[0.0], np.cumsum(seg)])
            self.q_door = self._s_at_u(1.0)                 # arc length of the wall line from the far outside end
        self.pipes = []
        pipe_way = ([(49.7, 25.95), (49.0, 25.75), (48.2, 25.6), (47.5, 25.55), (46.6, 25.5)],      # Abqaiq -> west (East-West line)
                    [(53.75, 24.05), (54.8, 24.35), (55.7, 24.75), (56.33, 25.12), (56.9, 25.0), (57.4, 24.95)])  # Habshan -> Fujairah
        for i in range(self.nby):
            uvp = dense_uv([self.uv(*q) for q in pipe_way[i % 2]], 120)
            xy = np.array([self.P(*q) for q in uvp])
            sl = np.concatenate([[0.0], np.cumsum(np.hypot(*np.diff(xy, axis=0).T))])
            west = i % 2 == 0
            j = int(np.argmax(uvp[:, 0] <= 0.0)) if west else int(np.argmax(uvp[:, 0] >= 1.0))
            ta = self.bypass_at + i * 0.38
            hit = ta + 0.55 * sl[j] / sl[-1]
            self.pipes.append(dict(uv=uvp, xy=xy, s=sl, j=j, west=west, ta=ta, hit=hit))
            self.ev(ta, "m_draw")
            self.ev(hit, "m_thud")

    def _s_at_u(self, u):
        j = int(np.argmax(self.q_uv[:, 0] <= u))
        return float(self.q_s[j])

    def P(self, u, v):
        return self.L + u * (self.B - self.L) + v * (self.F - self.L)

    def uv(self, lon, lat):
        lo0, lo1, la0, la1 = GULF_BOX
        return ((lon - lo0) / (lo1 - lo0), (la1 - lat) / (la1 - la0))

    def _floor(self):
        """navy floor with the Gulf's land faint on it (affine map of lon/lat into the floor parallelogram)."""
        lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(lay)
        R = self.P(1, 1)
        d.polygon([tuple(self.L), tuple(self.B), tuple(R), tuple(self.F)], fill=(10, 24, 38, 255))
        for i in range(1, 10):                              # faint floor grid
            k = i / 10
            d.line([tuple(self.P(k, 0)), tuple(self.P(k, 1))], fill=(40, 70, 96, 70), width=1)
            d.line([tuple(self.P(0, k)), tuple(self.P(1, k))], fill=(40, 70, 96, 70), width=1)
        lo0, lo1, la0, la1 = GULF_BOX
        land = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ld = ImageDraw.Draw(land)
        for ring in lonlat_polys(1):
            if ring[:, 0].max() < lo0 - 2 or ring[:, 0].min() > lo1 + 2 or ring[:, 1].max() < la0 - 2 or ring[:, 1].min() > la1 + 2:
                continue
            u = np.clip((ring[:, 0] - lo0) / (lo1 - lo0), 0, 1)
            v = np.clip((la1 - ring[:, 1]) / (la1 - la0), 0, 1)
            pts = self.L[None, :] + u[:, None] * (self.B - self.L)[None, :] + v[:, None] * (self.F - self.L)[None, :]
            pl = [tuple(q) for q in pts.tolist()]
            if len(pl) > 2:
                ld.polygon(pl, fill=(52, 56, 60, 200))
        lay.alpha_composite(land)
        bd = ImageDraw.Draw(lay)
        for ring in lonlat_polys(1):
            if ring[:, 0].max() < lo0 - 2 or ring[:, 0].min() > lo1 + 2 or ring[:, 1].max() < la0 - 2 or ring[:, 1].min() > la1 + 2:
                continue
            u = (ring[:, 0] - lo0) / (lo1 - lo0)
            v = (la1 - ring[:, 1]) / (la1 - la0)
            ok = (u > 0.003) & (u < 0.997) & (v > 0.003) & (v < 0.997)
            pts = self.L[None, :] + u[:, None] * (self.B - self.L)[None, :] + v[:, None] * (self.F - self.L)[None, :]
            seg = []
            for q, o in zip(pts.tolist(), ok):              # coastline only inside the floor (no ruler lines on the floor edge)
                if o:
                    seg.append(tuple(q))
                else:
                    if len(seg) > 1:
                        bd.line(seg, fill=GOLD + (130,), width=2)
                    seg = []
            if len(seg) > 1:
                bd.line(seg, fill=GOLD + (130,), width=2)
        return lay

    def wall(self, a, b):
        return [tuple(a), tuple(b), (b[0], b[1] - self.Hw), (a[0], a[1] - self.Hw)]

    def frame(self, t):
        from .maps import cum_len, upto
        im = backdrop().copy()
        R = self.P(1, 1)
        up = np.array((0.0, self.Hw))
        ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        od = ImageDraw.Draw(ov)
        wk = prog(t, self.t0 - 0.3, self.t0 + 0.45)
        for wa, wb in ((self.L, self.B), (self.B, R)):      # the two back walls (navy panels, gold line work)
            od.polygon(self.wall(wa, wb), fill=(14, 24, 38, int(240 * wk)))
        for i in range(1, 8):
            k = i / 8
            a = self.P(k, 0)
            od.line([tuple(a), tuple(a - up)], fill=GOLD + (int(55 * wk),), width=1)
            b = self.P(1, k)
            if not (self.dv0 - 0.04 < k < self.dv1 + 0.04):
                od.line([tuple(b), tuple(b - up)], fill=GOLD + (int(55 * wk),), width=1)
        im.alpha_composite(ov)
        fk = prog(t, self.t0 - 0.3, self.t0 + 0.5)
        fl = self.floor
        if fk < 1:
            fl = fl.copy()
            fl.putalpha(fl.getchannel("A").point(lambda v: int(v * fk)))
        im.alpha_composite(fl)
        ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        od = ImageDraw.Draw(ov)
        door = prog(t, self.door_at, self.door_at + 0.55)   # 0 closed -> 1 open (90 deg)
        dA, dB = self.P(1, self.dv0), self.P(1, self.dv1)
        dh = self.Hw * 0.74
        hole = [tuple(dA), tuple(dB), tuple(dB - (0, dh)), tuple(dA - (0, dh))]
        od.polygon(hole, fill=(255, 214, 140, int(255 * door)) if door > 0 else (24, 34, 46, int(255 * wk)))
        if door > 0:                                        # warm light spills in across the floor
            lit = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            lg = ImageDraw.Draw(lit)
            sp = [tuple(dA), tuple(dB), tuple(self.P(0.55, self.dv1 + 0.2)), tuple(self.P(0.55, self.dv0 - 0.14))]
            lg.polygon(sp, fill=(255, 200, 120, int(110 * door)))
            lg.polygon(hole, fill=(255, 220, 150, int(200 * door)))
            ov.alpha_composite(lit.filter(ImageFilter.GaussianBlur(18)))
        draw_k = prog(t, self.t0 - 0.35, self.t0 + 0.6)     # gold edges draw in (already a third drawn on frame one)
        edges = [[self.L, self.B, R], [self.L, self.L - up], [self.B, self.B - up], [R, R - up],
                 [self.L - up, self.B - up, R - up], [R, self.F, self.L]]
        for e in edges:
            pl = np.array(e, float)
            pts = upto(pl, cum_len(pl), draw_k)
            if len(pts) > 1:
                od.line(pts, fill=GOLD + (235,), width=4, joint="curve")
        od.line([tuple(dA), tuple(dA - (0, dh)), tuple(dB - (0, dh)), tuple(dB)], fill=GOLD + (int(255 * draw_k),), width=4)
        ang = door * math.pi * 0.5                          # door leaf hinged at dB swings out of the room (+u)
        span = self.dv1 - self.dv0
        fpt = self.P(1.0 + math.sin(ang) * span * 1.1, self.dv1 - math.cos(ang) * span)
        leaf = [tuple(dB), tuple(fpt), tuple(fpt - (0, dh)), tuple(dB - (0, dh))]
        od.polygon(leaf, fill=mix((30, 42, 58), (120, 92, 46), door) + (255,), outline=GOLD + (int(255 * draw_k),))
        im.alpha_composite(ov)
        if self.queue:
            self.draw_queue(im, t)
            self.draw_pipes(im, t)
            self.parapet(im)
            self.draw_pipes(im, t, outside=True)
            im = push_crop(im, 1.0 + 0.06 * ease(t / self.d))
            footer(im, self.src)
            return im
        mv = prog(t, self.door_at + 0.3, self.d - 0.02)     # the first tanker sails to the door and out into the light
        door_in = np.array((0.96, (self.dv0 + self.dv1) / 2))
        for i, (u, v) in enumerate(self.ports):
            ta = self.t0 + 0.1 + i * 0.15
            k = out_back((t - ta) / 0.35)
            if k <= 0:
                continue
            pos = np.array((u, v), float) + 0.006 * math.sin(2.2 * t + i)
            alpha, look = 1.0, door_in
            if i == 0 and mv > 0:
                route = [np.array((u, v))] + [np.array(q) for q in self.route] + [door_in, door_in + (0.3, 0.0)]
                s_ = mv * (len(route) - 1)
                j = min(int(s_), len(route) - 2)
                pos = route[j] + (route[j + 1] - route[j]) * (s_ - j)
                alpha = 1 - prog(pos[0], 1.0, 1.16)
                look = route[j + 1] + (0.01, 0)
            c = self.P(*pos)
            tg = self.P(*look) - c
            a = math.degrees(math.atan2(-tg[1], tg[0]))
            sc = min(k, 1.15)
            tl = self.tile.resize((max(int(self.tile.width * sc), 2), max(int(self.tile.height * sc), 2)), Image.BILINEAR)
            tl = tl.rotate(a, resample=Image.BICUBIC, expand=True)
            if alpha < 1:
                tl.putalpha(tl.getchannel("A").point(lambda q_: int(q_ * max(alpha, 0))))
            g = Image.new("RGBA", (W, H), (0, 0, 0, 0))     # soft gold glow under each loaded tanker
            ImageDraw.Draw(g).ellipse((c[0] - 70, c[1] - 30, c[0] + 70, c[1] + 30), fill=GOLD + (int(70 * min(k, 1) * alpha),))
            im.alpha_composite(g.filter(ImageFilter.GaussianBlur(14)))
            im.alpha_composite(tl, (int(c[0] - tl.width / 2), int(c[1] - tl.height / 2)))
        im = push_crop(im, 1.0 + 0.06 * ease(t / self.d))
        footer(im, self.src)
        return im


    def creep(self, t):
        """queue advance in px: slow stop-and-go, never backwards."""
        return 34.0 * t + 9.0 * math.sin(2.6 * t)

    def draw_queue(self, im, t):
        """n tankers nose-to-tail along the sea route, creeping to the narrow door; the lead squeezes out into the light."""
        gap = self.qtile.width - 20 + 9                    # hull length + a short gap: nose to tail
        s_lead = self.q_door + 0.55 * gap - self.creep(t)
        for i in reversed(range(self.n)):
            s_ = s_lead + i * gap
            if s_ > self.q_s[-1] - 8:
                continue
            tail_a = 1 - prog(s_, self.q_s[-1] - 90, self.q_s[-1] - 8)   # the far end fades in, never pops
            j = min(int(np.searchsorted(self.q_s, s_)), len(self.q_s) - 1)
            j0 = max(j - 1, 0)
            f = (s_ - self.q_s[j0]) / max(self.q_s[j] - self.q_s[j0], 1e-6)
            c = self.q_xy[j0] + (self.q_xy[j] - self.q_xy[j0]) * f
            u = self.q_uv[j0][0] + (self.q_uv[j][0] - self.q_uv[j0][0]) * f
            ahead = self.q_xy[max(j0 - 6, 0)] - c        # bow points toward the door (lower s)
            a = math.degrees(math.atan2(-ahead[1], ahead[0])) if np.hypot(*ahead) > 1 else 30.0
            alpha = (1 - prog(u, 1.0, 1.12)) * tail_a
            if alpha <= 0:
                continue
            col, ga = (GOLD, 80) if i == 0 else ((220, 70, 50), 60 + int(25 * math.sin(6 * t + i)))
            soft_glow(im, c, 62, 26, col, int(ga * alpha), 12)
            tl = self.qtile.rotate(a, resample=Image.BICUBIC, expand=True)
            if alpha < 1:
                tl.putalpha(tl.getchannel("A").point(lambda q_: int(q_ * alpha)))
            im.alpha_composite(tl, (int(c[0] - tl.width / 2), int(c[1] - tl.height / 2)))

    def parapet(self, im):
        """low front walls (west + south edges) so a pipe has something to punch through on the near side."""
        R = self.P(1, 1)
        hp = 38.0
        lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(lay)
        for a, b in ((self.L, self.F), (self.F, R)):
            d.polygon([tuple(a), tuple(b), (b[0], b[1] - hp), (a[0], a[1] - hp)], fill=(16, 28, 44, 150))
            d.line([(a[0], a[1] - hp), (b[0], b[1] - hp)], fill=GOLD + (200,), width=3)
        for k in (0.0, 1.0):
            q = self.P(0, k)
            d.line([tuple(q), (q[0], q[1] - hp)], fill=GOLD + (200,), width=3)
        d.line([tuple(R), (R[0], R[1] - hp)], fill=GOLD + (200,), width=3)
        im.alpha_composite(lay)

    def draw_pipes(self, im, t, outside=False):
        """bypass pipelines: a gold pipe grows from the producer, punches through a wall (cracks + dust), oil pulses outward.
        inside pass = floor part (+ east-wall hole); outside pass (after the parapet) = west pipe beyond the near wall + its burst."""
        from .maps import upto
        for p_ in self.pipes:
            k = prog(t, p_["ta"], p_["ta"] + 0.55)
            if k <= 0:
                continue
            xy, sl, j, west = p_["xy"], p_["s"], p_["j"], p_["west"]
            if not outside:                                 # pump station at the producer end pops in first
                pk = out_back((t - p_["ta"]) / 0.3)
                if pk > 0:
                    x0_, y0_ = xy[0]
                    r_ = 17 * min(pk, 1.2)
                    soft_glow(im, (x0_, y0_), 30, 22, GOLD, 110, 8)
                    ImageDraw.Draw(im).ellipse((x0_ - r_, y0_ - r_ * 0.6, x0_ + r_, y0_ + r_ * 0.6), fill=(16, 18, 22, 255),
                                               outline=GOLD + (255,), width=4)
                part, psl = xy[: j + 1], sl[: j + 1]
            elif west:
                part, psl = xy[j:], sl[j:]
            else:
                part, psl = xy[:0], sl[:0]                  # east pipe runs on behind the wall: hidden
            head = sl[-1] * k
            if len(part) > 1 and head > psl[0]:
                pts = upto(part, psl - psl[0], min((head - psl[0]) / max(psl[-1] - psl[0], 1e-6), 1.0))
                if len(pts) > 1:
                    d = ImageDraw.Draw(im)
                    d.line(pts, fill=(16, 18, 22, 255), width=21, joint="curve")
                    d.line(pts, fill=GOLD + (255,), width=13, joint="curve")
                    d.line(pts, fill=(255, 226, 130, 255), width=3, joint="curve")
                    if k < 1 and head <= psl[-1]:
                        soft_glow(im, pts[-1], 22, 22, (255, 230, 150), 200, 8)
            if k >= 1:                                      # oil pulses flow out along the visible pipe
                hi = len(xy) - 1 if (west and outside) else j
                lo = j if (west and outside) else 0
                if hi > lo:
                    for m in range(3):
                        f = ((t - p_["ta"] - 0.55) * 0.8 + m / 3) % 1
                        px, py = xy[lo + int(f * (hi - lo))]
                        ImageDraw.Draw(im).ellipse((px - 5, py - 5, px + 5, py + 5), fill=(255, 238, 170, 255))
            dk = t - p_["hit"]
            if dk < 0 or outside != west:                   # burst drawn once: west on the outside pass, east on the inside pass
                continue
            q = xy[j]
            d = ImageDraw.Draw(im)
            if not west:                                    # hole in the east wall base
                d.ellipse((q[0] - 14, q[1] - 24, q[0] + 14, q[1] + 4), fill=(8, 10, 14, 255), outline=GOLD + (255,), width=3)
            rng = np.random.default_rng(7 + j)
            for a in rng.uniform(-2.9, -0.25, 6):           # cracks radiate up the wall
                ln = rng.uniform(26, 58) * min(dk / 0.12, 1.0)
                d.line([(q[0], q[1] - 10), (q[0] + math.cos(a) * ln, q[1] - 10 + math.sin(a) * ln)], fill=(150, 132, 96, 230), width=2)
            if dk < 0.9:                                    # dust puff
                g = Image.new("RGBA", (W, H), (0, 0, 0, 0))
                gd = ImageDraw.Draw(g)
                for m in range(16):
                    a = rng.uniform(0, 2 * math.pi)
                    r_ = rng.uniform(60, 190) * (1 - math.exp(-dk * 4.5)) / 4.5 * 3
                    px, py = q[0] + math.cos(a) * r_, q[1] - 10 + math.sin(a) * r_ * 0.6 - 30 * dk
                    rad = 7 + 22 * dk
                    gd.ellipse((px - rad, py - rad, px + rad, py + rad), fill=(196, 176, 140, int(150 * (1 - dk / 0.9))))
                im.alpha_composite(g.filter(ImageFilter.GaussianBlur(5)))


def soft_glow(im, c, rx, ry, col, a, blur):
    """blurred ellipse composited from a small local patch (a full-frame blur per glow costs ~0.25 s)."""
    pad = int(blur * 3)
    w_, h_ = int(2 * rx + 2 * pad), int(2 * ry + 2 * pad)
    g = Image.new("RGBA", (w_, h_), col + (0,))
    ImageDraw.Draw(g).ellipse((pad, pad, pad + 2 * rx, pad + 2 * ry), fill=col + (int(a),))
    g = g.filter(ImageFilter.GaussianBlur(blur))
    x, y = int(c[0] - rx - pad), int(c[1] - ry - pad)
    if x >= 0 and y >= 0 and x + w_ <= W and y + h_ <= H:
        im.alpha_composite(g, (x, y))
    else:                                               # partly off-frame: paste onto a full-frame layer (paste clips)
        lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        lay.paste(g, (x, y))
        im.alpha_composite(lay)


def dense_uv(way, n):
    """resample a uv polyline to n points evenly by uv length."""
    a = np.array(way, float)
    sl = np.concatenate([[0.0], np.cumsum(np.hypot(*np.diff(a, axis=0).T))])
    q = np.linspace(0, sl[-1], n)
    return np.stack([np.interp(q, sl, a[:, 0]), np.interp(q, sl, a[:, 1])], 1)


# ----------------------------------------------------------------------------- side-view supertanker cutaway (loading)
def side_hull(x0, x1, deck, keel):
    """side profile of a tanker hull, stern at x0 (left), raked bow at x1."""
    k = (keel - deck) / 270.0
    return [(x0 + 10, deck), (x1 - 60 * k, deck), (x1, deck - 14 * k), (x1 - 40 * k, keel - 40 * k), (x1 - 110 * k, keel),
            (x0 + 40 * k, keel), (x0, keel - 70 * k), (x0 + 4, deck)]


class Cutaway(Kind):
    def __init__(self, scene, spec):
        super().__init__(scene, spec)
        p = self.p
        self.nt = max(int(p.get("tanks", 5)), 1)
        self.t0, self.dur = float(p.get("at", 0.1)), float(p.get("dur", self.d * 0.8))
        self.jetty, self.cap = bool(p.get("jetty", True)), str(p.get("cap", "") or "")
        self.lng = str(p.get("ship", "vlcc")).lower() == "lng"     # LNG carrier: spherical Moss tanks, icy fill, frost
        self.wl = 640                                       # waterline (screen y)
        self.arm_on = self.t0 + 0.45
        self.fill0 = self.arm_on + 0.08
        self.ft = max(self.t0 + self.dur - self.fill0, 0.5) / self.nt
        self.ev(0.05, "m_pan")
        self.ev(self.arm_on, "m_thud")
        self.ev(self.fill0 + self.ft * self.nt - 0.05, "m_ping")

    def frame(self, t):
        im = backdrop().copy()
        ox = -70 * ease(t / self.d)                          # camera tracks along the hull
        fullk = prog(t, self.fill0, self.fill0 + self.ft * self.nt)
        sink = (30 if self.lng else 46) * fullk
        x0, x1 = 300 + ox, 1600 + ox
        deck, keel = 430 + sink, 700 + sink
        tx, ty = 690 + ox * 0.6, 190
        if self.jetty:                                      # jetty behind the ship: terminal skyline, piles, deck, loading tower
            jl = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            jd = ImageDraw.Draw(jl)
            for j, (bx, bw, bh) in enumerate(((60, 150, 70), (240, 110, 52), (1300, 170, 80), (1500, 120, 58), (1700, 150, 66))):
                bx += ox * 0.3                              # storage tanks of the terminal (far, slow parallax)
                jd.rectangle((bx, 548 - bh, bx + bw, 548), fill=(22, 30, 40, 255))
                jd.ellipse((bx, 548 - bh - 12, bx + bw, 548 - bh + 12), fill=(30, 40, 52, 255))
            fx = 1220 + ox * 0.3                            # flare stack with a flickering flame
            jd.rectangle((fx, 300, fx + 10, 548), fill=(26, 34, 44, 255))
            fl_ = 1 + 0.25 * math.sin(t * 23) + 0.15 * math.sin(t * 37)
            jd.ellipse((fx - 9 * fl_, 300 - 34 * fl_, fx + 19 * fl_, 302), fill=(255, 170, 60, 230))
            jd.ellipse((fx - 2, 300 - 18 * fl_, fx + 12, 302), fill=(255, 236, 170, 255))
            for px in range(80, 2000, 150):
                jd.rectangle((px + ox * 0.6, 560, px + 14 + ox * 0.6, self.wl + 40), fill=(34, 40, 48, 255))
            jd.rectangle((0, 548, W, 566), fill=(46, 52, 60, 255))
            jd.rectangle((tx - 16, ty - 10, tx + 16, 560), fill=(46, 52, 60, 255), outline=GOLD + (140,), width=2)
            for y in range(ty + 10, 550, 40):
                jd.line((tx - 16, y, tx + 16, y + 40), fill=GOLD + (90,), width=2)
            im.alpha_composite(jl)
        hull = side_hull(x0, x1, deck, keel)
        hl = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        hd = ImageDraw.Draw(hl)
        hd.polygon(hull, fill=(58, 62, 70, 255))
        red = Image.new("L", (W, H), 0)                     # red antifouling below the loaded waterline
        ImageDraw.Draw(red).rectangle((0, self.wl + 4, W, H), fill=255)
        red = ImageChops.offset(red, 0, int(sink - 46))
        hm = Image.new("L", (W, H), 0)
        ImageDraw.Draw(hm).polygon(hull, fill=255)
        hl.paste(Image.new("RGBA", (W, H), (150, 44, 38, 255)), (0, 0), ImageChops.multiply(red, hm))
        hd.line(hull + hull[:1], fill=(16, 18, 22, 255), width=4)
        ix0, ix1, iy0, iy1 = x0 + 190, x1 - 170, deck + 22, keel - 26   # the cut-away: cargo tanks
        tw = (ix1 - ix0) / self.nt
        if self.lng:                                        # cut-away band only as deep as the spheres (no empty void below)
            iy1 = deck + min(tw * 0.44, 112) * 1.4 + 18
        hd.rectangle((ix0 - 8, iy0 - 8, ix1 + 8, iy1 + 8), fill=(12, 16, 22, 255), outline=GOLD + (255,), width=3)
        if self.lng:
            self.moss(hl, t, ix0, tw, deck)
        for i in range(self.nt if not self.lng else 0):
            a, b = ix0 + i * tw + 5, ix0 + (i + 1) * tw - 5
            k = ease((t - self.fill0 - i * self.ft) / self.ft)
            hd.rectangle((a, iy0, b, iy1), fill=(18, 24, 32, 255), outline=(120, 96, 30, 255), width=2)
            if k > 0:
                top = iy1 - (iy1 - iy0 - 6) * k
                wob = 4 * math.sin(t * 9 + i) * (1 - k)
                hd.polygon([(a + 2, iy1 - 2), (b - 2, iy1 - 2), (b - 2, top + wob), (a + 2, top - wob)], fill=(214, 166, 36, 255))
                hd.line((a + 2, top - wob, b - 2, top + wob), fill=(255, 226, 130, 255), width=3)
        sx = x0 + 30                                        # superstructure + funnel at the stern
        hd.rectangle((sx, deck - 120, sx + 120, deck), fill=(232, 232, 232, 255), outline=(16, 18, 22, 255), width=3)
        hd.rectangle((sx - 14, deck - 128, sx + 134, deck - 112), fill=(232, 232, 232, 255), outline=(16, 18, 22, 255), width=2)
        for wx in range(int(sx + 6), int(sx + 118), 18):    # bridge windows + two rows of portholes
            hd.rectangle((wx, deck - 106, wx + 11, deck - 94), fill=(40, 60, 80, 255))
        for wy in (deck - 70, deck - 42):
            for wx in range(int(sx + 14), int(sx + 110), 24):
                hd.ellipse((wx, wy - 5, wx + 10, wy + 5), fill=(70, 84, 100, 255))
        hd.polygon([(sx + 70, deck - 120), (sx + 110, deck - 120), (sx + 104, deck - 170), (sx + 76, deck - 170)], fill=(36, 40, 46, 255))
        hd.rectangle((sx + 76, deck - 170, sx + 104, deck - 158), fill=GOLD + (255,))
        dm = x1 - 100                                       # draft marks on the bow
        for j in range(7):
            y = keel - 30 - j * 22
            hd.line((dm, y, dm + 16, y), fill=(235, 235, 235, 255), width=3)
        if not self.lng:
            hd.line((ix0, deck, ix1, deck), fill=GOLD + (255,), width=3)
        im.alpha_composite(hl)
        mx, my = (ix0 + ix1) / 2 + 60, deck - 6             # loading arm swings from the tower down onto the manifold
        if self.lng:                                        # LNG manifold sits in the V between the 2nd and 3rd dome
            r_ = min(tw * 0.44, 112)
            mx, my = ix0 + tw * (self.nt // 2), deck + r_ * 0.4 - r_ * 0.95
            md = ImageDraw.Draw(im)
            md.rectangle((mx - 22, my, mx + 22, deck), fill=(226, 228, 232, 255), outline=(16, 18, 22, 255), width=3)
            md.rectangle((mx - 30, my - 8, mx + 30, my + 4), fill=GOLD + (255,), outline=(16, 18, 22, 255), width=2)
        ak = out_back((t - self.t0) / max(self.arm_on - self.t0, 0.1))
        far = (tx - 40, ty - 300)                           # parked: pointing up beside the tower
        tip = (far[0] + (mx - far[0]) * ak, far[1] + (my - far[1]) * ak)
        elbow = ((tx + tip[0]) / 2 + 20, min(ty, tip[1]) - 110)
        ad = ImageDraw.Draw(im)
        ad.line([(tx, ty), elbow, tip], fill=(16, 18, 22, 255), width=16, joint="curve")
        ad.line([(tx, ty), elbow, tip], fill=GOLD + (255,), width=9, joint="curve")
        ad.ellipse((tx - 12, ty - 12, tx + 12, ty + 12), fill=(236, 236, 236, 255))
        ad.ellipse((elbow[0] - 9, elbow[1] - 9, elbow[0] + 9, elbow[1] + 9), fill=(236, 236, 236, 255))
        pulse = (225, 248, 255, 255) if self.lng else (255, 230, 140, 255)
        if self.arm_on <= t and fullk < 1:                  # cargo pulses through the arm while loading
            ph = (t * 2.4) % 1
            for q in (ph, (ph + 0.5) % 1):
                a_, b_, u = ((tx, ty), elbow, q * 2) if q < 0.5 else (elbow, tip, (q - 0.5) * 2)
                px, py = a_[0] + (b_[0] - a_[0]) * u, a_[1] + (b_[1] - a_[1]) * u
                ad.ellipse((px - 7, py - 7, px + 7, py + 7), fill=pulse)
        if self.lng and t >= self.arm_on:                   # frost on the arm + manifold: cold vapour + sparkles
            fr = prog(t, self.arm_on, self.arm_on + 1.2)
            soft_glow(im, tip, 46, 26, (220, 240, 255), int(110 * fr * (0.8 + 0.2 * math.sin(t * 7))), 12)
            rng = np.random.default_rng(3)
            for m in range(14):
                u = rng.uniform(0, 1)
                a_, b_, uu = ((tx, ty), elbow, u * 2) if u < 0.5 else (elbow, tip, (u - 0.5) * 2)
                if u > fr:                                  # frost creeps from the tower down to the ship
                    continue
                px, py = a_[0] + (b_[0] - a_[0]) * uu + rng.uniform(-8, 8), a_[1] + (b_[1] - a_[1]) * uu + rng.uniform(-8, 8)
                tw_ = 0.5 + 0.5 * math.sin(t * rng.uniform(6, 11) + m)
                sparkle(ad, px, py, 4 + 6 * tw_, (235, 250, 255, int(120 + 135 * tw_)))
        wa = Image.new("RGBA", (W, H), (0, 0, 0, 0))        # water in front: translucent so the cut-away stays readable
        wd = ImageDraw.Draw(wa)
        xs_ = list(range(0, W + 20, 20))
        ys = [self.wl + 5 * math.sin(x / 60 + t * 3) for x in xs_]
        wd.polygon(list(zip(xs_, ys)) + [(W, H), (0, H)], fill=(14, 50, 72, 120))
        wd.line(list(zip(xs_, ys)), fill=CYAN + (200,), width=3)
        im.alpha_composite(wa)
        if self.cap:
            from .maps import pill
            ca = prog(t, self.fill0 + 0.2, self.fill0 + 0.6)
            if ca > 0:
                pill(im, ((ix0 + ix1) / 2, keel + 110), self.cap, 30, anchor="m", alpha=ca)
        footer(im, self.src)
        return im


def sparkle(d, x, y, r, col):
    """4-point frost star."""
    d.line((x - r, y, x + r, y), fill=col, width=2)
    d.line((x, y - r, x, y + r), fill=col, width=2)
    d.ellipse((x - 2, y - 2, x + 2, y + 2), fill=col)


def _moss(self, hl, t, ix0, tw, deck):
    """LNG carrier: spherical Moss tanks (domes above the deck, cut away), each fills with icy LNG in turn, frost on the rims."""
    hd = ImageDraw.Draw(hl)
    r = min(tw * 0.44, 112)
    cy = deck + r * 0.40                                  # the domes stand well above the deck (Moss silhouette)
    hd.line((ix0 - 8, deck, ix0 + tw * self.nt + 8, deck), fill=(16, 18, 22, 255), width=4)
    for i in range(self.nt):
        cx = ix0 + (i + 0.5) * tw
        hd.ellipse((cx - r - 14, cy - r - 14, cx + r + 14, cy + r + 14), fill=(226, 228, 232, 255), outline=(16, 18, 22, 255), width=4)
        hd.ellipse((cx - r - 3, cy - r - 3, cx + r + 3, cy + r + 3), fill=(40, 46, 56, 255))
        hd.ellipse((cx - r, cy - r, cx + r, cy + r), fill=(14, 20, 28, 255), outline=GOLD + (255,), width=3)
        hd.rectangle((cx - 9, cy - r - 30, cx + 9, cy - r - 12), fill=(226, 228, 232, 255), outline=(16, 18, 22, 255), width=2)
        k = ease((t - self.fill0 - i * self.ft) / self.ft)
        if k > 0:
            lay = Image.new("RGBA", hl.size, (0, 0, 0, 0))
            ld = ImageDraw.Draw(lay)
            top = cy + r - 2 * r * k
            wob = 4 * math.sin(t * 9 + i) * (1 - k)
            ld.polygon([(cx - r, cy + r), (cx + r, cy + r), (cx + r, top + wob), (cx - r, top - wob)], fill=(196, 232, 248, 255))
            ld.line((cx - r, top - wob, cx + r, top + wob), fill=(245, 253, 255, 255), width=3)
            m = Image.new("L", hl.size, 0)
            ImageDraw.Draw(m).ellipse((cx - r + 3, cy - r + 3, cx + r - 3, cy + r - 3), fill=255)
            hl.paste(lay, (0, 0), ImageChops.multiply(lay.getchannel("A"), m))
            hd = ImageDraw.Draw(hl)
            hd.arc((cx - r * 0.72, cy - r * 0.72, cx + r * 0.72, cy + r * 0.72), 200, 250, fill=(255, 255, 255, 160), width=4)
            rng = np.random.default_rng(11 + i)
            for a in rng.uniform(math.pi * 1.05, math.pi * 1.95, 5):   # frost glints on the upper rim of a cold tank
                if k < 0.35:
                    break
                tw_ = 0.5 + 0.5 * math.sin(t * 8 + a * 5)
                sparkle(hd, cx + math.cos(a) * (r + 6), cy + math.sin(a) * (r + 6), 3 + 6 * tw_, (235, 250, 255, int(110 + 145 * tw_)))


Cutaway.moss = _moss


# ----------------------------------------------------------------------------- lineup: supertankers bow-to-stern across the strait
def _ship_poly(x, y, L, B):
    """top-down VLCC heading +x, stern at x."""
    return [(x + L, y), (x + L * 0.88, y - B / 2), (x + 2, y - B / 2), (x, y - B / 2 + B * 0.15), (x, y + B / 2 - B * 0.15),
            (x + 2, y + B / 2), (x + L * 0.88, y + B / 2)]


class Lineup(Kind):
    def __init__(self, scene, spec):
        super().__init__(scene, spec)
        p = self.p
        self.n = max(int(p.get("count", 100)), 2)
        self.t0, self.dur = float(p.get("at", 0.1)), float(p.get("dur", self.d * 0.65))
        self.north, self.south = str(p.get("north", "") or ""), str(p.get("south", "") or "")
        self.cap = str(p.get("cap", "") or "")
        self.drop = [self.t0 + self.dur * math.sqrt(i / self.n) for i in range(self.n)]   # faster and faster
        for tl in self.drop[:3]:
            self.ev(tl + 0.05, "m_draw")
        self.ev(self.t0 + self.dur * 0.35, "m_pan")
        self.ev(self.drop[-1] + 0.12, "m_ping")
        self.jag = np.random.default_rng(5).random(64)

    def placed(self, t):
        return sum(1 for tl in self.drop if t >= tl)

    def coast(self, d, xs, side, s, ox):
        """vertical jagged coast at world x `xs` (ship units), land on `side` (-1 left / +1 right)."""
        pts = []
        for j, y in enumerate(range(-40, H + 80, 40)):
            jx = (self.jag[(j + (0 if side < 0 else 31)) % 64] - 0.5) * 22 + 10 * math.sin(j * 0.7)
            pts.append((xs * s + ox + side * (14 + jx), y))
        far = -400 if side < 0 else W + 400
        d.polygon(pts + [(far, H + 80), (far, -40)], fill=LAND + (255,))
        d.line(pts, fill=GOLD + (230,), width=3)

    LENS_C, LENS_R, LENS_S = (W // 2, 795), 200, 175.0   # magnifier under the line: real hull detail once ships get small

    def lens(self, im, t, s, ox, ycl):
        """Pilot r1 fault: pulled out to 100 ships the line is a 19 px hairline on an empty sea (blackdetect 1.1 s). A round
        magnifier rises under it once ships are small, tracking the newest ship while the line grows, then gliding to the middle:
        close-up hulls (bridge, deck line, wake) so the frame stays full and every dot still reads as a 330 m supertanker."""
        a = prog(-s, -70.0, -56.0)
        n = self.placed(t)
        if a <= 0 or not n:
            return
        fin = prog(t, self.drop[-1] + 0.1, self.drop[-1] + 0.9)
        f = (n - 1.5) + ((self.n / 2) - (n - 1.5)) * ease(fin)
        R, S = self.LENS_R, self.LENS_S
        cx, cy = self.LENS_C
        cy += (1 - out_back(a)) * 60
        lay = Image.new("RGBA", (2 * R, 2 * R), (24, 62, 92, 255))
        ld = ImageDraw.Draw(lay)
        for j in range(9):                                  # water streaks drift in the lens too
            yy = 30 + j * 37
            xx = ((j * 97 + t * 140) % (2 * R + 120)) - 60
            ld.line((xx, yy, xx + 46, yy), fill=(50, 100, 135, 110), width=2)
        B = 0.2 * S
        for i in range(int(f) - 2, int(f) + 3):
            if i < 0 or i >= n:
                continue
            x = R + (i - f) * S - S / 2 + 0.015 * S
            L = 0.97 * S
            ld.line((x + L, R + B * 0.6, x + L + 70, R + B * 1.6), fill=(200, 220, 235, 90), width=3)   # wake off the stern side
            ld.polygon(_ship_poly(x + 4, R + 5, L, B), fill=(0, 0, 0, 140))
            ld.polygon(_ship_poly(x, R, L, B), fill=(150, 156, 168, 255))
            ld.line((x + L * 0.18, R, x + L * 0.86, R), fill=GOLD + (255,), width=3)
            for q in range(5):                              # tank hatches
                hx = x + L * (0.24 + q * 0.12)
                ld.rectangle((hx, R - B * 0.22, hx + L * 0.06, R + B * 0.22), outline=(90, 96, 108, 255), width=2)
            ld.rectangle((x + L * 0.03, R - B * 0.32, x + L * 0.13, R + B * 0.32), fill=(236, 236, 236, 255))
        m = Image.new("L", (2 * R, 2 * R), 0)
        ImageDraw.Draw(m).ellipse((0, 0, 2 * R - 1, 2 * R - 1), fill=int(255 * min(a, 1)))
        lay.putalpha(m)
        lx = ox + (f + 0.5) * s                             # where the lens looks on the line
        od = ImageDraw.Draw(im, "RGBA")
        al = int(220 * min(a, 1))
        od.line((lx, ycl + 8, cx, cy - R), fill=GOLD + (al,), width=3)
        od.ellipse((lx - 2.6 * s, ycl - 14, lx + 2.6 * s, ycl + 14), outline=GOLD + (al,), width=3)
        im.alpha_composite(lay, (int(cx - R), int(cy - R)))
        od = ImageDraw.Draw(im, "RGBA")
        od.ellipse((cx - R, cy - R, cx + R, cy + R), outline=GOLD + (al,), width=5)

    def frame(self, t):
        from .tech import font
        from .maps import ANTON, MONT, pill, dash_line
        im = backdrop().copy()
        k = max(t - self.t0, 0) / self.dur
        nf = self.n * min(k, 1) ** 2                       # continuous count of placed ships (matches the sqrt drop times)
        width = max(9.0, min(nf * 1.25 + 6, self.n + 12.0))
        fin = prog(t, self.t0 + self.dur, self.t0 + self.dur + 0.5)
        s = W / width                                       # px per ship length (one unit = one ship)
        ox = 4.5 * s                                        # the north coast stays near the left edge while the line grows
        ox += ((W - self.n * s) / 2 - ox) * fin            # then the whole line centres coast to coast
        ycl = 560
        sea = Image.new("RGBA", (W, H), (0, 0, 0, 0))      # the strait's lit water band behind the line (pilot r1: frame too dark)
        ImageDraw.Draw(sea).rectangle((0, ycl - 230, W, ycl + 390), fill=(34, 86, 122, 120))
        im.alpha_composite(sea.filter(ImageFilter.GaussianBlur(90)))
        d = ImageDraw.Draw(im)
        for j in range(26):                                 # current streaks drifting: water, never a still frame
            yy = 140 + (j * 37) % 820
            xx = ((j * 211 + t * 90) % (W + 200)) - 100
            d.line((xx, yy, xx + 60, yy), fill=(40, 80, 110, 70), width=2)
        self.coast(d, 0, -1, s, ox)
        self.coast(d, self.n, 1, s, ox)
        sx_ = self.n * s + ox
        ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        od = ImageDraw.Draw(ov)
        rk = prog(t, self.t0, self.t0 + 0.4)                # dashed ruler coast to coast above the ships
        ry = ycl - max(0.45 * s, 64)
        if rk > 0:
            x_end = ox + self.n * s
            dash_line(od, [(ox, ry), (ox + (x_end - ox) * rk, ry)], (235, 235, 235, 220), 3, 16, 10)
            od.line((ox, ry - 16, ox, ry + 16), fill=(235, 235, 235, 230), width=3)
            if rk >= 1:
                od.line((x_end, ry - 16, x_end, ry + 16), fill=(235, 235, 235, 230), width=3)
        B = max(0.2 * s, 9.0)                               # stylised beam: stays readable when the camera is far out
        for i, tl in enumerate(self.drop):
            if t < tl:
                break
            a = min((t - tl) / 0.18, 1)
            kk = out_back(a)
            L = 0.97 * s * (1.25 - 0.25 * kk)
            x = ox + i * s + (s - L) / 2
            y = ycl - (1 - a) * 0.4 * s
            fill = mix((255, 236, 170), (150, 156, 168) if s > 40 else GOLD, a)
            if s > 10:
                od.polygon(_ship_poly(x + 0.05 * s, y + 0.06 * s, L, B), fill=(0, 0, 0, 120))
            od.polygon(_ship_poly(x, y, L, B), fill=fill + (255,))
            if s > 14:
                od.line((x + L * 0.18, y, x + L * 0.86, y), fill=GOLD + (255,), width=max(1, int(s / 60)))
                od.rectangle((x + L * 0.03, y - B * 0.32, x + L * 0.13, y + B * 0.32), fill=(236, 236, 236, 255))
            elif s > 8:
                od.line((x + L * 0.25, y, x + L * 0.8, y), fill=(90, 64, 10, 255), width=1)
            if a < 1:                                       # landing flash
                r = max(0.4 * s, 10)
                od.ellipse((x + L / 2 - r, y - r, x + L / 2 + r, y + r), outline=GOLD + (int(200 * (1 - a)),), width=max(2, int(s / 40)))
        im.alpha_composite(ov)
        self.lens(im, t, s, ox, ycl)
        n = self.placed(t)                                  # counter races beside the line
        if n:
            cd = ImageDraw.Draw(im)
            box = (W - 330, 770, W - 70, 940)
            pop = 1 + 0.12 * max(0, 1 - (t - self.drop[-1]) / 0.3) if n >= self.n else 1
            cd.rounded_rectangle(box, 18, fill=(6, 10, 16, 215), outline=GOLD + (200,), width=3)
            cd.text(((box[0] + box[2]) / 2, (box[1] + box[3]) / 2 - 4), str(n), font=font(ANTON, int(118 * pop)),
                    fill=GOLD if n >= self.n else (245, 245, 245), anchor="mm")
        if self.cap and t > self.drop[-1]:
            pill(im, (W / 2, ry - 44), self.cap, 30, anchor="m", alpha=prog(t, self.drop[-1] + 0.1, self.drop[-1] + 0.45))
        im = push_crop(im, 1.0 + 0.05 * prog(t, self.drop[-1] + 0.2, self.d))
        if self.north:                                      # coast names stay pinned to the frame corners (drawn after the push)
            pill(im, (40, 120), self.north.upper(), 30, alpha=prog(t, 0.0, 0.3))
        if self.south and sx_ < W - 60:
            pill(im, (W - 40, 120), self.south.upper(), 30, anchor="r", alpha=prog(sx_, W - 60, W - 260))
        cd = ImageDraw.Draw(im)                             # north arrow (north is to the left in this strip)
        ax, ay = 120, 900
        cd.ellipse((ax - 52, ay - 52, ax + 52, ay + 52), fill=(6, 10, 16, 200), outline=(201, 162, 39, 160), width=2)
        cd.polygon([(ax - 36, ay), (ax + 22, ay - 18), (ax + 10, ay), (ax + 22, ay + 18)], fill=GOLD + (255,))
        cd.text((ax - 26, ay - 30), "N", font=font(MONT, 22), fill=(230, 230, 230), anchor="mm")
        footer(im, self.src)
        return im


# ----------------------------------------------------------------------------- cross-section of the strait
class Section(Kind):
    SURF = 330
    PXM = 4.6                                               # px per metre (schematic)

    def __init__(self, scene, spec):
        super().__init__(scene, spec)
        p = self.p
        self.t0 = float(p.get("at", 0.0))
        self.ship_at = float(p.get("ship_at", 1.2))
        self.draft = float(p.get("draft_m", 21))
        self.cap = str(p.get("cap", "") or "")
        self.xs = np.arange(0, W + 9, 8, dtype=np.float64)
        self.depth = np.array([self.profile(x) for x in self.xs])
        self.ev(self.t0 + 0.05, "m_draw")
        self.ev(self.ship_at, "m_pan")
        self.ev(self.ship_at + 1.0, "m_ping")

    @staticmethod
    def profile(x):
        """schematic depth (m, negative = above water) along Iran (x=0) -> Musandam (x=W)."""
        if x < 150:
            return -40 + x / 150 * 48                       # Iranian coast going under
        if x < 900:
            d = 8 + 6 * math.sin((x - 150) / 120) ** 2      # shallow shelf (never as deep as a laden supertanker's keel)
            for c, w in ((420, 60), (660, 48)):             # two islands breaking the surface
                d -= 48 * math.exp(-((x - c) / w) ** 2)
            return d
        if x < 1120:
            return 8 + (x - 900) / 220 * 80                 # slope into the channel
        if x < 1620:
            return 88 + 8 * math.sin((x - 1120) / 90)       # deep channel
        if x < 1760:
            return 92 - (x - 1620) / 140 * 152              # steep Musandam wall
        return -60 - (x - 1760) * 0.25

    def frame(self, t):
        from .tech import font
        from .maps import MONT, pill, dash_line
        im = backdrop().copy()
        SURF, PXM = self.SURF, self.PXM
        oy = 130 * (1 - ease(t / 1.1))                      # starts at the surface; the camera sinks below the waterline
        sy = SURF + oy
        yb = sy + self.depth * PXM
        yy = np.arange(H, dtype=np.float32)[:, None]
        dm = np.clip((yy - sy) / (100 * PXM), 0, 1)
        top, deep = np.array((26, 86, 112), np.float32), np.array((6, 20, 34), np.float32)
        colr = top * (1 - dm) + deep * dm
        water = np.zeros((H, W, 4), np.uint8)               # depth-graded water body
        water[:, :, :3] = np.broadcast_to(colr[:, None, :], (H, W, 3)).astype(np.uint8)
        water[:, :, 3] = np.broadcast_to((yy >= sy) * 255, (H, W)).astype(np.uint8)
        im.alpha_composite(Image.fromarray(water))
        ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        od = ImageDraw.Draw(ov)
        tint = prog(t, self.t0 + 0.4, self.t0 + 0.9)       # water over the shallow shelf red, over the deep channel teal
        if tint > 0:
            sp = [(x, y) for x, y in zip(self.xs, yb) if 150 <= x <= 900]
            od.polygon([(150, sy)] + sp + [(900, sy)], fill=(205, 52, 48, int(95 * tint)))
            cp = [(x, y) for x, y in zip(self.xs, yb) if 1120 <= x <= 1620]
            od.polygon([(1120, sy)] + cp + [(1620, sy)], fill=(38, 160, 150, int(85 * tint)))
        im.alpha_composite(ov)
        ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        od = ImageDraw.Draw(ov)
        rock = [(x, y) for x, y in zip(self.xs, yb)] + [(W + 10, H + 10), (-10, H + 10)]
        bed_k = prog(t, self.t0 - 0.3, self.t0 + 0.8)      # rock rises in with the seabed line drawing itself
        od.polygon(rock, fill=LAND + (int(255 * min(bed_k * 1.6, 1)),))
        nb = max(int(len(self.xs) * bed_k), 2)
        od.line([(x, y) for x, y in zip(self.xs[:nb], yb[:nb])], fill=GOLD + (255,), width=4, joint="curve")
        im.alpha_composite(ov)
        d = ImageDraw.Draw(im)
        xs_ = list(range(0, W + 20, 20))
        ys = [min(sy + 4 * math.sin(x / 50 + t * 3), float(yb[min(int(x / 8), len(yb) - 1)])) for x in xs_]
        d.line(list(zip(xs_, ys)), fill=CYAN + (230,), width=3)
        tk = prog(t, self.t0 + 0.2, self.t0 + 0.6)          # depth ticks at the right
        f = font(MONT, 24)
        for m in (0, 50, 100):
            y = sy + m * PXM
            d.line((W - 70, y, W - 36, y), fill=(230, 230, 230, int(230 * tk)), width=3)
            if tk > 0:
                d.text((W - 80, y), f"{m} M", font=f, fill=(230, 230, 230, int(230 * tk)), anchor="rm")
        nk = prog(t, self.t0 + 0.3, self.t0 + 0.7)
        if nk > 0:
            pill(im, (60, sy - 150), "IRAN", 28, alpha=nk)
            pill(im, (W - 300, sy - 230), "MUSANDAM", 28, anchor="r", alpha=nk)
        sk = ease((t - self.ship_at) / 0.9)                 # a loaded VLCC slides in over the deep channel
        if sk > 0:
            L = 470
            xc = 1330 + (1 - sk) * 110
            dpx = self.draft * PXM
            deck, keel = sy - 34, sy + dpx
            hull = side_hull(xc - L / 2, xc + L / 2, deck, keel)
            hl = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            hd = ImageDraw.Draw(hl)
            hd.polygon(hull, fill=(58, 62, 70, 255), outline=(16, 18, 22, 255))
            hd.polygon([(q[0], max(q[1], sy + 2)) for q in hull], fill=(150, 44, 38, 255))
            hd.line((xc - L / 2 + 90, deck, xc + L / 2 - 40, deck), fill=GOLD + (255,), width=3)
            bx = xc - L / 2 + 16
            hd.rectangle((bx, deck - 60, bx + 60, deck), fill=(232, 232, 232, 255))
            hd.rectangle((bx + 36, deck - 86, bx + 52, deck - 60), fill=(36, 40, 46, 255))
            if sk < 1:
                hl.putalpha(hl.getchannel("A").point(lambda v: int(v * min(sk * 1.6, 1))))
            im.alpha_composite(hl)
            wa = Image.new("RGBA", (W, H), (0, 0, 0, 0))     # water in front of the submerged hull
            ImageDraw.Draw(wa).rectangle((0, sy + 3, W, keel + 4), fill=(20, 70, 96, 60))
            im.alpha_composite(wa)
            dk = ease((t - self.ship_at - 0.6) / 0.7)        # dashed draft line drops from the surface to the keel depth
            if dk > 0:
                y = sy + dpx * dk
                ov2 = Image.new("RGBA", (W, H), (0, 0, 0, 0))
                dash_line(ImageDraw.Draw(ov2), [(150, y), (xc + L / 2 + 20, y)], (255, 226, 130, 255), 4, 18, 12)
                im.alpha_composite(ov2)
                if self.cap:
                    ca = prog(t, self.ship_at + 1.1, self.ship_at + 1.4)
                    if ca > 0:
                        pill(im, (xc + L / 2 + 40, y + 6), self.cap, 26, alpha=ca)
        footer(im, self.src)
        return im
