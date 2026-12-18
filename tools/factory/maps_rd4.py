"""Rate Desk batch 2b-2 (fed-hike-mortgage-down full, 2026-12-18, Opus director): the people / object kinds, same house look as
maps_rd (navy + teal (18, 165, 148), Fed GOLD, RED for cost), lit + moving from frame one, bottom-right ~30% x 34% (presenter
window, x > 1344 and y > 713) kept free of key content, digits / units only (no word that repeats the narration), SFX events
per reveal, unknown modes raise.

  loan_office: {mode keys|income}. keys {amount, keys_at}: bright bank office, a loan officer slides a growing gold coin tower
               across the desk to the young couple (same couple as home_letter) while a $ counter rolls to amount, then hands
               over the house keys. income {stubs}: top-down desk, pay stubs slide in, a magnifier glides over (real lens
               zoom), green ticks land on each stub.
  bond_bundle: {mode pass|stamp|cutoff}. pass {out_at}: a loan folder with a house on it slides onto a conveyor and out of a
               back door (more folders follow). stamp {stamp_at, investors}: house cards fly into a crate, the lid slams, a gold
               stamp turns it into a bond certificate that slides to the investors. cutoff {cut_at}: a stream of gold coins
               flows house -> investor, a red X snaps it, the big coins fall away, a thin trickle is left, investor shrugs.
  scale:       {mode both|bills}. both {look_every}: investor with a briefcase in front of a balance scale - teal mortgage bond
               (house seal) on one pan, gold Treasury note (eagle seal) on the other; he looks from one to the other (the
               watched pan glows). bills {a, b, tip_at}: the two monthly bills on the pans (year-ago warm, today cool), the
               heavier side drops, the extra slice glows red, a counter rolls to +(b - a).
  bond_card:   {mode mortgage|treasury|risk}. mortgage {coupon_every}: close on the teal bond, its coupon stubs tear off as
               coins and fall onto a pile. treasury {years}: gold note with an eagle seal, a segmented ribbon fills segment by
               segment. risk {shield_at}: the teal bond, an amber shield builds over it plate by plate.
  yield_desk:  {mode live|odds|flat|watch|jolt}: night trading desk for a YIELD (main screen + two tape screens + trader seen
               from behind). live {values}: the gold line never stops wiggling, the % readout flickers through values (2 dec),
               trader types. odds {swing_at, to}: a big odds dial (flat arrow side .. gold up arrow side, no words) swings to
               `to` and stays. flat {mark_at}: the line runs flat through a dashed announcement marker (gavel), trader leans
               back + shrugs. watch {spot_at}: dark desk, a spotlight sweeps onto the 10Y screen. jolt {jolt_at}: calm line
               jerks up, screens flash, trader sits up.
  surprise:    {mode guess|cards}. guess {items}: investor at a dusk window weighs a glowing thermometer and a % rail in his
               hands, '?' blinks over each. cards {items, every}: a red-hot thermometer card, then a jobs card (bars, short
               red last bar) burst in; the yield line behind jerks up each time.
"""
import math

import numpy as np
from PIL import Image, ImageDraw

from .maps_bb import GREEN, RED, SKIN, WHITE, _C, _layer, person, soft
from .maps_bb2 import glow, text, tick
from .maps_ff import GOLD, H, W, Kind, stage_pool
from .maps_rd import HAIR, SUITS, TEAL, TEAL_L, chip, drift_grid, finish_cam, hair, house, lerp, lit_rd, motes, updown
from .maps_rd2 import coin, coin_stack
from .maps_rd3 import INK, bill_paper, dashed
from .maps_stage import Pen
from .tech import ease, mix, out_back, prog

RD4_KINDS = ("loan_office", "bond_bundle", "scale", "bond_card", "yield_desk", "surprise")
MODES = {"loan_office": ("keys", "income"), "bond_bundle": ("pass", "stamp", "cutoff"), "scale": ("both", "bills"),
         "bond_card": ("mortgage", "treasury", "risk"), "yield_desk": ("live", "odds", "flat", "watch", "jolt"),
         "surprise": ("guess", "cards")}
DEFAULT = {"loan_office": "keys", "bond_bundle": "pass", "scale": "both", "bond_card": "mortgage", "yield_desk": "live",
           "surprise": "guess"}
SURPRISE_ITEMS = ("thermometer", "rate", "thermometer_hot", "jobs_weak")
AMBER = (232, 150, 40)
CREAM = (238, 232, 214)
WOOD = (122, 84, 54)
# the couple of home_letter (woman, man) + a loan officer + investors in suits
WOMAN = dict(skin=SKIN[1], body=(176, 64, 82), hs="long", hc=HAIR[0])
MAN = dict(skin=SKIN[2], body=(52, 96, 150), hs="short", hc=HAIR[1])


def _mode(k, p):
    return str(p.get("mode", DEFAULT[k]))


def supported(k, p):
    if k not in RD4_KINDS or _mode(k, p) not in MODES[k]:
        return False
    if k == "surprise" and any(str(i) not in SURPRISE_ITEMS for i in (p.get("items") or [])):
        return False
    return True


def make(scene, k):
    p = scene.sc[k]
    if not supported(k, p):
        raise ValueError(f"maps_rd4: unsupported {k} spec {p!r}")
    return {"loan_office": LoanOffice, "bond_bundle": BondBundle, "scale": Scale, "bond_card": BondCard,
            "yield_desk": YieldDesk, "surprise": Surprise}[k](scene, p)


# ----------------------------------------------------------------------------- shared people / props
def body_bob(x, fy, h, t, k):
    bob = math.sin(t * 2.3 + k) * h * .004
    return fy - .74 * h + bob, fy - .43 * h + bob                       # shoulder y, hip y (same maths as maps_bb.person)


def suit_person(pen, x, fy, h, t, suit=SUITS[0], skin=SKIN[0], hs="short", hc=HAIR[1], tie=TEAL, k=0.0, **kw):
    """maps_bb.person in a dark suit: white shirt V + tie drawn over the torso, hair on top."""
    hair(pen, x, fy, h, t, hs, hc, k=k, back=True)
    hands = person(pen, x, fy, h, t, body=suit, pants=mix(suit, (0, 0, 0), .2), skin=skin, hat=None, k=k, stripes=False, **kw)
    sy, hip = body_bob(x, fy, h, t, k)
    pen.poly([(x - .06 * h, sy), (x + .06 * h, sy), (x, sy + .15 * h)], (236, 238, 242))
    pen.poly([(x - .014 * h, sy + .01 * h), (x + .014 * h, sy + .01 * h), (x + .02 * h, sy + .17 * h), (x, sy + .2 * h),
              (x - .02 * h, sy + .17 * h)], tie)
    hair(pen, x, fy, h, t, hs, hc, k=k)
    return hands


def casual_person(pen, x, fy, h, t, who, k=0.0, **kw):
    hair(pen, x, fy, h, t, who["hs"], who["hc"], k=k, back=True)
    hands = person(pen, x, fy, h, t, body=who["body"], pants=(40, 44, 56), skin=who["skin"], hat=None, k=k, stripes=False, **kw)
    hair(pen, x, fy, h, t, who["hs"], who["hc"], k=k)
    return hands


def money_counter(im, cx, cy, v, size=92, col=GOLD, a=255, sign="$", plus=False, w=None):
    """dark rounded panel + gold digits (a counter, never a caption)."""
    s = ("+" if plus else "") + sign + f"{v:,.0f}"
    w = w or int(size * .62 * len(s) + 80)
    pen = Pen()
    pen.rect(cx - w / 2, cy - size * .72, cx + w / 2, cy + size * .72, fill=(8, 14, 22), a=int(a * .86))
    pen.rect(cx - w / 2, cy - size * .72, cx + w / 2, cy + size * .72, outline=mix(col, (0, 0, 0), .3), width=4, a=a)
    im.alpha_composite(pen.image())
    text(im, (cx, cy), s, size, col, a)


def keys_icon(pen, x, y, s, ang, a=255):
    """a key ring with two keys hanging from (x, y), swung by ang."""
    pen.ell(x, y, s * .22, outline=(220, 220, 226), width=s * .05, a=a)
    for j, (col, off) in enumerate((((214, 170, 40), -.18), ((200, 204, 212), .2))):
        aa = ang + off
        ux, uy = math.sin(aa), math.cos(aa)
        bx, by = x + ux * s * .3, y + uy * s * .3
        ex, ey = x + ux * s * 1.0, y + uy * s * 1.0
        pen.ell(bx, by, s * .16, fill=col, a=a)
        pen.line([(bx, by), (ex, ey)], col, s * .09, a)
        for q in (.6, .8):                                              # teeth
            tx, ty = x + ux * s * q, y + uy * s * q
            pen.line([(tx, ty), (tx + uy * s * .1, ty - ux * s * .1)], col, s * .06, a)


def card_house(pen, x, y, s, a=255, col=TEAL):
    """small white property card with a house on it."""
    pen.rect(x - s * .5, y - s * .62, x + s * .5, y + s * .62, fill=(236, 238, 242), a=a)
    pen.rect(x - s * .5, y - s * .62, x + s * .5, y - s * .38, fill=mix(col, (0, 0, 0), .15), a=a)
    house(pen, x, y + s * .22, s * .5, col=col, a=a)
    pen.rect(x - s * .36, y + s * .34, x + s * .36, y + s * .4, fill=(180, 184, 190), a=a)


def eagle(pen, x, y, s, col, a=255):
    """flat heraldic eagle: spread wings, head, tail (no words)."""
    for sd in (-1, 1):
        pen.poly([(x, y - s * .05), (x + sd * s * .95, y - s * .55), (x + sd * s * .8, y - s * .2), (x + sd * s * .98, y - s * .25),
                  (x + sd * s * .7, y + s * .05), (x + sd * s * .85, y + s * .05), (x + sd * s * .3, y + s * .25)], col, a)
    pen.ell(x, y - s * .1, s * .26, s * .36, fill=col, a=a)
    pen.ell(x, y - s * .55, s * .16, fill=col, a=a)
    pen.poly([(x + s * .12, y - s * .6), (x + s * .32, y - s * .52), (x + s * .12, y - s * .46)], col, a)
    pen.poly([(x - s * .2, y + s * .2), (x + s * .2, y + s * .2), (x + s * .28, y + s * .62), (x - s * .28, y + s * .62)], col, a)


def seal(pen, x, y, r, kind, col, a=255, k=0.0):
    """round seal with tick ring; kind house|eagle."""
    dark = mix(col, (0, 0, 0), .45)
    pen.ell(x, y, r, fill=dark, a=a)
    for i in range(36):
        an = math.radians(i * 10 + k * 40)
        pen.line([(x + math.cos(an) * r * .84, y + math.sin(an) * r * .84), (x + math.cos(an) * r * .97, y + math.sin(an) * r * .97)],
                 mix(col, (255, 255, 255), .35), max(r * .03, 1.5), a)
    pen.ell(x, y, r * .78, outline=mix(col, (255, 255, 255), .3), width=max(r * .04, 2), a=a)
    if kind == "house":
        house(pen, x, y + r * .3, r * .82, col=mix(col, (255, 255, 255), .35), a=a)
    else:
        eagle(pen, x, y + r * .05, r * .55, mix(col, (255, 255, 255), .45), a)


def bond_img(kind, w=900, h=560):
    """bond certificate (no words): teal mortgage bond with a house seal / gold Treasury note with an eagle seal."""
    key = ("rd4_bond", kind, w, h)
    if key in _C:
        return _C[key]
    base = TEAL if kind == "mortgage" else GOLD
    lay = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    p = Pen(w, h)
    paper = mix(base, (0, 0, 0), .55) if kind == "mortgage" else mix(base, (40, 26, 0), .45)
    p.rect(0, 0, w, h, fill=paper)
    for i in range(26):                                                 # guilloche waves
        pts = [(x, h * .5 + math.sin(x / w * math.tau * 3 + i * .5) * h * .36 * math.cos(i * .21)) for x in np.linspace(0, w, 90)]
        p.line(pts, mix(base, (255, 255, 255), .1), 1.4, 90)
    p.rect(14, 14, w - 14, h - 14, outline=mix(base, (255, 255, 255), .45), width=5)
    p.rect(30, 30, w - 30, h - 30, outline=mix(base, (255, 255, 255), .2), width=2)
    for cx_, cy_ in ((70, 70), (w - 70, 70), (70, h - 70), (w - 70, h - 70)):   # corner rosettes
        p.ell(cx_, cy_, 30, outline=mix(base, (255, 255, 255), .4), width=3)
        p.ell(cx_, cy_, 14, fill=mix(base, (255, 255, 255), .3))
    for i in range(4):                                                  # wordless value lines
        p.rect(w * .44, h * (.26 + i * .1), w * (.86 - i * .07), h * (.26 + i * .1) + 12, fill=mix(base, (255, 255, 255), .32), a=200)
    p.rect(w * .44, h * .7, w * .62, h * .7 + 4, fill=mix(base, (255, 255, 255), .5))   # signature line
    p.line([(w * .45, h * .69), (w * .5, h * .63), (w * .53, h * .69), (w * .57, h * .62), (w * .61, h * .68)],
           mix(base, (255, 255, 255), .6), 3)
    lay.alpha_composite(p.image())
    _C[key] = lay
    return lay


def office_bg():
    """bright bank office: lit teal-grey wall, window with daylight + blinds, framed house picture, floor."""
    if "rd4_office" not in _C:
        im = Image.new("RGBA", (W, H), (0, 0, 0, 255))
        yy = np.linspace(0, 1, H, dtype=np.float32)[:, None]
        top, bot = np.array((84, 112, 126), np.float32), np.array((44, 64, 80), np.float32)
        g = (top * (1 - yy[..., None]) + bot * yy[..., None]).repeat(W, 1)
        im = Image.fromarray(np.clip(g, 0, 255).astype(np.uint8)).convert("RGBA")
        p = Pen()
        p.rect(0, 620, W, H, fill=(40, 52, 64))                        # wainscot
        p.rect(0, 612, W, 626, fill=(96, 122, 134))
        for i in range(9):
            p.rect(30 + i * 214, 660, 214 + i * 214, 1040, outline=(52, 66, 80), width=4)
        p.rect(150, 90, 760, 520, fill=(160, 200, 216))                # window + daylight
        p.rect(150, 380, 760, 520, fill=(126, 168, 186))
        for bx, bw, bh in ((190, 70, 170), (280, 90, 240), (390, 60, 130), (470, 110, 290), (600, 80, 200), (690, 60, 150)):
            p.rect(bx, 520 - bh, bx + bw, 520, fill=(104, 138, 158))
        p.rect(140, 80, 770, 530, outline=(220, 226, 230), width=14)
        p.line([(455, 80), (455, 530)], (220, 226, 230), 10)
        p.rect(1440, 150, 1740, 380, fill=(30, 40, 52))                # framed house picture
        p.rect(1440, 150, 1740, 380, outline=(196, 160, 90), width=10)
        house(p, 1590, 340, 150, col=TEAL)
        im.alpha_composite(p.image())
        im.alpha_composite(stage_pool(W * .45, 420, 900, 420, 70, (255, 236, 200)))
        _C["rd4_office"] = im
    return _C["rd4_office"].copy()


def blinds(im, t, box=(150, 90, 760, 520)):
    """sun slats drifting over the window and the wall (keeps the office alive)."""
    pen = Pen()
    x0, y0, x1, y1 = box
    off = (t * 9) % 34
    for y in np.arange(y0 + off, y1, 34):
        pen.line([(x0, y), (x1, y)], (236, 240, 240), 7, 150)
    for i in range(5):
        x = 820 + i * 120 + 30 * math.sin(t * .4 + i)
        pen.poly([(x, 120), (x + 60, 120), (x + 200, 600), (x + 140, 600)], (255, 240, 210), 16)
    im.alpha_composite(pen.image())


def desk_front(pen, x0, x1, top):
    pen.poly([(x0, top), (x1, top), (x1 + 30, top + 40), (x0 - 30, top + 40)], (150, 104, 66))
    pen.rect(x0 - 30, top + 40, x1 + 30, H, fill=(96, 64, 40))
    pen.rect(x0 - 30, top + 40, x1 + 30, top + 54, fill=(120, 82, 52))
    for i in range(3):
        pen.rect(x0 + 40 + i * (x1 - x0 - 80) / 3, top + 90, x0 + 20 + (i + 1) * (x1 - x0 - 80) / 3, H - 20,
                 outline=(118, 80, 50), width=4)


def wood_top():
    """top-down desk (cached): wood with grain, folder, keyboard edge, mug."""
    if "rd4_wood" not in _C:
        im = Image.new("RGBA", (W, H), WOOD + (255,))
        p = Pen()
        rng = np.random.default_rng(7)
        for i in range(70):
            y = rng.uniform(0, H)
            amp = rng.uniform(4, 14)
            p.line([(x, y + amp * math.sin(x / rng.uniform(180, 420) + i)) for x in np.linspace(0, W, 40)],
                   mix(WOOD, (0, 0, 0), rng.uniform(.08, .2)), rng.uniform(1.5, 4))
        p.rect(200, 240, 1360, 760, fill=mix(TEAL, (0, 0, 0), .3))     # teal folder under the stubs
        p.rect(200, 220, 520, 250, fill=mix(TEAL, (0, 0, 0), .2))
        p.rect(1500, -20, 2000, 150, fill=(36, 38, 44))                 # keyboard edge (top right)
        for i in range(12):
            p.rect(1520 + i * 34, 20, 1546 + i * 34, 46, fill=(60, 64, 72))
            p.rect(1520 + i * 34, 64, 1546 + i * 34, 90, fill=(60, 64, 72))
        p.ell(1620, 400, 88, fill=(232, 232, 232))                     # mug from above
        p.ell(1620, 400, 66, fill=(70, 44, 28))
        p.rect(1700, 384, 1760, 416, fill=(232, 232, 232))
        p.line([(90, 900), (520, 860)], (30, 34, 44), 18)               # pen
        p.line([(90, 900), (130, 896)], GOLD, 18)
        im.alpha_composite(p.image())
        im.alpha_composite(stage_pool(W * .4, H * .45, 900, 520, 90, (255, 226, 180)))
        _C["rd4_wood"] = im
    return _C["rd4_wood"].copy()


def stub_img(w=300, h=390, seed=0):
    key = ("rd4_stub", w, h, seed)
    if key not in _C:
        lay = Image.new("RGBA", (w + 24, h + 24), (0, 0, 0, 0))
        p = Pen(w + 24, h + 24)
        p.rect(18, 18, w + 18, h + 18, fill=(0, 0, 0), a=70)            # shadow
        p.rect(6, 6, w + 6, h + 6, fill=(244, 244, 240))
        p.rect(6, 6, w + 6, 66, fill=mix(TEAL, (0, 0, 0), .15))
        rng = np.random.default_rng(seed)
        for i in range(6):
            p.rect(30, 96 + i * 34, 30 + rng.uniform(.4, .8) * (w - 60), 110 + i * 34, fill=(184, 188, 196))
        p.rect(30, h - 92, w - 18, h - 30, fill=(214, 238, 222))
        p.rect(30, h - 92, w - 18, h - 30, outline=GREEN, width=4)
        for y in np.arange(14, h, 22):                                  # perforated tear edge
            p.ell(w - 22, y, 4, fill=(200, 200, 204))
        lay.alpha_composite(p.image())
        text(lay, (64, h - 61), "$", 46, (40, 150, 90))
        _C[key] = lay
    return _C[key]


# ----------------------------------------------------------------------------- loan_office
class LoanOffice(Kind):
    def __init__(self, scene, spec):
        super().__init__(scene, spec)
        p = self.p
        self.mode = _mode("loan_office", p)
        self.at = float(p.get("at", 0))
        self.word = str(scene.sc.get("cam", "push"))
        if self.mode == "keys":
            self.amount = float(p.get("amount", 400000))
            self.keys_at = float(p.get("keys_at", 1.6))
            self.ev(self.at, "m_pan")
            self.ev(self.at + .1, "m_draw")
            self.ev(self.keys_at + .45, "m_ping")
        else:
            self.n = max(1, min(int(p.get("stubs", 3)), 4))
            for i in range(self.n):
                self.ev(self.at + .05 + i * .3, "m_pan")
            self.mag0 = self.at + .3 * self.n + .1
            self.ev(self.mag0, "m_draw")
            for i in range(self.n):
                self.ev(self.t_tick(i), "m_ping")

    def frame(self, t):
        return self.frame_keys(t) if self.mode == "keys" else self.frame_income(t)

    def frame_keys(self, t):
        im = office_bg()
        blinds(im, t)
        slide = ease(prog(t, self.at + .1, self.keys_at - .15))
        kk = prog(t, self.keys_at, self.keys_at + .45)
        hand_k = ease(prog(t, self.keys_at - .2, self.keys_at + .25))
        took = t > self.keys_at + .45
        tower_x = lerp(560, 810, slide)
        pen = Pen()
        # loan officer (left, behind the desk)
        ox = 420
        if t < self.keys_at - .2:
            hr = (tower_x - 70, 730 + 4 * math.sin(t * 6))
        else:
            hr = (lerp(tower_x - 70, 800, hand_k), lerp(730, 590, hand_k))
            if took:
                hr = (lerp(800, 600, ease(prog(t, self.keys_at + .45, self.keys_at + .9))), lerp(590, 730, ease(prog(t, self.keys_at + .45,
                                                                                                                 self.keys_at + .9))))
        suit_person(pen, ox, 1180, 880, t, suit=SUITS[0], skin=SKIN[0], hs="short", hc=HAIR[3], tie=TEAL, k=.3,
                    expr="grin" if t > self.keys_at else "neutral", hl=(ox - 130, 740), hr=hr, gaze=.6)
        # the couple (right)
        wx, mx = 960, 1170
        wh = None
        if t > self.keys_at:
            wh = (lerp(wx - 140, 830, hand_k), lerp(740, 600, hand_k))
            if took:
                lift = ease(prog(t, self.keys_at + .45, self.keys_at + .95))
                wh = (lerp(830, wx - 40, lift), lerp(600, 430, lift) + 8 * math.sin(t * 8))
        casual_person(pen, wx, 1170, 840, t, WOMAN, k=.7, expr="grin" if took else "neutral", gaze=-.7, hl=wh,
                      hr=(wx + 120, 740))
        casual_person(pen, mx, 1190, 880, t, MAN, k=1.4, expr="grin" if took else "neutral", gaze=-.9 if not took else -.4,
                      hl=(mx - 150, 735), hr=None)
        im.alpha_composite(pen.image())
        pen = Pen()
        desk_front(pen, 220, 1300, 760)
        im.alpha_composite(pen.image())
        # gold coin tower slides across, growing as the counter rolls
        n = int(4 + 10 * ease(prog(t, self.at, self.keys_at - .3)))
        pen = Pen()
        pen.ell(tower_x, 772, 60, 12, fill=(0, 0, 0), a=90)
        coin_stack(pen, tower_x, 768, n, rx=46)
        im.alpha_composite(pen.image())
        glow(im, "ell", (tower_x - 90, 768 - n * 12 - 60, tower_x + 90, 790), GOLD, 50 + 30 * math.sin(t * 5), 30)
        v = self.amount * ease(prog(t, self.at + .1, self.keys_at - .1))
        money_counter(im, 760, 170, round(v / 1000) * 1000 if v < self.amount else self.amount, 96, w=600)
        # keys: in the officer's hand, then the woman's, raised
        if t > self.keys_at - .2:
            ka = int(255 * ease(prog(t, self.keys_at - .2, self.keys_at)))
            pos = hr if not took else wh
            pen = Pen()
            keys_icon(pen, pos[0], pos[1] + 30, 115, .35 * math.sin(t * 7) * math.exp(-max(t - self.keys_at, 0) * .8), ka)
            im.alpha_composite(pen.image())
            if kk > 0:
                glow(im, "ell", (pos[0] - 120, pos[1] - 60, pos[0] + 120, pos[1] + 180), (255, 220, 140), 120 * (1 - kk * .5), 26)
        return finish_cam(im, self.word, t, self.d, self.src)

    def t_tick(self, i):
        return self.mag0 + (i + .5) / self.n * (self.d - .3 - self.mag0)

    def frame_income(self, t):
        im = wood_top()
        xs = [lerp(380, 1160, i / max(self.n - 1, 1)) if self.n > 1 else 760 for i in range(self.n)]
        rot = (-4, 3, -2, 5)
        for i, x in enumerate(xs):                                      # stubs slide in from the left, one by one
            f = ease(prog(t, self.at + .05 + i * .3, self.at + .4 + i * .3))
            if f <= 0:
                continue
            st = stub_img(seed=i).rotate(rot[i] * f, expand=True, resample=Image.BICUBIC)
            cx = lerp(-300, x, f)
            im.alpha_composite(st, (int(cx - st.width / 2), int(500 - st.height / 2)))
        # magnifier glides over the stubs (real lens zoom of what is under it)
        if t > self.mag0 - .2:
            u = ease(prog(t, self.mag0, self.d - .25))
            mxp = lerp(xs[0] - 160, xs[-1] + 40, u)
            myp = 470 + 40 * math.sin(t * 3.1)
            R = 130
            src = im.crop((int(mxp - R / 1.6), int(myp - R / 1.6), int(mxp + R / 1.6), int(myp + R / 1.6))).resize((2 * R, 2 * R))
            mask = Image.new("L", (2 * R, 2 * R), 0)
            ImageDraw.Draw(mask).ellipse((0, 0, 2 * R - 1, 2 * R - 1), fill=255)
            pen = Pen()
            ha = math.radians(40)
            pen.line([(mxp + math.cos(ha) * R, myp + math.sin(ha) * R), (mxp + math.cos(ha) * (R + 190), myp + math.sin(ha) * (R + 190))],
                     (40, 32, 26), 34)
            pen.ell(mxp + 16, myp + 20, R + 10, fill=(0, 0, 0), a=70)
            im.alpha_composite(pen.image())
            im.paste(src, (int(mxp - R), int(myp - R)), mask)
            pen = Pen()
            pen.ell(mxp, myp, R, outline=(40, 44, 52), width=16)
            pen.arc(mxp, myp, R - 24, 200, 250, (255, 255, 255), 8, 150)
            im.alpha_composite(pen.image())
        pen = Pen()
        for i, x in enumerate(xs):
            tt = self.t_tick(i)
            if t > tt:
                tick(pen, x + 92, 330, 50, prog(t, tt, tt + .35))
        im.alpha_composite(pen.image())
        return finish_cam(im, self.word, t, self.d, self.src)


# ----------------------------------------------------------------------------- bond_bundle
def shelves():
    """archive shelves full of loan files (cached layer)."""
    if "rd4_shelves" not in _C:
        pen = Pen()
        for r in range(3):
            y = 150 + r * 150
            pen.rect(60, y + 112, 1240, y + 126, fill=(70, 76, 88))
            rng = np.random.default_rng(40 + r)
            x = 80
            while x < 1220:
                fw, fh = rng.uniform(22, 40), rng.uniform(80, 108)
                pen.rect(x, y + 112 - fh, x + fw, y + 112, fill=mix((214, 180, 120), (120, 96, 70), rng.uniform(0, .5)))
                x += fw + rng.uniform(2, 8)
        _C["rd4_shelves"] = pen.image()
    return _C["rd4_shelves"]


def folder(pen, x, y, s, a=255):
    """manila loan folder seen from the side/front with a teal house on it."""
    pen.rect(x - s * .5, y - s * .7, x - s * .1, y - s * .6, fill=(196, 160, 100), a=a)
    pen.rect(x - s * .5, y - s * .62, x + s * .5, y, fill=(214, 180, 120), a=a)
    pen.rect(x - s * .5, y - s * .62, x + s * .5, y - s * .55, fill=(232, 204, 150), a=a)
    house(pen, x, y - s * .14, s * .36, col=TEAL, a=a)


def crate(pen, x, top, w, h, a=255):
    pen.rect(x - w / 2, top, x + w / 2, top + h, fill=(132, 92, 52), a=a)
    for i in range(4):
        y = top + i * h / 4
        pen.rect(x - w / 2, y + 4, x + w / 2, y + h / 4 - 4, fill=(150, 106, 62), a=a)
    for sx in (-1, 1):
        pen.rect(x + sx * w / 2 - 18 if sx > 0 else x - w / 2, top, x + sx * w / 2 if sx > 0 else x - w / 2 + 18, top + h,
                 fill=(104, 70, 40), a=a)
    pen.line([(x - w / 2 + 18, top + h - 10), (x + w / 2 - 18, top + 10)], (104, 70, 40), 16, a)


class BondBundle(Kind):
    def __init__(self, scene, spec):
        super().__init__(scene, spec)
        p = self.p
        self.mode = _mode("bond_bundle", p)
        self.at = float(p.get("at", 0))
        self.word = str(scene.sc.get("cam", "pull"))
        if self.mode == "pass":
            self.out = self.at + float(p.get("out_at", .6))
            self.ev(self.at + .05, "m_draw")
            self.ev(self.out, "m_pan")
            self.ev(self.out + .7, "m_thud")
            self.ev(self.t_exit(0), "m_ping")
        elif self.mode == "stamp":
            self.st = self.at + float(p.get("stamp_at", 1.1))
            self.inv = max(1, min(int(p.get("investors", 3)), 4))
            self.ev(self.at + .05, "m_draw")
            self.ev(self.st - .25, "m_thud")
            self.ev(self.st, "m_thud")
            self.ev(self.st + .4, "m_pan")
            self.ev(self.st + 1.1, "m_ping")
        else:
            self.cut = self.at + float(p.get("cut_at", 1.0))
            self.ev(self.at + .05, "m_draw")
            self.ev(self.cut, "m_thud")
            self.ev(self.cut + .6, "m_ping")

    def frame(self, t):
        return {"pass": self.frame_pass, "stamp": self.frame_stamp, "cutoff": self.frame_cutoff}[self.mode](t)

    # -- pass
    def t_exit(self, i):
        return self.out + .35 + i * .55 + 1.25

    def folder_x(self, t, i):
        t0 = self.out + i * .55
        if t < t0:
            return 260 if i == 0 else None
        f = prog(t, t0, t0 + .35)
        if f < 1:
            return lerp(260 if i == 0 else 380, 520, ease(f))
        return lerp(520, 1640, prog(t, t0 + .35, t0 + .35 + 1.25))

    def frame_pass(self, t):
        im = lit_rd(cx=W * .5, cy=H * .4, a=140, col=(40, 92, 110))
        drift_grid(im, t, a=18)
        pen = Pen()
        pen.rect(0, 780, W, H, fill=(22, 28, 36))                      # floor
        im.alpha_composite(shelves())
        pen.rect(1430, 180, 1770, 210, fill=(120, 132, 146))            # back door frame + light outside
        pen.rect(1450, 200, 1750, 700, fill=(14, 20, 28))
        dk = ease(prog(t, self.out + .5, self.out + .9))
        pen.rect(1470, 220, 1730, 700, fill=mix((30, 40, 52), (255, 226, 170), dk))
        if dk > 0:
            for j in range(5):
                pen.rect(1490 + j * 50, 270, 1520 + j * 50, 700, fill=(255, 240, 210), a=int(60 * dk))
        dw = 260 * (1 - dk * .82)                                       # the door swings open (narrows)
        pen.rect(1470, 220, 1470 + dw, 700, fill=(70, 84, 104))
        pen.ell(1470 + dw - 24, 470, 12, fill=GOLD)
        # back-office desk (left)
        pen.rect(40, 630, 440, 664, fill=(150, 104, 66))
        pen.rect(60, 664, 420, 800, fill=(96, 64, 40))
        # conveyor
        pen.rect(440, 660, 1480, 704, fill=(46, 52, 62))
        off = (t * 300) % 60
        for x in np.arange(440 - 60 + off, 1480, 60):
            pen.line([(x, 660), (x + 22, 660)], (110, 118, 130), 6)
        for x in np.arange(470, 1480, 100):
            pen.ell(x, 704, 24, fill=(70, 76, 88))
            an = t * 12
            pen.line([(x - 20 * math.cos(an), 704 - 20 * math.sin(an)), (x + 20 * math.cos(an), 704 + 20 * math.sin(an))], (140, 146, 156), 4)
        for x in (520, 980, 1400):
            pen.rect(x - 12, 726, x + 12, 860, fill=(40, 46, 56))
        im.alpha_composite(pen.image())
        im.alpha_composite(stage_pool(1600, 460, 280, 300, int(130 * dk), (255, 220, 160)))
        pen = Pen()
        for i in range(3):
            x = self.folder_x(t, i)
            if x is None:
                continue
            a = 255 if x < 1500 else int(255 * max(0.0, 1 - (x - 1500) / 120))
            if a <= 0:
                continue
            y = 656
            if i == 0 and t < self.out + .35:
                y = lerp(630, 656, ease(prog(t, self.out, self.out + .35)))
            folder(pen, x, y, 230 if i == 0 else 180, a)
        motes(pen, t, n=18, seed=9)
        im.alpha_composite(pen.image())
        return finish_cam(im, self.word, t, self.d, self.src)

    # -- stamp
    def frame_stamp(self, t):
        im = lit_rd(cx=W * .45, cy=H * .42, a=150, col=(36, 90, 108))
        drift_grid(im, t, a=18)
        cx, top, cw, chh = 480, 540, 460, 250
        st = self.st
        flash = max(0.0, 1 - (t - st) / .35) if t >= st else 0.0
        pen = Pen()
        pen.rect(0, 800, W, H, fill=(22, 28, 36))
        pen.ell(cx, top + chh + 10, 300, 30, fill=(0, 0, 0), a=100)
        im.alpha_composite(pen.image())
        if t < st:
            pen = Pen()
            crate(pen, cx, top, cw, chh)
            im.alpha_composite(pen.image())
            pen = Pen()                                                 # house cards fly in (behind the lid line)
            rng = np.random.default_rng(5)
            for i in range(12):
                t0 = self.at + i * .05
                f = prog(t, t0, t0 + .45)
                if f <= 0:
                    continue
                sx, sy = rng.uniform(-200, 1500), rng.uniform(-150, 200)
                ex, ey = cx + rng.uniform(-170, 170), top + 30
                k = ease(f)
                x = lerp(sx, ex, k)
                y = lerp(sy, ey, k) - math.sin(k * math.pi) * 160
                a = 255 if f < 1 else 0
                if a:
                    card_house(pen, x, y, 90, a)
            im.alpha_composite(pen.image())
            lid = ease(prog(t, st - .45, st - .25))                     # lid drops and slams
            pen = Pen()
            ly = lerp(top - 360, top - 30, lid)
            pen.rect(cx - cw / 2 - 16, ly, cx + cw / 2 + 16, ly + 34, fill=(150, 106, 62), a=int(255 * min(lid * 3, 1)))
            im.alpha_composite(pen.image())
        else:
            slide = ease(prog(t, st + .4, st + 1.1))
            bx = lerp(cx, 720, slide)
            sc = lerp(1.0, .52, slide)
            b = bond_img("mortgage", 600, 380).resize((int(600 * sc), int(380 * sc)))
            sq = out_back(prog(t, st, st + .3))
            b = b.resize((max(int(b.width * (1.25 - .25 * sq)), 1), max(int(b.height * (.7 + .3 * sq)), 1)))
            glow(im, "rect", (bx - b.width / 2 - 20, top + chh / 2 - b.height / 2 - 20, bx + b.width / 2 + 20, top + chh / 2 + b.height / 2 + 20),
                 TEAL, 110, 30)
            im.alpha_composite(b, (int(bx - b.width / 2), int(top + chh / 2 - b.height / 2)))
            pen = Pen()
            seal(pen, bx - b.width * .28, top + chh / 2, 70 * sc, "house", TEAL_L, k=t)
            im.alpha_composite(pen.image())
        # the gold stamp
        sf = prog(t, st - .3, st)
        up = ease(prog(t, st + .15, st + .5))
        if t > st - .3 and up < 1:
            sy = lerp(-200, top - 160, ease(sf)) - up * 400
            pen = Pen()
            pen.rect(cx - 30, sy - 170, cx + 30, sy, fill=(80, 60, 30))
            pen.ell(cx, sy - 190, 56, fill=(110, 80, 40))
            pen.rect(cx - 140, sy, cx + 140, sy + 90, fill=GOLD)
            pen.rect(cx - 150, sy + 90, cx + 150, sy + 120, fill=mix(GOLD, (0, 0, 0), .3))
            im.alpha_composite(pen.image())
        if flash > 0:
            glow(im, "ell", (cx - 400, top - 200, cx + 400, top + chh + 200), (255, 236, 170), 200 * flash, 50)
        # investors (right) wait for the bond
        pen = Pen()
        for i in range(self.inv):
            x = 1290 - (self.inv - 1 - i) * 160
            got = t > st + 1.0
            suit_person(pen, x, 850, 540, t, suit=SUITS[(i + 1) % len(SUITS)], skin=SKIN[i % 3], hs=("short", "bald", "long")[i % 3],
                        hc=HAIR[(i + 1) % len(HAIR)], tie=(GOLD, TEAL, RED)[i % 3], k=i * 1.3, expr="grin" if got else "neutral",
                        gaze=-1.0)
        im.alpha_composite(pen.image())
        return finish_cam(im, self.word, t, self.d, self.src)

    # -- cutoff
    def arc_pt(self, u):
        x0, y0, x1, y1 = 470, 560, 1010, 610
        return lerp(x0, x1, u), lerp(y0, y1, u) - math.sin(u * math.pi) * 300

    def frame_cutoff(self, t):
        im = lit_rd(cx=W * .45, cy=H * .45, a=150, col=(36, 90, 108))
        drift_grid(im, t, a=18)
        pen = Pen()
        pen.rect(0, 760, W, H, fill=(22, 30, 38))
        pen.line([(0, 760), (W, 760)], mix(TEAL, (0, 0, 0), .3), 3)
        pen.ell(350, 762, 220, 20, fill=(0, 0, 0), a=100)
        house(pen, 350, 760, 300, col=TEAL)
        im.alpha_composite(pen.image())
        cut = self.cut
        xu = .55                                                        # where the stream snaps
        pen = Pen()
        spawn = .08
        tt = self.at - 1.2
        i = 0
        while tt < t:                                                   # big coins along the arc
            age = t - tt
            u = age / 1.1
            if tt < cut:
                if u <= 1:
                    x, y = self.arc_pt(u)
                    coin(pen, x, y, 26)
            else:
                if u <= xu:
                    x, y = self.arc_pt(u)
                    coin(pen, x, y, 26)
                else:                                                   # blocked: falls away below the X
                    fall = (u - xu) * 1.1
                    x, y = self.arc_pt(xu)
                    x += 60 * fall + 10 * (i % 3)
                    y += 900 * fall * fall + 30 * fall
                    if y < 800:
                        coin(pen, x, y, 26, a=int(255 * max(0.0, 1 - fall * 1.2)))
            i += 1
            tt += spawn
        if t > cut + .3:                                                # the thin trickle that is left
            tt = cut + .3
            while tt < t:
                u = (t - tt) / 1.1
                if u <= 1:
                    x, y = self.arc_pt(u)
                    coin(pen, x, y, 11, a=230)
                tt += .42
        im.alpha_composite(pen.image())
        if t > cut:                                                     # red X snaps in
            f = out_back(prog(t, cut, cut + .25))
            x, y = self.arc_pt(xu)
            pen = Pen()
            s = 70 * f
            pen.line([(x - s, y - s), (x + s, y + s)], RED, 26)
            pen.line([(x - s, y + s), (x + s, y - s)], RED, 26)
            im.alpha_composite(pen.image())
            glow(im, "ell", (x - 120, y - 120, x + 120, y + 120), RED, 120 * max(0.3, 1 - (t - cut)), 30)
        # investor: catches coins, then shrugs
        sh = ease(prog(t, cut + .5, cut + .85))
        pen = Pen()
        ix, ih, ify = 1140, 640, 900
        sy, hip = body_bob(ix, ify, ih, t, 2.1)
        catch = (1010, 640 + 6 * math.sin(t * 8))
        hl = (lerp(catch[0], ix - 210, sh), lerp(catch[1], sy - 30, sh))
        hr = (ix + 210, sy - 30) if sh > 0 else None
        if hr is not None:
            hr = (lerp(ix + 120, ix + 210, sh), lerp(hip, sy - 30, sh))
        suit_person(pen, ix, ify, ih, t, suit=SUITS[2], skin=SKIN[1], hs="short", hc=HAIR[2], tie=GOLD, k=2.1,
                    expr="puzzled" if sh > .2 else "grin", hl=hl, hr=hr, gaze=-1.0 if sh < .5 else 0.0)
        im.alpha_composite(pen.image())
        return finish_cam(im, self.word, t, self.d, self.src)


# ----------------------------------------------------------------------------- scale
class Scale(Kind):
    def __init__(self, scene, spec):
        super().__init__(scene, spec)
        p = self.p
        self.mode = _mode("scale", p)
        self.at = float(p.get("at", 0))
        self.word = str(scene.sc.get("cam", "drift"))
        self.ev(self.at + .05, "m_draw")
        if self.mode == "both":
            self.le = max(float(p.get("look_every", .9)), .3)
            k = 1
            while self.at + self.le * k < self.d - .2:
                self.ev(self.at + self.le * k, "m_ping")
                k += 1
        else:
            self.a, self.b = float(p.get("a", 2452.47)), float(p.get("b", 2701.63))
            self.tip = self.at + float(p.get("tip_at", .6))
            self.ev(self.tip + .35, "m_thud")
            self.ev(self.tip + 1.0, "m_ping")

    def beam(self, pen, px, py, L, ang, a=255):
        """beam + pivot; returns the two hang points (left, right)."""
        ca, sa = math.cos(ang), math.sin(ang)
        l, r = (px - L * ca, py - L * sa), (px + L * ca, py + L * sa)
        pen.line([l, r], (196, 200, 210), 18, a)
        pen.line([l, r], (236, 238, 242), 5, a)
        pen.ell(px, py, 26, fill=GOLD, a=a)
        pen.ell(px, py, 10, fill=mix(GOLD, (0, 0, 0), .4), a=a)
        for q in (l, r):
            pen.ell(q[0], q[1], 12, fill=(196, 200, 210), a=a)
        return l, r

    def pan(self, pen, hx, hy, drop, w=240, a=255):
        """chains from the hang point + shallow bowl; returns the bowl rim y."""
        ry = hy + drop
        for s in (-1, 0, 1):
            pen.line([(hx, hy), (hx + s * w * .45, ry)], (170, 176, 186), 3, a)
        pen.poly([(hx - w / 2, ry), (hx + w / 2, ry), (hx + w * .36, ry + 36), (hx - w * .36, ry + 36)], (186, 192, 202), a)
        pen.ell(hx, ry, w / 2, 14, fill=(214, 218, 226), a=a)
        return ry

    def frame(self, t):
        im = lit_rd(cx=W * .46, cy=H * .4, a=150, col=(36, 92, 108))
        drift_grid(im, t, a=16)
        if self.mode == "both":
            return self.frame_both(im, t)
        return self.frame_bills(im, t)

    def frame_both(self, im, t):
        px, py, L = 960, 210, 520
        ang = .045 * math.sin(t * 2.2)
        pen = Pen()
        pen.rect(0, 900, W, H, fill=(22, 30, 38))
        pen.rect(px - 14, py, px + 14, 900, fill=(170, 176, 186))
        pen.poly([(px - 160, 900), (px + 160, 900), (px + 110, 856), (px - 110, 856)], (130, 136, 148))
        l, r = self.beam(pen, px, py, L, ang)
        rl = self.pan(pen, l[0], l[1], 300, w=320)
        rr = self.pan(pen, r[0], r[1], 300, w=320)
        im.alpha_composite(pen.image())
        # what he looks at glows
        ph = (t - self.at) / self.le
        g = max(-1.0, min(1.0, math.sin(ph * math.pi + math.pi / 2) * -3))
        gl = (1 - g) / 2
        glow(im, "ell", (l[0] - 220, rl - 240, l[0] + 220, rl + 50), TEAL, 150 * gl, 34)
        glow(im, "ell", (r[0] - 220, rr - 240, r[0] + 220, rr + 50), GOLD, 150 * (1 - gl), 34)
        bm = bond_img("mortgage", 340, 212)
        bt = bond_img("treasury", 340, 212)
        im.alpha_composite(bm, (int(l[0] - 170), int(rl - 210)))
        im.alpha_composite(bt, (int(r[0] - 170), int(rr - 210)))
        pen = Pen()
        seal(pen, l[0] - 92, rl - 104, 52, "house", TEAL_L, k=t)
        seal(pen, r[0] - 92, rr - 104, 52, "eagle", (250, 210, 90), k=-t)
        # investor with briefcase in front of the post, looking left / right
        ix, ih, ify = 960, 720, 1120
        sy, hip = body_bob(ix, ify, ih, t, .5)
        bx, by = ix + .2 * ih, hip + .05 * ih
        suit_person(pen, ix, ify, ih, t, suit=SUITS[1], skin=SKIN[2], hs="short", hc=HAIR[1], tie=GOLD, k=.5, expr="puzzled",
                    gaze=g * 1.4, hr=(bx, by))
        pen.rect(bx - 70, by + 10, bx + 70, by + 110, fill=(92, 58, 34))
        pen.rect(bx - 70, by + 10, bx + 70, by + 24, fill=(120, 80, 48))
        pen.rect(bx - 24, by - 6, bx + 24, by + 10, outline=(60, 40, 24), width=6)
        motes(pen, t, n=16, seed=21)
        im.alpha_composite(pen.image())
        return finish_cam(im, self.word, t, self.d, self.src)

    def frame_bills(self, im, t):
        px, py, L = 860, 200, 470
        tip = ease(prog(t, self.tip, self.tip + .45))
        wob = math.exp(-max(t - self.tip - .45, 0) * 3) * math.sin((t - self.tip) * 14) * .02 if t > self.tip + .45 else 0.0
        ang = (.03 * math.sin(t * 2.4)) * (1 - tip) + .17 * tip + wob
        pen = Pen()
        pen.rect(0, 920, W, H, fill=(22, 30, 38))
        pen.rect(px - 16, py, px + 16, 920, fill=(170, 176, 186))
        pen.poly([(px - 180, 920), (px + 180, 920), (px + 120, 872), (px - 120, 872)], (130, 136, 148))
        l, r = self.beam(pen, px, py, L, ang)
        rl = self.pan(pen, l[0], l[1], 330, w=360)
        rr = self.pan(pen, r[0], r[1], 330, w=360)
        im.alpha_composite(pen.image())
        bw, bh = 380, 240
        ago = bill_paper(warm=True).resize((bw, bh))
        now = bill_paper(warm=False).resize((bw, int(bh * self.b / self.a)))
        im.alpha_composite(ago, (int(l[0] - bw / 2), int(rl - bh - 4)))
        ny = int(rr - now.height - 4)
        im.alpha_composite(now, (int(r[0] - bw / 2), ny))
        extra = now.height - bh                                         # the extra slice on today's bill
        rf = prog(t, self.tip + .3, self.tip + .6)
        if rf > 0:
            glow(im, "rect", (r[0] - bw / 2 - 10, ny - 10, r[0] + bw / 2 + 10, ny + extra + 10), RED, 160 * rf * (.75 + .25 * math.sin(t * 6)), 18)
            pen = Pen()
            pen.rect(r[0] - bw / 2, ny, r[0] + bw / 2, ny + max(extra, 14), fill=RED, a=int(220 * rf))
            im.alpha_composite(pen.image())
        cf = prog(t, self.tip + .4, self.tip + 1.0)
        if cf > 0:
            v = (self.b - self.a) * ease(cf)
            money_counter(im, r[0], ny - 120, v, 84, col=RED, a=int(255 * min(cf * 3, 1)), plus=True, w=340)
        pen = Pen()
        motes(pen, t, n=16, seed=23)
        im.alpha_composite(pen.image())
        return finish_cam(im, self.word, t, self.d, self.src)


# ----------------------------------------------------------------------------- bond_card
def shield_w(yy):
    """half-width factor of the shield at height fraction yy (0 top .. 1 tip)."""
    return 1.0 if yy < .42 else max(0.0, 1 - ((yy - .42) / .58) ** 1.7) ** .8


class BondCard(Kind):
    def __init__(self, scene, spec):
        super().__init__(scene, spec)
        p = self.p
        self.mode = _mode("bond_card", p)
        self.at = float(p.get("at", 0))
        self.word = str(scene.sc.get("cam", "push"))
        self.ev(self.at + .05, "m_draw")
        if self.mode == "mortgage":
            self.ce = max(float(p.get("coupon_every", .5)), .2)
            self.coupons = [self.at + .35 + i * self.ce for i in range(8) if self.at + .35 + i * self.ce < self.d - .2]
            for c in self.coupons[:4]:
                self.ev(c + .5, "m_ping")
        elif self.mode == "treasury":
            self.n = max(2, min(int(p.get("years", 10)), 30))
            self.s0, self.s1 = self.at + .3, self.d - .25
            self.ev(self.t_seg(self.n // 2 - 1), "m_ping")
            self.ev(self.t_seg(self.n - 1), "m_ping")
        else:
            self.sh = self.at + float(p.get("shield_at", .5))
            self.plates = [self.sh + .3 + i * .22 for i in range(6)]
            self.ev(self.sh, "m_draw")
            for i in (0, 2, 5):
                self.ev(self.plates[i], "m_thud")
            self.ev(self.plates[-1] + .3, "m_ping")

    def t_seg(self, i):
        return self.s0 + (i + 1) / self.n * (self.s1 - self.s0)

    def card(self, im, kind, cx, cy, w, h, t, tilt):
        b = bond_img(kind, w, h).rotate(tilt, expand=True, resample=Image.BICUBIC)
        glow(im, "rect", (cx - w / 2 - 20, cy - h / 2 - 20, cx + w / 2 + 20, cy + h / 2 + 20), TEAL if kind == "mortgage" else GOLD,
             90 + 30 * math.sin(t * 3), 40)
        im.alpha_composite(b, (int(cx - b.width / 2), int(cy - b.height / 2)))
        pen = Pen()
        sc_ = TEAL_L if kind == "mortgage" else (250, 210, 90)
        sx = cx - w * .28 * math.cos(math.radians(tilt))
        sy_ = cy + w * .28 * math.sin(math.radians(tilt))
        seal(pen, sx, sy_, h * .25, "house" if kind == "mortgage" else "eagle", sc_, k=t)
        im.alpha_composite(pen.image())
        glow(im, "ell", (sx - h * .3, sy_ - h * .3, sx + h * .3, sy_ + h * .3), sc_, 80 + 60 * math.sin(t * 4), 22)

    def frame(self, t):
        im = lit_rd(cx=W * .44, cy=H * .42, a=150, col=(36, 92, 108) if self.mode != "treasury" else (96, 84, 46))
        drift_grid(im, t, col=TEAL if self.mode != "treasury" else GOLD, a=16)
        pen = Pen()
        motes(pen, t, n=20, seed=31, col=TEAL_L if self.mode != "treasury" else (250, 220, 130))
        im.alpha_composite(pen.image())
        return {"mortgage": self.frame_mortgage, "treasury": self.frame_treasury, "risk": self.frame_risk}[self.mode](im, t)

    def frame_mortgage(self, im, t):
        cx, cy, w, h = 830, 390, 1040, 600
        tilt = 3 * math.sin(t * .9)
        self.card(im, "mortgage", cx, cy, w, h, t, tilt)
        pen = Pen()
        n = 8
        sw = (w - 80) / n
        y0 = cy + h / 2 + 8
        for i in range(n):                                              # coupon stubs (torn ones are gone)
            gone = i < len(self.coupons) and t > self.coupons[i]
            if gone:
                continue
            x = cx - w / 2 + 40 + i * sw
            pen.rect(x + 4, y0, x + sw - 4, y0 + 70, fill=mix(TEAL, (0, 0, 0), .35))
            pen.ell(x + sw / 2, y0 + 35, 20, outline=TEAL_L, width=3)
            dashed(pen, (x + 4, y0), (x + sw - 4, y0), (200, 220, 220), 2, 200, 6, 5)
        # torn coupons fall as coins onto a pile
        pile = 0
        for i, c in enumerate(self.coupons):
            if t <= c:
                continue
            x0 = cx - w / 2 + 40 + (i + .5) * sw
            q = t - c
            fall = min(q / .55, 1)
            y = lerp(y0 + 35, 960 - pile * 16, fall ** 2)
            x = lerp(x0, 640 + (i % 3) * 40, fall)
            rx = 46 * (abs(math.cos(q * 9)) * (1 - fall) + fall) + 4
            coin(pen, x, y, rx)
            if fall >= 1:
                pile += 1
        im.alpha_composite(pen.image())
        return finish_cam(im, self.word, t, self.d, self.src)

    def frame_treasury(self, im, t):
        cx, cy, w, h = 830, 380, 1000, 580
        self.card(im, "treasury", cx, cy, w, h, t, 2 * math.sin(t * .8))
        x0, x1, y = cx - w / 2, cx + w / 2, cy + h / 2 + 60
        gap = 10
        sw = (x1 - x0 - gap * (self.n - 1)) / self.n
        pen = Pen()
        for i in range(self.n):
            xs = x0 + i * (sw + gap)
            pen.rect(xs, y, xs + sw, y + 60, fill=(40, 36, 26))
            ts = self.t_seg(i)
            f = prog(t, ts - (self.s1 - self.s0) / self.n, ts)
            if f > 0:
                pen.rect(xs, y, xs + sw * ease(f), y + 60, fill=GOLD)
            pen.rect(xs, y, xs + sw, y + 60, outline=mix(GOLD, (0, 0, 0), .3), width=3)
        im.alpha_composite(pen.image())
        done = sum(1 for i in range(self.n) if t >= self.t_seg(i))
        if done:
            xe = x0 + done * (sw + gap) - gap
            glow(im, "rect", (xe - 60, y - 10, xe + 10, y + 70), (255, 230, 140), 160, 18)
        return finish_cam(im, self.word, t, self.d, self.src)

    def frame_risk(self, im, t):
        cx, cy, w, h = 800, 440, 760, 460
        self.card(im, "mortgage", cx, cy, w, h, t, 2 * math.sin(t * .8))
        sx, top, sh, sw = cx, cy - 300, 600, 330                       # heater shield over the bond
        f = prog(t, self.sh, self.sh + .35)
        if f <= .04:
            return finish_cam(im, self.word, t, self.d, self.src)
        ys = np.linspace(0, 1, 40)
        outline = ([(sx - sw * shield_w(v), top + v * sh) for v in ys] + [(sx + sw * shield_w(v), top + v * sh) for v in ys[::-1]]
                   + [(sx - sw, top)])
        m = max(3, int(len(outline) * ease(f)))
        glow(im, "line", outline[:m], AMBER, 130, 16, 22)
        pen = Pen()
        pen.line(outline[:m], AMBER, 12)
        im.alpha_composite(pen.image())
        pen = Pen()
        bands = (0, .3, .62, 1.0)
        for i, pt in enumerate(self.plates):                            # plates snap on, 2 per band
            k = prog(t, pt, pt + .2)
            if k <= 0:
                continue
            row, side = i // 2, (-1, 1)[i % 2]
            b0, b1 = bands[row] + .014, bands[row + 1] - .014
            vv = np.linspace(b0, b1, 16)
            poly = [(sx + side * 8, top + v * sh) for v in vv] + [(sx + side * (sw * shield_w(v) - 12), top + v * sh) for v in vv[::-1]]
            dy = (1 - out_back(k)) * -70
            poly = [(x, y + dy) for x, y in poly]
            a = int(205 * min(k * 2, 1))
            pen.poly(poly, mix(AMBER, (255, 255, 255), .1) if side < 0 else mix(AMBER, (0, 0, 0), .12), a)
            pen.line([poly[0], poly[len(vv) * 2 - 1]], mix(AMBER, (255, 255, 255), .55), 5, a)     # lit top bevel
            for q in (poly[0], poly[len(vv) * 2 - 1]):                  # rivets
                pen.ell(q[0] - side * 18, q[1] + 18, 7, fill=mix(AMBER, (60, 30, 0), .4), a=a)
        im.alpha_composite(pen.image())
        if t > self.plates[-1] + .2:                                    # rim closes, a boss lands, sheen sweeps
            pen = Pen()
            pen.line(outline, mix(AMBER, (255, 255, 255), .25), 14)
            kb = out_back(prog(t, self.plates[-1] + .2, self.plates[-1] + .45))
            pen.ell(sx, top + sh * .42, 64 * kb, fill=mix(AMBER, (80, 40, 0), .35))
            pen.ell(sx, top + sh * .42, 64 * kb, outline=mix(AMBER, (255, 255, 255), .5), width=6)
            house(pen, sx, top + sh * .42 + 26 * kb, 62 * kb, col=TEAL_L)
            im.alpha_composite(pen.image())
            q = ((t - self.plates[-1] - .2) * .9) % 1.2
            xx = sx - sw + q * 2 * sw
            glow(im, "line", [(xx - 60, top + sh * .9), (xx + 60, top + 20)], (255, 240, 200), 110, 14, 40)
        return finish_cam(im, self.word, t, self.d, self.src)


# ----------------------------------------------------------------------------- yield_desk
class YieldDesk(Kind):
    BOX = (330, 90, 1330, 690)

    def __init__(self, scene, spec):
        super().__init__(scene, spec)
        p = self.p
        self.mode = _mode("yield_desk", p)
        self.at = float(p.get("at", 0))
        self.word = str(scene.sc.get("cam", "push"))
        self.values = [float(v) for v in (p.get("values") or [])]
        rng = np.random.default_rng({"live": 3, "odds": 5, "flat": 7, "watch": 9, "jolt": 11}[self.mode])
        self.noise = np.cumsum(rng.normal(0, 1, 900)).astype(np.float32)
        self.noise -= np.convolve(self.noise, np.ones(60) / 60, mode="same")
        self.noise /= max(float(np.abs(self.noise).max()), 1e-6)
        self.tape = rng.random((80, 2)).astype(np.float32)
        self.ev(self.at + .02, "m_draw")
        if self.mode == "live":
            self.ev(self.at + .9, "m_ping")
            self.ev(self.at + 1.9, "m_ping")
        elif self.mode == "odds":
            self.sw = self.at + float(p.get("swing_at", .4))
            self.to = min(max(float(p.get("to", .95)), 0.0), 1.0)
            self.ev(self.sw, "m_pan")
            self.ev(self.sw + .45, "m_ping")
        elif self.mode == "flat":
            self.mk = self.at + float(p.get("mark_at", .4))
            self.ev(self.mk, "m_thud")
            self.ev(self.mk + .8, "m_ping")
        elif self.mode == "watch":
            self.sp = self.at + float(p.get("spot_at", .3))
            self.ev(self.sp, "m_pan")
            self.ev(self.sp + .9, "m_ping")
        else:
            self.jo = self.at + float(p.get("jolt_at", 1.6))
            self.ev(self.jo, "m_thud")
            self.ev(self.jo + .3, "m_ping")

    # line value (screen units -1..1) at screen fraction x for time t
    def yv(self, x, t):
        n = self.noise
        if self.mode == "live":
            j = (x * 300 + t * 160) % (len(n) - 1)
            return float(n[int(j)]) * .55 + .12 * math.sin(x * 9 + t * 3)
        base = float(n[int(x * 300) % (len(n) - 1)]) * .08
        if self.mode == "jolt":
            xj = self.xhead(self.jo)
            if x > xj:
                return base + .62 * (1 - math.exp(-(x - xj) * 40)) - .1 * math.exp(-(x - xj) * 6)
        return base

    def xhead(self, t):
        if self.mode in ("flat", "jolt"):
            return min(.35 + .65 * (t - self.at) / max(self.d - self.at, .5), 1.0)
        return 1.0

    def bg(self, t):
        im = lit_rd(cx=W * .42, cy=H * .36, a=150, col=(40, 80, 104))
        pen = Pen()
        pen.poly([(0, 870), (W, 870), (W, H), (0, H)], (16, 20, 26))
        pen.line([(0, 870), (W, 870)], mix(GOLD, (0, 0, 0), .4), 3)
        pen.rect(560, 940, 1160, 1010, fill=(28, 32, 40))
        for i in range(22):
            for j in range(3):
                pen.rect(572 + i * 26, 948 + j * 20, 590 + i * 26, 962 + j * 20, fill=(44, 50, 60))
        pen.rect(1210, 900, 1270, 980, fill=(70, 74, 82))               # mug
        im.alpha_composite(pen.image())
        for sx, sy, w, h, seed in ((20, 240, 280, 420, 0), (1380, 110, 480, 420, 40)):
            im.alpha_composite(self.side(w, h, t, seed), (sx, sy))
        pen = Pen()
        for j in range(3):                                              # mug steam
            ph = (t * .6 + j / 3) % 1
            pen.line([(1240 + 10 * math.sin(ph * 9 + j), 890 - ph * 90), (1240 + 10 * math.sin(ph * 9 + j + 1), 870 - ph * 90)],
                     (200, 210, 220), 4, int(120 * (1 - ph)))
        im.alpha_composite(pen.image())
        return im

    def side(self, w, h, t, seed):
        s = Image.new("RGBA", (w, h), (10, 18, 26, 255))
        s.alpha_composite(stage_pool(w / 2, h / 2, w * .8, h * .8, 120, (40, 70, 92), size=(w, h)))
        d = ImageDraw.Draw(s)
        rh = 34
        sp = 120 if not (self.mode == "jolt" and t > self.jo) else 420
        off = (t * sp + seed) % rh
        for i in range(h // rh + 2):
            y = h - (i * rh + off) - 10
            j = int((i + int((t * sp + seed) // rh)) % 80)
            ln = 60 + self.tape[j, 0] * (w - 160)
            up = self.tape[j, 1] < .5
            c = GOLD if up else TEAL
            d.polygon([(22, y + 7), (42, y + 7), (32, y - 9)] if up else [(22, y - 9), (42, y - 9), (32, y + 7)], fill=c + (230,))
            d.rectangle((58, y - 7, 58 + ln, y + 5), fill=c + (120,))
        d.rectangle((0, 0, w - 1, h - 1), outline=(46, 64, 80, 255), width=4)
        return s

    def screen(self, t, lit=1.0):
        x0, y0, x1, y1 = self.BOX
        w, h = x1 - x0, y1 - y0
        s = Image.new("RGBA", (w, h), (8, 16, 24, 255))
        s.alpha_composite(stage_pool(w / 2, h * .5, w * .9, h * .9, 140, (40, 80, 104), size=(w, h)))
        p = Pen(w, h)
        for gy in np.linspace(140, h - 60, 5):
            p.line([(90, gy), (w - 50, gy)], (30, 48, 62), 1.5)
        for gx in np.arange(90, w - 50, 90):
            p.line([(gx, 140), (gx, h - 60)], (24, 40, 52), 1.2)
        s.alpha_composite(p.image())
        if self.mode == "odds":
            self.dial(s, t)
        else:
            self.line(s, t)
        chip(s, (100, 60), "10Y", 30, GOLD)
        hot = max(0.0, 1 - (t - self.jo) / .5) if self.mode == "jolt" and t >= self.jo else 0.0
        d = ImageDraw.Draw(s)
        d.rectangle((0, 0, w - 1, h - 1), outline=mix(mix((40, 60, 76), GOLD, .3), (255, 240, 200), hot) + (255,), width=6)
        if hot > 0:
            s.alpha_composite(Image.new("RGBA", (w, h), (255, 236, 180, int(120 * hot))))
        if lit < 1:
            s.alpha_composite(Image.new("RGBA", (w, h), (0, 0, 0, int(200 * (1 - lit)))))
        return s

    def line(self, s, t):
        w, h = s.size
        px0, px1, py0, py1 = 90, w - 50, 150, h - 70
        mid = (py0 + py1) / 2 + (60 if self.mode == "jolt" else 0)
        amp = (py1 - py0) * .38
        xe = self.xhead(t)
        xs = np.linspace(0, xe, max(int(220 * xe), 2))
        pts = [(px0 + (px1 - px0 - 40) * float(x), mid - amp * self.yv(float(x), t)) for x in xs]
        if self.mode == "flat" and t > self.mk - .2:                    # the announcement marker
            xm = px0 + (px1 - px0 - 40) * self.xhead(self.mk + .3)
            f = ease(prog(t, self.mk - .2, self.mk + .1))
            p = Pen(w, h)
            dashed(p, (xm, py0 - 30), (xm, lerp(py0 - 30, py1, f)), (210, 214, 224), 4, 230)
            gx, gy = xm, py0 - 52
            p.line([(gx - 26, gy - 26), (gx + 10, gy + 10)], (150, 110, 70), 10)
            p.rect(gx - 50, gy - 46, gx - 4, gy - 22, fill=(176, 130, 80))
            s.alpha_composite(p.image())
        gl = _layer(w, h)
        gd = ImageDraw.Draw(gl)
        if len(pts) > 1:
            gd.line(pts, fill=GOLD + (255,), width=18, joint="curve")
        soft(s, gl, 11)
        d = ImageDraw.Draw(s)
        if len(pts) > 1:
            d.line(pts, fill=GOLD + (255,), width=6, joint="curve")
        hx, hy = pts[-1]
        pr = 12 + 6 * math.sin(t * 9)
        d.ellipse((hx - pr, hy - pr, hx + pr, hy + pr), outline=WHITE + (200,), width=3)
        d.ellipse((hx - 9, hy - 9, hx + 9, hy + 9), fill=WHITE + (255,))
        if self.values:                                                 # readout flickers through the given values
            v = self.values[int((t - self.at) * 7) % len(self.values)] if t >= self.at else self.values[0]
            text(s, (w - 70, 66), f"{v:.2f}%", 84, GOLD, anchor="rm")
        elif self.mode == "jolt" and t > self.jo:
            pen = Pen(w, h)
            updown(pen, w - 110, 70, 44 * out_back(prog(t, self.jo, self.jo + .25)), GOLD, True)
            s.alpha_composite(pen.image())

    def dial(self, s, t):
        w, h = s.size
        cx, cy, R = w / 2, h - 110, 330
        k0 = .5
        f = prog(t, self.sw, self.sw + .55)
        v = lerp(k0, self.to, out_back(f) if f < 1 else 1.0) + (.006 * math.sin(t * 13) if f >= 1 else .02 * math.sin(t * 4) * (1 - f))
        v = min(max(v, 0.0), 1.0)
        p = Pen(w, h)
        p.arc(cx, cy, R, 180, 360, (40, 52, 66), 46)
        p.arc(cx, cy, R, 180, 180 + 180 * v, GOLD, 46)
        for i in range(21):                                             # scale ticks
            an = math.radians(180 + i * 9)
            big = i % 5 == 0
            p.line([(cx + math.cos(an) * (R + 34), cy + math.sin(an) * (R + 34)),
                    (cx + math.cos(an) * (R + (64 if big else 48)), cy + math.sin(an) * (R + (64 if big else 48)))], INK, 4 if big else 2)
        # end icons: flat arrow (left) .. gold up arrow (right)
        p.line([(cx - R - 120, cy + 40), (cx - R - 40, cy + 40)], (150, 170, 186), 12)
        p.poly([(cx - R - 40, cy + 22), (cx - R - 8, cy + 40), (cx - R - 40, cy + 58)], (150, 170, 186))
        updown(p, cx + R + 70, cy + 20, 46, GOLD, True)
        an = math.radians(180 + 180 * v)
        p.line([(cx, cy), (cx + math.cos(an) * (R - 50), cy + math.sin(an) * (R - 50))], WHITE, 12)
        p.ell(cx, cy, 30, fill=GOLD)
        s.alpha_composite(p.image())
        if f > 0:                                                       # the up side warms as the needle lands
            gl = _layer(w, h)
            ImageDraw.Draw(gl).ellipse((cx + R * .7 - 120, cy - 170, cx + R * .7 + 160, cy + 60), fill=GOLD + (int(90 * min(f * 2, 1)),))
            soft(s, gl, 30)

    def trader(self, im, t):
        pen = Pen()
        tx = 780
        sit = 0.0
        lean = 0.0
        if self.mode == "jolt":
            sit = out_back(prog(t, self.jo + .05, self.jo + .4))
        if self.mode == "flat":
            lean = ease(prog(t, self.mk + .6, self.mk + 1.0))
        ty = 1110 - 70 * sit + 30 * lean + (14 * (1 - sit) if self.mode == "jolt" else 0)
        rim = GOLD
        pen.ell(tx, ty - 30, 270, 150, fill=(10, 12, 16))
        hy = ty - 230 + 20 * lean
        pen.ell(tx, hy, 95, 110, fill=(14, 16, 20))
        pen.arc(tx, hy, 96, 200, 330, rim, 5, 200)
        if lean > 0:                                                    # shrug: hands up, palms out
            for s in (-1, 1):
                el = (tx + s * (270 + 30 * lean), ty - 90 - 20 * lean)
                hd = (tx + s * (290 + 50 * lean), ty - 200 - 60 * lean)
                pen.line([(tx + s * 200, ty - 70), el, hd], (12, 14, 18), 56)
                pen.ell(hd[0], hd[1], 34, 22, fill=(18, 20, 24))            # flat open palm
                pen.arc(hd[0], hd[1], 35, 190, 350, rim, 4, 170)
        else:                                                           # hands on the keyboard (typing in live)
            for s in (-1, 1):
                ph = math.sin(t * (18 if self.mode == "live" else 3) + (0 if s < 0 else math.pi))
                hd = (tx + s * 200 + 60, 955 - (10 * max(ph, 0) if self.mode == "live" else 0) - 50 * sit)
                pen.line([(tx + s * 210, ty - 80), hd], (12, 14, 18), 54)
                pen.ell(hd[0], hd[1], 30, fill=(18, 20, 24))
        im.alpha_composite(pen.image())

    def frame(self, t):
        im = self.bg(t)
        lit = 1.0
        if self.mode == "watch":
            lit = ease(prog(t, self.sp + .5, self.sp + .9)) * .55 + .45
        im.alpha_composite(self.screen(t, lit), self.BOX[:2])
        self.trader(im, t)
        if self.mode == "watch":                                        # dark room, a spotlight sweeps onto the 10Y screen
            u = ease(prog(t, self.sp, self.sp + .9))
            sx = lerp(260, (self.BOX[0] + self.BOX[2]) / 2, u) + 14 * math.sin(t * 2.2)
            sy = lerp(640, (self.BOX[1] + self.BOX[3]) / 2, u)
            dark = Image.new("L", (W, H), 72)
            ImageDraw.Draw(dark).ellipse((sx - 430, sy - 330, sx + 430, sy + 330), fill=0)
            from PIL import ImageFilter
            dark = dark.filter(ImageFilter.GaussianBlur(60))
            sh = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            sh.putalpha(dark)
            im.alpha_composite(sh)
            gl = _layer()
            ImageDraw.Draw(gl).polygon([(140, -40), (260, -40), (sx + 400, sy + 200), (sx - 400, sy + 200)], fill=(255, 240, 200, 26))
            soft(im, gl, 40)
        if self.mode == "jolt" and t >= self.jo:
            fa = max(0.0, 1 - (t - self.jo) / .4)
            if fa > 0:
                im.alpha_composite(Image.new("RGBA", (W, H), (255, 236, 180, int(70 * fa))))
        shake = max(0.0, 1 - (t - self.jo) / .5) if self.mode == "jolt" and t >= self.jo else 0.0
        return finish_cam(im, self.word, t, self.d, self.src, shake=shake)


# ----------------------------------------------------------------------------- surprise
def thermometer(pen, x, y, s, level, hot=0.0, a=255):
    """glass thermometer standing on its bulb at (x, y); level 0..1, hot = red-hot glow tint."""
    tube = mix((220, 70, 60), (255, 120, 60), hot)
    pen.rect(x - s * .12, y - s, x + s * .12, y - s * .14, fill=(226, 232, 236), a=a)
    pen.ell(x, y - s, s * .12, fill=(226, 232, 236), a=a)
    pen.ell(x, y, s * .22, fill=(226, 232, 236), a=a)
    pen.ell(x, y, s * .16, fill=tube, a=a)
    top = y - s * .14 - (s * .82) * level
    pen.rect(x - s * .055, top, x + s * .055, y - s * .1, fill=tube, a=a)
    for i in range(6):
        yy = y - s * .25 - i * s * .13
        pen.line([(x + s * .12, yy), (x + s * .22, yy)], (180, 188, 196), max(s * .02, 2), a)


def rate_rail_icon(pen, im, x, y, s, level, a=255):
    """small vertical % rail with a teal fill (held in the hand)."""
    pen.rect(x - s * .14, y - s, x + s * .14, y, fill=(16, 26, 40), a=a)
    pen.rect(x - s * .14, y - s * level, x + s * .14, y, fill=TEAL, a=a)
    pen.rect(x - s * .14, y - s, x + s * .14, y, outline=TEAL_L, width=max(s * .03, 2), a=a)


def window_dusk():
    if "rd4_dusk" not in _C:
        im = lit_rd(cx=W * .45, cy=H * .4, a=130, col=(40, 80, 104))
        p = Pen()
        x0, y0, x1, y1 = 140, 70, 1300, 660
        sky = [(255, 170, 110), (150, 110, 150), (40, 60, 100)]
        for i in range(60):
            k = i / 59
            c = mix(sky[0], sky[1], k * 2) if k < .5 else mix(sky[1], sky[2], (k - .5) * 2)
            yy = y1 - (y1 - y0) * k
            p.rect(x0, yy - (y1 - y0) / 59 - 1, x1, yy, fill=c)
        rng = np.random.default_rng(12)
        x = x0
        while x < x1:                                                   # skyline
            bw, bh = rng.uniform(50, 130), rng.uniform(80, 330)
            p.rect(x, y1 - bh, min(x + bw, x1), y1, fill=(24, 30, 48))
            for j in range(int(bh // 40)):
                if rng.random() < .5:
                    wx = x + rng.uniform(10, max(bw - 20, 11))
                    p.rect(wx, y1 - bh + 20 + j * 40, wx + 10, y1 - bh + 34 + j * 40, fill=(255, 210, 130), a=200)
            x += bw + rng.uniform(4, 20)
        p.rect(x0, y0, x1, y1, outline=(200, 206, 214), width=16)
        p.line([((x0 + x1) / 2, y0), ((x0 + x1) / 2, y1)], (200, 206, 214), 10)
        p.line([(x0, (y0 + y1) / 2), (x1, (y0 + y1) / 2)], (200, 206, 214), 8)
        p.rect(0, 700, W, H, fill=(30, 36, 46))
        im.alpha_composite(p.image())
        _C["rd4_dusk"] = im
    return _C["rd4_dusk"].copy()


class Surprise(Kind):
    def __init__(self, scene, spec):
        super().__init__(scene, spec)
        p = self.p
        self.mode = _mode("surprise", p)
        self.at = float(p.get("at", 0))
        self.word = str(scene.sc.get("cam", "drift"))
        if self.mode == "guess":
            self.items = [str(i) for i in (p.get("items") or ["thermometer", "rate"])][:2]
            self.q = [self.at + .4, self.at + 1.0]
            self.ev(self.at + .05, "m_draw")
            for q in self.q:
                self.ev(q, "m_ping")
        else:
            self.items = [str(i) for i in (p.get("items") or ["thermometer_hot", "jobs_weak"])][:3]
            self.ev_ = max(float(p.get("every", 1.5)), .4)
            self.bursts = [self.at + .1 + i * self.ev_ for i in range(len(self.items))]
            self.ev(self.at + .02, "m_draw")
            for b in self.bursts:
                self.ev(b, "m_thud")
                self.ev(b + .2, "m_ping")

    def frame(self, t):
        return self.frame_guess(t) if self.mode == "guess" else self.frame_cards(t)

    def held(self, pen, im, item, x, y, t, hot=0.0):
        if item.startswith("thermometer"):
            thermometer(pen, x, y, 250, .55 + .1 * math.sin(t * 2), hot)
        else:
            rate_rail_icon(pen, im, x, y, 250, .5 + .12 * math.sin(t * 2 + 1))

    def frame_guess(self, t):
        im = window_dusk()
        bob = 26 * math.sin(t * 2.6)
        im.alpha_composite(stage_pool(720, 700, 700, 420, 110, (90, 130, 150)))
        ix, ih, ify = 720, 1180, 1500
        sy, hip = body_bob(ix, ify, ih, t, .9)
        L = (ix - 330, 690 + bob)
        R = (ix + 330, 690 - bob)
        act = 0 if t < self.q[1] else 1
        gaze = -1.0 if act == 0 else 1.0
        pen = Pen()
        suit_person(pen, ix, ify, ih, t, suit=(78, 92, 118), skin=SKIN[0], hs="short", hc=HAIR[2], tie=TEAL, k=.9, expr="puzzled",
                    hl=L, hr=R, gaze=gaze)
        im.alpha_composite(pen.image())
        for j, (hx, hy) in enumerate((L, R)):
            item = self.items[j] if j < len(self.items) else "rate"
            col = RED if item.startswith("thermometer") else TEAL
            glow(im, "ell", (hx - 130, hy - 320, hx + 130, hy + 50), col, 110 + 40 * math.sin(t * 4 + j), 30)
            pen = Pen()
            self.held(pen, im, item, hx, hy - 30, t)
            im.alpha_composite(pen.image())
            if t > self.q[j]:
                on = (t - self.q[j]) % .8 < .55 or t - self.q[j] < .5
                if on:
                    s = out_back(prog(t, self.q[j], self.q[j] + .25))
                    glow(im, "ell", (hx - 80 * s, hy - 420 - 80 * s, hx + 80 * s, hy - 420 + 80 * s), col, 150, 24)
                    text(im, (hx, hy - 420), "?", int(160 * s), mix(col, (255, 255, 255), .4))
        return finish_cam(im, self.word, t, self.d, self.src)

    def frame_cards(self, t):
        im = lit_rd(cx=W * .45, cy=H * .42, a=140, col=(40, 80, 104))
        drift_grid(im, t, a=16)
        # the yield line behind: flat, jerks up at every burst
        px0, px1 = 80, 1860
        xs = np.linspace(0, 1, 260)
        head = min(.55 + .45 * (t - self.at) / max(self.d, .5), 1.0)
        pts = []
        for x in xs[xs <= head]:
            tt = self.at + (x - .55) / .45 * self.d if x > .55 else self.at - 1
            v = .015 * math.sin(x * 40)
            for b in self.bursts:
                if tt > b:
                    v += .16 * (1 - math.exp(-(tt - b) * 14)) + .05 * math.exp(-(tt - b) * 5) * math.sin((tt - b) * 30)
            pts.append((px0 + (px1 - px0) * float(x), 720 - 520 * v))
        gl = _layer()
        if len(pts) > 1:
            ImageDraw.Draw(gl).line(pts, fill=GOLD + (200,), width=20, joint="curve")
        soft(im, gl, 12)
        if len(pts) > 1:
            pen = Pen()
            pen.line(pts, GOLD, 6, 220)
            pen.ell(pts[-1][0], pts[-1][1], 12, fill=WHITE)
            im.alpha_composite(pen.image())
        for i, (item, b) in enumerate(zip(self.items, self.bursts)):
            if t < b:
                continue
            k = out_back(prog(t, b, b + .3))
            cx, cy = (520, 1040, 1300)[i], 450 + 10 * math.sin(t * 2 + i)
            w, h = 400 * k, 500 * k
            if k <= 0.01:
                continue
            ring_f = prog(t, b, b + .5)
            if ring_f < 1:
                pen = Pen()
                pen.ell(cx, cy, 120 + 380 * ring_f, outline=(255, 240, 210), width=8, a=int(220 * (1 - ring_f)))
                im.alpha_composite(pen.image())
            hot = item == "thermometer_hot"
            glow(im, "rect", (cx - w / 2 - 20, cy - h / 2 - 20, cx + w / 2 + 20, cy + h / 2 + 20), RED if hot else TEAL, 110, 30)
            pen = Pen()
            pen.rect(cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2, fill=(14, 22, 34))
            pen.rect(cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2, outline=RED if hot else TEAL, width=6)
            if hot:
                thermometer(pen, cx, cy + 170 * k, 360 * k, .93, hot=1.0)
                for j in range(3):                                      # heat waves
                    x = cx + (j - 1) * 90 * k
                    pen.line([(x + 14 * math.sin(yy / 18 + t * 8 + j), yy) for yy in np.linspace(cy - 200 * k, cy - 80 * k, 12)],
                             (255, 140, 80), 6, 200)
            else:
                hs = (.8, .86, .78, .84, .82, .3)
                bw = w * .1
                for j, hv in enumerate(hs):
                    grow = ease(prog(t, b + .15 + j * .05, b + .4 + j * .05))
                    x = cx - w * .38 + j * w * .15
                    yb = cy + h * .36
                    pen.rect(x, yb - h * .55 * hv * grow, x + bw, yb, fill=RED if j == len(hs) - 1 else TEAL)
                pen.ell(cx, cy - h * .33, 26 * k, fill=INK)                # a worker icon (head + shoulders)
                pen.ell(cx, cy - h * .22, 46 * k, 26 * k, fill=INK)
            im.alpha_composite(pen.image())
            if hot:
                glow(im, "ell", (cx - 80 * k, cy + 100 * k, cx + 80 * k, cy + 240 * k), (255, 120, 60), 140 + 60 * math.sin(t * 9), 20)
        return finish_cam(im, self.word, t, self.d, self.src)
