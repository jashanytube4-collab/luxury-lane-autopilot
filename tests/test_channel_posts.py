import json
from datetime import datetime

import pytest

from tools import channel_posts as cp
from tools import ds_posts


def test_pending_skips_done_and_past(tmp_path, monkeypatch):
    (tmp_path / "w").mkdir()
    man = [{"date": "2026-12-21", "time": "09:30", "caption": "a"}, {"date": "2026-12-21", "time": "19:30", "caption": "b"},
           {"date": "2026-12-22", "time": "09:30", "caption": "c"}]
    monkeypatch.setattr(cp, "load_manifest", lambda key: man)
    monkeypatch.setattr(cp, "DONE", tmp_path / "done.json")
    (tmp_path / "done.json").write_text(json.dumps(["deepspace:2026-12-22_09:30"]))
    got = cp.pending("deepspace", now=datetime(2026, 12, 21, 10, 0))
    assert [p["caption"] for _, p in got] == ["b"]


def test_picture_post(tmp_path, monkeypatch):
    monkeypatch.setattr(cp, "ROOT", tmp_path)
    (tmp_path / "a.jpg").write_bytes(b"x")
    assert cp.picture({"image": None}) is None
    assert cp.picture({"image": "a.jpg"}) == tmp_path / "a.jpg"
    with pytest.raises(FileNotFoundError):
        cp.picture({"image": "missing.jpg"})


def test_curated_keeps_the_picture(tmp_path):
    f = tmp_path / "p.yaml"
    f.write_text("- date: '2099-01-01'\n  time: '17:00'\n  image: work/a.jpg\n  text: \"Look.\\n\\nSubscribe.\"\n",
                 encoding="utf-8")
    assert ds_posts.curated(f)[0]["image"] == "work/a.jpg"
