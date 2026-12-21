"""Offload a render job to a free Kaggle CPU (or GPU) kernel (rule 80): 4 cores, ~30 GB RAM, 12 h sessions.

A JOB is a folder holding everything the render needs (script, inputs) plus job.json:
    {"cmd": "python make.py", "outputs": ["out/*.mp4"], "pip": ["pillow"], "apt": [], "gpu": false}
The tool: zips the folder into a private dataset, pushes a generic runner kernel (ffmpeg is preinstalled on Kaggle),
polls it, downloads the kernel output into <job>/kaggle_out/.  Resumable: state in <job>/kaggle_state.json.

    .venv\\Scripts\\python.exe -m tools.kaggle_render run <job_dir> [--name slug] [--gpu] [--no-wait]
    .venv\\Scripts\\python.exe -m tools.kaggle_render status <job_dir>
    .venv\\Scripts\\python.exe -m tools.kaggle_render fetch <job_dir>
    .venv\\Scripts\\python.exe -m tools.kaggle_render init <job_dir> "<cmd>" "<glob>" ...   (writes job.json)

Limits: dataset <= ~20 GB, kernel disk 20 GB working; internet on in the kernel (allows downloading public assets).
Never prints the Kaggle key. Laptop keeps only light jobs; heavy ones go here when the pack needs no local-only footage."""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
KAGGLE = str(ROOT / ".venv" / "Scripts" / "kaggle.exe")
OWNER = "jashanpreetsingh001"
SKIP_DIRS = {"kaggle_out", "__pycache__", ".git", "kaggle_stage"}

RUNNER = r'''"""Generic Kaggle render runner. Reads job.json from the mounted dataset, runs cmd, copies outputs."""
import glob, json, os, shutil, subprocess, sys, time
T0 = time.time()
def log(*a): print(f"[{time.time()-T0:6.0f}s]", *a, flush=True)
hits = glob.glob("/kaggle/input/**/job.json", recursive=True)
if not hits: raise SystemExit("no job.json in /kaggle/input")
SRC = os.path.dirname(hits[0]); W = "/kaggle/working"; JOB = os.path.join("/kaggle/temp", "job")
os.makedirs("/kaggle/temp", exist_ok=True); shutil.rmtree(JOB, ignore_errors=True); shutil.copytree(SRC, JOB)
job = json.load(open(os.path.join(JOB, "job.json"))); log("job", job)
for p in job.get("pip", []): subprocess.run([sys.executable, "-m", "pip", "install", "-q", p], check=False)
if job.get("apt"): subprocess.run("apt-get install -y -q " + " ".join(job["apt"]), shell=True, check=False)
log("cpus", os.cpu_count(), "ffmpeg", subprocess.run("ffmpeg -version | head -1", shell=True, capture_output=True, text=True).stdout.strip())
r = subprocess.run(job["cmd"], shell=True, cwd=JOB, env={**os.environ, "JOB_DIR": JOB, "OUT_DIR": W, "PYTHONUTF8": "1"})
log("cmd rc", r.returncode)
n = 0
for pat in job.get("outputs", []):
    for f in glob.glob(os.path.join(JOB, pat), recursive=True):
        if os.path.isfile(f):
            shutil.copy(f, os.path.join(W, os.path.basename(f))); n += 1; log("out", f)
open(os.path.join(W, "result.json"), "w").write(json.dumps({"rc": r.returncode, "outputs": n, "secs": round(time.time() - T0)}))
if r.returncode or not n: raise SystemExit(f"FAILED rc={r.returncode} outputs={n}")
log("DONE")
'''


def slug(s: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")
    return (s or "job")[:40]


def kernel_metadata(name: str, gpu: bool = False, owner: str = OWNER) -> dict:
    return {"id": f"{owner}/{name}-kernel", "title": f"{name} kernel", "code_file": "runner.py", "language": "python",
            "kernel_type": "script", "is_private": True, "enable_gpu": bool(gpu), "enable_tpu": False, "enable_internet": True,
            "dataset_sources": [f"{owner}/{name}-assets"], "competition_sources": [], "kernel_sources": [], "model_sources": []}


def dataset_metadata(name: str, owner: str = OWNER) -> dict:
    return {"title": f"{name} assets", "id": f"{owner}/{name}-assets", "licenses": [{"name": "CC0-1.0"}]}


def parse_status(out: str) -> str:
    m = re.search(r'status "?(?:KernelWorkerStatus\.)?([A-Za-z_]+)', out or "")
    return (m.group(1) if m else "unknown").lower()


def validate_job(job: dict) -> list[str]:
    errs = []
    if not str(job.get("cmd", "")).strip():
        errs.append("job.json needs 'cmd'")
    if not job.get("outputs"):
        errs.append("job.json needs 'outputs' (list of globs relative to the job dir)")
    for p in job.get("outputs", []):
        if os.path.isabs(p) or ".." in Path(p).parts:
            errs.append(f"output glob must be relative: {p}")
    return errs


def stage_job(job_dir: Path, name: str, gpu: bool = False) -> Path:
    """Copy job folder (minus junk) into <job>/kaggle_stage/{ds,kernel}; returns stage root."""
    stage = job_dir / "kaggle_stage"
    shutil.rmtree(stage, ignore_errors=True)
    ds, kern = stage / "ds", stage / "kernel"
    ds.mkdir(parents=True); kern.mkdir(parents=True)
    for p in job_dir.iterdir():
        if p.name in SKIP_DIRS or p.name.startswith("kaggle_state"):
            continue
        if p.is_dir():
            shutil.copytree(p, ds / p.name, ignore=shutil.ignore_patterns(*SKIP_DIRS))
        else:
            shutil.copy2(p, ds / p.name)
    (ds / "dataset-metadata.json").write_text(json.dumps(dataset_metadata(name)))
    (kern / "runner.py").write_text(RUNNER, encoding="utf-8")
    (kern / "kernel-metadata.json").write_text(json.dumps(kernel_metadata(name, gpu)))
    return stage


def k(*a, timeout=600, tries=3):
    for i in range(tries):
        try:
            r = subprocess.run([KAGGLE, *a], capture_output=True, text=True, encoding="utf-8", errors="replace",
                               timeout=timeout, cwd=ROOT, env={**os.environ, "PYTHONIOENCODING": "utf-8", "PYTHONUTF8": "1"})
            out = ((r.stdout or "") + (r.stderr or "")).strip()
            if r.returncode == 0 or i == tries - 1:
                return r.returncode, out
        except Exception as e:  # noqa: BLE001
            print(f"kaggle {a[:2]} try {i + 1}: {e!r}"[:200], flush=True)
        time.sleep(30)
    return 99, "kaggle cli unreachable"


def _state(job_dir: Path) -> dict:
    f = job_dir / "kaggle_state.json"
    return json.loads(f.read_text()) if f.exists() else {}


def _save(job_dir: Path, st: dict, **kw) -> None:
    st.update(kw)
    (job_dir / "kaggle_state.json").write_text(json.dumps(st))


def init_job(job_dir: Path, cmd: str, outputs: list[str], pip=None, gpu=False) -> Path:
    job_dir.mkdir(parents=True, exist_ok=True)
    job = {"cmd": cmd, "outputs": outputs, "pip": pip or [], "apt": [], "gpu": gpu}
    errs = validate_job(job)
    if errs:
        raise SystemExit("; ".join(errs))
    (job_dir / "job.json").write_text(json.dumps(job, indent=1))
    return job_dir / "job.json"


def push(job_dir: Path, name: str, gpu: bool) -> dict:
    job = json.loads((job_dir / "job.json").read_text())
    errs = validate_job(job)
    if errs:
        raise SystemExit("; ".join(errs))
    st = _state(job_dir)
    stage = stage_job(job_dir, name, gpu or bool(job.get("gpu")))
    ds = stage / "ds"
    dsid = f"{OWNER}/{name}-assets"
    c, o = k("datasets", "status", dsid)
    if c == 0 and "ready" in o.lower():
        c, o = k("datasets", "version", "-p", str(ds), "-m", f"run {time.strftime('%m-%d %H:%M')}", "-r", "zip", timeout=3600)
    else:
        c, o = k("datasets", "create", "-p", str(ds), "-r", "zip", timeout=3600)
    print("dataset:", c, o[-200:], flush=True)
    if c:
        raise SystemExit("dataset upload failed")
    for _ in range(90):
        if "ready" in k("datasets", "status", dsid)[1].lower():
            break
        time.sleep(20)
    time.sleep(90)
    c, o = k("kernels", "push", "-p", str(stage / "kernel"))
    print("push:", c, o[-250:], flush=True)
    if c or "error" in o.lower():
        raise SystemExit("kernel push failed")
    _save(job_dir, st, phase="pushed", name=name, t0=time.time(), kernel=f"{OWNER}/{name}-kernel")
    return st


def wait(job_dir: Path, hours: float = 11.5) -> str:
    st = _state(job_dir)
    t0 = st.get("t0", time.time())
    s = "unknown"
    for _ in range(int(hours * 60)):
        s = parse_status(k("kernels", "status", st["kernel"], timeout=180)[1])
        print(time.strftime("%H:%M:%S"), "status", s, f"({(time.time() - t0) / 60:.0f} min)", flush=True)
        if any(w in s for w in ("complete", "error", "cancel")):
            break
        time.sleep(60)
    _save(job_dir, st, final=s, minutes=round((time.time() - t0) / 60, 1))
    return s


def fetch(job_dir: Path) -> list[Path]:
    st = _state(job_dir)
    out = job_dir / "kaggle_out"
    shutil.rmtree(out, ignore_errors=True)
    out.mkdir()
    c, o = k("kernels", "output", st["kernel"], "-p", str(out), timeout=3600)
    print("output:", c, o[-150:], flush=True)
    files = [p for p in out.iterdir() if p.is_file() and p.suffix != ".log"]
    ok = (st.get("final", "") and "complete" in st["final"]) and any(p.suffix in (".mp4", ".mov", ".mkv", ".wav", ".mp3", ".png", ".json") and p.name != "result.json" for p in files)
    _save(job_dir, st, phase="done" if ok else "failed")
    if not ok:
        logs = list(out.glob("*.log"))
        print("FAILED", st.get("final"), (logs[0].read_text(errors="ignore")[-1500:] if logs else ""), flush=True)
    return files


def main(argv=None) -> int:
    a = list(sys.argv[1:] if argv is None else argv)
    if len(a) < 2 or a[0] not in ("run", "status", "fetch", "init"):
        print(__doc__)
        return 2
    cmd, job_dir = a[0], Path(a[1]).resolve()
    flags = [x for x in a[2:] if x.startswith("--")]
    rest = [x for x in a[2:] if not x.startswith("--")]
    if cmd == "init":
        print(init_job(job_dir, rest[0], rest[1:], gpu="--gpu" in flags))
        return 0
    st = _state(job_dir)
    if cmd == "status":
        if not st:
            print("no state")
            return 1
        print(json.dumps(st), parse_status(k("kernels", "status", st["kernel"], timeout=180)[1]))
        return 0
    if cmd == "fetch":
        print([str(p) for p in fetch(job_dir)])
        return 0
    name = slug(rest[0] if rest else job_dir.name)
    if st.get("phase") not in ("pushed", "done") or "--fresh" in flags:
        push(job_dir, name, "--gpu" in flags)
    if "--no-wait" in flags:
        return 0
    if _state(job_dir).get("phase") == "pushed":
        wait(job_dir)
        fetch(job_dir)
    return 0 if _state(job_dir).get("phase") == "done" else 1


if __name__ == "__main__":
    raise SystemExit(main())
