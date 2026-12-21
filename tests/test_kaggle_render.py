import json

from tools import kaggle_render as kr


def test_slug_and_status():
    assert kr.slug("DS ep178 / Proxima!") == "ds-ep178-proxima"
    assert kr.slug("") == "job"
    assert kr.parse_status('ref has status "KernelWorkerStatus.COMPLETE"') == "complete"
    assert kr.parse_status("") == "unknown"


def test_validate_job():
    assert kr.validate_job({"cmd": "python a.py", "outputs": ["out/*.mp4"]}) == []
    assert kr.validate_job({"cmd": "", "outputs": []})
    assert kr.validate_job({"cmd": "x", "outputs": ["../x.mp4"]})


def test_stage_job(tmp_path):
    job = tmp_path / "j"
    kr.init_job(job, "python make.py", ["out/*.mp4"])
    (job / "make.py").write_text("print(1)")
    (job / "sub").mkdir()
    (job / "sub" / "a.txt").write_text("a")
    (job / "kaggle_out").mkdir()
    (job / "kaggle_out" / "old.mp4").write_text("x")
    stage = kr.stage_job(job, "demo", gpu=True)
    assert (stage / "ds" / "job.json").exists() and (stage / "ds" / "sub" / "a.txt").exists()
    assert not (stage / "ds" / "kaggle_out").exists()
    meta = json.loads((stage / "kernel" / "kernel-metadata.json").read_text())
    assert meta["enable_gpu"] is True and meta["dataset_sources"] == [f"{kr.OWNER}/demo-assets"]
    assert "job.json" in (stage / "kernel" / "runner.py").read_text()
