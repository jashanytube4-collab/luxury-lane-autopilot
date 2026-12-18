"""Barrel Brief full-frame kinds for the maps engine (oil-below-zero-v2 pilot, 2026-12-17, Opus director).
Same look as the owner-approved Frontline Atlas hormuz v4 (navy gradient + map noise, gold, red, cyan, Montserrat/Anton)
with Barrel Brief orange (225, 125, 40) as the highlight. Every kind is lit and moving from frame one, keeps people as flat
figures where the story is human, never prints a word that repeats the narration, and emits SFX events (m_draw / m_ping /
m_thud / m_pan) through the Scene.

  crash:      {name, from, to, mode slide|break, at, dur, screens 1|3}  night trading desk; the main screen draws the price
              line from a short history stub, a digit readout follows it; side screens scroll red down-tick tapes. break: a
              glowing zero line, the line punches through it (crack burst + sparks), the readout and screen frame turn red,
              red flash + one shake; the trader in front puts both hands on his head.
  zero_floor: {at, coin_at, drop_at, barrel}  a gold barrel hangs on a cable over a glass floor; a one-cent coin rolls in and
              tips over onto the glass; at drop_at the cable snaps, the barrel smashes through (cracks, hole, shards), turns
              red and sinks into the red zone below.
  handoff:    {mode paid_to_take|pingpong, at, coins, seller rig, buyer truck, question}  dusk oil yard: a worker in a hard
              hat by a storage tank, a trucker by his tanker truck. paid_to_take: the worker rolls a drum over AND slides a coin
              stack with it, a red money arrow arcs toward the buyer. pingpong: the coin stack bounces hand to hand, a gold '?'
              pulses between them.
  trio:       {items [globe_empty, tank_full, contract], at [..]}  three glass plinths; each line-art object draws itself
              under a spotlight at its time, then fills and keeps moving.
  apron:      {planes, rows, at}  top-down airport apron at dusk, airliners parked wing to wing with red engine covers,
              beacons blinking, floodlights switching on one by one, one ground worker walking.
  queue:      {mode empty|busy, lanes, people, count_to, unit, at}  security checkpoint from above: scanner lanes and belts.
              empty: only one lane lit, one traveller with a case, an empty rope maze, a people counter.
              busy (a normal day): every lane lit green with trays rolling, a traveller in every arch, people loading
              trays at the belts and a crowd snaking through the full rope maze; the counter shows thousands with a comma.
  station:    {pumps, cars, at}  top-down petrol station at dusk: glowing canopy over the pump islands, one car filling
              (fuel pulses along the hose), a flickering LED price sign, an empty road.

Unknown modes / items raise (never a silent swap).
"""
import math

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from .maps_ff import CYAN, GOLD, H, W, Kind, backdrop, barrel_tile, footer, push_crop, stage_pool
from .maps_stage import Pen
from .tech import ease, mix, out_back, prog

ORANGE = (225, 125, 40)
RED = (214, 64, 52)
WHITE = (236, 238, 242)
STEEL = (150, 158, 168)
COPPER = (190, 112, 54)
GREEN = (70, 200, 120)
SKIN = ((168, 112, 76), (214, 166, 128), (122, 84, 58))
BB_KINDS = ("crash", "zero_floor", "handoff", "trio", "apron", "queue", "station")
TRIO_ITEMS = ("globe_empty", "tank_full", "contract", "battery_full", "switch_on", "tanker", "strait", "pipe", "sts")
HANDOFF_MODES = ("paid_to_take", "pingpong", "stranded", "shrug")
_C = {}


def supported(sc):
    from . import maps_bb2 as B2
    k = next((k for k in BB_KINDS + B2.B2_KINDS if sc.get(k)), None)
    if not k:
        return False
    p = sc[k]
    if k in B2.B2_KINDS:
        return B2.supported(k, p)
    if k == "crash":
        return str(p.get("mode", "slide")) in ("slide", "break") or B2.supported(k, p)
    if k == "handoff":
        return str(p.get("mode", "paid_to_take")) in HANDOFF_MODES
    if k == "queue":
        return str(p.get("mode", "empty")) in ("empty", "busy")
    if k == "trio":
        its = p.get("items") or TRIO_ITEMS[:3]
        if _rd_trio(p):
            from .maps_rd import RD_TRIO_ITEMS
            ok = TRIO_ITEMS + RD_TRIO_ITEMS
            return 1 <= len(its) <= 3 and all(str(i) in ok for i in its) and all(m in (None, "up", "down") for m in (p.get("marks") or []))
        return 1 <= len(its) <= 3 and all(str(i) in TRIO_ITEMS for i in its)
    return True


def make(scene, k):
    if not supported(scene.sc):
        raise ValueError(f"maps_bb: unsupported {k} spec {scene.sc.get(k)!r}")
    from . import maps_bb2 as B2
    if k in B2.B2_KINDS or (k == "crash" and B2.supported(k, scene.sc[k])):
        return B2.make(scene, k)
    if k == "trio" and _rd_trio(scene.sc[k]):
        from .maps_rd import TrioRD
        return TrioRD(scene, scene.sc[k])
    return {"crash": Crash, "zero_floor": ZeroFloor, "handoff": Handoff, "trio": Trio, "apron": Apron, "queue": Queue,
            "station": Station}[k](scene, scene.sc[k])


def _rd_trio(p):
    """Rate Desk trio (maps_rd.TrioRD): teal palette, credit_card / car_key / house items or per-item marks."""
    from .maps_rd import RD_TRIO_ITEMS
    return str(p.get("palette", "")) == "ratedesk" or bool(p.get("marks")) or any(str(i) in RD_TRIO_ITEMS for i in (p.get("items") or []))


# ----------------------------------------------------------------------------- shared pieces
def _layer(w=W, h=H):
    return Image.new("RGBA", (w, h), (0, 0, 0, 0))


def _fonts():
    from .maps import ANTON, MONT
    from .tech import font
    return font, ANTON, MONT


def cam_xform(im, k, dx=0.0, dy=0.0):
    """camera: scale k about the centre + offset (affine, keeps the frame full)."""
    if abs(k - 1) < 1e-4 and abs(dx) < .01 and abs(dy) < .01:
        return im
    a = 1.0 / k
    c = W / 2 - (W / 2 + dx) / k
    f = H / 2 - (H / 2 + dy) / k
    return im.transform((W, H), Image.AFFINE, (a, 0, c, 0, a, f), resample=Image.BILINEAR)


def cam_of(word, t, d):
    """(zoom, dx) for the shot's camera word; every word keeps moving to the last frame."""
    e = ease(t / max(d, .1))
    if word == "pull":
        return 1.11 - .09 * e, 0.0
    if word == "pan-l":
        return 1.08, -50 + 100 * e
    if word == "pan-r":
        return 1.08, 50 - 100 * e
    if word == "fly":
        return 1.16 - .12 * e, 30 - 60 * e
    return 1.01 + .07 * e, 0.0


def partial(pen, polys, f, col, width, a=255):
    """draw a list of polylines up to fraction f of their total length (line art drawing itself)."""
    lens = []
    for pts in polys:
        q = np.asarray(pts, np.float32)
        lens.append(float(np.sum(np.hypot(*np.diff(q, axis=0).T))) if len(q) > 1 else 0.0)
    left = max(min(f, 1.0), 0.0) * sum(lens)
    for pts, L in zip(polys, lens):
        if left <= 0:
            break
        if left >= L:
            pen.line([tuple(p) for p in pts], col, width, a)
            left -= L
            continue
        out = [tuple(pts[0])]
        for p0, p1 in zip(pts[:-1], pts[1:]):
            s = math.hypot(p1[0] - p0[0], p1[1] - p0[1])
            if s >= left:
                k = left / max(s, 1e-6)
                out.append((p0[0] + (p1[0] - p0[0]) * k, p0[1] + (p1[1] - p0[1]) * k))
                break
            out.append(tuple(p1))
            left -= s
        pen.line(out, col, width, a)
        break


def ring(cx, cy, rx, ry=None, n=64, a0=0.0, a1=360.0):
    ry = rx if ry is None else ry
    return [(cx + rx * math.cos(math.radians(a)), cy + ry * math.sin(math.radians(a))) for a in np.linspace(a0, a1, n)]


def soft(im, lay, r=12):
    im.alpha_composite(lay.filter(ImageFilter.GaussianBlur(r)))


def person(pen, x, fy, h, t, body=ORANGE, pants=(46, 52, 64), skin=SKIN[0], hat="hard", hat_col=(240, 196, 40),
           expr="neutral", hl=None, hr=None, gaze=0.0, k=0.0, stripes=True):
    """one flat modern figure facing the camera. hl / hr = hand targets (x, y) or None (arms hang and sway).
    expr: neutral / grin / grim / puzzled / shock / worried. Returns the hand points."""
    bob = math.sin(t * 2.3 + k) * h * .004
    r = .085 * h
    hy = fy - h + r + bob
    sy = fy - .74 * h + bob
    hip = fy - .43 * h + bob
    boot = (30, 30, 34)
    for s in (-1, 1):                                                   # legs + boots
        pen.line([(x + s * .055 * h, hip), (x + s * .065 * h, fy - .03 * h)], pants, .085 * h)
        pen.ell(x + s * .075 * h, fy - .02 * h, .055 * h, .03 * h, fill=boot)
    torso = [(x - .15 * h, sy), (x + .15 * h, sy), (x + .12 * h, hip + .02 * h), (x - .12 * h, hip + .02 * h)]
    pen.poly(torso, body)
    for s in (-1, 1):
        pen.ell(x + s * .13 * h, sy + .03 * h, .05 * h, .045 * h, fill=body)
    if stripes:
        for fyk in (.3, .55):
            yy = sy + (hip - sy) * fyk
            pen.line([(x - .14 * h + .01 * h * fyk, yy), (x + .14 * h - .01 * h * fyk, yy)], (232, 232, 214), .018 * h, 230)
    pen.rect(x - .028 * h, sy - .05 * h, x + .028 * h, sy + .01 * h, fill=mix(skin, (0, 0, 0), .15))   # neck
    hands = []
    for s, tgt in ((-1, hl), (1, hr)):
        sh = (x + s * .15 * h, sy + .035 * h)
        if tgt is None:
            sw = math.sin(t * 2.0 + k + s) * .015 * h
            tgt = (x + s * .19 * h + sw, hip + .02 * h)
        mx, my = (sh[0] + tgt[0]) / 2, (sh[1] + tgt[1]) / 2
        dist = math.hypot(tgt[0] - sh[0], tgt[1] - sh[1])
        bend = max(0.0, .36 * h - dist) * .5
        el = (mx + s * bend, my + bend * .4)
        pen.line([sh, el, tgt], body, .06 * h)
        pen.ell(tgt[0], tgt[1], .036 * h, fill=skin)
        hands.append(tgt)
    pen.ell(x, hy, r * .98, r * 1.08, fill=skin)                        # head
    for s in (-1, 1):
        pen.ell(x + s * r * .98, hy + r * .08, r * .16, r * .22, fill=mix(skin, (0, 0, 0), .1))
    gx = gaze * r * .14
    blink = (t * 1.0 + k) % 3.3 < .1
    ey = hy - r * .02
    for s in (-1, 1):
        ex = x + s * r * .36
        if blink:
            pen.line([(ex - r * .14, ey), (ex + r * .14, ey)], (30, 24, 20), r * .07)
        else:
            pen.ell(ex, ey, r * .17, r * .2, fill=(246, 246, 242))
            pen.ell(ex + gx, ey + r * .03, r * .085, fill=(30, 24, 20))
        tilt = {"grim": .1, "shock": -.14, "puzzled": .12 * s, "grin": -.05, "worried": -.2}.get(expr, 0.0)
        by = hy - r * .34
        pen.line([(ex - r * .2, by - s * tilt * r * -1), (ex + r * .2, by + s * tilt * r * -1)], (48, 34, 26), r * .09)
    my_ = hy + r * .48
    if expr == "grin":
        pen.arc(x, my_ - r * .22, r * .34, 25, 155, (60, 30, 26), r * .1)
    elif expr == "grim":
        pen.arc(x, my_ + r * .2, r * .3, 205, 335, (60, 30, 26), r * .1)
    elif expr == "shock":
        pen.ell(x, my_, r * .13, r * .18, fill=(60, 30, 26))
    elif expr == "worried":                                             # small wavy frown, brows raised in the middle
        pen.line([(x - r * .2, my_ + r * .06), (x - r * .08, my_ - r * .02), (x + r * .06, my_ + r * .01), (x + r * .2, my_ + r * .07)],
                 (60, 30, 26), r * .08)
    elif expr == "puzzled":
        pen.line([(x - r * .22, my_ + r * .04), (x - r * .05, my_ - r * .05), (x + r * .1, my_ + r * .04), (x + r * .24, my_ - r * .03)],
                 (60, 30, 26), r * .08)
    else:
        pen.line([(x - r * .2, my_), (x + r * .2, my_)], (60, 30, 26), r * .08)
    if hat == "hard":
        dome = ring(x, hy - r * .35, r * 1.08, r * .95, 30, 180, 360)
        pen.poly(dome, hat_col)
        pen.rect(x - r * 1.3, hy - r * .4, x + r * 1.3, hy - r * .25, fill=mix(hat_col, (0, 0, 0), .15))
        pen.line([(x, hy - r * 1.28), (x, hy - r * .42)], mix(hat_col, (255, 255, 255), .35), r * .14)
    elif hat == "cap":
        dome = ring(x, hy - r * .4, r * 1.0, r * .78, 30, 180, 360)
        pen.poly(dome, hat_col)
        bill = [(x - r * .2, hy - r * .44), (x + r * 1.45 * (1 if gaze >= 0 else -1), hy - r * .36),
                (x + r * 1.3 * (1 if gaze >= 0 else -1), hy - r * .26), (x - r * .2, hy - r * .3)]
        pen.poly(bill, mix(hat_col, (0, 0, 0), .25))
    return hands


def coin_stack(pen, x, by, n, w=74, a=255):
    """side-view stack of n gold coins standing on (x, by)."""
    ch = w * .17
    for i in range(n):
        y = by - i * ch * .92
        pen.rect(x - w / 2, y - ch, x + w / 2, y, fill=mix(GOLD, (0, 0, 0), .25), a=a)
        pen.ell(x, y, w / 2, ch * .45, fill=mix(GOLD, (0, 0, 0), .25), a=a)
        pen.ell(x, y - ch, w / 2, ch * .45, fill=mix(GOLD, (255, 255, 255), .18), a=a)
        pen.line([(x - w / 2 + 6, y - ch * .5), (x + w / 2 - 6, y - ch * .5)], (150, 110, 20), 1.5, a)


def drum_end(pen, x, y, r, ang, col=ORANGE, a=255):
    """oil drum seen end-on (lying, rolling): lid, two rims, bung turning with the roll."""
    pen.ell(x, y, r, fill=mix(col, (0, 0, 0), .3), a=a)
    pen.ell(x, y, r * .9, fill=col, a=a)
    pen.ell(x, y, r * .9, outline=mix(col, (0, 0, 0), .45), width=r * .07, a=a)
    pen.ell(x, y, r * .62, outline=mix(col, (255, 255, 255), .25), width=r * .04, a=a)
    for da, rr in ((0, .55), (150, .42)):
        q = math.radians(ang + da)
        pen.ell(x + math.cos(q) * r * rr, y + math.sin(q) * r * rr, r * .11, fill=mix(col, (0, 0, 0), .55), a=a)
    pen.ell(x - r * .35, y - r * .4, r * .18, r * .1, fill=(255, 255, 255), a=int(a * .25))


def arrow(pen, pts, col, width, f=1.0, a=255):
    """polyline arrow drawn to fraction f with a head at its tip."""
    if f <= 0:
        return
    partial(pen, [pts], f, col, width, a)
    q = np.asarray(pts, np.float32)
    seg = np.hypot(*np.diff(q, axis=0).T)
    cum = np.concatenate([[0], np.cumsum(seg)])
    L = cum[-1] * min(f, 1)
    i = int(np.clip(np.searchsorted(cum, L) - 1, 0, len(seg) - 1))
    k = (L - cum[i]) / max(seg[i], 1e-6)
    tip = q[i] + (q[i + 1] - q[i]) * k
    dv = (q[i + 1] - q[i]) / max(seg[i], 1e-6)
    nv = np.array([-dv[1], dv[0]])
    s = width * 2.6
    if L < s:                                                           # no half-transparent head (it reads as a dark smudge)
        return
    pen.poly([tuple(tip + dv * s * .6), tuple(tip - dv * s + nv * s * .8), tuple(tip - dv * s - nv * s * .8)], col, a)


def lit_bg(col=(46, 92, 118), a=160, cx=W / 2, cy=H * .45):
    im = backdrop().copy()
    im.alpha_composite(stage_pool(cx, cy, 1150, 650, a, col))
    return im


# ----------------------------------------------------------------------------- crash (night trading desk)
class Crash(Kind):
    def __init__(self, scene, spec):
        super().__init__(scene, spec)
        p = self.p
        self.name = str(p.get("name", "") or "").upper()
        self.p0, self.p1 = float(p.get("from", 18.27)), float(p.get("to", 6.0))
        self.mode = str(p.get("mode", "slide"))
        self.t0 = float(p.get("at", 0.0))
        self.dur = float(p.get("dur", self.d * .9))
        self.screens = 3 if int(p.get("screens", 3)) >= 3 else 1
        self.brk = self.mode == "break"
        self.uc = .42 if self.brk else 2.0
        self.tc = self.t0 + self.uc * self.dur
        rng = np.random.default_rng(37 if self.brk else 11)
        self.jit = np.cumsum(rng.normal(0, 1, 400)).astype(np.float32)
        self.jit -= np.linspace(0, self.jit[-1], 400, dtype=np.float32)
        self.hist = np.cumsum(rng.normal(0, 1, 120)).astype(np.float32)
        self.hist -= np.linspace(0, self.hist[-1], 120, dtype=np.float32)
        self.tape = rng.random((60, 2)).astype(np.float32)
        self.shards = rng.random((22, 4)).astype(np.float32)
        lo = min(self.p1, 0.0 if self.brk else self.p1) - (6 if self.brk else 2.5)
        hi = max(self.p0, self.p1) + (5 if self.brk else 3.5)
        self.lo, self.hi = lo, hi
        self.ev(self.t0 + .02, "m_draw")
        if self.brk:
            self.ev(self.tc, "m_thud")
            self.ev(self.t0 + self.dur, "m_ping")
        else:
            self.ev(self.t0 + self.dur * .55, "m_ping")
            self.ev(self.t0 + self.dur, "m_ping")
        word = str(scene.sc.get("cam", "push"))
        self.word = word

    def price(self, u):
        """price at line progress u (0..1)."""
        u = min(max(u, 0.0), 1.0)
        amp = abs(self.p0 - self.p1) * .035 + .25
        if not self.brk:
            steps = np.floor(u * 9) / 9
            base = self.p0 + (self.p1 - self.p0) * (ease(u) * .65 + steps * .35)
            return base + amp * float(self.jit[int(u * 399)]) * u * (1 - u)
        if u <= self.uc:
            v = u / self.uc
            return self.p0 * (1 - v ** 1.4) + amp * float(self.jit[int(u * 399)]) * .2 * math.sin(v * math.pi)
        v = (u - self.uc) / (1 - self.uc)
        return self.p1 * (1 - (1 - v) ** 2.4)

    def frame(self, t):
        font, ANTON, MONT = _fonts()
        after = self.brk and t >= self.tc
        hot = prog(t, self.tc, self.tc + .3) if self.brk else 0.0
        im = lit_bg(mix((46, 92, 118), (120, 40, 36), hot), 165)
        u = min(max((t - self.t0) / max(self.dur, .3), 0.0), 1.0)
        pen = Pen()
        # desk
        pen.poly([(0, 900), (W, 900), (W, H), (0, H)], (16, 20, 26))
        pen.line([(0, 900), (W, 900)], mix(GOLD, (0, 0, 0), .4), 3)
        pen.rect(640, 960, 1280, 1030, fill=(28, 32, 40))
        for i in range(24):
            for j in range(3):
                pen.rect(652 + i * 26, 968 + j * 20, 672 + i * 26, 982 + j * 20, fill=(44, 50, 60))
        pen.rect(1430, 930, 1500, 1010, fill=(70, 74, 82))
        pen.ell(1465, 930, 35, 10, fill=(36, 30, 26))
        im.alpha_composite(pen.image())
        # side screens: scrolling red down-tick tapes
        if self.screens == 3:
            for sx in (40, 1440):
                im.alpha_composite(self._side(440, 460, t, sx), (sx, 300))
        if self.screens == 3:
            box = (450, 110, 1470, 760)
        else:
            box = (170, 60, 1750, 900)
        scr = self._main(t, u, box, hot, after)
        im.alpha_composite(scr, (box[0], box[1]))
        # trader in front (back of head + shoulders, rim lit)
        pen = Pen()
        tx, ty = (300, 1080) if self.screens == 1 else (1640, 1080)
        rim = mix(GOLD, RED, hot)
        pen.ell(tx, ty - 40, 260, 150, fill=(10, 12, 16))
        pen.ell(tx, ty - 230, 95, 110, fill=(14, 16, 20))
        pen.arc(tx, ty - 230, 96, 200, 330, rim, 5, 200)
        if after:                                                       # hands go to the head
            k = out_back(min((t - self.tc - .15) / .35, 1.0)) if t > self.tc + .15 else 0.0
            for s in (-1, 1):
                el = (tx + s * (190 + 30 * k), ty - 120 - 160 * k)
                hd = (tx + s * (70 + 40 * (1 - k)), ty - 140 - 170 * k)
                pen.line([(tx + s * 200, ty - 60), el, hd], (12, 14, 18), 58)
                pen.ell(hd[0], hd[1], 34, fill=(18, 20, 24))
                pen.arc(el[0], el[1], 30, 180, 300, rim, 4, 160)
        im.alpha_composite(pen.image())
        if self.brk and t >= self.tc:                                   # red flash
            fa = max(0.0, 1 - (t - self.tc) / .45)
            if fa > 0:
                fl = Image.new("RGBA", (W, H), RED + (int(110 * fa),))
                im.alpha_composite(fl)
        k, dx = cam_of(self.word, t, self.d)
        if self.brk:
            k += .05
        dy = 0.0
        if self.brk and self.tc <= t < self.tc + .5:
            q = t - self.tc
            dx += 24 * math.sin(q * 62) * math.exp(-8 * q)
            dy += 14 * math.cos(q * 55) * math.exp(-8 * q)
        im = cam_xform(im, k, dx, dy)
        footer(im, self.src)
        return im

    def _side(self, w, h, t, seed):
        s = Image.new("RGBA", (w, h), (10, 18, 26, 255))
        s.alpha_composite(stage_pool(w / 2, h / 2, w * .8, h * .8, 120, (40, 70, 92), size=(w, h)))
        d = ImageDraw.Draw(s)
        rh = 34
        off = (t * 120 + seed) % rh
        n = h // rh + 2
        for i in range(n):
            y = h - (i * rh + off) - 10
            j = int((i + int((t * 120 + seed) // rh)) % 60)
            ln = 60 + self.tape[j, 0] * (w - 160)
            red = self.tape[j, 1] < .8
            c = RED if red else GREEN
            d.polygon([(22, y - 9), (42, y - 9), (32, y + 7)] if red else [(22, y + 7), (42, y + 7), (32, y - 9)], fill=c + (230,))
            d.rectangle((58, y - 7, 58 + ln, y + 5), fill=c + (120,))
        d.rectangle((0, 0, w - 1, h - 1), outline=(46, 64, 80, 255), width=4)
        return s

    def _main(self, t, u, box, hot, after):
        font, ANTON, MONT = _fonts()
        w, h = box[2] - box[0], box[3] - box[1]
        s = Image.new("RGBA", (w, h), (8, 16, 24, 255))
        s.alpha_composite(stage_pool(w / 2, h * .5, w * .9, h * .9, 140, mix((40, 80, 104), (110, 30, 30), hot), size=(w, h)))
        d = ImageDraw.Draw(s)
        px0, px1, py0, py1 = 110, w - 60, 140, h - 70

        def Y(v):
            return py1 - (v - self.lo) / (self.hi - self.lo) * (py1 - py0)
        fsm = font(MONT, 22)
        step = 10 if self.brk else 5
        v = math.ceil(self.lo / step) * step
        while v <= self.hi:
            y = Y(v)
            d.line((px0, y, px1, y), fill=(30, 48, 62, 255), width=1)
            d.text((px0 - 16, y), f"{v:.0f}", font=fsm, fill=(120, 140, 156, 255), anchor="rm")
            v += step
        for x in range(px0, px1, 90):
            d.line((x, py0, x, py1), fill=(24, 40, 52, 255), width=1)
        if self.brk:                                                    # glowing zero line
            zy = Y(0.0)
            gl = _layer(w, h)
            gd = ImageDraw.Draw(gl)
            zc = mix(CYAN, WHITE, max(0.0, 1 - abs(t - self.tc) / .2)) if t >= self.tc - .2 else CYAN
            gd.line((px0, zy, px1, zy), fill=zc + (255,), width=12)
            s.alpha_composite(gl.filter(ImageFilter.GaussianBlur(9)))
            x = px0
            while x < px1:
                d.line((x, zy, min(x + 26, px1), zy), fill=zc + (255,), width=4)
                x += 40
        # history stub + live line
        hx1 = px0 + (px1 - px0) * .22
        hp = self.p0 + (self.p0 * .1 + 1.2) * (np.linspace(.35, 0, 120) ** 1.2) + self.hist * .18
        xs = np.linspace(px0, hx1, 120)
        pts = [(float(a), Y(float(b))) for a, b in zip(xs, hp)]
        n = max(int(u * 160), 1)
        for i in range(n + 1):
            uu = i / 160
            pts.append((hx1 + (px1 - 30 - hx1) * uu, Y(self.price(uu))))
        gl = _layer(w, h)
        gd = ImageDraw.Draw(gl)
        if self.brk:
            pre = [q for q in pts if Y(0) >= q[1]]
            post = [q for q in pts[len(pre) - 1:]] if len(pre) < len(pts) else []
        else:
            pre, post = pts, []
        lc = GOLD if not self.brk else GOLD
        for dd, wd in ((gd, 18), (d, 6)):
            if len(pre) > 1:
                dd.line(pre, fill=lc + (255,), width=wd, joint="curve")
            if len(post) > 1:
                dd.line(post, fill=RED + (255,), width=wd + 2, joint="curve")
        s.alpha_composite(gl.filter(ImageFilter.GaussianBlur(11)))
        d = ImageDraw.Draw(s)
        hx, hy = pts[-1]
        pr = 12 + 6 * math.sin(t * 9)
        d.ellipse((hx - pr, hy - pr, hx + pr, hy + pr), outline=WHITE + (200,), width=3)
        d.ellipse((hx - 9, hy - 9, hx + 9, hy + 9), fill=WHITE + (255,))
        if self.brk and t >= self.tc:                                   # crack burst + sparks at the punch point
            q = t - self.tc
            cx, cy = hx1 + (px1 - 30 - hx1) * self.uc, Y(0.0)
            fa = max(0.0, 1 - q / .7)
            if fa > 0:
                for i, (a1, a2, a3, a4) in enumerate(self.shards):
                    ang = a1 * math.tau
                    r0 = 20 + 240 * ease(min(q / .3, 1)) * (.4 + .6 * a2)
                    x2, y2 = cx + math.cos(ang) * r0, cy + math.sin(ang) * r0 * .55
                    if i % 2 == 0:
                        d.line((cx, cy, cx + (x2 - cx) * .5 + a3 * 14, cy + (y2 - cy) * .5, x2, y2), fill=WHITE + (int(230 * fa),), width=3)
                    else:
                        sx, sy = cx + math.cos(ang) * r0 * 1.2, cy + math.sin(ang) * r0 * .7 + 300 * q * q
                        d.ellipse((sx - 5, sy - 5, sx + 5, sy + 5), fill=mix(GOLD, WHITE, a4) + (int(255 * fa),))
        # readout (follows the line: a live counter, not a caption)
        cur = self.price(u) if t >= self.t0 else self.p0
        neg = cur < 0
        txt = ("-" if neg else "") + f"{abs(cur):.2f}"
        rc = RED if neg else (mix(GOLD, ORANGE, u) if not self.brk else GOLD)
        fn = font(MONT, 30)
        fb = font(ANTON, 104 if self.screens == 3 else 128)
        d.text((px1 - 6, 36), self.name, font=fn, fill=(170, 186, 200, 255), anchor="ra")
        tw = d.textlength(txt, font=fb)
        tx = px1 - 6
        d.text((tx - tw - 64, 74), "$", font=font(ANTON, 70 if self.screens == 3 else 86), fill=rc + (255,), anchor="la")
        d.text((tx, 66), txt, font=fb, fill=rc + (255,), anchor="ra")
        if u > 0 and u < 1 and (t * 8) % 1 < .5:
            d.polygon([(tx - tw - 110, 98), (tx - tw - 80, 98), (tx - tw - 95, 120)], fill=RED + (255,))
        frame_c = mix(mix((40, 60, 76), GOLD, .3), RED, hot)
        d.rectangle((0, 0, w - 1, h - 1), outline=frame_c + (255,), width=6)
        return s


# ----------------------------------------------------------------------------- zero floor (barrel through the glass)
class ZeroFloor(Kind):
    FY = 650

    def __init__(self, scene, spec):
        super().__init__(scene, spec)
        p = self.p
        self.t0 = float(p.get("at", 0.0))
        self.tcoin = float(p.get("coin_at", self.t0 + .25))
        self.tdrop = float(p.get("drop_at", self.t0 + 1.35))
        self.hold = p.get("hold")                                       # lowered to `hold` x barrel height above the glass, never drops
        self.fall = .2
        self.timp = self.tdrop + self.fall
        self.bw, self.bh = 250, 340
        self.gold = barrel_tile(self.bw, self.bh, (196, 150, 30), (120, 86, 10), 1.0)
        self.red = barrel_tile(self.bw, self.bh, (196, 54, 44), (110, 26, 20), .8)
        rng = np.random.default_rng(5)
        self.cracks = []
        for i in range(16):
            ang = (i / 16 + rng.random() * .04) * math.tau
            pts, r = [(0.0, 0.0)], 0.0
            for _ in range(6):
                r += 40 + rng.random() * 70
                a = ang + rng.normal(0, .18)
                pts.append((math.cos(a) * r, math.sin(a) * r * .22))
            self.cracks.append(pts)
        self.shards = rng.random((30, 5)).astype(np.float32)
        self.ev(self.t0 + .02, "m_draw")
        self.ev(self.tcoin + .75, "m_ping")
        self.ev(self.timp, "m_thud")
        self.word = str(scene.sc.get("cam", "pull"))

    def frame(self, t):
        FY = self.FY
        im = lit_bg((60, 90, 110), 150, cy=420)
        below = stage_pool(W / 2, 960, 1100, 300, int(120 + 70 * prog(t, self.timp, self.timp + .4)), (150, 36, 32))
        im.alpha_composite(below)
        pen = Pen()
        for i in range(1, 6):                                           # depth lines in the red zone (negative territory)
            y = FY + 60 + i * 70
            pen.line([(120 + i * 30, y), (W - 120 - i * 30, y)], (170, 60, 50), 2, 60 - i * 8)
        im.alpha_composite(pen.image())
        bx0 = W / 2
        bx = bx0
        # barrel position
        swing = 0.0
        if self.hold is not None:
            gap = float(self.hold) * self.bh + 6
            k = ease((t - self.t0) / 1.2)
            bot = FY - 420 + (420 - gap) * k + 4 * math.sin(t * 2.4) * k
            swing = 16 * math.sin(t * 2.1) * (.4 + .6 * k)
            sink = 0.0
        elif t < self.tdrop:
            bot = FY - 170 + 10 * math.sin(t * 2.4)
            sink = 0.0
        else:
            q = t - self.tdrop
            if q < self.fall:
                bot = FY - 170 + 170 * (q / self.fall) ** 2
            else:
                q2 = q - self.fall
                bot = FY + 360 * (1 - math.exp(-2.6 * q2)) + 40 * q2
            sink = prog(t, self.timp, self.timp + .45)
        top = bot - self.bh
        bx = bx0 + swing
        # cable
        pen = Pen()
        if t < self.tdrop:
            pen.line([(bx0 + swing * .1, -10), (bx, top + 8)], (150, 156, 166), 5)
            pen.rect(bx - 26, top - 6, bx + 26, top + 12, fill=(90, 96, 106))
        else:
            q = t - self.tdrop
            ty = min(top, -10 + (top + 18) * max(0.0, 1 - q * 4))
            pen.line([(bx, -10), (bx + 30 * math.sin(q * 30) * math.exp(-4 * q), ty * .5), (bx, max(ty * .4 - q * 900, -10))],
                     (150, 156, 166), 5)
        im.alpha_composite(pen.image())
        tile = self.gold if sink <= 0 else Image.blend(self.gold, self.red, sink)
        if t >= self.timp:
            fade = max(0.25, 1 - .55 * prog(t, self.timp + .3, self.d))
            tile = tile.copy()
            tile.putalpha(tile.getchannel("A").point(lambda v, f=fade: int(v * f)))
        sh = _layer()
        gr = max(0.0, 1 - (FY - bot) / 260) if bot < FY else 0.0
        ImageDraw.Draw(sh).ellipse((bx - 150, FY - 22, bx + 150, FY + 22), fill=(0, 0, 0, int(140 * gr)))
        im.alpha_composite(sh.filter(ImageFilter.GaussianBlur(10)))
        if t < self.timp:
            gl = _layer()
            ImageDraw.Draw(gl).ellipse((bx - 220, top - 80, bx + 220, bot + 60), fill=GOLD + (70,))
            soft(im, gl, 50)
        im.alpha_composite(tile, (int(bx - self.bw / 2), int(top)))
        # glass floor (in front of the barrel's lower part once it is through)
        pen = Pen()
        back, front = FY - 48, FY + 46
        slab = [(220, back), (W - 220, back), (W - 80, front), (80, front)]
        broke = t >= self.timp
        pen.poly(slab, (120, 200, 230), 70 if not broke else 46)
        pen.line([(220, back), (W - 220, back)], (200, 240, 255), 3, 200)
        pen.line([(80, front), (W - 80, front)], CYAN, 6, 255)
        pen.poly([(80, front), (W - 80, front), (W - 80, front + 18), (80, front + 18)], (60, 140, 170), 150)
        if broke:
            q = t - self.timp
            g = ease(min(q / .35, 1))
            hole = [(bx + math.cos(a) * 170 * (1 + .18 * math.sin(a * 5)), FY + math.sin(a) * 40 * (1 + .2 * math.cos(a * 3)))
                    for a in np.linspace(0, math.tau, 18)]
            pen.poly(hole, (6, 10, 16), 200)
            for cr in self.cracks:
                pts = [(bx + x * g * 1.6, FY + y * g * 1.6) for x, y in cr]
                pen.line(pts, (236, 248, 255), 3, int(230 * max(.45, 1 - q)))
        im.alpha_composite(pen.image())
        gl = _layer()
        ImageDraw.Draw(gl).line((80, front, W - 80, front), fill=CYAN + (220,), width=14)
        soft(im, gl, 12)
        # coin: rolls in, tips over flat; jumps at the impact
        pen = Pen()
        cx_end = bx0 - 420
        if t >= self.tcoin:
            q = t - self.tcoin
            roll = ease(min(q / .62, 1))
            cx = -80 + (cx_end + 80) * roll
            tip = prog(t, self.tcoin + .62, self.tcoin + .85)
            rx, ry = 44, 44 * (1 - .74 * tip)
            hop = 0.0
            if t >= self.timp:
                qq = t - self.timp
                hop = max(0.0, 260 * qq - 900 * qq * qq)
            cy = FY - 6 - (ry if tip < 1 else ry) - hop
            if tip < .02:
                cy = FY - 44 - 4
            pen.ell(cx + 4, cy + 4, rx, ry, fill=(90, 50, 20))
            pen.ell(cx, cy, rx, ry, fill=COPPER)
            pen.ell(cx, cy, rx * .78, ry * .78, outline=mix(COPPER, (255, 255, 255), .3), width=3)
            if tip < .9:
                ang = -(cx + 80) / 44.0
                pen.line([(cx + math.cos(ang) * rx * .6, cy + math.sin(ang) * ry * .6),
                          (cx - math.cos(ang) * rx * .6, cy - math.sin(ang) * ry * .6)], mix(COPPER, (0, 0, 0), .3), 4)
            pen.ell(cx - rx * .3, cy - ry * .35, rx * .25, ry * .15, fill=(255, 230, 200), a=90)
        im.alpha_composite(pen.image())
        if broke:                                                       # shards + flash
            q = t - self.timp
            pen = Pen()
            for a1, a2, a3, a4, a5 in self.shards:
                vx = (a1 - .5) * 1500
                vy = -300 - a2 * 700
                x = bx + (a3 - .5) * 260 + vx * q
                y = FY + vy * q + 1500 * q * q
                if y > H + 40:
                    continue
                s = 10 + 22 * a4
                rot = a5 * 6 + q * (6 + 10 * a4)
                pts = [(x + math.cos(rot + k * 2.1) * s, y + math.sin(rot + k * 2.1) * s * .7) for k in range(3)]
                pen.poly(pts, mix(CYAN, WHITE, a4), int(220 * max(0.0, 1 - q / 1.1)))
            im.alpha_composite(pen.image())
            fa = max(0.0, 1 - q / .3)
            if fa > 0:
                gl = _layer()
                ImageDraw.Draw(gl).ellipse((bx - 380, FY - 160, bx + 380, FY + 160), fill=WHITE + (int(200 * fa),))
                soft(im, gl, 40)
        k, dx = cam_of(self.word, t, self.d)
        dy = 0.0
        if self.timp <= t < self.timp + .45:
            q = t - self.timp
            dy = 16 * math.sin(q * 60) * math.exp(-7 * q)
            dx += 10 * math.cos(q * 50) * math.exp(-7 * q)
        im = cam_xform(im, k, dx, dy)
        footer(im, self.src)
        return im


# ----------------------------------------------------------------------------- handoff (who pays whom)
def tank_side(pen, x0, x1, top, base):
    """vertical storage tank (side view) with a gold band, ladder and roof."""
    pen.rect(x0, top, x1, base, fill=(118, 126, 136))
    pen.rect(x0 + (x1 - x0) * .12, top, x0 + (x1 - x0) * .3, base, fill=(146, 154, 164))
    pen.rect(x1 - (x1 - x0) * .14, top, x1, base, fill=(96, 102, 112))
    pen.ell((x0 + x1) / 2, top, (x1 - x0) / 2, 22, fill=(136, 144, 154))
    pen.rect(x0, top + (base - top) * .3, x1, top + (base - top) * .36, fill=mix(GOLD, (0, 0, 0), .2))
    lx = x1 - (x1 - x0) * .3
    for s in (0, 26):
        pen.line([(lx + s, top + 10), (lx + s, base)], (70, 76, 84), 4)
    for y in np.arange(top + 30, base, 34):
        pen.line([(lx, y), (lx + 26, y)], (70, 76, 84), 3)


def truck_side(pen, x0, base, L=560, t=0.0):
    """tanker truck, side view, cab on the right."""
    tank_h = 170
    ty = base - 70 - tank_h
    pen.rect(x0, base - 76, x0 + L, base - 54, fill=(34, 36, 42))
    pen.rect(x0 + 30, ty, x0 + L - 170, ty + tank_h, fill=(188, 194, 202))
    pen.ell(x0 + 30, ty + tank_h / 2, 40, tank_h / 2, fill=(168, 174, 182))
    pen.ell(x0 + L - 170, ty + tank_h / 2, 40, tank_h / 2, fill=(204, 210, 218))
    pen.rect(x0 + 30, ty + tank_h * .45, x0 + L - 170, ty + tank_h * .58, fill=ORANGE)
    pen.rect(x0 + 50, ty + 14, x0 + L - 190, ty + 30, fill=(230, 234, 240), a=160)
    cx = x0 + L - 150
    pen.poly([(cx, base - 60), (cx, ty + 20), (cx + 100, ty + 20), (cx + 150, ty + 90), (cx + 150, base - 60)], ORANGE)
    pen.poly([(cx + 104, ty + 34), (cx + 138, ty + 88), (cx + 104, ty + 88)], (90, 170, 200))
    pen.rect(cx + 18, ty + 34, cx + 88, ty + 88, fill=(70, 140, 170))
    for wx in (x0 + 90, x0 + 200, x0 + L - 100):
        pen.ell(wx, base - 34, 36, fill=(22, 22, 26))
        pen.ell(wx, base - 34, 16, fill=(120, 124, 132))
    pen.ell(cx + 146, base - 90, 9, fill=(255, 220, 150))


class Handoff(Kind):
    BASE = 880
    HOR = 640

    def __init__(self, scene, spec):
        super().__init__(scene, spec)
        p = self.p
        self.mode = str(p.get("mode", "paid_to_take"))
        self.t0 = float(p.get("at", 0.0))
        self.n = max(1, int(p.get("coins", 4)))
        self.q = bool(p.get("question", self.mode == "pingpong"))
        self.sx, self.bxp = 700, 1240
        self.word = str(scene.sc.get("cam", "pan-r" if self.mode == "paid_to_take" else "push"))
        self.ev(self.t0 + .05, "m_draw")
        if self.mode == "paid_to_take":
            self.r0, self.r1 = self.t0 + .45, self.t0 + 1.75
            self.ev(self.r1, "m_thud")
            self.ev(self.r1 + .08, "m_ping")
            self.ev(self.t0 + 1.95, "m_draw")
        elif self.mode == "pingpong":
            self.per = .95
            t = self.t0 + .2 + self.per
            while t < self.d:
                self.ev(t, "m_ping")
                t += self.per
        elif self.mode == "stranded":
            self.locks = [self.t0 + .3, self.t0 + .65]
            for a in self.locks:
                self.ev(a, "m_ping")
            self.ev(self.t0 + 1.05, "m_thud")
        else:                                                           # shrug
            self.ts = self.t0 + .85
            self.ev(self.ts, "m_ping")

    def _yard(self, t):
        key = "hand_yard"
        if key not in _C:
            im = backdrop().copy()
            im.alpha_composite(stage_pool(W / 2, self.BASE - 40, 1300, 420, 170, (190, 110, 50)))
            im.alpha_composite(stage_pool(W / 2, 380, 1100, 500, 110, (46, 92, 118)))
            pen = Pen()
            pen.rect(0, self.HOR, W, self.BASE, fill=(40, 34, 34))
            pen.line([(0, self.HOR), (W, self.HOR)], mix(ORANGE, (0, 0, 0), .35), 2)
            pen.rect(0, self.BASE, W, H, fill=(30, 28, 30))
            pen.line([(0, self.BASE), (W, self.BASE)], mix(ORANGE, (0, 0, 0), .2), 3)
            for i in range(9):
                pen.line([(i * 240 - 300, H), (i * 240 + 60, self.BASE)], (44, 40, 40), 2)
            tank_side(pen, 190, 520, 430, self.BASE)
            tank_side(pen, 40, 200, 600, self.BASE)
            pen.line([(520, self.BASE - 90), (610, self.BASE - 90), (610, self.BASE)], (90, 96, 104), 14)
            truck_side(pen, 1330, self.BASE)
            im.alpha_composite(pen.image())
            _C[key] = im
        im = _C[key].copy()
        pen = Pen()                                                     # far pumpjacks nodding on the horizon
        for i, hx in enumerate((930, 1090, 800, 1620)):
            hy = self.HOR + 2
            ang = math.sin(t * 2.2 + i * 1.7) * .22
            s = (.5, .62, .42, .55)[i]
            pen.poly([(hx - 30 * s, hy), (hx, hy - 90 * s), (hx + 30 * s, hy)], (24, 26, 32))
            ex, ey = hx + math.cos(ang) * 80 * s, hy - 90 * s + math.sin(ang) * 80 * s
            fx_, fy_ = hx - math.cos(ang) * 60 * s, hy - 90 * s - math.sin(ang) * 60 * s
            pen.line([(fx_, fy_), (ex, ey)], (24, 26, 32), 12 * s)
            pen.poly([(ex, ey - 20 * s), (ex + 22 * s, ey), (ex, ey + 20 * s)], (24, 26, 32))
        im.alpha_composite(pen.image())
        return im

    def frame(self, t):
        font, ANTON, MONT = _fonts()
        im = self._yard(t)
        pen = Pen()
        fy, h = self.BASE + 10, 440
        sx, bx = self.sx, self.bxp
        if self.mode == "paid_to_take":
            roll = prog(t, self.r0, self.r1)
            push = prog(t, self.t0 + .1, self.r0 + .1) * (1 - prog(t, self.r1, self.r1 + .5))
            dr = 64
            x_drum = sx + 120 + (bx - 140 - (sx + 120)) * roll
            ang = (x_drum - sx) / dr * 57.3
            cxs = x_drum + 30 + 40 * (1 - roll) if roll < 1 else bx - 60
            got = prog(t, self.r1 + .15, self.r1 + .55)
            # seller pushes, buyer reaches for the coins
            hr_s = (sx + 120 + 90 * push, fy - 210 - 20 * push) if push > .02 else None
            hl_b = (bx - 90 - 40 * got, fy - 90 - 120 * got) if got > 0 else (bx - 110, fy - 220 + 6 * math.sin(t * 3))
            person(pen, sx, fy, h, t, ORANGE, (46, 52, 64), SKIN[0], "hard", (240, 196, 40), "grim" if roll > .3 else "neutral",
                   hr=hr_s, gaze=1.0, k=0.3)
            person(pen, bx, fy, h, t, (52, 120, 150), (40, 44, 56), SKIN[1], "cap", (190, 50, 44), "grin" if roll > .6 else "neutral",
                   hl=hl_b, gaze=-1.0, k=1.7, stripes=False)
            drum_end(pen, x_drum, self.BASE - dr, dr, ang)
            cy_ = self.BASE - 4 - 120 * got
            cx_ = cxs + (bx - 90 - 40 - cxs) * got
            coin_stack(pen, cx_, cy_, self.n)
            fa = prog(t, self.t0 + 1.9, self.t0 + 2.6)
            if fa > 0:                                                  # red money arrow -> the buyer
                ay, ah = (450, 110) if self.p.get("focus") else (300, 150)  # lower arc when the camera is close in
                pts = [(sx + 40 + (bx - 40 - sx - 40) * k, ay - ah * math.sin(math.pi * k)) for k in np.linspace(0, 1, 30)]
                a = int(255 * (0.75 + .25 * math.sin(t * 7)))
                arrow(pen, pts, RED, 16, fa, a)
                if fa > .3:                                             # pops in solid (a low-alpha stack reads grey)
                    coin_stack(pen, (sx + bx) / 2, ay - 90, 3, w=60 * max(out_back(min((fa - .3) / .25, 1.0)), .1))
        elif self.mode == "stranded":
            from .maps_bb2 import padlock
            x = 1000
            look = math.sin((t - self.t0) * 2.6)
            person(pen, x, fy, h, t, (52, 120, 150), (40, 44, 56), SKIN[1], "cap", (190, 50, 44), "grim", hl=(x - 52, fy - 250),
                   hr=(x + 52, fy - 250), gaze=look, k=1.7, stripes=False)
            pen.rect(x - 70, fy - 340, x + 70, fy - 180, fill=(28, 42, 64))     # the contract in his hands
            pen.rect(x - 62, fy - 332, x + 62, fy - 188, outline=GOLD, width=3)
            pen.rect(x - 62, fy - 332, x + 62, fy - 306, fill=GOLD)
            for r_ in range(3):
                pen.rect(x - 48, fy - 286 + r_ * 30, x + 40 - r_ * 14, fy - 278 + r_ * 30, fill=(70, 86, 108))
            pen.ell(x - 52, fy - 250, 16, fill=SKIN[1])
            pen.ell(x + 52, fy - 250, 16, fill=SKIN[1])
            for (lx, ly, sc_), a in zip(((355, 640, 1.7), (120, 730, 1.3)), self.locks):
                if t >= a - .05:
                    q = (t - a + .05) / .3
                    padlock(pen, lx, ly, sc_ * max(out_back(min(q, 1.0)), .01), RED, max(0.0, 1 - q * 1.5))
        elif self.mode == "shrug":
            sh = prog(t, self.ts, self.ts + .3) * (1 - prog(t, self.ts + 1.5, self.ts + 1.8))
            for x, body, pants, skin, hat, hc, g, kk, st in ((sx, ORANGE, (46, 52, 64), SKIN[0], "hard", (240, 196, 40), 1.0, .3, True),
                                                             (bx, (52, 120, 150), (40, 44, 56), SKIN[1], "cap", (190, 50, 44), -1.0, 1.7, False)):
                hl = (x - .3 * h, fy - .55 * h - .06 * h * sh) if sh > .05 else None
                hr = (x + .3 * h, fy - .55 * h - .06 * h * sh) if sh > .05 else None
                person(pen, x, fy - 8 * sh, h, t, body, pants, skin, hat, hc, "puzzled" if sh > .3 else "neutral", hl=hl, hr=hr,
                       gaze=g * (1 - sh), k=kk, stripes=st)
            drum_end(pen, (sx + bx) / 2, self.BASE - 64, 64, 10 * math.sin(t * 2))
        else:
            ph = max(0.0, t - self.t0 - .2) / self.per
            i, f = int(ph), ph - int(ph)
            left_to_right = i % 2 == 0
            a_x, b_x = (sx + 150, bx - 150) if left_to_right else (bx - 150, sx + 150)
            hy = fy - 300
            f2 = ease(f) if t > self.t0 + .2 else 0.0
            cx_ = a_x + (b_x - a_x) * f2
            cy_ = hy - 190 * math.sin(math.pi * f2)
            catch = 1 - min(f / .2, 1)
            hl_s = (sx + 150 - 10, hy + 20 + 20 * (catch if not left_to_right else 0))
            hr_b = (bx - 150 + 10, hy + 20 + 20 * (catch if left_to_right else 0))
            person(pen, sx, fy, h, t, ORANGE, (46, 52, 64), SKIN[0], "hard", (240, 196, 40), "puzzled", hr=hl_s,
                   gaze=1.0 if cx_ > sx else -1.0, k=.3)
            person(pen, bx, fy, h, t, (52, 120, 150), (40, 44, 56), SKIN[1], "cap", (190, 50, 44), "puzzled", hl=hr_b,
                   gaze=-1.0 if cx_ < bx else 1.0, k=1.7, stripes=False)
            drum_end(pen, (sx + bx) / 2, self.BASE - 64, 64, 10 * math.sin(t * 2))
            coin_stack(pen, cx_, cy_ + 10, self.n, w=62)
        im.alpha_composite(pen.image())
        if self.mode == "stranded":
            pu = .6 + .4 * math.sin(t * 7)
            f = font(ANTON, int(200 * (1 + .08 * math.sin(t * 7))))
            gl = _layer()
            ImageDraw.Draw(gl).text((1000, fy - h - 120), "!", font=f, fill=RED + (int(255 * pu),), anchor="mm")
            soft(im, gl, 16)
            im.alpha_composite(gl)
        if self.mode == "shrug" and t >= self.ts:
            a = int(200 * prog(t, self.ts, self.ts + .4))
            gl = _layer()
            ImageDraw.Draw(gl).text(((sx + bx) / 2, 300), "?", font=font(ANTON, 220), fill=(170, 176, 186, a), anchor="mm")
            im.alpha_composite(gl)
        if self.q:
            sc = 1 + .1 * math.sin(t * 5.5)
            f = font(ANTON, int(230 * sc))
            gl = _layer()
            ImageDraw.Draw(gl).text(((sx + bx) / 2, 250), "?", font=f, fill=GOLD + (255,), anchor="mm")
            soft(im, gl, 16)
            im.alpha_composite(gl)
        foc = self.p.get("focus")
        if foc in ("buyer", "seller"):                                  # close on one person: zoom in, frame kept full
            e = ease((t - self.t0) / max(self.d - self.t0, .5))
            k = 1.04 + .32 * e
            hw, hh = W / (2 * k), H / (2 * k)
            cx = min(max(W / 2 + ((self.bxp if foc == "buyer" else self.sx) - W / 2) * e, hw), W - hw)
            cy = min(max(H / 2 + (600 - H / 2) * e, hh), H - hh)
            im = cam_xform(im, k, (W / 2 - cx) * k, (H / 2 - cy) * k)
        else:
            k, dx = cam_of(self.word, t, self.d)
            im = cam_xform(im, k, dx)
        footer(im, self.src)
        return im


# ----------------------------------------------------------------------------- trio (three things on glass plinths)
class Trio(Kind):
    XS = (440, 960, 1480)
    TOPY = 690

    def __init__(self, scene, spec):
        super().__init__(scene, spec)
        p = self.p
        self.items = [str(i) for i in (p.get("items") or TRIO_ITEMS[:3])][:3]
        at = p.get("at") or [.3 + .9 * i for i in range(len(self.items))]
        self.at = [float(a) for a in at][:len(self.items)]
        while len(self.at) < len(self.items):
            self.at.append(self.at[-1] + .9 if self.at else .3)
        self.xs = {1: (960,), 2: (660, 1260), 3: self.XS}[len(self.items)]
        self.checks = [float(a) for a in (p.get("checks_at") or [])][:len(self.items)]
        self.draw = max(.3, float(p.get("draw", .75)))
        seen = set()
        for a in self.at:
            if round(a, 2) not in seen:
                self.ev(a, "m_draw")
                self.ev(a + self.draw, "m_ping")
            seen.add(round(a, 2))
        for a in self.checks:
            self.ev(a, "m_ping")
        self.word = str(scene.sc.get("cam", "push"))

    def _plinths(self):
        key = ("trio_base", self.xs)
        if key not in _C:
            im = backdrop().copy()
            im.alpha_composite(stage_pool(W / 2, 760, 1250, 420, 150, (46, 92, 118)))
            pen = Pen()
            pen.rect(0, 900, W, H, fill=(8, 14, 22), a=180)
            for x in self.xs:
                pen.poly([(x - 150, self.TOPY), (x + 150, self.TOPY), (x + 170, 920), (x - 170, 920)], (60, 120, 150), 80)
                pen.ell(x, 920, 170, 26, fill=(60, 120, 150), a=80)
                pen.ell(x, self.TOPY, 150, 28, fill=(120, 200, 230), a=110)
                pen.ell(x, self.TOPY, 150, 28, outline=(170, 235, 255), width=3, a=220)
                pen.line([(x - 150, self.TOPY), (x - 170, 920)], (170, 235, 255), 2, 150)
                pen.line([(x + 150, self.TOPY), (x + 170, 920)], (170, 235, 255), 2, 150)
            im.alpha_composite(pen.image())
            _C[key] = im
        return _C[key].copy()

    def frame(self, t):
        im = self._plinths()
        cy = 450
        for i, (x, it) in enumerate(zip(self.xs, self.items)):
            a = self.at[i]
            on = prog(t, a - .15, a + .2)
            if on > 0:                                                  # spotlight cone from above
                gl = _layer()
                ImageDraw.Draw(gl).polygon([(x - 50, 0), (x + 50, 0), (x + 230, self.TOPY + 10), (x - 230, self.TOPY + 10)],
                                           fill=(255, 236, 190, int(50 * on)))
                soft(im, gl, 24)
                im.alpha_composite(stage_pool(x, self.TOPY, 220, 60, int(140 * on), (255, 220, 150)))
            f = (t - a) / self.draw
            pen = Pen()
            bob = 8 * math.sin(t * 2.2 + i)
            if f <= 0:                                                  # waiting: faint ghost outline breathing
                pen.ell(x, cy + bob, 110, outline=(120, 170, 200), width=2, a=int(40 + 25 * math.sin(t * 3 + i)))
            else:
                getattr(self, "_" + it)(pen, x, cy + bob, min(f, 1.0), t - a)
            if i < len(self.checks) and t >= self.checks[i]:               # green tick lands on the plinth
                from .maps_bb2 import tick
                tick(pen, x + 120, self.TOPY - 40, 52, (t - self.checks[i]) / .35)
            im.alpha_composite(pen.image())
            if i < len(self.checks) and 0 <= t - self.checks[i] < .4:
                gl = _layer()
                ImageDraw.Draw(gl).ellipse((x - 100, self.TOPY - 160, x + 240, self.TOPY + 80), fill=GREEN + (int(150 * (1 - (t - self.checks[i]) / .4)),))
                soft(im, gl, 26)
        k, dx = cam_of(self.word, t, self.d)
        im = cam_xform(im, k, dx)
        footer(im, self.src)
        return im

    def _globe_empty(self, pen, x, y, f, q):
        r = 150
        spin = q * 40
        polys = [ring(x, y, r, n=72)]
        for lat in (-50, -20, 20, 50):
            yy = y - r * math.sin(math.radians(lat))
            hw = r * math.cos(math.radians(lat))
            polys.append([(x - hw, yy), (x + hw, yy)])
        for m in range(0, 180, 30):
            c = math.cos(math.radians(m + spin))
            polys.append(ring(x, y, abs(c) * r, r, 40, -90, 90) if c >= 0 else ring(x, y, abs(c) * r, r, 40, 90, 270))
        if f >= 1:
            pen.ell(x, y, r, fill=(30, 60, 80), a=150)
        partial(pen, polys, f, CYAN, 3.2)
        if f >= 1:
            dark = prog(q, self.draw + .1, self.draw + .7)
            for j, (u, v) in enumerate(((-.4, -.3), (.2, -.45), (.45, .1), (-.2, .25), (.05, .5), (-.55, .05))):
                c = mix(GOLD, (80, 86, 96), min(1.0, dark * (1 + j * .15)))
                pen.ell(x + u * r, y + v * r, 9, fill=c)

    def _tank_full(self, pen, x, y, f, q):
        w, h = 210, 250
        x0, x1, top, bot = x - w / 2, x + w / 2, y - h / 2, y + h / 2
        polys = [ring(x, top, w / 2, 24, 48), [(x0, top), (x0, bot)], [(x1, top), (x1, bot)], ring(x, bot, w / 2, 24, 30, 0, 180),
                 [(x1 - 30, top + 20), (x1 - 30, bot - 10)]]
        if f >= 1:
            lvl = ease(min((q - self.draw) / .9, 1)) if q > self.draw else 0
            ly = bot - (h - 18) * .96 * lvl
            wave = [(xx, ly + 5 * math.sin(xx / 22 + q * 6)) for xx in np.linspace(x0 + 3, x1 - 3, 30)]
            pen.poly(wave + [(x1 - 3, bot), (x0 + 3, bot)], GOLD, 200)
            pen.ell(x, bot, w / 2 - 3, 21, fill=GOLD, a=200)
            if lvl > .9:
                pen.ell(x, ly, w / 2 - 3, 18, fill=mix(GOLD, WHITE, .3), a=150)
        partial(pen, polys, f, GOLD, 3.4)

    def _contract(self, pen, x, y, f, q):
        w, h = 210, 270
        ang = math.radians(-6 + 3 * math.sin(q * 1.5))

        def P(u, v):
            return (x + u * math.cos(ang) - v * math.sin(ang), y + u * math.sin(ang) + v * math.cos(ang))
        out = [P(-w / 2, -h / 2), P(w / 2 - 40, -h / 2), P(w / 2, -h / 2 + 40), P(w / 2, h / 2), P(-w / 2, h / 2), P(-w / 2, -h / 2)]
        fold = [P(w / 2 - 40, -h / 2), P(w / 2 - 40, -h / 2 + 40), P(w / 2, -h / 2 + 40)]
        lines = [[P(-w / 2 + 26, -h / 2 + 40 + i * 30), P(w / 2 - (60 if i == 0 else 26) - (i * 13 % 40), -h / 2 + 40 + i * 30)]
                 for i in range(6)]
        sig = [P(-w / 2 + 30 + k * 4, h / 2 - 40 - 12 * math.sin(k * .5) * (1 if k % 7 else 1.6)) for k in range(26)]
        if f >= 1:
            pen.poly(out[:-1], (236, 226, 196), 230)
        partial(pen, [out, fold] + lines + [sig], f, WHITE if f < 1 else (60, 54, 44), 3.0)
        if f >= 1:
            s = out_back(min((q - self.draw) / .4, 1)) if q > self.draw else 0
            if s > 0:
                sx, sy = P(w / 2 - 50, h / 2 - 50)
                pen.ell(sx, sy, 32 * s, fill=RED)
                pen.ell(sx, sy, 22 * s, outline=mix(RED, WHITE, .4), width=3)


    def _strait(self, pen, x, y, f, q):
        from .maps_bb3 import trio_strait
        trio_strait(pen, x, y, f, q, self.draw)

    def _pipe(self, pen, x, y, f, q):
        from .maps_bb3 import trio_pipe
        trio_pipe(pen, x, y, f, q, self.draw)

    def _sts(self, pen, x, y, f, q):
        from .maps_bb3 import trio_sts
        trio_sts(pen, x, y, f, q, self.draw)

    def _battery_full(self, pen, x, y, f, q):
        w, h = 150, 250
        x0, x1, top, bot = x - w / 2, x + w / 2, y - h / 2 + 20, y + h / 2
        polys = [[(x0, top), (x1, top), (x1, bot), (x0, bot), (x0, top)], [(x - 30, top), (x - 30, top - 26), (x + 30, top - 26), (x + 30, top)]]
        if f >= 1:
            fl = (q * 3) % 1 < .55
            col = RED if fl and q > self.draw + .4 else GREEN
            for k in range(5):
                yy = bot - 12 - k * (h - 36) / 5
                pen.rect(x0 + 12, yy - (h - 36) / 5 + 8, x1 - 12, yy, fill=col, a=230)
            if q > self.draw + .4:                                      # incoming charge bounces off
                k = ((q - self.draw - .4) * 1.4) % 1
                bx = x1 + 140 - 120 * min(k * 2, 1) + 60 * max(k * 2 - 1, 0)
                pen.poly([(bx, y - 40), (bx - 26, y + 4), (bx - 4, y + 4), (bx - 18, y + 44), (bx + 22, y - 8), (bx, y - 8)], GOLD,
                         int(255 * (1 - max(k * 2 - 1, 0))))
        partial(pen, polys, f, WHITE if f < 1 else (200, 210, 220), 5)

    def _switch_on(self, pen, x, y, f, q):
        w, h = 170, 250
        polys = [[(x - w / 2, y - h / 2), (x + w / 2, y - h / 2), (x + w / 2, y + h / 2), (x - w / 2, y + h / 2), (x - w / 2, y - h / 2)]]
        partial(pen, polys, f, WHITE if f < 1 else (200, 210, 220), 5)
        if f < 1:
            return
        pen.rect(x - w / 2 + 4, y - h / 2 + 4, x + w / 2 - 4, y + h / 2 - 4, fill=(226, 230, 236), a=230)
        pen.rect(x - 34, y - 80, x + 34, y + 80, fill=(60, 66, 76))
        r = q - self.draw
        push = prog(r, .5, .85) * (1 - prog(r, 1.0, 1.25))               # hand pushes it down, it springs back up
        on = push < .5
        ty = y - 40 + 80 * push
        pen.rect(x - 28, ty - 36, x + 28, ty + 36, fill=GREEN if on else (120, 126, 136))
        pen.rect(x - 28, ty - 36, x + 28, ty - 24, fill=mix(GREEN if on else (150, 156, 166), WHITE, .3))
        if .3 < r < 1.5:
            hx, hy = x + 30, ty - 40 - 60 * (1 - prog(r, .3, .5)) - 80 * prog(r, 1.15, 1.5)
            pen.line([(hx + 120, hy - 140), (hx + 20, hy - 20)], (40, 62, 92), 46)
            pen.ell(hx + 10, hy - 10, 34, 28, fill=SKIN[1])
            pen.line([(hx + 4, hy - 4), (hx - 26, hy + 22)], SKIN[1], 18)
        if on and r > 1.0:
            for k in range(3):
                rr = ((r - 1.0) * 1.5 + k / 3) % 1
                pen.arc(x, y - 40, 70 + 80 * rr, 200, 340, GREEN, 5, int(220 * (1 - rr)))

    def _tanker(self, pen, x, y, f, q):
        L = 290
        hull = [(x - L / 2, y + 10), (x + L / 2 + 20, y + 10), (x + L / 2 - 10, y + 70), (x - L / 2 + 10, y + 70), (x - L / 2, y + 10)]
        deck = [[(x - L / 2 + 30, y + 10), (x - L / 2 + 30, y - 50), (x - L / 2 + 80, y - 50), (x - L / 2 + 80, y + 10)],
                [(x - L / 2 + 40, y - 50), (x - L / 2 + 40, y - 80)], [(x - 40, y + 2), (x + L / 2 - 10, y + 2)]]
        polys = [hull] + deck
        if f >= 1:
            pen.poly(hull[:-1], (58, 62, 70), 230)
            pen.rect(x - L / 2 + 30, y - 50, x - L / 2 + 80, y + 10, fill=(230, 232, 236), a=230)
            pen.line([(x - L / 2 + 6, y + 40), (x + L / 2 + 4, y + 40)], RED, 6)
            for k in range(5):
                pen.ell(x - 40 + k * 46, y + 2, 14, 6, fill=GOLD)
        partial(pen, polys, f, GOLD if f < 1 else (200, 210, 220), 4)
        wv = [(xx, y + 78 + 6 * math.sin(xx / 22 + q * 4)) for xx in np.linspace(x - L / 2 - 30, x + L / 2 + 40, 30)]
        pen.line(wv, CYAN, 4, int(200 * min(f * 2, 1)))


# ----------------------------------------------------------------------------- apron (grounded planes, top-down)
def plane_tile(L=300, livery=ORANGE):
    """top-down airliner pointing up, engine covers red. Drawn 2x and reduced."""
    S = 2
    w, h = int(L * 1.0) * S, int(L * 1.06) * S
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    cx = w / 2
    u = L * S / 300

    def P(x, y):
        return (cx + x * u, h / 2 + y * u)
    body = (226, 230, 236, 255)
    d.polygon([P(-14, -20), P(-148, 46), P(-148, 60), P(-14, 30), P(14, 30), P(148, 60), P(148, 46), P(14, -20)], fill=body)
    d.polygon([P(-10, 112), P(-58, 140), P(-58, 150), P(-10, 136), P(10, 136), P(58, 150), P(58, 140), P(10, 112)], fill=body)
    d.rounded_rectangle([P(-17, -150), P(17, 152)], radius=int(17 * u), fill=body)
    d.ellipse([P(-17, -158), P(17, -128)], fill=body)
    d.polygon([P(-9, -142), P(9, -142), P(6, -132), P(-6, -132)], fill=(40, 60, 80, 255))
    d.line([P(0, 108), P(0, 152)], fill=livery + (255,), width=int(7 * u))
    d.line([P(-12, -80), P(-12, 100)], fill=livery + (200,), width=int(3 * u))
    for s in (-1, 1):
        d.rounded_rectangle([P(s * 60 - 9, -6), P(s * 60 + 9, 30)] if s < 0 else [P(51, -6), P(69, 30)], radius=int(6 * u),
                            fill=(170, 176, 186, 255))
        ex = s * 60
        d.ellipse([P(ex - 10, -14), P(ex + 10, 2)], fill=(214, 46, 40, 255))
    return im.resize((w // S, h // S), Image.LANCZOS)


class Apron(Kind):
    def __init__(self, scene, spec):
        super().__init__(scene, spec)
        p = self.p
        self.n = max(2, int(p.get("planes", 12)))
        self.rows = max(1, min(int(p.get("rows", 2)), 2))
        self.t0 = float(p.get("at", 0.0))
        per = math.ceil(self.n / self.rows)
        self.slots = []
        gap = 2120 / per
        for r in range(self.rows):
            for i in range(per):
                if len(self.slots) >= self.n:
                    break
                x = -100 + gap * (i + .5)
                y = 270 if r == 0 else 810
                self.slots.append((x, y, r))
        self.lamps = [(-60 + i * 340, 540) for i in range(7)]
        self.lamp_on = [self.t0 + .1 + .14 * i for i in range(len(self.lamps))]
        self.ev(self.t0 + .02, "m_pan")
        self.ev(self.lamp_on[0], "m_ping")
        self.ev(self.lamp_on[-1], "m_ping")
        self.word = str(scene.sc.get("cam", "pull"))

    def _base(self):
        if "apron_base" in _C:
            return _C["apron_base"]
        from .maps import data
        nz = data()["noise"]
        g = (nz - .5)[:, :, None]
        yy = np.linspace(0, 1, H, dtype=np.float32)[:, None, None]
        xx = np.linspace(0, 1, W, dtype=np.float32)[None, :, None]
        base = np.array((54, 60, 70), np.float32) * (1 - .25 * yy) + g * 16
        warm = np.array((60, 30, 0), np.float32) * np.clip(xx * (1 - yy) - .2, 0, 1)
        im = Image.fromarray(np.clip(base + warm, 0, 255).astype(np.uint8)).convert("RGBA")
        pen = Pen()
        pen.rect(0, 470, W, 610, fill=(40, 44, 52))
        x = 0
        while x < W:
            pen.ell(x, 540, 5, fill=(80, 200, 120))
            x += 46
        for sx, sy, r in self.slots:
            y0, y1 = (sy - 200, 470) if r == 0 else (610, sy + 200)
            pen.line([(sx, y0), (sx, y1)], (230, 190, 40), 4, 220)
            pen.line([(sx - 150, y1 if r == 0 else y0), (sx + 150, y1 if r == 0 else y0)], (230, 190, 40), 4, 160)
        pen.rect(0, 0, W, 40, fill=(30, 34, 40))
        pen.rect(0, H - 40, W, H, fill=(30, 34, 40))
        im.alpha_composite(pen.image())
        livs = (ORANGE, CYAN, GOLD, (190, 60, 60))
        for i, (sx, sy, r) in enumerate(self.slots):
            tl = plane_tile(300, livs[i % 4])
            if r == 0:
                tl = tl.rotate(180, resample=Image.BICUBIC)
            sh = tl.getchannel("A").point(lambda v: int(v * .55)).filter(ImageFilter.GaussianBlur(6))
            shadow = Image.new("RGBA", tl.size, (0, 0, 0, 255))
            shadow.putalpha(sh)
            im.alpha_composite(shadow, (int(sx - tl.width / 2 + 14), int(sy - tl.height / 2 + 16)))
            im.alpha_composite(tl, (int(sx - tl.width / 2), int(sy - tl.height / 2)))
        _C["apron_base"] = im
        return im

    def frame(self, t):
        im = self._base().copy()
        for (lx, ly), ton in zip(self.lamps, self.lamp_on):
            on = prog(t, ton, ton + .12)
            if on > 0:
                pool = stage_pool(lx, ly, 230, 260, 64, (255, 210, 140))
                if on < 1:
                    pool = pool.copy()
                    pool.putalpha(pool.getchannel("A").point(lambda v, k=on: int(v * k)))
                im.alpha_composite(pool)
        pen = Pen()
        for (lx, ly), ton in zip(self.lamps, self.lamp_on):
            on = prog(t, ton, ton + .12)
            pen.ell(lx, ly, 14, fill=(60, 64, 72))
            pen.ell(lx, ly, 9, fill=mix((90, 90, 90), (255, 236, 190), on))
        for i, (sx, sy, r) in enumerate(self.slots):
            s = -1 if r == 0 else 1
            blink = ((t + i * .37) % 1.1) < .14
            if blink:
                pen.ell(sx, sy + s * 10, 9, fill=(255, 60, 50))
            pen.ell(sx - 146 * s, sy + 50 * s * -1 + 0, 4, fill=(255, 70, 60))
            pen.ell(sx + 146 * s, sy + 50 * s * -1 + 0, 4, fill=(80, 255, 120))
        wx = -60 + (W + 120) * ((t / max(self.d, 1)) * .25 + .35)       # one ground worker walking the taxiway
        wy = 520
        step = math.sin(t * 9)
        pen.ell(wx, wy, 20, 15, fill=ORANGE)
        pen.line([(wx - 8, wy + 4), (wx - 8 - 10 * step, wy + 10)], (40, 40, 44), 6)
        pen.ell(wx, wy, 9, fill=(60, 44, 34))
        im.alpha_composite(pen.image())
        gl = _layer()
        gd = ImageDraw.Draw(gl)
        for i, (sx, sy, r) in enumerate(self.slots):
            if ((t + i * .37) % 1.1) < .14:
                gd.ellipse((sx - 40, sy - 40, sx + 40, sy + 40), fill=(255, 60, 50, 120))
        soft(im, gl, 14)
        k, dx = cam_of(self.word, t, self.d)
        im = cam_xform(im, k + .04, dx)
        footer(im, self.src)
        return im


# ----------------------------------------------------------------------------- queue (empty checkpoint from above)
class Queue(Kind):
    def __init__(self, scene, spec):
        super().__init__(scene, spec)
        p = self.p
        self.lanes = max(2, min(int(p.get("lanes", 6)), 8))
        self.mode = str(p.get("mode", "empty"))
        if self.mode not in ("empty", "busy"):
            raise ValueError(f"queue mode {self.mode!r}")
        self.busy = self.mode == "busy"
        self.people = max(0, int(p.get("people", 1)))
        self.t0 = float(p.get("at", 0.0))
        self.count_to = p.get("count_to")
        self.unit = str(p.get("unit", "") or "").upper()
        self.cnt0, self.cnt1 = self.t0 + .3, self.t0 + min(2.0, self.d * .65)
        gap = 1300 / self.lanes
        self.xs = [110 + gap * (i + .5) for i in range(self.lanes)]
        self.open = self.lanes // 2
        self.ev(self.t0 + .02, "m_draw")
        if self.count_to is not None:
            self.ev(self.cnt1, "m_ping")
        self.word = str(scene.sc.get("cam", "push"))

    def _base(self):
        key = ("queue_base", self.lanes)
        if key in _C:
            return _C[key]
        from .maps import data
        nz = data()["noise"]
        g = (nz - .5)[:, :, None]
        base = np.array((58, 64, 74), np.float32) + g * 10
        im = Image.fromarray(np.clip(np.broadcast_to(base, (H, W, 3)), 0, 255).astype(np.uint8)).convert("RGBA")
        pen = Pen()
        for x in range(0, W, 96):
            pen.line([(x, 0), (x, H)], (70, 76, 88), 2)
        for y in range(0, H, 96):
            pen.line([(0, y), (W, y)], (70, 76, 88), 2)
        for i, x in enumerate(self.xs):
            pen.rect(x - 34, 150, x + 34, 700, fill=(26, 28, 32))           # belt
            pen.rect(x - 66, 360, x + 66, 500, fill=(150, 156, 166))       # x-ray box
            pen.rect(x - 56, 372, x + 56, 488, fill=(110, 116, 126))
            for yy in (366, 494):
                for k in range(8):
                    pen.line([(x - 30 + k * 8.5, yy - 6), (x - 30 + k * 8.5, yy + 6)], (40, 40, 46), 4)
            ax = x + 110
            pen.rect(ax - 46, 560, ax + 46, 590, outline=(196, 200, 210), width=8)   # walk-through arch
            pen.rect(x - 90, 150, x - 70, 700, fill=(90, 96, 108))           # divider
        for r in range(4):                                                  # empty rope maze
            y = 790 + r * 66
            xs = np.arange(260, 1660, 140)
            xs = np.arange(200, 1420, 135)
            for x in xs:
                pen.ell(x, y, 10, fill=(190, 196, 206))
            pen.line([(xs[0], y), (xs[-1], y)], (40, 90, 150), 5)
        im.alpha_composite(pen.image())
        _C[key] = im
        return im

    def frame(self, t):
        font, ANTON, MONT = _fonts()
        im = self._base().copy()
        ox = self.xs[self.open]
        if self.busy:
            im.alpha_composite(self._busy_light())
            return self._busy(im, t)
        im.alpha_composite(stage_pool(ox, 430, 260, 520, 120, (255, 226, 170)))
        pen = Pen()
        for i, x in enumerate(self.xs):                                     # lane status lights
            on = i == self.open
            c = GREEN if on else RED
            pen.rect(x - 24, 112, x + 24, 136, fill=(20, 22, 26))
            pen.ell(x, 124, 9, fill=c, a=255 if (on or (t * 2 + i) % 2 > .2) else 120)
        off = (t * 90) % 24                                                 # rollers move on the open lane only
        y = 150 + off
        while y < 700:
            pen.line([(ox - 30, y), (ox + 30, y)], (54, 58, 66), 3)
            y += 24
        ty = 680 - ((t * 110) % 560)
        pen.rect(ox - 26, ty - 34, ox + 26, ty + 34, fill=(80, 84, 94))       # tray with a bag
        pen.rect(ox - 18, ty - 22, ox + 18, ty + 20, fill=ORANGE)
        if self.people:                                                     # the one traveller walking through the arch
            ax = ox + 110
            q = ((t - self.t0) / max(self.d, 1))
            py = 900 - 620 * q
            sw = math.sin(t * 8)
            px = ax if py < 760 else ax + (760 - py) * .0
            pen.rect(px + 30, py + 30 + 8 * sw, px + 60, py + 80 + 8 * sw, fill=(30, 110, 130))   # rolling case
            pen.line([(px + 22, py + 14), (px + 44, py + 34 + 8 * sw)], (40, 40, 44), 4)
            pen.ell(px, py, 40, 24, fill=(46, 120, 150))                    # shoulders
            pen.line([(px - 36, py), (px - 40, py - 18 * sw)], (46, 120, 150), 14)
            pen.line([(px + 36, py), (px + 40, py + 18 * sw)], (46, 120, 150), 14)
            pen.ell(px, py - 4, 19, fill=(70, 46, 34))
        im.alpha_composite(pen.image())
        return self._finish(im, t)

    def _finish(self, im, t):
        font, ANTON, MONT = _fonts()
        if self.count_to is not None:                                      # people counter (a live meter, not a caption)
            v = float(self.count_to) * ease((t - self.cnt0) / max(self.cnt1 - self.cnt0, .1)) if t > self.cnt0 else 0.0
            pan = _layer()
            d = ImageDraw.Draw(pan)
            x0, y0, x1, y1 = 1500, 60, 1870, 330
            d.rectangle((x0, y0, x1, y1), fill=(8, 12, 18, 235), outline=mix(GOLD, (0, 0, 0), .3) + (255,), width=4)
            d.ellipse((x0 + 34, y0 + 46, x0 + 74, y0 + 86), fill=GOLD + (255,))
            d.pieslice((x0 + 22, y0 + 92, x0 + 86, y0 + 156), 180, 360, fill=GOLD + (255,))
            d.text((x1 - 28, y0 + 112), f"{int(v):,}", font=font(ANTON, 130 if v < 1000 else 104), fill=GOLD + (255,),
                   anchor="rm")
            if self.unit:
                d.text((x1 - 28, y1 - 22), self.unit, font=font(MONT, 26), fill=(190, 198, 210, 255), anchor="rb")
            im.alpha_composite(pan)
        k, dx = cam_of(self.word, t, self.d)
        im = cam_xform(im, k, dx)
        footer(im, self.src)
        return im

    def _busy_light(self):
        key = ("queue_busy_light", self.lanes)
        if key not in _C:
            lay = _layer()
            for x in self.xs:
                lay.alpha_composite(stage_pool(x, 430, 150, 470, 70, (255, 226, 170)))
            lay.alpha_composite(stage_pool(W * .42, 890, 900, 200, 60, (255, 236, 200)))
            _C[key] = lay
        return _C[key]

    def _busy(self, im, t):
        """A normal-day checkpoint: every lane open, trays rolling, travellers in every arch, a crowd in the rope maze."""
        pen = Pen()
        rng = np.random.default_rng(7)
        for i, x in enumerate(self.xs):
            pen.rect(x - 24, 112, x + 24, 136, fill=(20, 22, 26))
            pen.ell(x, 124, 9, fill=GREEN)
            off = (t * 90 + i * 7) % 24
            y = 150 + off
            while y < 700:
                pen.line([(x - 30, y), (x + 30, y)], (54, 58, 66), 3)
                y += 24
            for j in range(3):                                              # three trays per belt
                ty = 680 - ((t * 110 + j * 187 + i * 61) % 560)
                pen.rect(x - 26, ty - 34, x + 26, ty + 34, fill=(80, 84, 94))
                pen.rect(x - 18, ty - 22, x + 18, ty + 20, fill=(ORANGE, (46, 120, 150), (120, 60, 140))[(i + j) % 3])
            ax = x + 110                                                    # a traveller walking through every arch
            q = ((t * .55 + i * .37) % 1.0)
            self._person(pen, ax, 700 - 560 * q, i, t, case=(i % 2 == 0))
            for k in range(2):                                              # two people loading trays at the belt end
                self._person(pen, x - 8 + k * 46, 726 + k * 18, i * 3 + k + 11, t, sway=.4)
        rows = (757, 823, 889, 955, 1021)
        span0, span1, gap = 190, 1430, 78
        for r, yy in enumerate(rows):                                       # the crowd snakes through the maze
            d = 1 if r % 2 == 0 else -1
            n = int((span1 - span0) / gap)
            for k in range(n):
                u = (k * gap + d * t * 46 + r * 23) % (span1 - span0)
                px = span0 + u
                jit = rng.uniform(-6, 6)
                self._person(pen, px, yy + jit, r * 40 + k, t, case=(k % 5 == 0))
        im.alpha_composite(pen.image())
        return self._finish(im, t)

    def _person(self, pen, px, py, seed, t, case=False, sway=1.0):
        """Top-down traveller: soft shadow, coat shoulders with swinging arms + hands, hair with a skin face edge (never an 'eye')."""
        coats = ((46, 120, 150), ORANGE, (120, 60, 140), (60, 150, 90), (176, 60, 60), (70, 80, 160), (150, 120, 70),
                 (40, 96, 84))
        hair = ((40, 30, 24), (70, 46, 34), (26, 24, 24), (120, 90, 60), (92, 64, 40))
        c = coats[seed % len(coats)]
        dark = mix(c, (0, 0, 0), .35)
        sw = math.sin(t * 8 + seed) * sway
        pen.ell(px + 7, py + 9, 34, 22, fill=(0, 0, 0), a=70)               # shadow
        if case:
            pen.rect(px + 28, py + 18 + 6 * sw, px + 52, py + 56 + 6 * sw, fill=(30, 110, 130))
        for sgn in (-1, 1):                                                 # arms + hands
            hx, hy = px + sgn * 33, py - sgn * 13 * sw
            pen.line([(px + sgn * 22, py), (hx, hy)], dark, 12)
            pen.ell(hx, hy, 6, fill=SKIN[seed % 3])
        pen.ell(px, py, 30, 17, fill=c, outline=dark, width=3)              # shoulders
        pen.ell(px, py - 5, 14, fill=SKIN[seed % 3])                       # face edge (walking up the screen)
        pen.ell(px, py - 1, 14, 13, fill=hair[seed % len(hair)])            # hair from above

# ----------------------------------------------------------------------------- station (empty petrol station at dusk)
SEG = {"0": "abcdef", "1": "bc", "2": "abged", "3": "abgcd", "4": "fgbc", "5": "afgcd", "6": "afgedc", "7": "abc", "8": "abcdefg",
       "9": "abcfgd"}


def seg7(pen, x, y, w, h, on, col, a=255):
    s = w * .16
    P = {"a": [(x, y), (x + w, y)], "b": [(x + w, y), (x + w, y + h / 2)], "c": [(x + w, y + h / 2), (x + w, y + h)],
         "d": [(x, y + h), (x + w, y + h)], "e": [(x, y + h / 2), (x, y + h)], "f": [(x, y), (x, y + h / 2)],
         "g": [(x, y + h / 2), (x + w, y + h / 2)]}
    for k, pts in P.items():
        pen.line(pts, col, s, a if k in on else int(a * .12))


def car_top(pen, x, y, ang, col, L=210, B=96):
    ca, sa = math.cos(ang), math.sin(ang)

    def P(u, v):
        return (x + u * ca - v * sa, y + u * sa + v * ca)
    body = [P(-L / 2 + 14, -B / 2), P(L / 2 - 18, -B / 2), P(L / 2, -B / 2 + 18), P(L / 2, B / 2 - 18), P(L / 2 - 18, B / 2),
            P(-L / 2 + 14, B / 2), P(-L / 2, B / 2 - 14), P(-L / 2, -B / 2 + 14)]
    pen.poly([(px + 10, py + 12) for px, py in body], (0, 0, 0), 110)
    pen.poly(body, col)
    pen.poly([P(L * .12, -B / 2 + 10), P(L * .3, -B / 2 + 14), P(L * .3, B / 2 - 14), P(L * .12, B / 2 - 10)], (30, 44, 58))
    pen.poly([P(-L * .3, -B / 2 + 12), P(-L * .2, -B / 2 + 14), P(-L * .2, B / 2 - 14), P(-L * .3, B / 2 - 12)], (30, 44, 58))
    pen.poly([P(-L * .2, -B / 2 + 14), P(L * .12, -B / 2 + 14), P(L * .12, B / 2 - 14), P(-L * .2, B / 2 - 14)],
             mix(col, (255, 255, 255), .2))
    for v in (-B / 2 + 14, B / 2 - 14):
        hx, hy = P(L / 2 - 4, v)
        pen.ell(hx, hy, 7, fill=(255, 236, 180))
    return P(-L * .32, B / 2)


class Station(Kind):
    CAN = (360, 230, 1560, 770)

    def __init__(self, scene, spec):
        super().__init__(scene, spec)
        p = self.p
        self.pumps = max(2, min(int(p.get("pumps", 8)), 12))
        self.cars = max(0, min(int(p.get("cars", 1)), 2))
        self.t0 = float(p.get("at", 0.0))
        per = math.ceil(self.pumps / 2)
        x0, y0, x1, y1 = self.CAN
        self.isl = [(x0 + (x1 - x0) * (i + .5) / per, y0 + (y1 - y0) * (.3 if r == 0 else .72))
                    for r in range(2) for i in range(per)][:self.pumps]
        rng = np.random.default_rng(9)
        self.flick = rng.random(200).astype(np.float32)
        self.ev(self.t0 + .02, "m_draw")
        self.ev(self.t0 + .9, "m_ping")
        self.word = str(scene.sc.get("cam", "pull"))

    def _base(self):
        key = ("station_base", self.pumps)
        if key in _C:
            return _C[key]
        from .maps import data
        nz = data()["noise"]
        g = (nz - .5)[:, :, None]
        base = np.array((36, 40, 46), np.float32) + g * 16
        im = Image.fromarray(np.clip(np.broadcast_to(base, (H, W, 3)), 0, 255).astype(np.uint8)).convert("RGBA")
        pen = Pen()
        pen.rect(200, 130, 1720, 880, fill=(84, 88, 96))                    # concrete forecourt
        for x in range(200, 1720, 152):
            pen.line([(x, 130), (x, 880)], (70, 74, 82), 2)
        pen.rect(0, 930, W, H, fill=(26, 28, 32))                           # empty road
        x = 0
        while x < W:
            pen.line([(x, 1005), (x + 70, 1005)], (220, 222, 226), 6)
            x += 150
        pen.rect(1760, 200, 1900, 520, fill=(70, 74, 82))                   # shop roof
        pen.rect(1772, 212, 1888, 508, fill=(96, 100, 108))
        for ix, iy in self.isl:
            pen.rect(ix - 34, iy - 90, ix + 34, iy + 90, fill=(150, 154, 160))
            pen.rect(ix - 22, iy - 30, ix + 22, iy + 30, fill=(40, 42, 48))
            pen.rect(ix - 22, iy - 30, ix + 22, iy - 18, fill=ORANGE)
        im.alpha_composite(pen.image())
        _C[key] = im
        return im

    def frame(self, t):
        im = self._base().copy()
        pen = Pen()
        car_ix, car_iy = self.isl[1] if len(self.isl) > 1 else self.isl[0]
        flap = None
        if self.cars:
            flap = car_top(pen, car_ix + 150, car_iy + 4, math.pi / 2, (200, 74, 52))
        rx_ = -300 + (W + 600) * ((t / max(self.d, 1)) * .32 + .1)            # one lone car on the empty road
        car_top(pen, rx_, 968, 0.0, (70, 130, 170), L=180, B=82)
        im.alpha_composite(pen.image())
        x0, y0, x1, y1 = self.CAN                                            # canopy roof (see-through) + light spill
        im.alpha_composite(stage_pool((x0 + x1) / 2, (y0 + y1) / 2, 900, 520, 120, (255, 226, 170)))
        pen = Pen()
        pen.rect(x0, y0, x1, y1, fill=(220, 224, 230), a=70)
        pen.rect(x0, y0, x1, y1, outline=ORANGE, width=16)
        for j in range(10):                                                 # canopy lights (one flickers)
            lx = x0 + 70 + j * (x1 - x0 - 140) / 9
            for ly in (y0 + 90, y1 - 90):
                fl = 1.0
                if j == 6 and ly == y0 + 90:
                    fl = 1.0 if self.flick[int(t * 18) % 200] > .35 else .15
                pen.rect(lx - 30, ly - 9, lx + 30, ly + 9, fill=mix((120, 120, 120), (255, 246, 220), fl))
        if flap is not None:                                                # hose + fuel pulses + the driver
            hx, hy = car_ix + 24, car_iy - 10
            pts = [(hx, hy), ((hx + flap[0]) / 2, (hy + flap[1]) / 2 + 26), flap]
            pen.line(pts, (30, 30, 34), 7)
            for k in range(4):
                f = ((t * 1.6) + k / 4) % 1
                px = hx + (flap[0] - hx) * f
                py = hy + (flap[1] - hy) * f + 26 * math.sin(math.pi * f)
                pen.ell(px, py, 6, fill=GOLD)
            dx_, dy_ = car_ix + 78, car_iy - 158 + 4 * math.sin(t * 3)      # driver (top-down) waiting behind the car
            pen.ell(dx_ + 6, dy_ + 8, 44, 27, fill=(0, 0, 0), a=90)
            pen.ell(dx_, dy_, 44, 27, fill=(46, 120, 150))
            pen.ell(dx_ - 40, dy_ + 6, 11, fill=SKIN[1])
            pen.ell(dx_ + 40, dy_ + 6, 11, fill=SKIN[1])
            pen.ell(dx_, dy_ - 2, 20, fill=(54, 38, 28))
        sx, sy = 212, 600                                                     # pylon price sign (LED segments flicker)
        pen.rect(sx + 60, sy + 260, sx + 80, 930, fill=(60, 64, 72))
        pen.rect(sx, sy, sx + 140, sy + 270, fill=(14, 16, 20))
        pen.rect(sx, sy, sx + 140, sy + 30, fill=ORANGE)
        for row in range(3):
            for c in range(3):
                digit = "8"
                on = "".join(ch for i, ch in enumerate(SEG[digit]) if self.flick[(int(t * 7) + i * 7 + row * 13 + c * 5) % 200] > .45)
                seg7(pen, sx + 16 + c * 42, sy + 50 + row * 72, 26, 50, on, ORANGE)
        im.alpha_composite(pen.image())
        gl = _layer()
        ImageDraw.Draw(gl).rectangle((x0, y0, x1, y1), outline=ORANGE + (200,), width=24)
        soft(im, gl, 22)
        k, dx = cam_of(self.word, t, self.d)
        im = cam_xform(im, k, dx)
        footer(im, self.src)
        return im
