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
