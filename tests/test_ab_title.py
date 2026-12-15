import pytest

pytest.importorskip("playwright")  # CI self-test has no playwright
from tools import ab_thumb  # noqa: E402


def test_title_test_rejects_empty_and_too_long_titles():
    with pytest.raises(SystemExit):
        ab_thumb.run_title("x", [""], dry=True)
    with pytest.raises(SystemExit):
        ab_thumb.run_title("x", ["a" * 101], dry=True)
