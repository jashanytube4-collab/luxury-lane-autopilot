"""maps_ff full-frame kinds (Frontline Atlas v4): each kind draws a full, non-blank frame from t=0 and emits SFX events."""
import numpy as np
import pytest

from tools.factory import maps

PROF = {"accent": "#c9a227", "grade": ""}
SCENES = {
    "globe": {"globe": {"lat": 22, "from_lon": -35, "to_lon": 54, "at": 0.0, "dur": 2.3, "zoom_end": 1.9,
                        "pulse": {"lat": 26.57, "lon": 56.25, "at": 1.5, "n": 2}}, "src": "Natural Earth"},
    "share": {"share": {"icon": "barrel", "n": 5, "hi": 1, "at": 0.05, "build": 1.0, "hi_at": 1.6}},
    "fleet": {"fleet": {"ships": 10, "at": 0.0, "dur": 2.6, "gate": True, "bar": True}},
    "radar": {"radar": {"lat": 26.5, "lon": 56.3, "span": 2.6, "blips": 9, "sweep": 2.2, "at": 0.0, "lanes": True}},
    "unfold": {"unfold": {"lat": 26.6, "lon": 55.2, "span": 9, "panels": 3, "at": 0.0, "dur": 1.4, "rose": True, "lanes": True}},
    "tilt": {"tilt": {"pitch": 52, "yaw_from": -7, "yaw_to": 5, "relief": True}, "fill": [{"c": "Oman", "color": "teal", "at": 0.1}],
             "src": "Natural Earth"},
    "room": {"room": {"at": 0.0, "door_at": 1.7, "tankers": 4, "floor": "gulf"}},
    "cutaway": {"cutaway": {"ship": "vlcc", "tanks": 5, "at": 0.1, "dur": 2.0, "jetty": True, "cap": "~2M BARRELS"}},
    "lineup": {"lineup": {"width_km": 33, "ship_m": 330, "count": 100, "at": 0.1, "dur": 2.6, "north": "IRAN", "south": "OMAN",
                          "cap": "100 x 330 M"}},
    "section": {"section": {"at": 0.0, "ship_at": 1.2, "draft_m": 21, "profile": "hormuz", "cap": "~21 M DRAFT"}},
    "road": {"road": {"at": 0.0, "morph_at": 1.2, "vehicles": 8, "median": True}},
    "road_sea": {"road": {"at": 0.0, "morph_at": 0.0, "vehicles": 6, "median": True, "start": "sea"}},
    "donut": {"donut": {"n": 100, "hi": 20, "at": 0.05, "build": 1.0, "peel_at": 1.5, "icon": "barrel", "gap": True}},
    "split_tanks": {"split": {"mode": "tanks", "left": {"kind": "strait", "value": 20, "color": "gold", "label": "HORMUZ"},
                              "right": {"kind": "pipes", "value": 2.6, "color": "cyan", "label": "BYPASS"}, "max": 20,
                              "unit": "M B/D", "at": 0.1, "dur": 2.0}},
    "split_live": {"split": {"mode": "live_vs_price", "left": {"kind": "strait_live"}, "right": {"kind": "price", "jump_at": 0.9},
                             "at": 0.0, "dur": 2.6}},
    "pipe": {"pipe": {"from": "Abqaiq", "to": "Yanbu", "km": 1200, "pumps": 4, "at": 0.0, "dur": 2.6, "terrain": "desert"}},
    "ticker": {"ticker": {"name": "BRENT", "at": 0.0, "jump_at": 1.2, "dur": 2.8, "cities": ["Tokyo", "Seoul", "Delhi"],
                          "illustrative": True}},
    "gauge": {"gauge": {"from": 0.15, "to": 0.8, "at": 0.2, "dur": 2.0, "ship": True, "coins": True}},
    "scroll": {"scroll": {"decades": ["1980s", "1990s", "2000s", "2010s", "2020s"], "at": 0.0, "dur": 2.8, "ships_per": 3,
                          "stop_at": "2020s"}},
    "funnel": {"funnel": {"sources": 6, "at": 0.0, "jam_at": 1.6}},
    "fleet_pass": {"fleet": {"ships": 10, "at": 0.0, "dur": 2.8, "gate": True, "bar": True, "pass": 2.5, "recover": 4.5,
                             "recover_at": 2.4}},
    "radar_alarm": {"radar": {"lat": 26.5, "lon": 56.3, "span": 2.6, "blips": 10, "sweep": 1.8, "at": 0.0, "lanes": True,
                              "alarm_at": 1.9}},
    "globe_ext": {"globe": {"lat": 25, "from_lon": 40, "to_lon": 95, "at": 0.0, "dur": 2.6, "zoom_from": 1.6, "zoom_end": 1.0,
                            "arcs": [{"lat": 35, "lon": 105, "at": 0.3}, {"lat": 48, "lon": 10, "at": 0.6}], "lanes": True,
                            "pins": [{"name": "Suez Canal", "lat": 30.0, "lon": 32.55, "at": 0.4}],
                            "pulse": {"lat": 26.57, "lon": 56.25, "at": 0.1, "n": 2}}, "src": "Natural Earth"},
}


@pytest.mark.parametrize("kind", sorted(SCENES))
def test_kind_draws_full_frames(kind):
    try:
        maps.data()
    except Exception as e:  # noqa: BLE001
        pytest.skip(f"Natural Earth not cached: {e}")
    S = maps.Scene(dict(SCENES[kind], view={"lat": 26.5, "lon": 56.4, "span": 3}), PROF, 3.0, None, 0)
    assert S.ff is not None
    assert S.events, "kind must emit SFX events"
    for t in (0.0, 1.5, 2.95):
        a = np.asarray(S.frame(t).convert("RGB"), dtype=np.float32)
        assert a.shape == (1080, 1920, 3)
        assert a.mean() > 8, f"{kind} frame at {t}s is near-black"
        assert a.std() > 6, f"{kind} frame at {t}s is flat / blank"


def test_plain_map_scene_has_no_ff():
    try:
        maps.data()
    except Exception as e:  # noqa: BLE001
        pytest.skip(f"Natural Earth not cached: {e}")
    S = maps.Scene({"view": {"lat": 26.5, "lon": 56.4, "span": 3}}, PROF, 3.0, None, 0)
    assert S.ff is None


def test_overlays_counter_flow_barrel():
    """map overlays (v4 P0): counter ticks and lands with a ping, flow ribbons draw with m_draw, barrel movers roll."""
    try:
        maps.data()
    except Exception as e:  # noqa: BLE001
        pytest.skip(f"Natural Earth not cached: {e}")
    sc = {"view": {"lat": 26.5, "lon": 56.4, "span": 3},
          "counter": [{"lat": 26.4, "lon": 56.2, "from": 0, "to": 20, "unit": "M B/D", "at": 0.1, "dur": 1.0}],
          "flow": [{"pts": [[26.5, 56.5], [25, 57.5]], "value": 80, "max": 100, "at": 0.2, "dur": 1.0}],
          "movers": [{"icon": "barrel", "pts": [[26.1, 55.0], [26.5, 56.5], [25.8, 57.3]], "period": 2.0, "loop": False, "at": 0.0}]}
    S = maps.Scene(sc, PROF, 3.0, None, 0)
    assert S.ff is None
    kinds = [k for _, k in S.events]
    assert "m_draw" in kinds and "m_ping" in kinds
    assert any(abs(t - 1.1) < 1e-6 and k == "m_ping" for t, k in S.events), "counter must ping when it lands"
    a0 = np.asarray(S.frame(0.15).convert("RGB"), dtype=np.int16)
    a1 = np.asarray(S.frame(1.6).convert("RGB"), dtype=np.int16)
    assert np.abs(a1 - a0).mean() > 0.5, "overlays must change the frame"


def test_lane_band_is_translucent_and_unlabelled():
    """lane fronts: band blended (not a solid bar), label '' draws no pill."""
    try:
        maps.data()
    except Exception as e:  # noqa: BLE001
        pytest.skip(f"Natural Earth not cached: {e}")
    base = {"view": {"lat": 26.5, "lon": 56.4, "span": 1.2}, "names": False}
    lane = dict(base, front=[{"pts": [[26.5, 56.0], [26.5, 56.8]], "label": "", "style": "lane", "color": "gold", "at": 0.0}])
    a = np.asarray(maps.Scene(lane, PROF, 2.0, None, 0).frame(1.5).convert("RGB"), dtype=np.int16)
    b = np.asarray(maps.Scene(base, PROF, 2.0, None, 0).frame(1.5).convert("RGB"), dtype=np.int16)
    ys, xs = np.nonzero(np.abs(a - b).sum(2) > 30)
    assert len(ys), "lane must draw"
    cy = int(np.median(ys))
    mid = a[cy, int(np.median(xs))]
    assert mid[0] < 150, f"band centre should be a soft tint, got {mid}"


def test_tilt_wraps_the_map_and_keeps_footer_flat():
    """tilt draws the normal map (map_frame) on a perspective plane; the map's own source footer is not warped into it."""
    try:
        maps.data()
    except Exception as e:  # noqa: BLE001
        pytest.skip(f"Natural Earth not cached: {e}")
    S = maps.Scene(dict(SCENES["tilt"], view={"lat": 25.6, "lon": 56.0, "span": 5}), PROF, 2.8, None, 0)
    assert S.sc.get("src") == "" and S.ff.src == "Natural Earth"
    q = S.ff.quad(0.0)
    assert q[0][1] > 0 and q[2][1] > 1080, "far edge inside the frame, near edge below it"
    assert q[3][0] < 0 and q[2][0] > 1920, "near edge wider than the frame (no empty corners)"
    a = np.asarray(S.frame(0.0).convert("RGB"), dtype=np.float32)
    assert a[: int(q[0][1]) - 20].std() < a[int(q[0][1]) + 40:].std(), "sky above the horizon is calmer than the map"


def test_lineup_counts_to_n_and_section_shelf_is_shallower_than_draft():
    from tools.factory import maps_ff
    try:
        maps.data()
    except Exception as e:  # noqa: BLE001
        pytest.skip(f"Natural Earth not cached: {e}")
    S = maps.Scene(SCENES["lineup"], PROF, 4.0, None, 0)
    assert S.ff.placed(0.0) == 0 and S.ff.placed(2.8) == 100
    gaps = np.diff(S.ff.drop)
    assert gaps[0] > gaps[-1] * 5, "ships drop faster and faster"
    shelf = [maps_ff.Section.profile(x) for x in range(160, 900, 10)]
    assert max(shelf) < 21, "the shallow shelf must be shallower than a laden VLCC draft"
    assert min(maps_ff.Section.profile(x) for x in range(1130, 1610, 10)) > 70, "deep channel"


def test_lineup_lens_fills_the_far_out_frame():
    """v4 pilot r1: pulled out to 100 ships the strip was a hairline on an empty sea (blackdetect 1.1 s). The magnifier lens must
    show bright close-up hulls under the line once the ships are small."""
    from tools.factory import maps_ff
    try:
        maps.data()
    except Exception as e:  # noqa: BLE001
        pytest.skip(f"Natural Earth not cached: {e}")
    S = maps.Scene(SCENES["lineup"], PROF, 4.0, None, 0)
    a = np.asarray(S.frame(3.5).convert("L"), dtype=float)
    (cx, cy), R = maps_ff.Lineup.LENS_C, maps_ff.Lineup.LENS_R
    lens = a[cy - R // 2: cy + R // 2, cx - R // 2: cx + R // 2]
    assert (lens > 120).mean() > 0.04, "close-up hulls visible in the lens"


def test_road_morphs_to_sea_and_donut_peels_the_share():
    """road: asphalt (grey) before morph_at, navy sea after; donut: the `hi` barrels leave the ring through the gap."""
    try:
        maps.data()
    except Exception as e:  # noqa: BLE001
        pytest.skip(f"Natural Earth not cached: {e}")
    S = maps.Scene(dict(SCENES["road"], view={"lat": 26.5, "lon": 56.4, "span": 3}), PROF, 3.0, None, 0)
    mid = slice(400, 500), slice(0, 1920)
    a0 = np.asarray(S.frame(0.2).convert("RGB"), dtype=np.float32)[mid]
    a1 = np.asarray(S.frame(2.9).convert("RGB"), dtype=np.float32)[mid]
    assert a0[..., 2].mean() - a0[..., 0].mean() < 8, "road should be grey asphalt before the morph"
    assert a1[..., 2].mean() - a1[..., 0].mean() > 8, "road should be navy sea after the morph"
    D = maps.Scene(dict(SCENES["donut"], view={"lat": 26.5, "lon": 56.4, "span": 3}), PROF, 3.8, None, 0)
    ff = D.ff
    assert len(ff.go) == 20 and min(ff.go.values()) > ff.peel
    xs = [ff.pos(i, ff.peel)[0] for i in range(ff.hi)]
    assert min(xs) > ff.c[0], "the lit share must sit on the gap side of the ring"


def test_batch5_motion_and_story_beats():
    """ticker jumps then flashes every city; gauge needle lands near `to` and coins stack; scroll stops on stop_at;
    funnel lower bulb drains after the jam."""
    from tools.factory import maps_ff3
    try:
        maps.data()
    except Exception as e:  # noqa: BLE001
        pytest.skip(f"Natural Earth not cached: {e}")
    S = maps.Scene(SCENES["ticker"], PROF, 3.0, None, 0)
    kinds = [k for _, k in S.events]
    assert kinds.count("m_ping") == 3 and "m_thud" in kinds
    g = maps.Scene(SCENES["gauge"], PROF, 3.0, None, 0).ff
    assert isinstance(g, maps_ff3.Gauge)
    assert abs(g.val(0.0) - 0.15) < 1e-6 and abs(g.val(2.9) - 0.8) < 0.03
    sc = maps.Scene(SCENES["scroll"], PROF, 3.0, None, 0).ff
    assert sc._pos(0.0) < 1.0 and abs(sc._pos(2.95) - 4) < 1e-6
    f = maps.Scene(SCENES["funnel"], PROF, 3.0, None, 0)
    a0 = np.asarray(f.frame(1.0).convert("L"), dtype=np.float32)[700:1000, 600:1320]
    a1 = np.asarray(f.frame(2.95).convert("L"), dtype=np.float32)[700:1000, 600:1320]
    assert (a1 > 200).sum() < (a0 > 200).sum() * 0.3, "lower bulb must drain after the jam"


def test_batch6_fleet_pass_radar_alarm_flow_shrink():
    """v4 full 18f/21d/18e: fleet stops at 2.5 then recovers towards 4.5; radar freezes red after alarm_at; ribbon thins."""
    S = maps.Scene(SCENES["fleet_pass"], PROF, 3.5, None, 0)
    F = S.ff
    fill = lambda t: [min(max((F.pos(i, t) - F.gate) / F.LE, 0), 1) for i in range(F.n)]
    assert sum(fill(2.3)) == pytest.approx(2.5, abs=0.05)          # two and a half segments while the queue waits
    assert sum(fill(3.46)) > 4.3 and sum(fill(3.46)) <= 4.5 + 1e-6  # recovery, never past `recover`
    assert all(F.pos(i, 2.3) < F.gate for i in range(3, F.n))       # the rest wait behind the gate
    assert F.drift(2.2) - F.drift(2.0) < 0.3 * 260 * 0.2             # camera slows with the queue
    assert any(k == "m_thud" for _, k in S.events)
    R = maps.Scene(SCENES["radar_alarm"], PROF, 3.2, None, 0)
    r = R.ff
    assert r.blip_xy(0, r.blips[0][1], min(3.0, r.ta)) == r.blip_xy(0, r.blips[0][1], min(2.5, r.ta))
    assert r.beam_t(3.2) - r.beam_t(2.9) < 0.02 and r.beam_t(1.0) == 1.0
    assert all(t < r.ta for t, k in R.events if k == "m_ping") and (1.9, "m_thud") in R.events
    a = np.asarray(R.frame(2.6).convert("RGB"), np.int16)
    red = (a[..., 0] > 150) & (a[..., 1] < 90) & (a[..., 2] < 90)
    assert red.sum() > 800                                           # red blips + rim
    from tools.factory.maps import flow_value
    f = {"value": 21.6, "shrink_to": 5.1, "shrink_at": 0.9, "shrink_dur": 1.2}
    assert flow_value(f, 0.5) == (21.6, 0.5)
    v, trav = flow_value(f, 2.9)
    assert v == pytest.approx(5.1) and 0.9 < trav < 2.9 - 1.0       # particles slowed after the shrink
    assert flow_value({"value": 8}, 1.7) == (8.0, 1.7)


def test_batch7_globe_zoom_arcs_lanes_pins():
    """v4 full 8c/21b/23a: radius pulls zoom_from -> zoom_end, arcs land with pings, lanes + pins draw, pins hide on the far side."""
    try:
        maps.data()
    except Exception as e:  # noqa: BLE001
        pytest.skip(f"Natural Earth not cached: {e}")
    S = maps.Scene(SCENES["globe_ext"], PROF, 3.0, None, 0)
    G = S.ff
    assert G.radius(0.0)[0] == pytest.approx(640) and G.radius(3.0)[0] == pytest.approx(400)
    pings = sorted(t for t, k in S.events if k == "m_ping")
    assert pytest.approx(0.3 + 0.55) in pings and pytest.approx(0.6 + 0.55) in pings
    assert any(k == "m_draw" for _, k in S.events)
    lo = np.asarray(S.frame(2.0).convert("RGB"), np.int16)
    gold = (lo[..., 0] > 200) & (lo[..., 1] > 150) & (lo[..., 2] < 120)
    assert gold.sum() > 1500                                     # arcs + hot Gulf lane
    plain = maps.Scene({"globe": {k: v for k, v in SCENES["globe_ext"]["globe"].items() if k not in ("arcs", "lanes", "pins")}},
                       PROF, 3.0, None, 0)
    assert np.abs(lo - np.asarray(plain.frame(2.0).convert("RGB"), np.int16)).mean() > 0.5
    from tools.factory.maps_ff import gc_pts
    pts, ang = gc_pts((0, 0), (0, 90), 3)
    assert ang == pytest.approx(np.pi / 2) and pts[1] == pytest.approx([0, 45])
    far = maps.Scene({"globe": {"lat": 20, "from_lon": 56, "to_lon": 56, "at": 0, "dur": 1,
                                "pins": [{"name": "Panama Canal", "lat": 9.1, "lon": -79.7, "at": 0.0}]}}, PROF, 1.0, None, 0)
    near = maps.Scene({"globe": {"lat": 20, "from_lon": -79, "to_lon": -79, "at": 0, "dur": 1,
                                 "pins": [{"name": "Panama Canal", "lat": 9.1, "lon": -79.7, "at": 0.0}]}}, PROF, 1.0, None, 0)
    base = maps.Scene({"globe": {"lat": 20, "from_lon": 56, "to_lon": 56, "at": 0, "dur": 1}}, PROF, 1.0, None, 0)
    a = lambda sc: np.asarray(sc.frame(0.8).convert("RGB"), np.int16)
    assert np.array_equal(a(far), a(base))                       # pin behind the globe = not drawn
    assert np.abs(a(near) - a(maps.Scene({"globe": {"lat": 20, "from_lon": -79, "to_lon": -79, "at": 0, "dur": 1}},
                                         PROF, 1.0, None, 0))).sum() > 0


def test_batch7b_cutaway_lng_and_room_queue_bypass():
    """v4 full 9b/10a: LNG carrier fills icy (not gold) Moss spheres; room queue = 6 tankers fully drawn on frame one, 2 bypass pipes thud."""
    lng = maps.Scene({"cutaway": {"ship": "lng", "tanks": 4, "at": 0.1, "dur": 2.6, "jetty": True, "cap": ""}}, PROF, 3.3, None, 0)
    a = np.asarray(lng.frame(3.2).convert("RGB"), np.int16)
    icy = (a[..., 2] > 230) & (a[..., 1] > 215) & (a[..., 0] > 170) & (a[..., 0] < 215)
    gold = (a[..., 0] > 200) & (a[..., 1] > 150) & (a[..., 1] < 190) & (a[..., 2] < 60)
    assert icy.sum() > 60000 and gold.sum() < 30000                  # four full icy spheres, no gold oil
    try:
        maps.data()
    except Exception as e:  # noqa: BLE001
        pytest.skip(f"Natural Earth not cached: {e}")
    spec = {"at": 0.0, "door_at": 0.0, "tankers": 6, "queue": True, "bypass_at": 2.4, "bypass": 2, "floor": "gulf"}
    S = maps.Scene({"room": spec}, PROF, 3.7, None, 0)
    assert len(S.ff.pipes) == 2 and S.ff.pipes[0]["west"] and not S.ff.pipes[1]["west"]
    thuds = sorted(t for t, k in S.events if k == "m_thud")
    assert len(thuds) == 2 and 2.4 < thuds[0] < 3.0 < thuds[1] < 3.7     # one thud per wall punch, none for the open door
    assert S.ff.creep(0.0) == 0 and all(S.ff.creep(t + 0.05) > S.ff.creep(t) for t in np.arange(0, 3.7, 0.05))
    f0 = np.asarray(S.frame(0.0).convert("RGB"), np.int16)
    f2 = np.asarray(S.frame(2.3).convert("RGB"), np.int16)
    f3 = np.asarray(S.frame(3.6).convert("RGB"), np.int16)
    g = lambda x: ((x[..., 0] > 190) & (x[..., 1] > 140) & (x[..., 2] < 90)).sum()
    assert g(f0) > 0.8 * g(f2)                                       # room already drawn on frame one ('back in the room')
    assert g(f3) > g(f2) + 2000                                      # gold pipes added


def test_batch8_zone_daynight_unfold_alarm():
    """v4 full 6d/16b zone (sea-only hatched area, grows), 18d daynight (night side dark, moves west), 18a unfold alarm rings."""
    try:
        maps.data()
    except Exception as e:  # noqa: BLE001
        pytest.skip(f"Natural Earth not cached: {e}")
    red = lambda x: ((x[..., 0] > 70) & (x[..., 0] > x[..., 1] * 1.8) & (x[..., 0] > x[..., 2] * 1.6)).sum()
    zone = [{"pts": [[26.95, 56.5], [26.0, 57.2], [25.2, 55.6], [25.6, 52.8], [27.2, 51.5], [26.9, 54.2]], "color": "red", "at": 0.1,
             "grow": 1.6}]
    S = maps.Scene({"view": {"lat": 26.4, "lon": 54.5, "span": 7}, "zone": zone, "names": False}, PROF, 2.8, None, 0)
    assert (0.1, "m_draw") in S.events
    r = [red(np.asarray(S.frame(t).convert("RGB"), np.int16)) for t in (0.05, 0.9, 2.6)]
    assert r[0] < 2000 < r[1] < r[2]                                   # spreads from its first point
    land = np.asarray(S.last_mask) > 200
    a = np.asarray(S.frame(2.6).convert("RGB"), np.int16)
    assert red(a * land[..., None]) < 0.03 * r[2]                      # sea only
    band = maps.Scene({"view": {"lat": 26.62, "lon": 56.4, "span": 1.3}, "names": False,
                       "zone": [{"pts": [[26.55, 56.2], [26.65, 56.6]], "color": "red", "at": 0.0, "width": 0.08, "grow": 1.2}]},
                      PROF, 2.6, None, 0)
    assert red(np.asarray(band.frame(2.5).convert("RGB"), np.int16)) > 3 * red(np.asarray(band.frame(0.3).convert("RGB"), np.int16))
    D = maps.Scene({"view": {"lat": 26.55, "lon": 56.35, "span": 2.0}, "daynight": {"at": 0.0, "dur": 2.9, "cycles": 3}, "names": False},
                   PROF, 3.0, None, 0)
    cols = lambda t: np.asarray(D.frame(t).convert("L"), np.float32)[300:700].mean(0)
    c1, c2 = cols(1.0), cols(1.1)
    assert c1.max() - c1.min() > 12                                    # a visible day / night split across the screen
    lag = max(range(-200, 1), key=lambda k: np.corrcoef(c1[400:1500], c2[400 + k:1500 + k])[0, 1])
    assert lag < -20                                                   # the terminator travels east -> west
    U = maps.Scene({"unfold": {"lat": 26.6, "lon": 55.2, "span": 9, "panels": 4, "at": 0.0, "dur": 1.2, "rose": True, "lanes": False,
                               "alarm_at": 1.4}}, PROF, 3.0, None, 0)
    assert (1.4, "m_thud") in U.events and len(U.ff.alarms) == 5
    a1, a2 = (np.asarray(U.frame(t).convert("RGB"), np.int16) for t in (1.35, 2.6))
    assert red(a2) > red(a1) + 3000                                    # rings + red sheet edge after alarm_at
