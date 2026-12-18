"""maps_bb3 (Barrel Brief batch 3 kinds for fujairah-back-door): every (kind, mode) builds through maps.Scene, is lit and
moves from frame one, emits a draw/pan + ping/thud; unknown modes raise; the new trio items draw; the strike board fills
exactly `crude` cards with crude (gold edge) and dims the rest."""
import numpy as np
import pytest

from tools.factory import maps, maps_bb as BB, maps_bb3 as B3

PROF = {"accent": "#e08a00", "grade": ""}
SPECS = [
    ("anchor_strike", {"mode": "dive", "at": 0.0, "drones": 4, "hits_at": [1.3, 1.6, 1.9, 2.2], "fire_at": 1.5}),
    ("anchor_strike", {"mode": "bow", "at": 0.0, "hit_at": 1.2}),
    ("anchor_strike", {"mode": "still", "at": 0.0, "clock": True, "name": "Ocean Loyalty"}),
    ("strike_board", {"n": 8, "crude": 6, "at": 0.0, "hits_at": [.6, .8, 1.0, 1.2, 1.4, 1.6, 1.8, 2.0], "crude_at": 2.3}),
    ("anchorage", {"mode": "wait", "ships": 24, "at": 0.0, "safe_at": 0.4, "q_at": 1.0}),
    ("anchorage", {"mode": "hits", "ships": 20, "at": 0.0, "dates": ["5 DEC", "14 DEC", "16 DEC"]}),
    ("anchorage", {"mode": "count", "ships": 20, "at": 0.0, "days": ["13 DEC", "14 DEC", "15 DEC", "16 DEC"], "per_day": [2, 3, 2, 7]}),
    ("sts", {"mode": "transfer", "at": 0.0, "hose_at": 0.4}),
    ("sts", {"mode": "interrupted", "at": 0.0, "hose_at": 0.3, "cut_at": 1.2}),
]


@pytest.mark.parametrize("kind,spec", SPECS, ids=[f"{k}-{s.get('mode', 'board')}" for k, s in SPECS])
def test_batch3_kind_lit_moving_with_sfx(kind, spec):
    sc = {kind: spec, "cam": "push", "src": ""}
    S = maps.Scene(sc, PROF, 3.0, None, 1)
    a = np.asarray(S.frame(0.0).convert("L"), np.float32)
    b = np.asarray(S.frame(1.8).convert("L"), np.float32)
    assert a.mean() > 25, (kind, a.mean())
    assert np.abs(a - b).mean() > 1.0, kind
    ev = {k for _, k in S.events}
    assert ev & {"m_draw", "m_pan"} and ev & {"m_ping", "m_thud"}, (kind, ev)


@pytest.mark.parametrize("kind", B3.B3_KINDS)
def test_unknown_batch3_mode_raises(kind):
    class FS:
        def __init__(self):
            self.sc, self.d, self.events = {kind: {"mode": "nope"}}, 3.0, []
    with pytest.raises(ValueError):
        B3.make(FS(), kind)


def test_trio_new_items_draw():
    sc = {"trio": {"items": ["strait", "pipe", "sts"], "at": [0.1, 0.5, 0.9], "draw": 0.45}, "cam": "push", "src": ""}
    assert BB.supported(sc)
    S = maps.Scene(sc, PROF, 2.5, None, 1)
    a = np.asarray(S.frame(0.0).convert("L"), np.float32)
    b = np.asarray(S.frame(2.0).convert("L"), np.float32)
    assert np.abs(a - b).mean() > 1.0


def test_strike_board_crude_split():
    class FS:
        def __init__(self):
            self.sc = {"strike_board": {"n": 8, "crude": 6, "at": 0.0, "hits_at": [.2 * i for i in range(8)], "crude_at": 2.0},
                       "cam": "push", "src": ""}
            self.d, self.events = 3.5, []
    K = B3.make(FS(), "strike_board")
    im = np.asarray(K.frame(3.4).convert("RGB"), np.int32)
    gold = lambda x, y: im[y - 5:y + 5, x - 5:x + 5].reshape(-1, 3)
    # left edge of the first card (crude -> gold border) vs the last card (non-crude -> grey, dimmed)
    k, ddx = 1.01 + .07, 0.0
    x0, y0 = K.pos[0]
    x7, y7 = K.pos[7]

    def edge(x, y):
        X = int(960 + (x - 200 - 960) * k)
        Y = int(540 + (y - 540) * k)
        return gold(X, Y).mean(0)
    e0, e7 = edge(x0, y0), edge(x7, y7)
    assert e0[0] > e0[1] > e0[2] and e0[0] - e0[2] > 50, e0      # gold edge (blended with the dark card)
    assert e7[0] - e7[2] < 40, e7                                  # grey, dimmed
