from PIL import Image, ImageDraw

from tools.factory.queue import is_empty_dark


def test_empty_dark_frame_is_black():
    assert is_empty_dark(Image.new("L", (320, 180), 0))
    assert is_empty_dark(Image.new("L", (320, 180), 7))


def test_dark_frame_with_caption_is_not_black():
    im = Image.new("L", (320, 180), 6)
    ImageDraw.Draw(im).rectangle((90, 155, 230, 165), fill=240)   # caption strip ~2.4% of pixels
    assert not is_empty_dark(im)


def _pack(path, words):
    import json
    path.write_text(json.dumps({"channel": "c", "beats": [{"text": " ".join(["w"] * words)}]}), encoding="utf-8")


def test_persist_keeps_jobs_added_meanwhile(tmp_path, monkeypatch):
    """2026-12-02 lost update: a long run-next saved its old in-memory queue over an 'add --redo' made meanwhile."""
    import tools.factory.queue as q
    monkeypatch.setattr(q, "QUEUE", tmp_path / "queue.json")
    running = dict(channel="c", slug="a", added="t1", state="github", log=[])
    q.save([running])
    q.save(q.load() + [dict(channel="c", slug="b", added="t2", state="queued", log=[])])   # other process adds
    running["state"] = "done"
    q.persist(running)
    jobs = {j["slug"]: j["state"] for j in q.load()}
    assert jobs == {"a": "done", "b": "queued"}


def test_run_next_holds_short_packs(tmp_path, monkeypatch):
    import argparse
    import tools.factory.queue as q
    (tmp_path / "s").mkdir()
    _pack(tmp_path / "s" / "short.json", 150)
    monkeypatch.setattr(q, "ROOT", tmp_path)
    monkeypatch.setattr(q, "QUEUE", tmp_path / "queue.json")
    monkeypatch.setattr(q, "LOCK", tmp_path / "queue.lock")
    q.save([dict(channel="c", slug="short", added="t", pack="s/short.json", state="queued", github=True, attempts=0, log=[])])
    q.cmd_run_next(argparse.Namespace(force_fallback=False, timeout_min=1))
    job = q.load()[0]
    assert job["state"] == "held" and "too short: 150 words" in job["reason"]
    assert not (tmp_path / "queue.lock").exists()
