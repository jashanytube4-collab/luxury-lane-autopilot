import json

import pytest

from tools import end_screen


def test_channel_id_comes_from_upload_meta(tmp_path):
    for slug, cid in (("a", None), ("b", "UCabc")):
        d = tmp_path / "ratedesk" / slug
        d.mkdir(parents=True)
        (d / "meta.json").write_text(json.dumps({"channel_id": cid}), encoding="utf-8")
    assert end_screen.channel_id("ratedesk", tmp_path) == "UCabc"


def test_channel_without_id_stops(tmp_path):
    with pytest.raises(SystemExit):
        end_screen.channel_id("nothing", tmp_path)


def test_start_time_on_short_and_long_videos():
    assert end_screen._start_for("9:05:07") == "8:55:07"
    assert end_screen._start_for("1:31:18:07") == "1:31:08:07"
    assert end_screen._start_for("1:00:05:00") == "0:59:55:00"


def test_zero_padded_time_is_the_same_time():
    assert end_screen._same_time("09:56:24", "9:56:24")
    assert not end_screen._same_time("09:56:24", "9:57:24")
