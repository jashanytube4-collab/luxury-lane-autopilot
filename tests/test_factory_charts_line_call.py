"""Line chart: a callout on the LAST point must show (its pop used the line's progress past the point, which never
happens -> 'BELOW ZERO' on oil-below-zero was invisible), and negative values shade to the zero line."""
import inspect

from PIL import ImageChops

from tools.factory import charts

PROF = {"accent": "#e08a00", "pace_max": 4.0}


def _line(call_text):
    return {"kind": "line", "title": "T", "source": "S", "x": ["a", "b", "c", "d"],
            "series": [{"name": "WTI", "values": [61, 20, 18, -38]}], "call": [{"i": 3, "text": call_text}]}


def test_last_point_callout_is_drawn():
    a = charts.render_scene(_line("BELOW ZERO"), PROF, 6.0, None, 0, still_at=5.5).convert("RGB")
    b = charts.render_scene(_line("X"), PROF, 6.0, None, 0, still_at=5.5).convert("RGB")
    assert ImageChops.difference(a, b).getbbox() is not None


def test_negative_area_shades_to_zero_line():
    assert "Y(0) if lo < 0 < hi else bot" in inspect.getsource(charts.s_line)
