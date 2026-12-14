"""maps.py P1 scene kinds (Fable 2026-12-14, Hormuz v3 plan engine_needs): pulse rings, pop-in icons, icon grid, building chart."""
import numpy as np

from tools.factory import core, maps, plan_apply

VIEW = {"lat": 26.5, "lon": 56.4, "span": 3.0}
PT = {"lat": 26.57, "lon": 56.25}


def _scene(**extra):
    maps._CAM[0] = None
    return maps.Scene({"view": VIEW, "names": False, **extra}, core.profile("frontlineatlas"), 4.0, None, 0)


def _diff(a, b):
    return np.abs(np.asarray(a.convert("RGB"), np.int16) - np.asarray(b.convert("RGB"), np.int16)).sum(axis=2) > 40


def test_pulse_rings_expand_then_fade_and_ping_once():
    base = _scene()
    S = _scene(pulse=[{**PT, "color": "gold", "at": 0.5, "n": 2}])
    early, late, gone = (_diff(S.frame(t), base.frame(t)) for t in (0.7, 1.3, 3.5))
    assert early.sum() > 200 and late.sum() > early.sum()           # rings grow outward
    assert gone.sum() < 50                                           # burst is over: nothing left behind
    assert S.events.count((0.5, "m_ping")) == 1


def test_icons_pop_in_and_count_repeats_in_a_row():
    base = _scene()
    one = _scene(icons=[{"kind": "barrel", **PT, "at": 0.2}])
    three = _scene(icons=[{"kind": "barrel", **PT, "at": 0.2, "count": 3}])
    pump = _scene(icons=[{"kind": "pump", **PT, "at": 0.2}, {"kind": "refinery", "lat": 26.3, "lon": 56.0, "at": 0.2}])
    assert _diff(one.frame(0.21), base.frame(0.21)).sum() < _diff(one.frame(1.5), base.frame(1.5)).sum()   # pops in, not a hard cut
    m1, m3 = _diff(one.frame(1.5), base.frame(1.5)), _diff(three.frame(1.5), base.frame(1.5))
    assert m3.sum() > m1.sum() * 2
    xs3 = np.nonzero(m3)[1]
    assert xs3.max() - xs3.min() > (np.nonzero(m1)[1].max() - np.nonzero(m1)[1].min()) * 2   # a wider row
    assert _diff(pump.frame(1.0), pump.frame(1.4)).sum() > 10        # pumps nod / flare flickers: not a still
    assert [e for e in one.events if e[1] == "m_ping"] == [(0.2, "m_ping")]


def test_grid_builds_in_a_side_box_with_gold_block_and_label():
    S = _scene(grid={"icon": "barrel", "total": 100, "hi": 20, "label": "1 IN 5 BARRELS", "at": 0.3, "build": 1.2})
    assert S.split                                                   # map shifts left like a panel
    f_mid, f_end = (np.asarray(S.frame(t).convert("RGB"), np.int16) for t in (0.9, 3.0))
    box = (slice(140, 800), slice(1150, 1830))
    acc = np.array(S.acc)
    gold = lambda f: (np.abs(f[box] - acc).sum(axis=2) < 90).sum()
    assert gold(f_end) > gold(f_mid) > 0                             # gold barrels keep appearing while it builds
    grey = (np.abs(f_end[box] - np.array((96, 102, 112))).sum(axis=2) < 60).sum()
    assert grey > gold(f_end) * 2                                    # 80 grey vs 20 gold
    assert ("m_thud" in {e[1] for e in S.events}) and S.events[0] == (0.3, "m_ping")


def test_chart_line_builds_left_to_right_and_marks_ping():
    ch = {"title": "Oil price, illustrative", "kind": "line", "series": [[0, 0.5], [0.5, 0.5], [0.55, 0.85], [1.0, 0.75]],
          "marks": [{"x": 0.55, "label": "INCIDENT"}], "at": 0.3, "dur": 2.0}
    S = _scene(chart=ch)
    assert S.split
    base = _scene(chart={**ch, "series": [], "marks": []})
    right = lambda t: np.nonzero(_diff(S.frame(t), base.frame(t))[300:700, 1150:1830])[1].max()
    assert right(1.0) < right(1.6) < right(2.5)                      # the line's leading edge moves right
    pings = sorted(e[0] for e in S.events if e[1] == "m_ping")
    assert len(pings) == 1 and 0.3 + 2.0 * 0.5 < pings[0] < 0.3 + 2.0 * 0.95   # mark pings while the line is building
    assert (0.3, "m_draw") in S.events


def test_plan_apply_splits_camera_for_grid_and_chart():
    plan = {"channel": "frontlineatlas", "slug": "t", "title": "t", "beats": [{"i": 0, "text": "a b c d e f", "shots": [
        {"id": "1", "kind": "map", "dur": 4, "scene": {"view": {"fit": ["Saudi Arabia", "India"]}, "grid": {"icon": "barrel", "total": 10, "hi": 2}}, "cam": "push in"},
        {"id": "2", "kind": "map", "dur": 4, "scene": {"view": {"fit": ["Saudi Arabia", "India"]}, "pins": [{"name": "x", **PT}]}, "cam": "push in"}]}]}
    beats, _, _ = plan_apply.convert(plan, None, {})
    g, p = beats[0]["scene"]
    assert g["camera_from"]["span"] > p["camera_from"]["span"]       # split fit keeps the map in the left part: wider view
