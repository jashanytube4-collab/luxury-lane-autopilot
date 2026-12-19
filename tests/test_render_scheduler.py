from tools import render_scheduler as rs


def _setup(tmp_path, monkeypatch, free=4000, heavy=0, gpu_used=0):
    monkeypatch.setattr(rs, "STATE", tmp_path / "q.json")
    monkeypatch.setattr(rs, "GPU_LOCK", tmp_path / "gpu.lock")
    monkeypatch.setattr(rs, "RUNDIR", tmp_path / "run")
    monkeypatch.setattr(rs, "free_mb", lambda: free)
    monkeypatch.setattr(rs, "total_mb", lambda: 7500)
    monkeypatch.setattr(rs, "procs", lambda s=0: [{"pid": 100 + i, "ppid": 1, "name": "python.exe", "ws": 900, "cpu": 1, "cmd": "x render.py"} for i in range(heavy)])
    monkeypatch.setattr(rs, "gpu", lambda: {"used_mb": gpu_used, "total_mb": 4096, "util": 0})
    monkeypatch.setattr(rs, "alive", lambda pid: False)
    monkeypatch.setattr(rs, "launch", lambda j: 777)
    monkeypatch.setattr(rs.time, "sleep", lambda s: None)


def _add(ch, label, **kw):
    st = rs.load(); st["seq"] += 1
    st["jobs"].append({"id": st["seq"], "channel": ch, "label": label, "status": "queued", "mem": 1500, "added": str(st["seq"]), **kw})
    rs.save(st)


def test_priority_and_heavy_cap(tmp_path, monkeypatch):
    _setup(tmp_path, monkeypatch, heavy=1)
    _add("ratedesk", "rd"); _add("luxury", "ll")
    st = rs.tick(False)
    s = {j["label"]: j["status"] for j in st["jobs"]}
    assert s == {"ll": "running", "rd": "queued"}   # one slot left, Luxury first


def test_ram_floor_blocks(tmp_path, monkeypatch):
    _setup(tmp_path, monkeypatch, free=2000)
    _add("luxury", "ll")
    assert rs.tick(False)["jobs"][0]["status"] == "queued"


def test_gpu_foreign_user_blocks_gpu_job_only(tmp_path, monkeypatch):
    _setup(tmp_path, monkeypatch, gpu_used=3000)
    _add("ratedesk", "lip", gpu=True); _add("deepspace", "cpu")
    s = {j["label"]: j["status"] for j in rs.tick(False)["jobs"]}
    assert s == {"lip": "queued", "cpu": "running"}


def test_dead_job_requeued_then_failed(tmp_path, monkeypatch):
    _setup(tmp_path, monkeypatch, free=1000)
    _add("luxury", "ll", status="running", pid=5, retries=1, exit_file=str(tmp_path / "none"))
    st = rs.tick(False); assert st["jobs"][0]["status"] == "queued"
    st["jobs"][0].update(status="running"); rs.save(st)
    assert rs.tick(False)["jobs"][0]["status"] == "failed"


def test_foreign_job_never_killed(tmp_path, monkeypatch):
    _setup(tmp_path, monkeypatch)
    _add("ratedesk", "codex", status="running", pid=18332, foreign=True)
    called = []
    monkeypatch.setattr(rs.subprocess, "run", lambda *a, **k: called.append(a))
    rs.cmd_cancel(type("A", (), {"id": 1}))
    assert not called
