import pytest

from tools import ab_thumb


def test_title_test_rejects_empty_and_too_long_titles():
    with pytest.raises(SystemExit):
        ab_thumb.run_title("x", [""], dry=True)
    with pytest.raises(SystemExit):
        ab_thumb.run_title("x", ["a" * 101], dry=True)
