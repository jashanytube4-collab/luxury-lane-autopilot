import pytest

np = pytest.importorskip("numpy")

from tools import picture_qa as pq


def test_frame_stats_tells_colour_and_edges_apart():
    grey = np.full((60, 80, 3), 120, np.uint8)
    sat, edge = pq.frame_stats(grey)
    assert sat < 1 and edge < 1
    stripes = np.zeros((60, 80, 3), np.uint8)
    stripes[:, ::2] = (255, 40, 40)
    sat, edge = pq.frame_stats(stripes)
    assert sat > 100 and edge > pq.SOFT_BELOW


def test_only_long_stretches_fail():
    assert pq.stretches([5] * 15 + [90] * 5, 25) == []
    assert pq.stretches([90] * 3 + [5] * 16, 25) == [(3, 19)]


def test_judge():
    assert pq.judge([(120, 150)] * 60)["pass"]
    bad = pq.judge([(120, 150)] * 20 + [(5, 150)] * 30)
    assert not bad["pass"] and bad["grey"] == [(20, 50)] and not bad["soft"]
    assert not pq.judge([])["pass"]


def test_uploader_gates_archive_channels_only(monkeypatch):
    from tools.factory import upload_studio as up
    monkeypatch.setattr(pq, "measure", lambda video: [(5, 20)] * 60)
    assert up.picture_gate("ratedesk", "x.mp4") == ""
    assert "picture quality FAIL" in up.picture_gate("scamautopsy", "x.mp4")
