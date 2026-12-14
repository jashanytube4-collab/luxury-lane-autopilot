"""maps.py `movers` (Fable 2026-12-14, Hormuz v3 plan engine_needs): icons sail along a lat/lon path, loop or hold, halt tints red."""
import numpy as np

from tools.factory import core, maps

PTS = [[26.1, 54.8], [26.4, 55.5], [26.55, 56.0], [26.5, 56.5], [26.2, 56.9], [25.7, 57.3]]
VIEW = {"lat": 26.5, "lon": 56.4, "span": 3.0}


def _scene(**extra):
    maps._CAM[0] = None
    return maps.Scene({"view": VIEW, "names": False, **extra}, core.profile("frontlineatlas"), 4.0, None, 0)


def _mask(a, b):
    return np.abs(np.asarray(a.convert("RGB"), np.int16) - np.asarray(b.convert("RGB"), np.int16)).sum(axis=2) > 40


def _blob(S, base, t):
    """centroid of the drawn icons in WORLD coordinates x1e4 (the camera itself drifts a little while holding)."""
    m = _mask(S.frame(t), base.frame(t))
    ys, xs = np.nonzero(m)
    if not m.any():
        return None, None, 0
    cx, cy, z, sx, sy = S.camera(t)
    return ((xs.mean() - sx) / z + cx) * 1e4, ((ys.mean() - sy) / z + cy) * 1e4, int(m.sum())


def test_movers_icons_visible_travel_and_make_no_sfx():
    base = _scene()
    S = _scene(movers=[{"icon": "tanker", "pts": PTS, "n": 3, "period": 6.0, "color": "gold", "at": 0.0}])
    x1, y1, n1 = _blob(S, base, 1.0)
    x2, y2, n2 = _blob(S, base, 2.0)
    assert n1 > 300 and n2 > 300                      # icons + wakes are drawn
    assert abs(x1 - x2) + abs(y1 - y2) > 2            # and they moved between the two frames (world units x1e4)
    assert not S.events                               # no SFX per icon (plan spec)


def test_movers_one_pass_holds_at_the_end():
    base = _scene()
    S = _scene(movers=[{"icon": "lng", "pts": PTS, "n": 1, "period": 2.0, "color": "cyan", "at": 0.0, "loop": False}])
    x1, y1, _ = _blob(S, base, 2.5)
    x2, y2, _ = _blob(S, base, 3.5)
    assert abs(x1 - x2) < 0.5 and abs(y1 - y2) < 0.5


def test_movers_halt_stops_and_tints_red():
    base = _scene()
    S = _scene(movers=[{"icon": "tanker", "pts": PTS, "n": 2, "period": 6.0, "color": "gold", "at": 0.0, "halt": 1.5}])
    x1, y1, _ = _blob(S, base, 2.0)
    x2, y2, _ = _blob(S, base, 3.0)
    assert abs(x1 - x2) < 0.5 and abs(y1 - y2) < 0.5
    f = np.asarray(S.frame(3.0).convert("RGB"), np.int16)
    m = _mask(S.frame(3.0), base.frame(3.0))
    r, g, b = f[m].mean(axis=0)
    assert r > g + 40 and r > b + 40                  # red tint after the halt
