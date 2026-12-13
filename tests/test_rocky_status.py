import sys
import pytest
from tools import rocky_call, rocky_status


def test_classify_collapses_and_labels():
    procs = [("claude.exe", 'claude.exe -p "Follow work/keepbusy/prompt.txt"'), ("claude.exe", "claude.exe --remote-control Rocky"),
             ("python.exe", "python -m tools.tag_seconds --pool"), ("python.exe", "python -m tools.tag_seconds --pool"),
             ("python.exe", ""), ("ffmpeg.exe", "ffmpeg -i a b")]
    rows = rocky_status.classify(procs)
    whats = [r["what"] for r in rows]
    assert sum("tagging" in w for w in whats) == 1
    assert any(r["who"] == "Claude" and "keepbusy" in r["what"] for r in rows)
    assert any("render" in w for w in whats)


@pytest.mark.skipif(sys.platform != "win32", reason="Status reads Windows memory/process info")
def test_snapshot_has_bars():
    s = rocky_status.snapshot()
    assert s["bars"] and all(0 <= b["pct"] <= 100 for b in s["bars"])


def test_job_poll_keeps_answer_when_page_is_away():
    job = {"id": "x", "events": [{"say": "hi"}, {"done": True}], "done": 1.0, "last_poll": 0}
    rocky_call.JOBS["x"] = job
    d = rocky_call.poll_job("x", 0, wait=0.1)
    assert d["done"] and len(d["events"]) == 2
    assert rocky_call.poll_job("nope", 0, wait=0.1)["gone"]
