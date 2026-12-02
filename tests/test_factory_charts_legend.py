"""Two-series line legend must not use a glyph missing from the body font (the '●' rendered as an empty box)."""
import inspect

from tools.factory import charts


def test_line_legend_draws_dot_as_shape():
    src = inspect.getsource(charts)
    assert '"● "' not in src


def test_two_series_line_renders():
    sc = {"kind": "line", "title": "T", "source": "S", "x": ["a", "b", "c"],
          "series": [{"name": "Diesel", "values": [1, 3, 2]}, {"name": "Petrol", "values": [1, 2, 1.5]}]}
    prof = {"accent": "#e08a00", "pace_max": 4.0}
    im = charts.render_scene(sc, prof, 3.0, None, 0, still_at=2.5)
    assert im.size == (charts.W, charts.H)
