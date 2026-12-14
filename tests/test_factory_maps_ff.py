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
