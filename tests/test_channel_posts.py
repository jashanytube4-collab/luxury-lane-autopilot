import json
from datetime import datetime

from tools import channel_posts as cp


def test_pending_skips_done_and_past(tmp_path, monkeypatch):
    (tmp_path / "w").mkdir()
    man = [{"date": "2026-12-21", "time": "09:30", "caption": "a"}, {"date": "2026-12-21", "time": "19:30", "caption": "b"},
           {"date": "2026-12-22", "time": "09:30", "caption": "c"}]
    monkeypatch.setattr(cp, "load_manifest", lambda key: man)
    monkeypatch.setattr(cp, "DONE", tmp_path / "done.json")
    (tmp_path / "done.json").write_text(json.dumps(["deepspace:2026-12-22_09:30"]))
    got = cp.pending("deepspace", now=datetime(2026, 12, 21, 10, 0))
    assert [p["caption"] for _, p in got] == ["b"]
