"""Maps engine (profile engine == 'maps'): one continuous animated map (Natural Earth, public domain) that the camera flies through.
Scenes are drawn with PIL (Mercator, dark relief look + gold borders) and piped to ffmpeg. Neutral/factual: disputed areas are hatched and footnoted.

A beat carries  "scene": {...} | [{...},{...}]  (shown one after another, optional "w" weight). All keys optional:
  view:   {"lat":..,"lon":..,"span":deg_lon} | {"fit":["Poland","Lithuania",[54.4,23.3]]}   camera target (flies from previous scene)
  fill:   [{"c":"Poland","color":"red|gold|teal|blue|green|grey|#hex","style":"solid|disputed","label":"POLAND","at":0.5}]
  stages: [{"fill":[...],"caption":"label shown while stage is active"}]       fills that change over time (border changes), cross-faded
  pins:   [{"name":"Kaliningrad","lat":54.7,"lon":20.5,"dir":"r|l|u|d","at":1.0}]
  arrows: [{"pts":[[lat,lon],..],"label":"..","color":"gold|cyan|red","at":1.0,"dur":1.6}]      glowing movement/route arrows
  supply: [{"pts":[[lat,lon],..],"label":".."}]                                  dotted moving supply line
  draw_borders: {at, dur}                                                          gold borders trace themselves round (pen dot)
  ruler:  [{"a":[lat,lon],"b":[lat,lon],"label":"optional (auto km); \"\" = no text (number is spoken)"}]
  front:  [{"pts":[[lat,lon],..],"label":"CONTACT LINE","color":"red","style":"lane"}]   shaded front-line band (red, ticks); style lane = soft shipping lane, no ticks
  xs:     [{"lat":..,"lon":..}]   red X (closed / blocked)
  chips:  [{"text":"ALMOST NONE","color":"red","lat":..,"lon":..}]  or without lat/lon -> placed top-left
  big:    {"text":"65 KM","sub":"at its narrowest"}                               big gold number, top centre
  timeline: [{"label":"Founded","at":0.2},..]                                    strip across the top, items light up
  panel:  {"title":"..","big":"3x","caption":"..","bars":[{"label":"A","value":12}]}   split map + stat panel (map shifts left)
  card:   {"title":"IT IS ABOUT THREE THINGS","items":["..",".."]}                 numbered promise card over a dimmed map
  text:   "ONE LAST DISTINCTION"           big statement over a dimmed map
  src:    "UN, World Bank"                small source footer          names: true|false (faint country names, default true)
  movers: [{"icon":"tanker|lng|ship|dot","pts":[[lat,lon],..],"n":3,"period":6,"color":"gold","at":0,"loop":true,"halt":2.5,"size":1}]
          n icons evenly spaced along the smoothed path at constant speed (period = s per full pass), heading follows the path, small
          fading wake; loop:false = one pass then hold at the end; halt = time when every icon stops and tints red. No SFX per icon.
  pulse:  [{"lat":..,"lon":..,"color":"gold","at":0.6,"n":2,"gap":0.4,"dur":1.2}]   n expanding, fading rings from the point (m_ping at `at`)
  icons:  [{"kind":"tanker|lng|ship|pump|barrel|refinery","lat":..,"lon":..,"at":0.5,"count":3,"size":1}]  ~36 px flat icons that pop in
          (out_back); count repeats the icon in a row; pumps nod, refinery flares (m_ping per entry)
  grid:   {"icon":"barrel","total":100,"hi":20,"label":"1 IN 5 BARRELS","at":0.5,"cols":10,"build":1.6}   icon array (10 per row) building in
          beside the map (map shifts left like panel); the first `hi` icons gold, the rest grey, label lands under it (m_thud)
  chart:  {"title":"..","kind":"line|bars","series":[[x 0-1,y 0-1],..] | "bars":[{"label":"A","value":12}],"marks":[{"x":0.55,"label":"INCIDENT"}],
           "at":0.6,"dur":2.4,"real":false}   panel-sized box; the gold line builds left->right with glow + area fill, marks drop a dashed
          vertical + pill when the line reaches them (m_ping); footer ILLUSTRATIVE unless real: true
  zone:   [{"pts":[[lat,lon],..],"color":"red","at":0.3,"hatch":true,"grow":0.9,"width":0.03,"sea_only":true}]   translucent area on
          its own RGBA layer: 2 pts = band along the line (`width` deg wide), >= 3 pts = polygon; grows from its first point over
          `grow` s (band extends, polygon spreads as a soft circle), drifting diagonal hatch, dashed bright edge, slow breathing;
          sea_only keeps it off the land (m_draw at `at`)
  daynight: {"at":0,"dur":2.9,"cycles":3}   a soft day/night terminator sweeps east -> west across the map `cycles` times: night side
          deep blue with warm coast lights, day side a faint warm wash; a small sun rides the day side and a moon the night side"""
import json
import math
import re
import subprocess
import tempfile
import time
from pathlib import Path
from PIL import Image, ImageChops, ImageDraw, ImageFilter
import numpy as np

from . import assets, core
from .tech import font, rgb, ease, mix, prog, out_back, glow

W, H, FPS = 1920, 1080, 30
CEN_Y = 470                                   # map centre line (subtitles live below ~880)
NE = "https://raw.githubusercontent.com/nvkelso/natural-earth-vector/master/geojson/"
SEA_A, SEA_B = (8, 15, 24), (15, 29, 43)
LAND = (44, 46, 48)
GOLD = (201, 162, 39)
PALETTE = {"red": (205, 52, 48), "gold": (214, 170, 40), "teal": (38, 160, 150), "blue": (64, 120, 205), "green": (70, 165, 90),
           "grey": (120, 124, 130), "cyan": (70, 205, 230), "white": (240, 240, 240), "orange": (225, 125, 40)}
MONT, ANTON = "Montserrat-ExtraBold.ttf", "Anton-Regular.ttf"
_G = {}
_CAM = [None]                                  # camera state carried scene to scene (cx, cy, ww)


def col(c, default=GOLD):
    if isinstance(c, (list, tuple)):
        return tuple(c[:3])
    if isinstance(c, str):
        if c.startswith("#"):
            return rgb(c)
        return PALETTE.get(c, default)
    return default


# ----------------------------------------------------------------------------- data
def merc(lat, lon):
    lat = max(min(lat, 84.0), -84.0)
    return (lon + 180.0) / 360.0, 0.5 - math.log(math.tan(math.pi / 4 + math.radians(lat) / 2)) / (2 * math.pi)


def _load(name):
    p = assets.CACHE / name
    if not p.exists() or p.stat().st_size < 10000:
        r = assets._get(NE + name.replace("ne_", "ne_", 1))
        if not r:
            raise RuntimeError("Natural Earth download failed: " + name)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(r.content)
    return json.loads(p.read_text(encoding="utf-8"))


def _ring(r):
    a = np.array(r, dtype=np.float64)
    lon, lat = a[:, 0], np.clip(a[:, 1], -84, 84)
    x = (lon + 180) / 360
    y = 0.5 - np.log(np.tan(np.pi / 4 + np.radians(lat) / 2)) / (2 * np.pi)
    return np.stack([x, y], 1).astype(np.float32)


def data():
    if "c" in _G:
        return _G
    cs = []
    for f in _load("ne_50m_admin_0_countries.geojson")["features"]:
        g, pr = f["geometry"], f["properties"]
        parts = g["coordinates"] if g["type"] == "MultiPolygon" else [g["coordinates"]]
        polys = [_ring(p[0]) for p in parts]
        polys = [p for p in polys if len(p) > 3]
        if not polys:
            continue
        names = {str(pr.get(k, "")).lower() for k in ("ADMIN", "NAME", "NAME_LONG", "SOVEREIGNT", "ISO_A3", "ADM0_A3", "BRK_NAME", "FORMAL_EN")}
        big = max(polys, key=lambda p: np.ptp(p[:, 0]) * np.ptp(p[:, 1]))
        own = names - {str(pr.get("SOVEREIGNT", "")).lower()} | {str(pr.get(k, "")).lower() for k in ("ADMIN", "NAME", "NAME_LONG")}
        cs.append(dict(names=names, own=own, polys=polys, bb=[(p[:, 0].min(), p[:, 1].min(), p[:, 0].max(), p[:, 1].max()) for p in polys],
                       big=big, cen=big.mean(0), label=str(pr.get("NAME", "")).upper()))
    _G["c"] = cs
    rv = []
    try:
        for f in _load("ne_50m_rivers_lake_centerlines.geojson")["features"]:
            g = f["geometry"]
            for ln in (g["coordinates"] if g["type"] == "MultiLineString" else [g["coordinates"]]):
                if len(ln) > 3:
                    rv.append(_ring(ln))
    except Exception:  # noqa: BLE001
        pass
    _G["r"] = [(r, (r[:, 0].min(), r[:, 1].min(), r[:, 0].max(), r[:, 1].max())) for r in rv]
    rng = np.random.default_rng(3)
    n = Image.fromarray((rng.random((H // 4, W // 4)) * 255).astype(np.uint8)).resize((W, H), Image.BICUBIC).filter(ImageFilter.GaussianBlur(2))
    _G["noise"] = np.asarray(n, dtype=np.float32) / 255.0
    sea = np.linspace(0, 1, H, dtype=np.float32)[:, None, None]
    base = np.array(SEA_A, np.float32) * (1 - sea) + np.array(SEA_B, np.float32) * sea
    base = np.broadcast_to(base, (H, W, 3)) + (_G["noise"][:, :, None] - 0.5) * 7
    _G["sea"] = Image.fromarray(np.clip(base, 0, 255).astype(np.uint8))
    st = Image.new("L", (W, H), 0)
    sd = ImageDraw.Draw(st)
    for k in range(-H, W, 14):
        sd.line((k, 0, k + H, H), fill=255, width=4)
    _G["stripes"] = st
    return _G


_PAL = {}


def palette_remap(im, pal):
    """recolour the base map (sea + land + graticule, before any overlay) by luminance into a channel palette:
    pal = {"sea": [dark, light], "land": [r, g, b]} - sea pixels (Y < ~38) run dark->light, land (Y ~46) lands on `land`,
    anything brighter keeps rising toward ivory. Cached LUTs; ~10 ms a frame."""
    key = json.dumps(pal, sort_keys=True)
    if key not in _PAL:
        sea0, sea1 = pal.get("sea", [[24, 18, 12], [46, 36, 24]])
        land = pal.get("land", [58, 48, 36])
        stops = [(0, (12, 9, 6)), (12, tuple(sea0)), (34, tuple(sea1)), (46, tuple(land)), (120, (150, 126, 92)), (255, (236, 228, 210))]
        luts = [[], [], []]
        for v in range(256):
            for (a, ca), (b, cb) in zip(stops[:-1], stops[1:]):
                if a <= v <= b:
                    k = (v - a) / max(b - a, 1)
                    for ch in range(3):
                        luts[ch].append(int(ca[ch] + (cb[ch] - ca[ch]) * k))
                    break
        _PAL[key] = luts
    luts = _PAL[key]
    L = im.convert("L")
    return Image.merge("RGB", [L.point(luts[c]) for c in range(3)])


def find(name):
    n = str(name).lower()
    d = data()["c"]
    for c in d:                       # own name first: SOVEREIGNT 'United States of America' also tags N. Mariana Is., Guam ...
        if n in c["own"]:
            return c
    for c in d:
        if n in c["names"]:
            return c
    raise KeyError("unknown country: " + str(name))


def _xy_sum():
    """x + y per pixel (int32, cached) for drifting diagonal hatch."""
    if "xy" not in _G:
        _G["xy"] = (np.arange(W, dtype=np.int32)[None, :] + np.arange(H, dtype=np.int32)[:, None])
    return _G["xy"]


def haversine(a, b):
    la1, lo1, la2, lo2 = map(math.radians, (a[0], a[1], b[0], b[1]))
    h = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    return 6371.0 * 2 * math.asin(math.sqrt(h))


def smooth(pts, per=14):
    """Catmull-Rom through world-coord points -> dense polyline."""
    p = [np.array(q, np.float64) for q in pts]
    if len(p) < 3:
        return np.array([p[0] + (p[-1] - p[0]) * t for t in np.linspace(0, 1, per * 2)])
    p = [p[0]] + p + [p[-1]]
    out = []
    for i in range(1, len(p) - 2):
        for t in np.linspace(0, 1, per, endpoint=False):
            out.append(0.5 * ((2 * p[i]) + (-p[i - 1] + p[i + 1]) * t + (2 * p[i - 1] - 5 * p[i] + 4 * p[i + 1] - p[i + 2]) * t * t
                              + (-p[i - 1] + 3 * p[i] - 3 * p[i + 1] + p[i + 2]) * t ** 3))
    out.append(p[-2])
    return np.array(out)


def wpts(pts):
    return [merc(a, b) for a, b in pts]


# ----------------------------------------------------------------------------- camera
def fit(spec, split=False):
    if "fit" not in spec:
        x, y = merc(spec["lat"], spec["lon"])
        return x, y, float(spec["span"]) / 360.0
    xs, ys = [], []
    for it in spec["fit"]:
        if isinstance(it, (list, tuple)):
            x, y = merc(*it)
            xs.append(x); ys.append(y)
        else:
            try:
                b = find(it)["big"]
            except KeyError:
                continue                                    # sub-national names: use coordinate entries
            xs += [float(b[:, 0].min()), float(b[:, 0].max())]
            ys += [float(b[:, 1].min()), float(b[:, 1].max())]
    bw, bh = max(xs) - min(xs), max(ys) - min(ys)
    usable = 0.52 if split else 0.74
    ww = max(bw / usable, bh * (W / H) / 0.58, 0.004)
    return (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2, ww


def cam_at(c0, c1, e):
    (x0, y0, w0), (x1, y1, w1) = c0, c1
    dist = math.hypot(x1 - x0, (y1 - y0))
    lw = math.log(w0) + (math.log(w1) - math.log(w0)) * e
    top = max(w0, w1, dist * 1.25)
    if top > max(w0, w1):
        lw += (math.log(top) - math.log(max(w0, w1))) * math.sin(math.pi * e) ** 1.2
    return x0 + (x1 - x0) * e, y0 + (y1 - y0) * e, math.exp(lw)


# ----------------------------------------------------------------------------- drawing helpers
def pill(im, xy, text, size=34, fill=(8, 10, 14, 225), fg=(245, 245, 245), under=GOLD, anchor="l", pad=14, alpha=1.0):
    d = ImageDraw.Draw(im, "RGBA")
    f = font(MONT, size)
    tw = d.textlength(text, font=f)
    x, y = xy
    x0 = x - tw / 2 - pad if anchor == "m" else x - tw - pad if anchor == "r" else x - pad
    box = (x0, y - size * 0.78, x0 + tw + 2 * pad, y + size * 0.52)
    a = int(255 * alpha)
    d.rectangle(box, fill=fill[:3] + (int(fill[3] * alpha),))
    if under:
        d.rectangle((box[0], box[3] - 4, box[2], box[3]), fill=tuple(under) + (a,))
    d.text((box[0] + pad, (box[1] + box[3]) / 2 - 2), text, font=f, fill=tuple(fg) + (a,), anchor="lm")
    return box


def dash_line(d, pts, fill, width, on=18, off=12, phase=0.0):
    pos = -phase % (on + off)
    for a, b in zip(pts[:-1], pts[1:]):
        L = math.hypot(b[0] - a[0], b[1] - a[1])
        if L < 1e-3:
            continue
        ux, uy = (b[0] - a[0]) / L, (b[1] - a[1]) / L
        s = pos - (on + off)
        while s < L:
            s0, s1 = max(s, 0), min(s + on, L)
            if s1 > s0:
                d.line((a[0] + ux * s0, a[1] + uy * s0, a[0] + ux * s1, a[1] + uy * s1), fill=fill, width=width)
            s += on + off
        pos = (pos + L) % (on + off)


def flow_value(f, t):
    """flow ribbon value at shot time t + particle travel time (integral of value/value0, so particles slow as it thins).
    keys: value, shrink_to, shrink_at (shot time), shrink_dur."""
    v0 = float(f.get("value", 50))
    if "shrink_to" not in f:
        return v0, t
    v1, sa, sd = float(f["shrink_to"]), float(f.get("shrink_at", 1.0)), max(float(f.get("shrink_dur", 1.0)), 1e-3)

    def v(u):
        return v0 + (v1 - v0) * (1 - (1 - min(max((u - sa) / sd, 0.0), 1.0)) ** 3)   # ease-out cubic = same curve as the counter
    if t <= sa:
        return v0, t
    us = np.linspace(sa, t, 33)
    r = np.array([v(u) for u in us]) / max(v0, 1e-6)
    return float(v(t)), sa + float(np.sum((r[1:] + r[:-1]) / 2 * np.diff(us)))


def cum_len(pl):
    seg = np.hypot(*np.diff(pl, axis=0).T) if len(pl) > 1 else np.zeros(1)
    return np.concatenate([[0], np.cumsum(seg)])


def upto(pl, c, frac):
    """sub-polyline from start to fraction of its length (in screen px), returns (list of pts)."""
    tgt = c[-1] * frac
    k = int(np.searchsorted(c, tgt))
    pts = [tuple(p) for p in pl[:k]]
    if 0 < k < len(pl):
        s = (tgt - c[k - 1]) / max(c[k] - c[k - 1], 1e-9)
        pts.append(tuple(pl[k - 1] + (pl[k] - pl[k - 1]) * s))
    return pts


def _inv_ease(v):
    """u in [0,1] with ease(u) == v (bisection); used to time chart-mark SFX on the eased line build."""
    v = min(max(float(v), 0.0), 1.0)
    lo, hi = 0.0, 1.0
    for _ in range(24):
        mid = (lo + hi) / 2
        if ease(mid) < v:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


# ----------------------------------------------------------------------------- scene

def _tile_r(size):
    """half size of an icon/mover sprite canvas: the shapes reach ~26 units * size from the centre, so a fixed 40 px canvas
    clipped every icon above size ~1.5 (Barrel Brief r1-r4 'x3' pumps/barrels stayed tiny + cut). 40 up to size ~1.4 = those renders unchanged."""
    return max(40, int(math.ceil(26 * float(size))) + 2)

class Scene:
    def __init__(self, sc, prof, d, cam0, idx):
        self.sc, self.prof, self.d, self.idx = sc, prof, d, idx
        self.acc = rgb(prof.get("accent", "#c9a227"))
        self.events = []
        self.split = bool(sc.get("panel") or sc.get("grid") or sc.get("chart"))
        v = sc.get("view") or self.autoview()
        self.cam1 = fit(v, self.split)
        camera_from = sc.get("camera_from")
        self.cam0 = fit(camera_from, self.split) if camera_from else cam0 or self.cam1
        moved = math.hypot(self.cam1[0] - self.cam0[0], self.cam1[1] - self.cam0[1]) > 0.002 or abs(math.log(self.cam1[2] / self.cam0[2])) > 0.15
        self.move = min(1.9, 0.5 * d) if (cam0 and moved) else 0.01
        if camera_from:
            if self.cam0 == self.cam1:
                raise ValueError("Planned map camera must move")
            self.move = d
        if moved and (cam0 or camera_from):
            self.events.append((0.05, "m_pan"))
        self.t_next = self.move * 0.35 + 0.2               # first item lands during the camera move (no bare-map opening)
        self.items = {}
        self.build()
        self.close = self.cam1[2] < 0.03                      # ~11 deg wide or less: viewers need names to orient
        self.name_pts = self.interior_names() if ((sc.get("names", True) or self.close) and sc.get("names") != "never") else []   # never = no auto country names even close up
        from . import maps_ff                                 # full-frame kinds (globe / share / fleet ...) draw the whole frame
        self.ff = maps_ff.make(self)

    def interior_names(self):
        """Name every big country visible in the FINAL view at the deepest interior point of its on-screen part,
        so close-up maps (straits, borders) still say which country is which."""
        import cv2
        cx, cy, ww = self.cam1
        z = W / ww
        sx = W * (0.30 if self.split else 0.5)
        x0, y0 = cx - sx / z, cy - CEN_Y / z
        x1, y1 = cx + (W - sx) / z, cy + (H - CEN_Y) / z
        k = 8
        out = []
        for c in data()["c"]:
            if not c["label"]:
                continue
            m = np.zeros((H // k, W // k), np.uint8)
            hit = False
            for p, bb in zip(c["polys"], c["bb"]):
                if bb[2] < x0 or bb[0] > x1 or bb[3] < y0 or bb[1] > y1:
                    continue
                pl = np.column_stack([(p[:, 0] - cx) * z + sx, (p[:, 1] - cy) * z + CEN_Y]) / k
                cv2.fillPoly(m, [np.round(pl).astype(np.int32)], 255)
                hit = True
            if not hit:
                continue
            m[: 70 // k] = 0; m[850 // k:] = 0; m[:, : 60 // k] = 0; m[:, -60 // k:] = 0
            if m.sum() / 255 * k * k < 25000:          # too small on screen to carry a name
                continue
            dt = cv2.distanceTransform(m, cv2.DIST_L2, 3)
            yy, xx = np.unravel_index(int(dt.argmax()), dt.shape)
            if dt[yy, xx] * k < 28:
                continue
            out.append((c, (cx + (xx * k - sx) / z, cy + (yy * k - CEN_Y) / z)))
        return out

    def autoview(self):
        fl = [f["c"] for f in self.fills_raw()]
        if fl:
            return {"fit": fl}
        return {"lat": 30, "lon": 20, "span": 150}

    def fills_raw(self):
        out = list(self.sc.get("fill", []))
        for s in self.sc.get("stages", []):
            out += s.get("fill", [])
        return out

    def at(self, it, step=0.8, ev=None):
        t = float(it["at"]) if "at" in it else self.t_next
        if "at" not in it:
            self.t_next += step
        if ev:
            self.events.append((t, ev))
        return t

    def build(self):
        sc = self.sc
        self.fills = []
        for f in sc.get("fill", []):
            self.fills.append(dict(f, t=self.at(f, 0.55), stage=None))
        self.stages = []
        for si, s in enumerate(sc.get("stages", [])):
            t = self.at(s, max(self.d * 0.8 / max(len(sc["stages"]), 1), 1.0), "m_thud" if si else None)
            self.stages.append(dict(t=t, caption=s.get("caption", ""), fill=[dict(f) for f in s.get("fill", [])]))
        self.pins = [dict(p, t=self.at(p, 0.5, "m_ping")) for p in sc.get("pins", [])]
        self.arrows = []
        for a in sc.get("arrows", []):
            wp = smooth(wpts(a["pts"]))
            self.arrows.append(dict(a, t=self.at(a, 1.4, "m_draw"), dur=a.get("dur", 1.6), wp=wp, dash=False))
        for a in sc.get("supply", []):
            self.arrows.append(dict(a, t=self.at(a, 1.4, "m_draw"), dur=a.get("dur", 1.4), wp=smooth(wpts(a["pts"])), dash=True,
                                    color=a.get("color", "cyan")))
        self.rulers = []
        for r in sc.get("ruler", []):
            r = dict(r)
            r.setdefault("label", f"{haversine(r['a'], r['b']):,.0f} KM")
            self.rulers.append(dict(r, t=self.at(r, 1.0, "m_draw")))
        self.fronts = [dict(f, t=self.at(f, 1.0, "m_thud"), wp=smooth(wpts(f["pts"]))) for f in sc.get("front", [])]
        self.xs = [dict(x, t=self.at(x, 0.5, "m_thud")) for x in sc.get("xs", [])]
        self.chips = [dict(c, t=self.at(c, 0.6, "m_ping")) for c in sc.get("chips", [])]
        self.movers = [dict(m, t=float(m.get("at", 0.0)), wp=smooth(wpts(m["pts"]))) for m in sc.get("movers", [])]
        self.flows = []
        for f in sc.get("flow", []):                          # ribbons: width = share (owner v4: 'thick gold Asia vs thin cyan')
            t0 = self.at(f, 0.5, "m_draw")
            self.flows.append(dict(f, t=t0, dur=float(f.get("dur", 1.6)), wp=smooth(wpts(f["pts"]))))
        self.counters = []
        for c in sc.get("counter", []):                       # Anton number ticking from -> to at a map point
            t0 = self.at(c, 0.6)
            dur = max(float(c.get("dur", 1.4)), 0.2)
            self.events.append((t0 + dur, "m_ping"))
            self.counters.append(dict(c, t=t0, dur=dur))
        self.pulses = [dict(p, t=self.at(p, 0.6, "m_ping")) for p in sc.get("pulse", [])]
        self.icons = [dict(i, t=self.at(i, 0.45, "m_ping")) for i in sc.get("icons", [])]
        self.grid = dict(sc["grid"], t=self.at(sc["grid"], 0.6, "m_ping")) if sc.get("grid") else None
        if self.grid:
            self.events.append((self.grid["t"] + 0.4 + float(self.grid.get("build", 1.6)), "m_thud"))
        self.chart = dict(sc["chart"], t=self.at(sc["chart"], 0.6, "m_draw")) if sc.get("chart") else None
        if self.chart:
            dur = max(float(self.chart.get("dur", 2.0)), 0.2)
            if self.chart.get("kind", "line") == "bars":
                self.events += [(self.chart["t"] + 0.3 + i * 0.25, "m_ping") for i in range(len(self.chart.get("bars", [])))]
            else:
                ser = self.chart.get("series", [])
                if len(ser) >= 2:
                    xa, xb = float(ser[0][0]), float(ser[-1][0])
                    for m in self.chart.get("marks", []):
                        frac = (float(m["x"]) - xa) / max(xb - xa, 1e-6)
                        self.events.append((self.chart["t"] + 0.3 + dur * _inv_ease(frac), "m_ping"))
        self.big = dict(sc["big"], t=self.at(sc["big"], 1.0, "m_thud")) if sc.get("big") else None
        self.tl = [dict(e, t=float(e.get("at", 0.3 + i * 0.9))) for i, e in enumerate(sc.get("timeline", []))]
        for e in self.tl:
            self.events.append((e["t"], "m_ping"))
        self.panel = dict(sc["panel"], t=self.at(sc["panel"], 0.6, "m_ping")) if sc.get("panel") else None
        self.card = dict(sc["card"], t=0.25) if sc.get("card") else None
        if self.card:
            for i in range(len(self.card["items"])):
                self.events.append((0.3 + i * 0.6, "m_ping"))
        self.zones = [dict(z_, t=self.at(z_, 0.8, "m_draw")) for z_ in sc.get("zone", [])]
        self.daynight = dict(sc["daynight"]) if sc.get("daynight") else None
        self._lights = None
        self.text = sc.get("text")
        self.dim = 0.62 if (self.card or self.text) else 0.0
        self.disputed = any(f.get("style") == "disputed" for f in self.fills_raw())

    # --- camera / projection -------------------------------------------------
    def camera(self, t):
        e = ease(t / self.move) if self.move > 0.05 else 1.0
        cx, cy, ww = cam_at(self.cam0, self.cam1, e)
        k = ease(max(t - self.move, 0) / max(self.d - self.move, 0.1))
        if not self.sc.get("camera_from"):
            ww *= 1 - 0.05 * k                               # slow push-in while holding
        z = W / ww
        sx = W * (0.30 if self.split else 0.5)
        return cx, cy, z, sx, CEN_Y

    # --- frame ----------------------------------------------------------------
    def frame(self, t):
        if self.ff is not None:
            return self.ff.frame(t)
        return self.map_frame(t)

    def map_frame(self, t):
        cx, cy, z, sx, sy = self.camera(t)
        D = data()
        x0, y0 = cx - sx / z, cy - sy / z
        x1, y1 = cx + (W - sx) / z, cy + (H - sy) / z
        ww = (x1 - x0)
        step = 6 if ww > 0.6 else 4 if ww > 0.3 else 2 if ww > 0.12 else 1

        def scr(a):
            a = a[::step] if step > 1 and len(a) > 40 else a
            return np.column_stack([(a[:, 0] - cx) * z + sx, (a[:, 1] - cy) * z + sy])

        def visible(bb):
            return not (bb[2] < x0 or bb[0] > x1 or bb[3] < y0 or bb[1] > y1)
        mask = Image.new("L", (W, H), 0)
        md = ImageDraw.Draw(mask)
        vis = []
        for c in D["c"]:
            for p, bb in zip(c["polys"], c["bb"]):
                if visible(bb):
                    pl = scr(p)
                    md.polygon([tuple(q) for q in pl.tolist()], fill=255)
                    vis.append((c, pl, bb))
        mask = mask.filter(ImageFilter.GaussianBlur(0.8))
        self.last_mask = mask                                 # land mask of this frame (tilt relief uses it)
        sea = D["sea"].copy()
        halo = mask.filter(ImageFilter.GaussianBlur(16)).point(lambda v: int(v * 0.55))
        shelf = Image.new("RGB", (W, H), (22, 52, 70))
        sea = Image.composite(shelf, sea, ImageChops.multiply(halo, ImageChops.invert(mask)))
        d0 = ImageDraw.Draw(sea)
        gs = 10 if ww > 0.25 else 5 if ww > 0.08 else 1 if ww > 0.02 else 0.5
        for lon in np.arange(-180, 181, gs):
            gx = ((lon + 180) / 360 - cx) * z + sx
            if -2 < gx < W + 2:
                d0.line((gx, 0, gx, H), fill=(20, 33, 47), width=1)
        for lat in np.arange(-80, 81, gs):
            gy = (merc(lat, 0)[1] - cy) * z + sy
            if -2 < gy < H + 2:
                d0.line((0, gy, W, gy), fill=(20, 33, 47), width=1)
        landc = np.zeros((H, W, 3), np.float32) + np.array(LAND, np.float32)
        landc += (D["noise"][:, :, None] - 0.5) * 16
        land = Image.fromarray(np.clip(landc, 0, 255).astype(np.uint8))
        im = Image.composite(land, sea, mask)
        if self.prof.get("map_palette"):                           # channel paper look (Boardroom Wars: umber, not navy)
            im = palette_remap(im, self.prof["map_palette"])
        im = im.convert("RGBA")
        # fills
        ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        od = ImageDraw.Draw(ov)
        hatch = Image.new("L", (W, H), 0)
        hd = ImageDraw.Draw(hatch)
        fills = self.active_fills(t)
        lab = []
        for f, a in fills:
            try:
                c = find(f["c"])
            except KeyError:
                continue
            cc = col(f.get("color", "red"))
            for p, bb in zip(c["polys"], c["bb"]):
                if not visible(bb):
                    continue
                pl = [tuple(q) for q in scr(p).tolist()]
                if f.get("style") == "disputed":
                    hd.polygon(pl, fill=int(255 * a))
                    od.polygon(pl, fill=cc + (int(70 * a),))
                else:
                    od.polygon(pl, fill=cc + (int(150 * a),))
                    od.line(pl + pl[:1], fill=tuple(min(255, int(v * 1.3)) for v in cc) + (int(255 * a),), width=3)
            if f.get("label", f.get("c")) and a > 0.5 and f.get("label", "") != "":
                cen = c["cen"]
                if "lbl" in f:
                    cen = merc(*f["lbl"])
                lab.append((f.get("label", c["label"]).upper(), ((cen[0] - cx) * z + sx, (cen[1] - cy) * z + sy), a, f))
        stripe = ImageChops.multiply(hatch, D["stripes"])
        ov.paste(Image.new("RGBA", (W, H), (240, 220, 160, 150)), (0, 0), stripe)
        im.alpha_composite(ov)
        # borders + rivers
        bd = ImageDraw.Draw(im, "RGBA")
        lw = 1 if ww > 0.5 else 2
        db = self.sc.get("draw_borders")
        bk = prog(t, float(db.get("at", 0.0)), float(db.get("at", 0.0)) + float(db.get("dur", 1.5))) if db else 1.0
        for c, pl, bb in vis:
            ring = np.vstack([pl, pl[:1]])
            if bk >= 1:
                bd.line([tuple(q) for q in ring.tolist()], fill=GOLD + (170,), width=lw, joint="curve")
            elif bk > 0:                                      # draw_borders: every border traces itself round from its first point
                cl = cum_len(ring)
                pts = upto(ring, cl, bk)
                if len(pts) > 1:
                    bd.line(pts, fill=GOLD + (230,), width=lw + 1, joint="curve")
                if len(pts) > 1 and cl[-1] > 240:               # pen dot only on the big outlines (no dots on every islet)
                    x, y = pts[-1]
                    bd.ellipse((x - 4, y - 4, x + 4, y + 4), fill=(255, 226, 130, 255))
        if ww < 0.45:
            for r, bb in D["r"]:
                if visible(bb):
                    bd.line([tuple(q) for q in scr(r).tolist()], fill=(70, 130, 165, 150), width=2 if ww < 0.1 else 1)
        # names
        done = set()
        if self.sc.get("names", True) and self.sc.get("names") != "never":
            best = {}
            for c, pl, bb in vis:
                best[id(c)] = max(best.get(id(c), 0), float(pl[:, 0].max() - pl[:, 0].min()))
            for c, pl, bb in vis:
                wpx = float(pl[:, 0].max() - pl[:, 0].min())
                if wpx > 190 and c["label"] and wpx == best[id(c)]:
                    mx, my = pl.mean(0)
                    if 40 < mx < W - 40 and 60 < my < 860:
                        f = font(MONT, 26)
                        bd.text((mx, my), c["label"], font=f, fill=(150, 156, 164, 130), anchor="mm")
                        done.add(id(c))
        if self.name_pts:
            done = done if (self.sc.get("names", True) and self.sc.get("names") != "never") else set()
            filled = {lb[0] for lb in lab}
            for c, (wx, wy) in self.name_pts:            # close-up: centre off screen -> interior point
                if id(c) in done or c["label"] in filled:
                    continue
                mx, my = (wx - cx) * z + sx, (wy - cy) * z + sy
                if 60 < mx < W - 60 and 70 < my < 850:
                    f = font(MONT, 34 if ww < 0.12 else 26)
                    bd.text((mx, my), c["label"], font=f, fill=(170, 176, 184, 165), anchor="mm")
        for text, (lx, ly), a, f in lab:
            if 40 < lx < W - 40 and 70 < ly < 850:
                pill(im, (lx, ly), text, 34, alpha=min(a, 1), anchor="m", under=col(f.get("color", "red")))
        if self.daynight:
            self.draw_daynight(im, t, cx, cy, z, sx, sy)
        if self.zones:
            self.draw_zones(im, t, cx, cy, z, sx, sy)
        # fronts
        glowl = Image.new("RGBA", (W // 2, H // 2), (0, 0, 0, 0))
        gd = ImageDraw.Draw(glowl)
        over = ImageDraw.Draw(im, "RGBA")
        for fr in self.fronts:
            a = ease((t - fr["t"]) / 0.8)
            if a <= 0:
                continue
            pl = scr(fr["wp"])
            pts = [tuple(q) for q in pl.tolist()]
            lane = fr.get("style") == "lane"
            cc = col(fr.get("color", "red"), PALETTE["red"]) if (lane or "color" in fr) else (205, 52, 48)
            hi = tuple(min(255, int(v * 1.15)) for v in cc) if (lane or "color" in fr) else (235, 70, 60)
            if lane:                                             # shipping lane: soft band + two bright edges, no ticks
                band = Image.new("RGBA", (W, H), (0, 0, 0, 0))   # own layer: drawing alpha straight onto RGBA overwrites (solid bar)
                ImageDraw.Draw(band).line(pts, fill=cc + (int(70 * a),), width=40, joint="curve")
                im.alpha_composite(band)
                over = ImageDraw.Draw(im, "RGBA")
                for side in (-1, 1):
                    edge = []
                    for i in range(len(pl)):
                        p_, q_ = pl[max(i - 1, 0)], pl[min(i + 1, len(pl) - 1)]
                        n = np.array([-(q_[1] - p_[1]), q_[0] - p_[0]]); n /= max(np.hypot(*n), 1e-6)
                        edge.append((pl[i][0] + n[0] * 19 * side, pl[i][1] + n[1] * 19 * side))
                    over.line(edge, fill=hi + (int(210 * a),), width=2, joint="curve")
            else:
                over.line(pts, fill=cc + (int(80 * a),), width=44, joint="curve")
                over.line(pts, fill=hi + (int(255 * a),), width=5, joint="curve")
                cl = cum_len(pl)
                for s in np.arange(0, cl[-1], 34):
                    k = int(np.searchsorted(cl, s))
                    if 0 < k < len(pl):
                        p, q = pl[k - 1], pl[k]
                        n = np.array([-(q[1] - p[1]), q[0] - p[0]]); n /= max(np.hypot(*n), 1e-6)
                        over.line((p[0], p[1], p[0] + n[0] * 16 * a, p[1] + n[1] * 16 * a), fill=hi + (int(255 * a),), width=3)
            mid = pts[len(pts) // 2]
            if fr.get("label", "CONTACT LINE"):                  # label "" = no pill (was an empty black box)
                pill(im, (mid[0], mid[1] - 56), fr.get("label", "CONTACT LINE"), 32, anchor="m", under=hi, alpha=a)
        # arrows / supply
        for ar in self.arrows:
            p = (t - ar["t"]) / ar["dur"]
            if p <= 0:
                continue
            pe = ease(min(p, 1))
            pl = scr(ar["wp"])
            cl = cum_len(pl)
            cc = col(ar.get("color", "gold"), GOLD)
            if ar["dash"]:
                pts = upto(pl, cl, pe)
                if len(pts) > 1:
                    over = ImageDraw.Draw(im, "RGBA")
                    sub = np.array(pts)
                    sc_ = cum_len(sub)
                    for s in np.arange((-t * 55) % 26, sc_[-1], 26):
                        k = int(np.searchsorted(sc_, s))
                        if 0 < k < len(sub):
                            u = (s - sc_[k - 1]) / max(sc_[k] - sc_[k - 1], 1e-6)
                            q = sub[k - 1] + (sub[k] - sub[k - 1]) * u
                            over.ellipse((q[0] - 5, q[1] - 5, q[0] + 5, q[1] + 5), fill=cc + (235,), outline=(10, 14, 20, 255))
                    lbl_pt = pts[len(pts) // 2]
            else:
                pts = upto(pl, cl, pe)
                if len(pts) > 1:
                    half = [(x / 2, y / 2) for x, y in pts]
                    gd.line(half, fill=cc + (190,), width=14, joint="curve")
                    over = ImageDraw.Draw(im, "RGBA")
                    over.line(pts, fill=(10, 12, 16, 230), width=13, joint="curve")
                    over.line(pts, fill=cc + (255,), width=8, joint="curve")
                    a_, b_ = np.array(pts[-4 if len(pts) > 4 else 0]), np.array(pts[-1])
                    dv = b_ - a_
                    dv /= max(np.hypot(*dv), 1e-6)
                    nv = np.array([-dv[1], dv[0]])
                    tip = b_ + dv * 22
                    over.polygon([tuple(tip), tuple(b_ - dv * 10 + nv * 22), tuple(b_ - dv * 10 - nv * 22)], fill=cc + (255,), outline=(10, 12, 16, 255))
                    lbl_pt = pts[len(pts) // 2]
            if len(pts) > 1 and ar.get("label") and p > 0.45:
                pill(im, (lbl_pt[0], lbl_pt[1] - 44), ar["label"].upper(), 32, anchor="m", under=cc, alpha=ease((p - 0.45) / 0.3))
        gl = glowl.filter(ImageFilter.GaussianBlur(6)).resize((W, H), Image.BILINEAR)
        im.alpha_composite(gl)
        if self.flows:
            self.draw_flows(im, t, cx, cy, z, sx, sy)
        # movers (tankers / LNG carriers / ships / dots sailing along their lane)
        if self.movers:
            self.draw_movers(im, t, cx, cy, z, sx, sy)
        if self.icons:
            self.draw_icons(im, t, cx, cy, z, sx, sy)
        # rulers
        over = ImageDraw.Draw(im, "RGBA")
        for r in self.rulers:
            p = ease((t - r["t"]) / 0.9)
            if p <= 0:
                continue
            a = np.array(wpts([r["a"]])[0]); b = np.array(wpts([r["b"]])[0])
            sa = ((a - [cx, cy]) * z + [sx, sy]); sb = ((b - [cx, cy]) * z + [sx, sy])
            e_ = sa + (sb - sa) * p
            dash_line(over, [tuple(sa), tuple(e_)], (245, 245, 245, 235), 4, 20, 12, t * 30)
            dv = (sb - sa) / max(np.hypot(*(sb - sa)), 1e-6)
            nv = np.array([-dv[1], dv[0]]) * 16
            for q in (sa, e_):
                over.line((q[0] - nv[0], q[1] - nv[1], q[0] + nv[0], q[1] + nv[1]), fill=(245, 245, 245, 255), width=4)
            if p > 0.8 and r["label"]:                              # label "" = measure only (voice says the number)
                m = (sa + sb) / 2
                pill(im, (m[0], m[1] - 34), r["label"].upper(), 36, anchor="m", fill=(8, 10, 14, 235), under=(245, 245, 245), alpha=ease((p - 0.8) / 0.2))
        # pulse rings
        if self.pulses:
            self.draw_pulses(im, t, cx, cy, z, sx, sy)
        # red X
        over = ImageDraw.Draw(im, "RGBA")
        for x in self.xs:
            p = out_back(min(max((t - x["t"]) / 0.35, 0), 1))
            if p <= 0:
                continue
            q = ((np.array(merc(x["lat"], x["lon"])) - [cx, cy]) * z + [sx, sy])
            s = 34 * p
            for w_, c_ in ((16, (10, 10, 12, 255)), (9, (235, 55, 50, 255))):
                over.line((q[0] - s, q[1] - s, q[0] + s, q[1] + s), fill=c_, width=w_)
                over.line((q[0] - s, q[1] + s, q[0] + s, q[1] - s), fill=c_, width=w_)
        # pins
        for pn in self.pins:
            p = out_back(min(max((t - pn["t"]) / 0.4, 0), 1))
            if p <= 0:
                continue
            q = ((np.array(merc(pn["lat"], pn["lon"])) - [cx, cy]) * z + [sx, sy])
            px, py = q
            if not (-50 < px < W + 50 and 50 < py < 870):
                continue
            pulse = (t * 1.4) % 1
            over.ellipse((px - 14 - 30 * pulse, py - 14 - 30 * pulse, px + 14 + 30 * pulse, py + 14 + 30 * pulse), outline=self.acc + (int(200 * (1 - pulse)),), width=3)
            r = 13 * p
            over.ellipse((px - r, py - r, px + r, py + r), fill=self.acc + (255,), outline=(255, 255, 255, 255), width=3)
            dr = pn.get("dir", "r")
            off = {"r": (26, 0, "l"), "l": (-26, 0, "r"), "u": (0, -42, "m"), "d": (0, 52, "m")}[dr]
            pill(im, (px + off[0], py + off[1]), pn["name"].upper(), 28, anchor=off[2], alpha=min(p, 1))
        if self.counters:
            self.draw_counters(im, t, cx, cy, z, sx, sy)
        # big number
        if self.big:
            p = ease((t - self.big["t"]) / 0.35)
            if p > 0:
                f = font(ANTON, 170)
                dd = ImageDraw.Draw(im, "RGBA")
                y = 150 - (1 - p) * 30
                dd.text((W // 2, y), self.big["text"].upper(), font=f, fill=self.acc + (int(255 * p),), anchor="mm", stroke_width=7, stroke_fill=(0, 0, 0, int(255 * p)))
                if self.big.get("sub"):
                    pill(im, (W // 2, y + 120), self.big["sub"].upper(), 32, anchor="m", alpha=p)
        # stage captions
        cap = self.stage_caption(t)
        if cap:
            pill(im, (W // 2, 120), cap[0].upper(), 38, anchor="m", alpha=cap[1])
        # chips
        for i, c in enumerate(self.chips):
            p = out_back(min(max((t - c["t"]) / 0.35, 0), 1))
            if p <= 0:
                continue
            if "lat" in c:
                q = ((np.array(merc(c["lat"], c["lon"])) - [cx, cy]) * z + [sx, sy])
                xy = (q[0], q[1])
                for pn in self.pins:
                    pq = ((np.array(merc(pn["lat"], pn["lon"])) - [cx, cy]) * z + [sx, sy])
                    if abs(pq[0] - q[0]) < 260 and abs(pq[1] - q[1]) < 60:
                        xy = (q[0], q[1] + (62 if pn.get("dir", "r") != "d" else -62))
                        break
            else:
                xy = (120, 130 + i * 84)
            cc = col(c.get("color", "red"))
            pill(im, xy, c["text"].upper(), 30 if "lat" in c else 40, fill=cc + (245,), under=None, fg=(245, 245, 245) if "lat" in c else (12, 12, 14),
                 anchor="m" if "lat" in c else "l", alpha=min(p, 1))
        # timeline strip (top)
        if self.tl:
            self.draw_timeline(im, t)
        if self.panel:
            self.draw_panel(im, t)
        if self.grid:
            self.draw_grid(im, t)
        if self.chart:
            self.draw_chart(im, t)
        if self.dim:
            k = ease(t / 0.4)
            shade = Image.new("RGBA", (W, H), (6, 9, 14, int(255 * self.dim * k)))
            im.alpha_composite(shade)
        if self.card:
            self.draw_card(im, t)
        if self.text:
            self.draw_text(im, t)
        if self.disputed:
            pill(im, (40, 1048), "HATCHED = DISPUTED / SPECIAL STATUS; BORDERS AS COMMONLY RECOGNISED", 20, fill=(8, 10, 14, 200), under=None, fg=(190, 195, 205))
        elif self.sc.get("src"):
            pill(im, (40, 1048), "SOURCE: " + self.sc["src"].upper(), 20, fill=(8, 10, 14, 200), under=None, fg=(190, 195, 205))
        return im

    # --- zone (hatched area / band) + day-night sweep --------------------------------
    def draw_zones(self, im, t, cx, cy, z, sx, sy):
        sea = None
        for zn in self.zones:
            a = ease((t - zn["t"]) / 0.35)
            if a <= 0:
                continue
            g = ease((t - zn["t"]) / max(float(zn.get("grow", 0.9)), 0.05))
            wp = np.array(wpts(zn["pts"]), np.float64)
            pl = np.column_stack([(wp[:, 0] - cx) * z + sx, (wp[:, 1] - cy) * z + sy])
            m = Image.new("L", (W, H), 0)
            md = ImageDraw.Draw(m)
            if len(pl) == 2:                                     # band along a line, extends from its first point
                wpx = max(float(zn.get("width", 0.03)) / 360.0 * z, 6.0)
                p0, p1 = pl[0], pl[0] + (pl[1] - pl[0]) * max(g, 0.02)
                dv = (p1 - p0) / max(np.hypot(*(p1 - p0)), 1e-6)
                nv = np.array([-dv[1], dv[0]]) * wpx / 2
                quad = [tuple(p0 + nv), tuple(p1 + nv), tuple(p1 - nv), tuple(p0 - nv)]
                md.polygon(quad, fill=255)
                edges = [[tuple(p0 + nv), tuple(p1 + nv)], [tuple(p0 - nv), tuple(p1 - nv)]]
            else:                                                # polygon, spreads from its first point as a soft circle
                ring = [tuple(q) for q in pl.tolist()]
                md.polygon(ring, fill=255)
                edges = [ring + ring[:1]]
                if g < 1:
                    rmax = float(np.hypot(*(pl - pl[0]).T).max()) + 40
                    rv = Image.new("L", (W, H), 0)
                    r = rmax * g
                    ImageDraw.Draw(rv).ellipse((pl[0][0] - r, pl[0][1] - r, pl[0][0] + r, pl[0][1] + r), fill=255)
                    m = ImageChops.multiply(m, rv.filter(ImageFilter.GaussianBlur(28)))
            e = Image.new("L", (W, H), 0)
            ed = ImageDraw.Draw(e)
            for eg in edges:
                dash_line(ed, eg, 255, 4, 22, 12, t * 40)
            if len(pl) > 2 and g < 1:
                e = ImageChops.multiply(e, m.point(lambda v: 255 if v > 60 else v * 4))
            if zn.get("sea_only", True) and getattr(self, "last_mask", None) is not None:
                if sea is None:
                    sea = ImageChops.invert(self.last_mask.filter(ImageFilter.GaussianBlur(2)))
                m = ImageChops.multiply(m, sea)
                e = ImageChops.multiply(e, sea)
            mf = np.asarray(m, np.float32) / 255.0
            breath = 0.88 + 0.12 * math.sin(t * 2 * math.pi / 1.6)
            alpha = mf * 0.30
            if zn.get("hatch", True):
                st = ((_xy_sum() + int(t * 36)) % 26) < 9
                alpha = alpha + mf * st * 0.34
            alpha = np.maximum(alpha * breath, np.asarray(e, np.float32) / 255.0 * 0.95) * a
            cc = col(zn.get("color", "red"), PALETTE["red"])
            lay = Image.new("RGBA", (W, H), cc + (0,))
            lay.putalpha(Image.fromarray(np.clip(alpha * 255, 0, 255).astype(np.uint8)))
            im.alpha_composite(lay)

    def draw_daynight(self, im, t, cx, cy, z, sx, sy):
        dn = self.daynight
        t0, dur = float(dn.get("at", 0.0)), max(float(dn.get("dur", self.d)), 0.2)
        cyc = float(dn.get("cycles", 1))
        fade = ease((t - t0) / 0.3)
        if fade <= 0:
            return
        u = cyc * min(max((t - t0) / dur, 0.0), 1.0) + 0.15      # starts with the sun up over the middle-left, dusk coming from the east
        x = np.arange(W, dtype=np.float32) / W
        c = np.cos(2 * math.pi * (x + u))                          # +1 = midnight, -1 = noon; pattern moves west as u grows
        night = np.clip((c + 0.25) / 0.9, 0, 1)
        night = night * night * (3 - 2 * night)                    # soft terminator ~0.2 W wide
        day = np.clip((-c - 0.2) / 0.8, 0, 1)
        row = lambda v: Image.fromarray(np.clip(v * 255, 0, 255).astype(np.uint8)[None, :]).resize((W, H), Image.BILINEAR)
        lay = Image.new("RGBA", (W, H), (6, 12, 38, 0))
        lay.putalpha(row(night * 0.62 * fade))
        im.alpha_composite(lay)
        warm = Image.new("RGBA", (W, H), (255, 196, 120, 0))
        warm.putalpha(row(day * 0.10 * fade))
        im.alpha_composite(warm)
        if self._lights is None:                                   # coast lights: land pixels near the shore, kept in world coords
            m = np.asarray(self.last_mask, np.uint8)
            inner = np.asarray(self.last_mask.filter(ImageFilter.MinFilter(9)).filter(ImageFilter.GaussianBlur(10)), np.uint8)
            yy, xx = np.nonzero((m > 128) & (inner < 200))
            rng = np.random.default_rng(self.idx * 7 + 3)
            k = rng.choice(len(xx), size=min(260, len(xx)), replace=False) if len(xx) else np.array([], int)
            self._lights = (np.column_stack([cx + (xx[k] - sx) / z, cy + (yy[k] - sy) / z]), rng.random(len(k)), rng.random(len(k)))
        wp, ph, sz = self._lights
        d = ImageDraw.Draw(im, "RGBA")
        if len(wp):
            px = (wp[:, 0] - cx) * z + sx
            py = (wp[:, 1] - cy) * z + sy
            for i in range(len(px)):
                if not (0 <= px[i] < W and 0 <= py[i] < H):
                    continue
                n = night[int(px[i])] * fade
                if n < 0.25:
                    continue
                tw = 0.75 + 0.25 * math.sin(t * 9 + ph[i] * 6.28)
                a = int(255 * min((n - 0.25) / 0.5, 1) * tw)
                r = 1.2 + 1.3 * sz[i]
                d.ellipse((px[i] - r * 2.6, py[i] - r * 2.6, px[i] + r * 2.6, py[i] + r * 2.6), fill=(255, 190, 90, a // 6))
                d.ellipse((px[i] - r, py[i] - r, px[i] + r, py[i] + r), fill=(255, 226, 150, a))
        for k, is_sun in ((0.5, True), (0.0, False)):               # sun at noon (phase .5), moon at midnight (phase 0)
            xs = ((k - u) % 1.0) * W
            for x_ in (xs, xs - W, xs + W):
                if -60 < x_ < W + 60:
                    y_ = 120 + 40 * (abs(x_ - W / 2) / (W / 2)) ** 2   # a shallow arc across the sky
                    if is_sun:
                        for rr, aa in ((54, 40), (40, 70), (26, 255)):
                            d.ellipse((x_ - rr, y_ - rr, x_ + rr, y_ + rr), fill=(255, 214, 120, int(aa * fade)))
                    else:
                        d.ellipse((x_ - 22, y_ - 22, x_ + 22, y_ + 22), fill=(226, 232, 245, int(235 * fade)))
                        d.ellipse((x_ - 10, y_ - 28, x_ + 30, y_ + 14), fill=(14, 22, 44, int(235 * fade)))

    # --- movers (icons sailing along a path) ------------------------------------
    MOVER_HULL = [(24, 0), (16, -7), (-20, -7), (-23, -4), (-23, 4), (-20, 7), (16, 7)]

    @staticmethod
    def _along(pl, cl, s):
        """point on the screen polyline pl at arc length s (cl = cum_len(pl))."""
        s = min(max(float(s), 0.0), float(cl[-1]))
        k = int(np.searchsorted(cl, s))
        k = min(max(k, 1), len(pl) - 1)
        u = (s - cl[k - 1]) / max(cl[k] - cl[k - 1], 1e-6)
        return pl[k - 1] + (pl[k] - pl[k - 1]) * u

    def _mover_tile(self, icon, cc, ang, a, size):
        """anti-aliased icon sprite drawn at 2x and rotated to heading `ang` (screen radians); returns (RGBA tile, half size)."""
        R, SS = _tile_r(size), 2
        tile = Image.new("RGBA", (2 * R * SS, 2 * R * SS), (0, 0, 0, 0))
        d = ImageDraw.Draw(tile)
        ca, sa = math.cos(ang), math.sin(ang)

        def P(x, y):
            x, y = x * size, y * size
            return (R * SS + (x * ca - y * sa) * SS, R * SS + (x * sa + y * ca) * SS)

        def disc(x, y, r, fill, outline=None):
            px, py = P(x, y)
            r = r * size * SS
            d.ellipse((px - r, py - r, px + r, py + r), fill=fill, outline=outline, width=SS)

        A = int(255 * a)
        dark = (10, 12, 16, A)
        fill = cc + (A,)
        light = (245, 245, 245, int(235 * a))
        if icon == "dot":
            disc(0, 0, 13, cc + (int(60 * a),))
            disc(0, 0, 7, fill, dark)
            return tile.resize((2 * R, 2 * R), Image.LANCZOS), R
        if icon == "barrel":                                   # side-view oil drum; ang = roll angle (it tumbles as it moves)
            body = [P(-11, -15), P(-8, -17), P(8, -17), P(11, -15), P(11, 15), P(8, 17), P(-8, 17), P(-11, 15)]
            d.polygon(body, fill=fill)
            d.polygon([P(-7, -14), P(-4, -14), P(-4, 14), P(-7, 14)], fill=(255, 255, 255, int(80 * a)))
            for y in (-6, 6):
                d.line([P(-11, y), P(11, y)], fill=dark, width=2 * SS)
            d.line(body + body[:1], fill=dark, width=2 * SS, joint="curve")
            d.line([P(-9, -17), P(9, -17)], fill=light, width=SS)
            return tile.resize((2 * R, 2 * R), Image.LANCZOS), R
        hull = [P(*q) for q in self.MOVER_HULL]
        d.polygon(hull, fill=fill)
        d.line(hull + hull[:1], fill=dark, width=2 * SS, joint="curve")
        if icon == "lng":                                      # bridge at the stern + three domes
            d.polygon([P(-21, -4), P(-14, -4), P(-14, 4), P(-21, 4)], fill=light)
            for x in (-5, 4, 13):
                disc(x, 0, 4, light, dark)
        elif icon == "ship":                                   # mid superstructure
            d.polygon([P(-8, -4), P(6, -4), P(6, 4), P(-8, 4)], fill=light)
            disc(10, 0, 1.6, dark)
        else:                                                  # tanker: bridge at the stern, deck pipe, tank seams
            d.polygon([P(-21, -4), P(-13, -4), P(-13, 4), P(-21, 4)], fill=light)
            d.line([P(-11, 0), P(17, 0)], fill=dark, width=SS)
            for x in (-6, 2, 10):
                d.line([P(x, -4), P(x, 4)], fill=dark, width=SS)
        return tile.resize((2 * R, 2 * R), Image.LANCZOS), R

    def draw_movers(self, im, t, cx, cy, z, sx, sy):
        lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ld = ImageDraw.Draw(lay)
        for m in self.movers:
            el = t - m["t"]
            if el < 0:
                continue
            halt = m.get("halt")
            halted = halt is not None and t >= float(halt)
            if halted:
                el = max(float(halt) - m["t"], 0.0)
            fade = ease(el / 0.35)
            pl = (m["wp"] - [cx, cy]) * z + [sx, sy]
            cl = cum_len(pl)
            L = float(cl[-1])
            if L < 4:
                continue
            n = max(int(m.get("n", 1)), 1)
            period = max(float(m.get("period", 6.0)), 0.2)
            loop = bool(m.get("loop", True))
            size = float(m.get("size", 1.8))
            icon = m.get("icon", "tanker")
            cc = PALETTE["red"] if halted else col(m.get("color", "gold"), GOLD)
            for i in range(n):
                if loop:
                    frac = (el / period + i / n) % 1.0
                    edge = min(1.0, frac * L / 40.0, (1.0 - frac) * L / 40.0)   # fade at both path ends: no popping
                else:
                    frac = min(max(el / period - i / n, 0.0), 1.0)               # staggered single pass, hold at the end
                    edge = 1.0 if i == 0 else min(1.0, frac * L / 30.0)
                a = fade * edge
                if a <= 0.03:
                    continue
                s = frac * L
                q = self._along(pl, cl, s)
                if not (-60 < q[0] < W + 60 and -60 < q[1] < H + 60):
                    continue
                pa, pb = self._along(pl, cl, s - 10), self._along(pl, cl, s + 10)
                ang = math.atan2(pb[1] - pa[1], pb[0] - pa[0])
                if icon == "barrel":                                           # roll: turn by distance / radius
                    ang = s / (15.0 * size)
                    ld.ellipse((q[0] - 15 * size, q[1] + 12 * size, q[0] + 15 * size, q[1] + 22 * size), fill=(0, 0, 0, int(90 * a)))
                if icon not in ("dot", "barrel") and not halted:                               # small fading wake behind the stern
                    for j in range(1, 7):
                        s1 = s - (20 + (j - 1) * 9) * size
                        s0 = s - (20 + j * 9) * size
                        if s1 <= 0:
                            break
                        p0, p1 = self._along(pl, cl, s0), self._along(pl, cl, s1)
                        ld.line((p0[0], p0[1], p1[0], p1[1]), fill=(210, 235, 245, int(a * (150 - 22 * j))), width=int(3 + j * size))
                tile, R = self._mover_tile(icon, cc, ang, a, size)
                lay.paste(tile, (int(round(q[0] - R)), int(round(q[1] - R))), tile)
        im.alpha_composite(lay)


    # --- flow ribbons + counters (Frontline Atlas v4) ---------------------------------
    def draw_flows(self, im, t, cx, cy, z, sx, sy):
        """ribbon drawn from the source (ease), width 4 + 30 * value/max px, soft glow, arrow tip, particles streaming along it."""
        glow_l = Image.new("RGBA", (W // 2, H // 2), (0, 0, 0, 0))
        gd = ImageDraw.Draw(glow_l)
        lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ld = ImageDraw.Draw(lay)
        for f in self.flows:
            p = (t - f["t"]) / f["dur"]
            if p <= 0:
                continue
            pe = ease(min(p, 1))
            pl = (f["wp"] - [cx, cy]) * z + [sx, sy]
            cl = cum_len(pl)
            pts = upto(pl, cl, pe)
            if len(pts) < 2:
                continue
            cc = col(f.get("color", "gold"), GOLD)
            hi = tuple(min(255, int(v * 1.25 + 30)) for v in cc)
            v0, mx_ = float(f.get("value", 50)), max(float(f.get("max", 100)), 1e-6)
            val, travel = flow_value(f, t)                          # flow_shrink: width eases value -> shrink_to, particles slow
            wv = 4 + 30 * val / mx_
            if val < v0 - 1e-6:                                     # ghost of the old width stays faint behind the thin ribbon
                wg = 4 + 30 * v0 / mx_
                k = min((v0 - val) / max(v0 - float(f.get("shrink_to", val)), 1e-6), 1.0)
                ld.line(pts, fill=cc + (int(55 * k),), width=int(wg), joint="curve")
            gd.line([(x / 2, y / 2) for x, y in pts], fill=cc + (170,), width=max(int(wv * 0.9), 4), joint="curve")
            ld.line(pts, fill=(10, 12, 16, 220), width=int(wv + 6), joint="curve")
            ld.line(pts, fill=cc + (255,), width=int(wv), joint="curve")
            r0 = wv / 2 + 3
            ld.ellipse((pts[0][0] - r0, pts[0][1] - r0, pts[0][0] + r0, pts[0][1] + r0), fill=cc + (255,), outline=(10, 12, 16, 220), width=3)
            a_, b_ = np.array(pts[-4 if len(pts) > 4 else 0], float), np.array(pts[-1], float)
            dv = b_ - a_
            dv /= max(np.hypot(*dv), 1e-6)
            nv = np.array([-dv[1], dv[0]])
            hw = wv / 2 + 12
            tip = b_ + dv * (hw + 6)
            ld.polygon([tuple(tip), tuple(b_ - dv * 6 + nv * hw), tuple(b_ - dv * 6 - nv * hw)], fill=cc + (255,), outline=(10, 12, 16, 255))
            sub = np.array(pts, float)
            sl = cum_len(sub)
            gap = 46 + 4 + 30 * v0 / mx_                         # fixed spacing (no jump while it thins)
            pr = max(1.6, wv * 0.16)
            for s_ in np.arange((travel * 140) % gap, sl[-1] - 10, gap):  # particles stream source -> tip
                q = self._along(sub, sl, s_)
                ld.ellipse((q[0] - pr, q[1] - pr, q[0] + pr, q[1] + pr), fill=hi + (235,))
        im.alpha_composite(glow_l.filter(ImageFilter.GaussianBlur(7)).resize((W, H), Image.BILINEAR))
        im.alpha_composite(lay)

    def draw_counters(self, im, t, cx, cy, z, sx, sy):
        """dark pill at the map point; Anton number ticks from -> to (ease-out), unit small under it, pulse ring when it lands."""
        for c in self.counters:
            el = t - c["t"]
            if el < 0:
                continue
            q = (np.array(merc(c["lat"], c["lon"])) - [cx, cy]) * z + [sx, sy]
            px, py = float(q[0]), float(q[1])
            if not (-200 < px < W + 200 and 0 < py < H):
                continue
            k = min(el / c["dur"], 1.0)
            v0, v1 = float(c.get("from", 0)), float(c["to"])
            v = v0 + (v1 - v0) * (1 - (1 - k) ** 3)
            dec = int(c.get("dec", 0 if float(v1).is_integer() and float(v0).is_integer() else 1))
            txt = f"{v:,.{dec}f}" if dec else f"{int(round(v)):,}"
            txt = str(c.get("prefix", "")) + txt + str(c.get("suffix", ""))
            cc = col(c.get("color", "gold"), GOLD)
            pop = out_back(min(el / 0.35, 1.0))
            land = max(0.0, 1 - (el - c["dur"]) / 0.35) if el >= c["dur"] else 0.0
            fN = font(ANTON, int(86 * (0.6 + 0.4 * pop) * (1 + 0.08 * land)))
            fU = font(MONT, 22)
            unit = str(c.get("unit", "")).upper()
            tw = max(fN.getbbox(f"{v1:,.{dec}f}" if dec else f"{int(v1):,}")[2] + 40, fU.getbbox(unit)[2] + 36 if unit else 0, 150)
            hh = 128 if unit else 104
            lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            ld = ImageDraw.Draw(lay)
            A = min(pop, 1.0)
            if el >= c["dur"]:                                              # landing pulse
                kk = min((el - c["dur"]) / 0.9, 1.0)
                if kk < 1:
                    rr = tw / 2 + 30 * ease(kk)
                    ld.rounded_rectangle((px - rr, py - hh / 2 - 30 * ease(kk), px + rr, py + hh / 2 + 30 * ease(kk)), 28,
                                         outline=cc + (int(230 * (1 - kk)),), width=4)
            ld.rounded_rectangle((px - tw / 2, py - hh / 2, px + tw / 2, py + hh / 2), 22, fill=(8, 10, 14, int(225 * A)),
                                 outline=cc + (int(255 * A),), width=3)
            ld.text((px, py - (14 if unit else 0)), txt, font=fN, fill=cc + (int(255 * A),), anchor="mm")
            if unit:
                ld.text((px, py + hh / 2 - 22), unit, font=fU, fill=(225, 228, 232, int(235 * A)), anchor="mm")
            im.alpha_composite(lay)

    # --- pulse rings ------------------------------------------------------------
    def draw_pulses(self, im, t, cx, cy, z, sx, sy):
        lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ld = ImageDraw.Draw(lay)
        for p in self.pulses:
            q = ((np.array(merc(p["lat"], p["lon"])) - [cx, cy]) * z + [sx, sy])
            px, py = float(q[0]), float(q[1])
            if not (-220 < px < W + 220 and -220 < py < H + 220):
                continue
            cc = col(p.get("color", "gold"), GOLD)
            n = max(int(p.get("n", 2)), 1)
            gap, life = float(p.get("gap", 0.4)), max(float(p.get("dur", 1.2)), 0.2)
            total = life + gap * (n - 1)
            kk = (t - p["t"]) / total
            if 0 <= kk < 1:                                           # hot core while the burst runs
                g = glow(140, cc, 0.9 * (1 - kk))
                lay.paste(g, (int(px - 70), int(py - 70)), g)
            for i in range(n):
                k = (t - p["t"] - i * gap) / life
                if not 0 < k < 1:
                    continue
                r = 16 + 170 * ease(k)
                a = (1 - k) ** 1.1
                ld.ellipse((px - r, py - r, px + r, py + r), fill=cc + (int(60 * a),))
                ld.ellipse((px - r, py - r, px + r, py + r), outline=cc + (int(250 * a),), width=max(3, int(9 - 4 * k)))
        im.alpha_composite(lay)

    # --- flat explainer icons -------------------------------------------------------
    def _icon_tile(self, kind, cc, a, t, size=1.0):
        """static icon sprite (pump / barrel / refinery; tanker / lng / ship / dot reuse the mover hulls), drawn at 2x; returns (RGBA tile, half size)."""
        if kind in ("tanker", "lng", "ship", "dot"):
            return self._mover_tile(kind, cc, 0.0, a, 1.4 * size)              # ~66 px hull: readable next to a pin pill
        R, SS = _tile_r(size), 2
        tile = Image.new("RGBA", (2 * R * SS, 2 * R * SS), (0, 0, 0, 0))
        d = ImageDraw.Draw(tile)
        A = int(255 * a)
        dark = (10, 12, 16, A)
        fill = cc + (A,)
        light = (245, 245, 245, int(235 * a))

        def P(x, y):
            return (R * SS + x * size * SS, R * SS + y * size * SS)

        def B(x0, y0, x1, y1):
            return P(x0, y0) + P(x1, y1)
        if kind == "barrel":
            d.rounded_rectangle(B(-11, -17, 11, 17), radius=5 * size * SS, fill=fill, outline=dark, width=2 * SS)
            for y in (-7, 7):
                d.line([P(-11, y), P(11, y)], fill=dark, width=2 * SS)
            d.rounded_rectangle(B(-7, -14, -4, 14), radius=2 * size * SS, fill=(255, 255, 255, int(70 * a)))
        elif kind == "pump":                                        # pumpjack: base, A-frame, nodding beam with horse head
            rock = math.sin(t * 2.4) * 0.2
            d.rectangle(B(-18, 14, 18, 18), fill=dark)
            d.rectangle(B(-17, 15, 17, 18), fill=fill)
            d.line([P(-10, 14), P(0, -5), P(10, 14)], fill=fill, width=3 * SS, joint="curve")
            ca, sa = math.cos(rock), math.sin(rock)

            def Q(x, y):                                            # beam coordinates around the pivot (0, -5)
                return P(x * ca - y * sa, -5 + x * sa + y * ca)
            d.line([Q(-15, 0), Q(13, 0)], fill=fill, width=3 * SS)
            d.polygon([Q(12, -5), Q(19, -3), Q(19, 5), Q(12, 5)], fill=light, outline=dark)
            d.ellipse(B(-17.5 * ca + 2.5 * sa - 3, -5 - 17.5 * sa - 3, -17.5 * ca + 2.5 * sa + 3, -5 - 17.5 * sa + 3), fill=light, outline=dark)
            d.line([Q(-15, 0), P(-13, 14)], fill=light, width=SS)
        elif kind == "house":                                       # Rate Desk: flat house (roof, door, one lit window)
            d.rectangle(B(-14, -4, 14, 16), fill=fill, outline=dark, width=SS)
            d.polygon([P(-18, -3), P(0, -19), P(18, -3)], fill=fill, outline=dark)
            d.rectangle(B(7, -17, 11, -9), fill=fill, outline=dark, width=SS)
            d.rectangle(B(-3, 5, 3, 16), fill=dark)
            d.rectangle(B(-11, 0, -5, 6), fill=(255, 214, 120, A))
        elif kind == "car":                                         # Rate Desk: flat side-view car (body, cabin, lit window, two wheels)
            d.rounded_rectangle(B(-19, -2, 19, 9), radius=3 * size * SS, fill=fill, outline=dark, width=SS)
            d.polygon([P(-10, -2), P(-6, -11), P(8, -11), P(13, -2)], fill=fill, outline=dark)
            d.polygon([P(-7, -3), P(-4.5, -9), P(1, -9), P(1, -3)], fill=(255, 214, 120, A))
            d.polygon([P(3, -3), P(3, -9), P(7, -9), P(10.5, -3)], fill=(255, 214, 120, A))
            for wx in (-11, 11):
                d.ellipse(B(wx - 5, 4, wx + 5, 14), fill=dark)
                d.ellipse(B(wx - 2, 7, wx + 2, 11), fill=light)
            d.rectangle(B(16, 0, 19, 3), fill=(255, 240, 180, A))
        else:                                                       # refinery: two towers, pipe, tank, flare
            d.rectangle(B(-15, -16, -9, 16), fill=fill, outline=dark, width=SS)
            d.rectangle(B(-3, -8, 3, 16), fill=fill, outline=dark, width=SS)
            d.line([P(-9, -2), P(14, -2)], fill=dark, width=3 * SS)
            d.line([P(-9, -2), P(14, -2)], fill=light, width=SS)
            d.rounded_rectangle(B(8, 4, 18, 16), radius=3 * size * SS, fill=light, outline=dark, width=SS)
            fl = 4 + 2 * math.sin(t * 9)
            d.polygon([P(-15, -16), P(-12, -16 - fl), P(-9, -16)], fill=(235, 140, 40, A))
        return tile.resize((2 * R, 2 * R), Image.LANCZOS), R

    def draw_icons(self, im, t, cx, cy, z, sx, sy):
        lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        for ic in self.icons:
            q = ((np.array(merc(ic["lat"], ic["lon"])) - [cx, cy]) * z + [sx, sy])
            for pn in self.pins:                                     # same spot as a pin: sit under (or over) its pill
                pq = ((np.array(merc(pn["lat"], pn["lon"])) - [cx, cy]) * z + [sx, sy])
                if abs(pq[0] - q[0]) < 40 and abs(pq[1] - q[1]) < 40:
                    q = q + [0, -50 if pn.get("dir", "r") == "d" else 50]
                    break
            n = max(int(ic.get("count", 1)), 1)
            size = float(ic.get("size", 1.0))
            cc = col(ic.get("color", "gold"), GOLD)
            pitch = 36 * size
            for i in range(n):
                k = out_back(min(max((t - ic["t"] - i * 0.14) / 0.4, 0), 1))
                if k <= 0:
                    continue
                x, y = q[0] + (i - (n - 1) / 2) * pitch, q[1]
                if not (-80 < x < W + 80 and -80 < y < H + 80):
                    continue
                tile, R = self._icon_tile(ic.get("kind", "tanker"), cc, min(1.0, k * 2), t, size * max(k, 0.05))
                lay.paste(tile, (int(round(x - R)), int(round(y - R))), tile)
        im.alpha_composite(lay)

    # --- side boxes: icon grid + chart -----------------------------------------------
    def side_box(self, im, t, t0, title):
        a = ease((t - t0) / 0.5)
        if a <= 0:
            return None, 0.0
        x0 = int(W - 780 + (1 - a) * 160)
        box = (x0, 120, x0 + 700, 820)
        d = ImageDraw.Draw(im, "RGBA")
        d.rectangle(box, fill=(8, 10, 14, int(232 * a)), outline=self.acc + (int(255 * a),), width=3)
        d.rectangle((box[0], box[1], box[2], box[1] + 8), fill=self.acc + (int(255 * a),))
        if title:
            d.text((box[0] + 40, box[1] + 56), str(title).upper(), font=font(MONT, 30), fill=self.acc + (int(255 * a),), anchor="lm")
        return box, a

    def draw_grid(self, im, t):
        g = self.grid
        box, a = self.side_box(im, t, g["t"], g.get("title", ""))
        if not box:
            return
        total, hi = max(int(g.get("total", 100)), 1), int(g.get("hi", 0))
        cols = max(int(g.get("cols", 10)), 1)
        rows = math.ceil(total / cols)
        cell = min(56, 620 // cols, 540 // rows)
        gw, gh = cell * cols, cell * rows
        gx = box[0] + 40 + (620 - gw) // 2
        gy = box[1] + (110 if g.get("title") else 70) + (540 - gh) // 2
        build = max(float(g.get("build", 1.6)), 0.2)
        lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        for i in range(total):
            k = out_back(min(max((t - g["t"] - 0.3 - build * i / total) / 0.35, 0), 1))
            if k <= 0:
                break
            r, c = divmod(i, cols)
            x, y = gx + c * cell + cell / 2, gy + r * cell + cell / 2
            cc = self.acc if i < hi else (96, 102, 112)
            tile, R = self._icon_tile(g.get("icon", "barrel"), cc, min(1.0, k * 2), t, 0.8 * cell / 36 * min(k, 1.1))
            lay.paste(tile, (int(round(x - R)), int(round(y - R))), tile)
        im.alpha_composite(lay)
        kl = ease((t - g["t"] - 0.4 - build) / 0.4)
        if kl > 0:
            d = ImageDraw.Draw(im, "RGBA")
            if hi:                                                  # dashed frame around the highlighted block
                hr, hc = divmod(hi, cols)
                pts = [(gx, gy), (gx + gw, gy), (gx + gw, gy + hr * cell)]
                if hc:
                    pts += [(gx + hc * cell, gy + hr * cell), (gx + hc * cell, gy + (hr + 1) * cell), (gx, gy + (hr + 1) * cell)]
                else:
                    pts += [(gx, gy + hr * cell)]
                dash_line(d, pts + pts[:1], self.acc + (int(255 * kl),), 3, 14, 10, t * 40)
            if g.get("label"):
                pill(im, (box[0] + 350, gy + gh + 50), str(g["label"]).upper(), 40, anchor="m", under=self.acc, alpha=kl)

    def draw_chart(self, im, t):
        ch = self.chart
        box, a = self.side_box(im, t, ch["t"], ch.get("title", ""))
        if not box:
            return
        d = ImageDraw.Draw(im, "RGBA")
        px0, py0, px1, py1 = box[0] + 60, box[1] + 150, box[2] - 50, box[3] - 110
        for i in range(5):
            y = py0 + (py1 - py0) * i / 4
            d.line((px0, y, px1, y), fill=(60, 66, 76, int(160 * a)), width=1)
        d.line((px0, py1, px1, py1), fill=(150, 156, 166, int(255 * a)), width=2)
        d.line((px0, py0, px0, py1), fill=(150, 156, 166, int(255 * a)), width=2)
        dur = max(float(ch.get("dur", 2.0)), 0.2)
        p = ease((t - ch["t"] - 0.3) / dur)
        cc = col(ch.get("color", "gold"), GOLD)
        if ch.get("kind", "line") == "bars":
            bars = ch.get("bars", [])
            mx = max((float(b["value"]) for b in bars), default=1) or 1
            bw = (px1 - px0) / max(len(bars), 1)
            for i, b in enumerate(bars):
                k = ease((t - ch["t"] - 0.3 - i * 0.25) / 0.7)
                if k <= 0:
                    continue
                x = px0 + bw * i + bw * 0.18
                h = (py1 - py0) * 0.88 * float(b["value"]) / mx * k
                d.rectangle((x, py1 - h, x + bw * 0.64, py1), fill=(cc if (i == 0 or b.get("hi")) else (110, 118, 130)) + (255,))
                d.text((x + bw * 0.32, py1 + 26), str(b["label"]).upper(), font=font(MONT, 22), fill=(205, 210, 220, 255), anchor="mm")
                d.text((x + bw * 0.32, py1 - h - 22), f"{b['value']:,}", font=font(MONT, 26), fill=(245, 245, 245, int(255 * k)), anchor="mm")
        else:
            ser = [(float(x), float(y)) for x, y in ch.get("series", [])]
            if len(ser) >= 2 and p > 0:
                xa, xb = ser[0][0], ser[-1][0]
                xcut = xa + (xb - xa) * p

                def X(x):
                    return px0 + (px1 - px0) * (x - xa) / max(xb - xa, 1e-6)

                def Y(y):
                    return py1 - (py1 - py0) * (0.08 + 0.84 * y)
                pts = [ser[0]]
                for (x0_, y0_), (x1_, y1_) in zip(ser, ser[1:]):
                    if x1_ <= xcut:
                        pts.append((x1_, y1_))
                    else:
                        u = (xcut - x0_) / max(x1_ - x0_, 1e-6)
                        pts.append((xcut, y0_ + (y1_ - y0_) * u))
                        break
                spts = [(X(x), Y(y)) for x, y in pts]
                if len(spts) >= 2:
                    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
                    ld = ImageDraw.Draw(lay)
                    ld.polygon(spts + [(spts[-1][0], py1), (spts[0][0], py1)], fill=cc + (45,))
                    ld.line(spts, fill=cc + (70,), width=18, joint="curve")
                    ld.line(spts, fill=cc + (255,), width=6, joint="curve")
                    ex, ey = spts[-1]
                    ld.ellipse((ex - 11, ey - 11, ex + 11, ey + 11), fill=cc + (255,), outline=(255, 255, 255, 255), width=3)
                    im.alpha_composite(lay)
                    d = ImageDraw.Draw(im, "RGBA")
                    for mi, m in enumerate(ch.get("marks", [])):
                        mx_ = float(m["x"])
                        lead = max(0.05 * (xb - xa), 1e-6)
                        km = ease((xcut - mx_ + lead) / lead)
                        if km <= 0:
                            continue
                        yv = None
                        for (x0_, y0_), (x1_, y1_) in zip(ser, ser[1:]):
                            if x0_ <= mx_ <= x1_:
                                yv = y0_ + (y1_ - y0_) * (mx_ - x0_) / max(x1_ - x0_, 1e-6)
                                break
                        yv = ser[-1][1] if yv is None else yv
                        mxp = X(mx_)
                        dash_line(d, [(mxp, Y(yv)), (mxp, py0 - 6)], (245, 245, 245, int(210 * km)), 2, 10, 8, t * 30)
                        d.ellipse((mxp - 7, Y(yv) - 7, mxp + 7, Y(yv) + 7), fill=(245, 245, 245, int(255 * km)))
                        rel = (mx_ - xa) / max(xb - xa, 1e-6)
                        anchor = "l" if rel < 0.2 else "r" if rel > 0.8 else "m"
                        ly = py0 - 26 if mi % 2 == 0 else py0 + 34
                        pill(im, (mxp, ly), str(m.get("label", "")).upper(), 24, anchor=anchor, under=cc, alpha=km)
        if not ch.get("real"):
            d = ImageDraw.Draw(im, "RGBA")
            d.text((box[2] - 40, box[3] - 36), "ILLUSTRATIVE", font=font(MONT, 20), fill=(150, 156, 166, int(255 * a)), anchor="rm")

    def active_fills(self, t):
        out = [(f, ease((t - f["t"]) / 0.6)) for f in self.fills]
        for i, s in enumerate(self.stages):
            nxt = self.stages[i + 1]["t"] if i + 1 < len(self.stages) else 1e9
            a_in = ease((t - s["t"]) / 0.7)
            a_out = 1 - ease((t - nxt) / 0.7)
            a = a_in * a_out if i + 1 < len(self.stages) else a_in
            if a > 0:
                out += [(f, a) for f in s["fill"]]
        return [(f, a) for f, a in out if a > 0]

    def stage_caption(self, t):
        best = None
        for i, s in enumerate(self.stages):
            if s["caption"] and t >= s["t"]:
                nxt = self.stages[i + 1]["t"] if i + 1 < len(self.stages) else 1e9
                best = (s["caption"], ease((t - s["t"]) / 0.4) * (1 - ease((t - nxt + 0.3) / 0.3)))
        return best

    def draw_timeline(self, im, t):
        d = ImageDraw.Draw(im, "RGBA")
        n = len(self.tl)
        large = self.sc.get("timeline_large", False)
        x0, x1, y = 200, W - 200, H // 2 if large else 78
        d.rectangle((x0 - 40, y - 46, x1 + 40, y + 76), fill=(8, 10, 14, 200))
        d.line((x0, y, x1, y), fill=(90, 96, 106, 255), width=4)
        last = max([i for i, e in enumerate(self.tl) if t >= e["t"]], default=-1)
        if last >= 0:
            xe = x0 + (x1 - x0) * last / max(n - 1, 1)
            d.line((x0, y, xe, y), fill=self.acc + (255,), width=6)
        for i, e in enumerate(self.tl):
            x = x0 + (x1 - x0) * i / max(n - 1, 1)
            on = t >= e["t"]
            p = out_back(min(max((t - e["t"]) / 0.3, 0), 1)) if on else 0
            r = 8 + 6 * p
            d.ellipse((x - r, y - r, x + r, y + r), fill=(self.acc if on else (70, 76, 86)) + (255,), outline=(255, 255, 255, 255 if on else 90), width=2)
            d.text((x, y + 38), e["label"].upper(), font=font(MONT, 44 if large else 22), fill=(245, 245, 245, 255) if on else (120, 126, 136, 255), anchor="mm")

    def draw_panel(self, im, t):
        p = self.panel
        a = ease((t - p["t"]) / 0.5)
        if a <= 0:
            return
        x0 = int(W - 780 + (1 - a) * 160)
        box = (x0, 120, x0 + 700, 820)
        d = ImageDraw.Draw(im, "RGBA")
        d.rectangle(box, fill=(8, 10, 14, int(232 * a)), outline=self.acc + (int(255 * a),), width=3)
        d.rectangle((box[0], box[1], box[2], box[1] + 8), fill=self.acc + (int(255 * a),))
        d.text((box[0] + 40, box[1] + 56), p.get("title", "").upper(), font=font(MONT, 30), fill=self.acc + (int(255 * a),), anchor="lm")
        y = box[1] + 150
        if p.get("big"):
            m = re.match(r"^(\D*)([\d,.]+)(.*)$", str(p["big"]))
            txt = str(p["big"])
            if m:
                try:
                    v = float(m.group(2).replace(",", ""))
                    k = ease((t - p["t"] - 0.2) / 1.0)
                    dec = len(m.group(2).split(".")[1]) if "." in m.group(2) else 0
                    num = f"{v * k:,.{dec}f}"
                    txt = m.group(1) + num + m.group(3)
                except ValueError:
                    pass
            d.text((box[0] + 40, y + 50), txt.upper(), font=font(ANTON, 150), fill=(245, 245, 245, int(255 * a)), anchor="lm", stroke_width=4, stroke_fill=(0, 0, 0, int(255 * a)))
            y += 160
        if p.get("caption"):
            for i, ln in enumerate(self.wrap(d, p["caption"], font(MONT, 30), 620)):
                d.text((box[0] + 40, y + i * 42), ln, font=font(MONT, 30), fill=(205, 210, 220, int(255 * a)), anchor="lm")
            y += 42 * (i + 1) + 30
        bars = p.get("bars", [])
        if bars:
            mx = max(b["value"] for b in bars)
            for i, b in enumerate(bars):
                by = y + i * 66
                k = ease((t - p["t"] - 0.5 - i * 0.2) / 0.7)
                d.text((box[0] + 40, by), b["label"].upper(), font=font(MONT, 24), fill=(205, 210, 220, 255), anchor="lm")
                d.rectangle((box[0] + 40, by + 18, box[0] + 40 + 480 * b["value"] / mx * k, by + 38), fill=(self.acc if i == 0 else (110, 118, 130)) + (255,))
                d.text((box[2] - 40, by + 28), f"{b['value']:,}", font=font(MONT, 26), fill=(245, 245, 245, int(255 * k)), anchor="rm")

    @staticmethod
    def wrap(d, text, f, maxw):
        out, cur = [], ""
        for w in text.split():
            if d.textlength((cur + " " + w).strip(), font=f) > maxw and cur:
                out.append(cur); cur = w
            else:
                cur = (cur + " " + w).strip()
        return out + [cur]

    def draw_card(self, im, t):
        c = self.card
        d = ImageDraw.Draw(im, "RGBA")
        a = ease(t / 0.4)
        d.text((W // 2, 150), c["title"].upper(), font=font(ANTON, 96), fill=self.acc + (int(255 * a),), anchor="mm", stroke_width=4, stroke_fill=(0, 0, 0, int(255 * a)))
        for i, it in enumerate(c["items"]):
            p = out_back(min(max((t - 0.3 - i * 0.6) / 0.4, 0), 1))
            if p <= 0:
                continue
            y = 330 + i * 150
            x = 330 - (1 - min(p, 1)) * 60
            al = int(255 * min(p, 1))
            d.rectangle((x, y - 52, x + 1260, y + 52), fill=(8, 10, 14, int(235 * min(p, 1))), outline=self.acc + (al,), width=3)
            d.rectangle((x, y - 52, x + 104, y + 52), fill=self.acc + (al,))
            d.text((x + 52, y), str(i + 1), font=font(ANTON, 80), fill=(10, 10, 12, al), anchor="mm")
            d.text((x + 140, y), it.upper(), font=font(MONT, 42), fill=(245, 245, 245, al), anchor="lm")

    def draw_text(self, im, t):
        a = ease(t / 0.4)
        d = ImageDraw.Draw(im, "RGBA")
        txt = self.text.upper()
        f = font(ANTON, 150)
        lines = self.wrap(d, txt, f, W - 360)
        y0 = 430 - (len(lines) - 1) * 80
        for i, ln in enumerate(lines):
            d.text((W // 2, y0 + i * 165), ln, font=f, fill=(245, 245, 245, int(255 * a)), anchor="mm", stroke_width=6, stroke_fill=(0, 0, 0, int(255 * a)))
        d.rectangle((W // 2 - 130, y0 + len(lines) * 165 - 60, W // 2 + 130, y0 + len(lines) * 165 - 52), fill=self.acc + (int(255 * a),))


# ----------------------------------------------------------------------------- render + planning
def render_scene(sc, prof, idx, chap, d, out: Path, nframes, trans=None, _tries=2):
    """Render one shot. A dead ffmpeg pipe (low RAM on this laptop: OSError 22 / BrokenPipe) is retried once
    from a fresh Scene; the second failure raises with ffmpeg's own stderr so the log says why."""
    for attempt in range(_tries):
        S = Scene(sc, prof, d, _CAM[0], idx)
        cmd = [core.FF, "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", FPS, "-i", "-",
               "-vf", f"{prof['grade']}{core._fade(trans)},format=yuv420p", "-c:v", "libx264", "-preset", "veryfast", "-crf", "18",
               "-pix_fmt", "yuv420p", "-threads", "3", out]
        p = subprocess.Popen([str(c) for c in cmd], stdin=subprocess.PIPE, stderr=subprocess.PIPE)
        try:
            try:
                for i in range(nframes):
                    im = S.frame(i / FPS).convert("RGB")
                    p.stdin.write(im.tobytes())
                p.stdin.close()
            except OSError as e:
                if p.poll() is None:
                    p.kill()
                err = p.stderr.read().decode(errors="replace")[-600:]
                if attempt + 1 < _tries:
                    print(f"render_scene {out}: ffmpeg pipe died ({e}); retry. ffmpeg said: {err.strip()}", flush=True)
                    time.sleep(5)
                    continue
                raise RuntimeError(f"ffmpeg pipe died on {out}: {e}; ffmpeg said: {err}") from e
            err = p.stderr.read().decode(errors="replace")[-600:]
            p.wait()
            if p.returncode:
                raise RuntimeError(err)
        finally:
            if p.poll() is None:
                p.kill()
        break
    cx, cy, z, sx, sy = S.camera(S.d)
    _CAM[0] = (cx, cy, W / z)
    return S.events


def auto_scene(b):
    return {"fill": [], "view": {"lat": 30, "lon": 20, "span": 150}}


def render_footage(scene, prof, duration, out):
    source = str(scene["clip"])
    start = float(scene.get("start", 0))
    label = scene.get("label", "")
    if len(label.split()) > 4:
        raise ValueError(f"Map footage label exceeds four words: {label}")
    width, height, available = core.probe(source)
    if not width or not height or not (0 <= start <= available - duration + 0.001):
        raise ValueError(f"Map footage cannot cover its planned cut: {source}")
    if not label:
        core.cut_clip(source, start, duration, out, prof, None, width / height)
    else:
        with tempfile.TemporaryDirectory(dir=out.parent) as directory:
            cut = Path(directory) / "cut.mp4"
            overlay = Path(directory) / "label.png"
            core.cut_clip(source, start, duration, cut, prof, None, width / height)
            canvas = Image.new("RGBA", (W, H))
            pill(canvas, (64, 95), label, 34)
            canvas.save(overlay)
            core.run([core.FF, "-y", "-loglevel", "error", "-i", cut, "-i", overlay,
                      "-filter_complex", "overlay", "-an", "-c:v", "libx264",
                      "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p",
                      "-threads", "3", out])
    if not core.shot_ok(out):
        raise ValueError(f"Map footage failed shot QA: {source}")


def plan_shots(beats, timing, prof, work: Path, broll=()):
    shots, credits, events, t = [], [], [], 0.0
    _CAM[0] = None
    (work / "shots").mkdir(exist_ok=True)
    chap, since_flash = 0, 99
    for bi, (b, tm) in enumerate(zip(beats, timing)):
        D = tm["dur"]
        scs = b.get("scene") or auto_scene(b)
        scs = scs if isinstance(scs, list) else [scs]
        ws = [float(s.get("w", 1)) for s in scs]
        mood = core.mood(b["text"])
        if bi > 0 and b.get("chapter", bi % 4 == 0):
            chap += 1
        st = t
        for si, sc in enumerate(scs):
            sd = D * ws[si] / sum(ws)
            f0, f1 = round(st * FPS), round((st + sd) * FPS)
            nf = max(f1 - f0, 2)
            trans = None
            if si == 0 and bi > 0 and "clip" not in sc and "cut_sfx" not in sc:
                if mood == "reveal" and since_flash >= 8:
                    trans = "flash"; since_flash = 0
                elif b.get("chapter", bi % 4 == 0):
                    trans = "dip"
            since_flash += 1
            sp = work / "shots" / f"m{bi:03d}_{si}.mp4"
            if "clip" in sc:
                render_footage(sc, prof, nf / FPS, sp)
                if sc.get("credit") and sc["credit"] not in credits:
                    credits.append(sc["credit"])
                evs = []
            else:
                evs = render_scene(sc, prof, bi * 3 + si, chap, nf / FPS, sp, nf, trans)
            events += [(st + e, k) for e, k in evs]
            events.extend((st, sound) for sound in sc.get("cut_sfx", []))
            if trans == "flash":
                events.append((max(st - 0.05, 0), "m_thud"))
            shots.append((sp, nf / FPS))
            st += nf / FPS
        t = st
        t = max(t, tm["start"] + D) if abs(t - (tm["start"] + D)) < 0.1 else t
    return shots, credits, events


def sfx_bank(sr):
    rng = np.random.default_rng(21)
    n = int(0.32 * sr)
    x = rng.standard_normal(n).astype(np.float32)
    env = np.minimum(np.arange(n) / (0.04 * sr), 1) * np.exp(-np.arange(n) / sr * 7)
    pen = np.convolve(x, np.ones(6) / 6, "same") * env
    pen = pen - np.convolve(pen, np.ones(60) / 60, "same")
    draw = 0.34 * pen / (np.abs(pen).max() + 1e-6)
    m = int(0.35 * sr)
    tt = np.arange(m) / sr
    ping = (np.sin(2 * np.pi * 988 * tt) * np.exp(-tt * 14) + 0.4 * np.sin(2 * np.pi * 1480 * tt) * np.exp(-tt * 20)).astype(np.float32) * 0.2
    k = int(0.9 * sr)
    t2 = np.arange(k) / sr
    thud = (np.sin(2 * np.pi * np.cumsum(52 + 60 * np.exp(-t2 * 16)) / sr) * np.exp(-t2 * 5.5)).astype(np.float32) * 0.75
    w = int(0.9 * sr)
    y = np.zeros(w, np.float32); s = 0.0
    xs = rng.standard_normal(w).astype(np.float32)
    a = np.linspace(0.03, 0.22, w)
    for i in range(w):
        s += a[i] * (xs[i] - s); y[i] = s
    pan = 0.22 * y * np.sin(np.linspace(0, np.pi, w)) ** 2 / (np.abs(y).max() + 1e-6)
    h = int(0.16 * sr)                                   # hoof on a cobbled street: wooden knock + a short gritty scuff
    th = np.arange(h) / sr
    knock = np.sin(2 * np.pi * np.cumsum(420 - 1200 * th) / sr) * np.exp(-th * 60)
    grit = np.convolve(rng.standard_normal(h), np.ones(4) / 4, "same") * np.exp(-th * 45)
    hoof = ((0.7 * knock + 0.25 * grit) / (np.abs(0.7 * knock + 0.25 * grit).max() + 1e-6) * 0.3).astype(np.float32)
    return {"m_draw": draw, "m_ping": ping, "m_thud": thud, "m_pan": pan, "m_hoof": hoof}
