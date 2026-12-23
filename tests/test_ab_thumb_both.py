import pytest

from tools import ab_thumb


def test_both_refuses_a_bad_title_before_any_browser_opens(tmp_path):
    for title in ("", "   ", "x" * 101):
        with pytest.raises(SystemExit, match="title"):
            ab_thumb.run_both("vid", title, tmp_path / "t.jpg")


def test_both_refuses_a_missing_thumbnail(tmp_path):
    with pytest.raises(SystemExit, match="not found"):
        ab_thumb.run_both("vid", "A fair title", tmp_path / "missing.jpg")
