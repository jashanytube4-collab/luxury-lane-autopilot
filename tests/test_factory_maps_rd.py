"""maps_rd (Rate Desk kinds for the fed-hike-mortgage-down pilot): every kind the pilot plan uses builds through maps.Scene,
is lit and moves from frame one and emits a draw/pan + ping/thud; the Rate Desk trio routes to TrioRD; unknown modes /
stations / trio items raise instead of silently swapping; the map house icon draws."""
from pathlib import Path

import numpy as np
import pytest
import yaml

from tools.factory import maps, maps_bb as BB, maps_ff as FF, maps_rd as RD
from tools.factory.plan_apply import convert

PROF = {"accent": "#12a594", "grade": ""}
PLAN = Path(__file__).resolve().parents[1] / "factory" / "plans" / "ratedesk" / "fed-hike-mortgage-down.yaml"
VIEW = {"lat": 38.5, "lon": -97.0, "span": 34}


def _rd_scenes():
    plan = yaml.safe_load(PLAN.read_text(encoding="utf-8"))
    plan["beats"] = plan["beats"][:6]                                   # the rendered pilot (beats 0-5)
    beats, _, _ = convert(plan)
    seen = {}
    for b in beats:
        for sc in b["scene"]:
            k = next((k for k in RD.RD_KINDS if sc.get(k)), None)
            if k is None and sc.get("trio", {}).get("palette") == "ratedesk":
                k = "trio_rd"
            if k:
                key = (k, (sc.get(k) or {}).get("mode") if k != "trio_rd" else None)
                seen.setdefault(key, sc)
    return seen


def test_every_rd_kind_in_the_pilot_renders_lit_and_moving():
    seen = _rd_scenes()
    assert {k for k, _ in seen} >= set(RD.RD_KINDS) | {"trio_rd"}
    for key, sc in seen.items():
        S = maps.Scene(sc, PROF, 3.0, None, 1)
        if key[0] == "trio_rd":
            assert isinstance(S.ff, RD.TrioRD)
        a = np.asarray(S.frame(0.0).convert("L"), np.float32)
        b = np.asarray(S.frame(1.8).convert("L"), np.float32)
        assert a.mean() > 25, (key, a.mean())
        assert np.abs(a - b).mean() > 0.5, key
        ev = {k for _, k in S.events}
        assert ev & {"m_draw", "m_pan"} and ev & {"m_ping", "m_thud"}, (key, ev)


@pytest.mark.parametrize("kind,spec", [("rate_rail", {"mode": "sideways"}), ("home_letter", {"mode": "angry"}),
                                       ("mystery_path", {"stations": ["bank", "moon"]})])
def test_unknown_rd_modes_raise(kind, spec):
    sc = {"view": VIEW, kind: dict(spec, at=0.0)}
    with pytest.raises(ValueError):
        maps.Scene(sc, PROF, 3.0, None, 1)


def test_rd_trio_rejects_unknown_items_and_marks():
    assert not BB.supported({"trio": {"items": ["credit_card", "yacht"], "palette": "ratedesk"}})
    assert not BB.supported({"trio": {"items": ["credit_card"], "marks": ["sideways"], "palette": "ratedesk"}})
    assert BB.supported({"trio": {"items": ["credit_card", "car_key", "house"], "marks": ["up", "up", None], "palette": "ratedesk"}})
    assert BB.supported({"trio": {"items": ["credit_card"]}})                              # RD items alone route to TrioRD


def test_rd_kinds_registered_in_maps_ff():
    assert set(RD.RD_KINDS) <= set(FF.KINDS)


def test_house_icon_draws():
    sc = {"view": VIEW, "icons": [{"kind": "house", "lat": 40.71, "lon": -74.0, "at": 0.0, "count": 1, "color": "teal"}]}
    S = maps.Scene(sc, PROF, 2.0, None, 1)
    tile, R = S._icon_tile("house", (38, 160, 150), 1.0, 0.5, 1.0)
    a = np.asarray(tile)[..., 3]
    assert a.mean() > 20 and R >= 40


def _rd2_scenes():
    from tools.factory import maps_rd2 as RD2
    plan = yaml.safe_load(PLAN.read_text(encoding="utf-8"))
    beats, _, _ = convert(plan)
    seen = {}
    for b in beats:
        for sc in b["scene"]:
            k = next((k for k in RD2.RD2_KINDS if sc.get(k)), None)
            if k:
                seen.setdefault((k, RD2._mode(k, sc[k])), sc)
    return seen


def test_every_rd2_kind_mode_in_the_full_plan_renders_lit_and_moving():
    from tools.factory import maps_rd2 as RD2
    seen = _rd2_scenes()
    assert {k for k, _ in seen} == set(RD2.RD2_KINDS)
    for key, sc in seen.items():
        S = maps.Scene(sc, PROF, 3.0, None, 1)
        a = np.asarray(S.frame(0.0).convert("L"), np.float32)
        b = np.asarray(S.frame(1.6).convert("L"), np.float32)
        assert a.mean() > 22, (key, a.mean())
        assert np.abs(a - b).mean() > 0.5, key
        ev = {k for _, k in S.events}
        assert ev & {"m_draw", "m_pan"} and ev & {"m_ping", "m_thud"}, (key, ev)


@pytest.mark.parametrize("kind,spec", [("bank_night", {"mode": "fly"}), ("calendar_rd", {"mode": "weeks", "month": "NOV"}),
                                       ("coin_jar", {"mode": "fill", "color": "purple"}), ("term_ribbon", {"mode": "knot"}),
                                       ("short_loan", {"item": "watch"})])
def test_unknown_rd2_modes_raise(kind, spec):
    sc = {"view": VIEW, kind: dict(spec, at=0.0)}
    with pytest.raises(ValueError):
        maps.Scene(sc, PROF, 3.0, None, 1)


def test_map_car_icon_draws():
    sc = {"view": VIEW, "icons": [{"kind": "car", "lat": 38.5, "lon": -97.0, "at": 0.0, "count": 1, "size": 1.8, "color": "#eef4f2"}]}
    S = maps.Scene(sc, PROF, 2.0, None, 1)
    a = np.asarray(S.frame(1.0).convert("L"), np.float32)
    assert (a[420:520, 900:1020] > 200).sum() > 400                       # white car body + lit windows near the view centre


def _rd3_scenes():
    from tools.factory import maps_rd3 as RD3
    plan = yaml.safe_load(PLAN.read_text(encoding="utf-8"))
    beats, _, _ = convert(plan)
    seen = {}
    for b in beats:
        for sc in b["scene"]:
            k = next((k for k in RD3.RD3_KINDS if sc.get(k)), None)
            if k:
                seen.setdefault((k, RD3._mode(k, sc[k])), sc)
    return seen


def test_every_rd3_chart_kind_mode_in_the_full_plan_renders_lit_and_moving():
    from tools.factory import maps_rd3 as RD3
    seen = _rd3_scenes()
    assert {k for k, _ in seen} == set(RD3.RD3_KINDS)
    assert {m for k, m in seen if k == "rate_stack"} == set(RD3.MODES["rate_stack"])
    for key, sc in seen.items():
        S = maps.Scene(sc, PROF, 3.0, None, 1)
        a = np.asarray(S.frame(0.0).convert("L"), np.float32)
        b = np.asarray(S.frame(1.6).convert("L"), np.float32)
        assert a.mean() > 22, (key, a.mean())
        assert np.abs(a - b).mean() > 0.5, key
        ev = {k for _, k in S.events}
        assert ev & {"m_draw", "m_pan"} and ev & {"m_ping", "m_thud"}, (key, ev)


@pytest.mark.parametrize("kind,spec", [("rate_stack", {"mode": "melt"}), ("yield_line", {"mode": "one", "series": [["DEC 8", 5.0]]}),
                                       ("dot_plot", {"mode": "scatter"}), ("payment_meter", {"mode": "coins"}),
                                       ("outro", {"mode": "fade"})])
def test_unknown_rd3_modes_raise(kind, spec):
    sc = {"view": VIEW, kind: dict(spec, at=0.0)}
    with pytest.raises(ValueError):
        maps.Scene(sc, PROF, 3.0, None, 1)


def test_rd3_odometer_lands_on_the_rounded_bill():
    from tools.factory import maps_rd3 as RD3

    class S:
        sc, d, events = {"payment_meter": {"mode": "dollars", "amount": 2701.63}, "cam": "push"}, 3.5, []
    K = RD3.make(S, "payment_meter")
    assert K.target == 2702


def _rd4_scenes():
    from tools.factory import maps_rd4 as RD4
    plan = yaml.safe_load(PLAN.read_text(encoding="utf-8"))
    beats, _, _ = convert(plan)
    seen = {}
    for b in beats:
        for sc in b["scene"]:
            k = next((k for k in RD4.RD4_KINDS if isinstance(sc.get(k), dict)), None)
            if k:
                seen.setdefault((k, RD4._mode(k, sc[k])), sc)
    return seen


def test_every_rd4_kind_mode_in_the_full_plan_renders_lit_and_moving():
    from tools.factory import maps_rd4 as RD4
    seen = _rd4_scenes()
    assert {k for k, _ in seen} == set(RD4.RD4_KINDS)
    assert {m for k, m in seen if k == "yield_desk"} == set(RD4.MODES["yield_desk"])
    for key, sc in seen.items():
        S = maps.Scene(sc, PROF, 3.0, None, 1)
        a = np.asarray(S.frame(0.0).convert("L"), np.float32)
        b = np.asarray(S.frame(1.6).convert("L"), np.float32)
        assert a.mean() > 22, (key, a.mean())
        assert np.abs(a - b).mean() > 0.5, key
        ev = {k for _, k in S.events}
        assert ev & {"m_draw", "m_pan"} and ev & {"m_ping", "m_thud"}, (key, ev)


@pytest.mark.parametrize("kind,spec", [("loan_office", {"mode": "sign"}), ("bond_bundle", {"mode": "burn"}),
                                       ("scale", {"mode": "tilt"}), ("bond_card", {"mode": "stock"}),
                                       ("yield_desk", {"mode": "crash"}), ("surprise", {"mode": "cards", "items": ["dragon"]})])
def test_unknown_rd4_modes_raise(kind, spec):
    sc = {"view": VIEW, kind: dict(spec, at=0.0)}
    with pytest.raises(ValueError):
        maps.Scene(sc, PROF, 3.0, None, 1)


def test_rd4_kinds_registered_and_scale_counter_is_the_true_difference():
    from tools.factory import maps_rd4 as RD4
    assert set(RD4.RD4_KINDS) <= set(FF.KINDS)

    class S:
        sc, d, events = {"scale": {"mode": "bills", "a": 2452.47, "b": 2701.63, "tip_at": .6}, "cam": "push"}, 3.5, []
    K = RD4.make(S, "scale")
    assert round(K.b - K.a) == 249


# ----------------------------------------------------------------------------- batch 2c: new modes on the pilot kinds
def _rd_full_pilot_kind_scenes():
    plan = yaml.safe_load(PLAN.read_text(encoding="utf-8"))
    plan["beats"] = plan["beats"][6:]                                   # the full-only beats
    beats, _, _ = convert(plan)
    seen = {}
    for b in beats:
        for sc in b["scene"]:
            k = next((k for k in RD.RD_KINDS if sc.get(k)), None)
            if k:
                p = sc[k]
                key = (k, p.get("mode"), p.get("time"), "seal" in p, "ghost_from" in p, "color" in p, bool(p.get("lit")),
                       any(r[1] is None for r in p.get("rows") or []))
                seen.setdefault(key, sc)
    return seen


def test_every_new_pilot_kind_mode_in_the_full_plan_renders_lit_and_moving():
    seen = _rd_full_pilot_kind_scenes()
    modes = {(k, m) for k, m, *_ in seen}
    assert {("rate_rail", "pair"), ("rate_rail", "level"), ("rate_rail", "nudge"), ("home_letter", "refi"), ("home_letter", "ago"),
            ("home_letter", "worried"), ("fed_dial", "no_reach"), ("fed_dial", "up2")} <= modes
    for key, sc in seen.items():
        S = maps.Scene(sc, PROF, 3.0, None, 1)
        a = np.asarray(S.frame(0.0).convert("L"), np.float32)
        b = np.asarray(S.frame(1.8).convert("L"), np.float32)
        assert a.mean() > 22, (key, a.mean())
        assert np.abs(a - b).mean() > 0.5, key
        assert {k for _, k in S.events}, key


@pytest.mark.parametrize("kind,spec", [("fed_dial", {"mode": "spin"}), ("fed_ext", {"time": "noon"}),
                                       ("home_letter", {"mode": "furious"}), ("rate_rail", {"mode": "pairs"})])
def test_unknown_rd_batch2c_modes_raise(kind, spec):
    sc = {"view": VIEW, kind: dict(spec, at=0.0)}
    with pytest.raises(ValueError):
        maps.Scene(sc, PROF, 3.0, None, 1)


def test_rate_board_unknown_week_keeps_spinning():
    sc = {"view": VIEW, "rate_board": {"rows": [["DEC 10", 7.23], ["DEC 17", 7.15], ["DEC 24", None]], "hi": 2, "at": 0.0,
                                       "flip_at": 0.2}}
    S = maps.Scene(sc, PROF, 6.0, None, 1)
    a = np.asarray(S.frame(4.0).convert("L"), np.float32)
    b = np.asarray(S.frame(4.3).convert("L"), np.float32)
    assert np.abs(a - b).mean() > 0.3                                    # digits still flipping long after the flip
