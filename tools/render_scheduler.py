"""RAM/GPU-aware render queue (rule 57/76: laptop never idle, max ~2 heavy jobs, 7.4 GB RAM).

  python -m tools.render_scheduler status                      profile (RAM, heavy procs, GPU) + queue
  python -m tools.render_scheduler add <channel> <label> --cmd "<full command>" [--cwd DIR] [--mem 1500] [--gpu]
                                    [--prio N] [--done-file F] [--retries 2]
  python -m tools.render_scheduler adopt <pid> <channel> <label> [--gpu]   register a job someone else started (counted, NEVER killed)
  python -m tools.render_scheduler tick                        start what fits right now (one round, safe to call from keepbusy)
  python -m tools.render_scheduler daemon [--every 60]         tick forever
  python -m tools.render_scheduler cancel <id>                 only queued entries, or running ones THIS scheduler started

Rules: a job starts only if free RAM - mem floor >= its mem estimate, heavy count < MAX_HEAVY, and (for GPU jobs) the GPU lock
is free AND nvidia-smi shows no foreign GPU user. Priority = portfolio order (Luxury, Deep Space, Barrel Brief, Rate Desk,
Abyss Archive, Manhunt), then --prio, then age. Jobs are resumable: the command must be idempotent (resume from its own state);
a started job that dies without exit code 0 is re-queued up to --retries times. Foreign processes (Codex, Fable, owner) are
only counted, never touched. State: rocky/render_queue.json (Status page + audit). Hidden launch = WMI cmd /c python.exe
(never pythonw: its ffmpeg children die). No secrets are read or written."""
import argparse
import ctypes
import json
import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STATE = ROOT / "rocky" / "render_queue.json"
GPU_LOCK = ROOT / "work" / "render_gpu.lock"
RUNDIR = ROOT / "work" / "render_sched"
MEM_FLOOR_MB = 1200   # never start anything that would leave less than this free
MAX_HEAVY = 2         # rule 57/76
HEAVY_WS_MB = 350     # a python/ffmpeg using more than this counts as a heavy job
GPU_BUSY_MB = 1200    # nvidia-smi memory.used above this = somebody else owns the GPU
ORDER = ["luxury", "deepspace", "barrelbrief", "ratedesk", "abyssarchive", "manhunt"]
SERVICES = ("rocky_call", "rocky_telegram", "comment_replier", "llama-server", "telegram_delivery", "render_scheduler",
            "playwright", "codex.js", "claude")


def free_mb() -> int:
    class MS(ctypes.Structure):
        _fields_ = [("l", ctypes.c_ulong), ("load", ctypes.c_ulong), ("tp", ctypes.c_ulonglong), ("ap", ctypes.c_ulonglong),
                    ("tpf", ctypes.c_ulonglong), ("apf", ctypes.c_ulonglong), ("tv", ctypes.c_ulonglong),
                    ("av", ctypes.c_ulonglong), ("ex", ctypes.c_ulonglong)]
    m = MS()
    m.l = ctypes.sizeof(MS)
    ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
    return int(m.ap / 2**20)


def total_mb() -> int:
    class MS(ctypes.Structure):
        _fields_ = [("l", ctypes.c_ulong), ("load", ctypes.c_ulong), ("tp", ctypes.c_ulonglong), ("ap", ctypes.c_ulonglong),
                    ("tpf", ctypes.c_ulonglong), ("apf", ctypes.c_ulonglong), ("tv", ctypes.c_ulonglong),
                    ("av", ctypes.c_ulonglong), ("ex", ctypes.c_ulonglong)]
    m = MS()
    m.l = ctypes.sizeof(MS)
    ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
    return int(m.tp / 2**20)


def _ps(script: str, timeout=60) -> str:
    r = subprocess.run(["powershell", "-NoProfile", "-Command", script], capture_output=True, text=True,
                       encoding="utf-8", errors="replace", timeout=timeout)
    return r.stdout


def procs(sample_s: float = 0.0) -> list:
    """python/ffmpeg/node processes: pid, name, ws_mb, cpu_s, cmd (and cpu delta when sample_s > 0)."""
    q = ("Get-CimInstance Win32_Process | Where-Object {$_.Name -match '^(python|ffmpeg|ffprobe|llama-server)'} | "
         "ForEach-Object {[pscustomobject]@{pid=$_.ProcessId;ppid=$_.ParentProcessId;name=$_.Name;ws=[int]($_.WorkingSetSize/1MB);"
         "cpu=[double](($_.KernelModeTime+$_.UserModeTime)/1e7);cmd=$_.CommandLine}} | ConvertTo-Json -Compress")

    def snap():
        out = _ps(q).strip()
        if not out:
            return []
        d = json.loads(out)
        return d if isinstance(d, list) else [d]
    a = snap()
    if sample_s:
        time.sleep(sample_s)
        b = {p["pid"]: p for p in snap()}
        for p in a:
            p["dcpu"] = round(b.get(p["pid"], p)["cpu"] - p["cpu"], 2)
    return a


def is_service(cmd: str) -> bool:
    c = (cmd or "").lower()
    return any(s in c for s in SERVICES)


def heavy_foreign(ps: list, own_pids: set) -> list:
    """Heavy = python/ffmpeg over HEAVY_WS_MB (or ffmpeg encoding) that is not a service and not a child counted twice."""
    heavy = [p for p in ps if p["name"].lower() in ("python.exe", "ffmpeg.exe") and p["ws"] >= HEAVY_WS_MB
             and not is_service(p.get("cmd")) and p["pid"] not in own_pids]
    # ffmpeg whose parent is already a heavy python is the same job
    hp = {p["pid"] for p in heavy}
    return [p for p in heavy if p["ppid"] not in hp]


def gpu() -> dict:
    try:
        r = subprocess.run(["nvidia-smi", "--query-gpu=memory.used,memory.total,utilization.gpu", "--format=csv,noheader,nounits"],
                           capture_output=True, text=True, timeout=15)
        u, t, g = [int(x) for x in r.stdout.strip().split(",")]
        return {"used_mb": u, "total_mb": t, "util": g}
    except Exception:
        return {"used_mb": 0, "total_mb": 0, "util": 0}


def alive(pid) -> bool:
    if not pid:
        return False
    out = _ps(f"if (Get-Process -Id {int(pid)} -ErrorAction SilentlyContinue) {{'1'}}")
    return out.strip() == "1"


def load() -> dict:
    if STATE.exists():
        try:
            return json.loads(STATE.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {"jobs": [], "seq": 0}


def save(st: dict, prof: dict | None = None) -> None:
    if prof is not None:
        st["profile"] = prof
    st["updated"] = time.strftime("%Y-%m-%d %H:%M:%S")
    STATE.parent.mkdir(parents=True, exist_ok=True)
    tmp = STATE.with_suffix(".tmp")
    tmp.write_text(json.dumps(st, indent=1), encoding="utf-8")
    os.replace(tmp, STATE)


def rank(j: dict):
    ch = (j.get("channel") or "").lower().replace(" ", "")
    return (ORDER.index(ch) if ch in ORDER else len(ORDER), j.get("prio", 5), j.get("added", ""))


def gpu_lock_owner():
    if GPU_LOCK.exists():
        try:
            pid = int(GPU_LOCK.read_text().split()[0])
            if alive(pid):
                return pid
        except Exception:
            pass
        GPU_LOCK.unlink(missing_ok=True)   # stale lock from a dead job
    return None


def launch(j: dict) -> int | None:
    """Hidden WMI launch; the wrapper bat records the exit code so a crash is told apart from a finish."""
    RUNDIR.mkdir(parents=True, exist_ok=True)
    bat = RUNDIR / f"job{j['id']}.bat"
    exitf = RUNDIR / f"job{j['id']}.exit"
    exitf.unlink(missing_ok=True)
    log = RUNDIR / f"job{j['id']}.log"
    bat.write_text("@echo off\r\nset PYTHONUTF8=1\r\ncd /d \"%s\"\r\n%s >> \"%s\" 2>&1\r\necho %%errorlevel%% > \"%s\"\r\n"
                   % (j.get("cwd") or ROOT, j["cmd"], log, exitf), encoding="utf-8")
    j["log"], j["exit_file"] = str(log), str(exitf)
    ps = ("$s=([wmiclass]'Win32_ProcessStartup').CreateInstance(); $s.ShowWindow=0; "
          "$r=([wmiclass]'Win32_Process').Create('cmd /c \"%s\"','%s',$s); \"$($r.ReturnValue) $($r.ProcessId)\"" % (bat, ROOT))
    out = _ps(ps).split()
    return int(out[1]) if len(out) == 2 and out[0] == "0" else None


def tick(verbose=True) -> dict:
    st = load()
    ps = procs()
    # 1. settle jobs this scheduler started
    for j in st["jobs"]:
        if j["status"] == "running" and not j.get("foreign"):
            if alive(j.get("pid")):
                continue
            ef = Path(j.get("exit_file", ""))
            code = ef.read_text().strip() if ef.exists() else None
            if code == "0" and (not j.get("done_file") or Path(j["done_file"]).exists()):
                j["status"], j["finished"] = "done", time.strftime("%Y-%m-%d %H:%M:%S")
            else:
                j["tries"] = j.get("tries", 0) + 1
                j["status"] = "queued" if j["tries"] <= j.get("retries", 2) else "failed"
                j["note"] = f"ended code={code}; try {j['tries']}"
        elif j["status"] == "running" and j.get("foreign") and not alive(j.get("pid")):
            j["status"], j["finished"] = "done", time.strftime("%Y-%m-%d %H:%M:%S")
    lock = gpu_lock_owner()
    if lock and not any(j.get("pid") == lock and j["status"] == "running" for j in st["jobs"]):
        pass  # foreign GPU lock holder: respected
    own = {j["pid"] for j in st["jobs"] if j["status"] == "running" and j.get("pid")}
    hf = heavy_foreign(ps, own)
    running_own = [j for j in st["jobs"] if j["status"] == "running"]
    heavy_n = len(hf) + len([j for j in running_own if not j.get("foreign")])
    g = gpu()
    prof = {"free_mb": free_mb(), "total_mb": total_mb(), "floor_mb": MEM_FLOOR_MB, "max_heavy": MAX_HEAVY, "heavy_now": heavy_n,
            "foreign_heavy": [{"pid": p["pid"], "mb": p["ws"], "cmd": (p.get("cmd") or "")[-110:]} for p in hf],
            "gpu": g, "ffmpeg_count": sum(1 for p in ps if p["name"].lower() == "ffmpeg.exe"),
            "idle_defect": heavy_n == 0 and not any(j["status"] == "queued" for j in st["jobs"])}
    started = []
    for j in sorted([x for x in st["jobs"] if x["status"] == "queued"], key=rank):
        fm = free_mb()
        if heavy_n >= MAX_HEAVY:
            break
        if fm - MEM_FLOOR_MB < j.get("mem", 1500):
            j["wait"] = f"RAM free {fm} - floor {MEM_FLOOR_MB} < need {j.get('mem', 1500)}"
            continue
        if j.get("gpu"):
            if gpu_lock_owner() or g["used_mb"] > GPU_BUSY_MB:
                j["wait"] = "GPU busy (lock or foreign user)"
                continue
        pid = launch(j)
        if not pid:
            j["wait"] = "launch failed"
            continue
        j.update(status="running", pid=pid, started=time.strftime("%Y-%m-%d %H:%M:%S"), wait="")
        if j.get("gpu"):
            GPU_LOCK.write_text(f"{pid} {j['id']} {j['channel']}")
        heavy_n += 1
        started.append(j["id"])
        time.sleep(20)   # let the job allocate before the next admission check
    prof["heavy_now"] = heavy_n
    save(st, prof)
    if verbose:
        print(f"free {prof['free_mb']} MB | heavy {heavy_n}/{MAX_HEAVY} | started {started} | queued "
              f"{sum(1 for j in st['jobs'] if j['status'] == 'queued')} | GPU {g['used_mb']} MB")
    return st


def cmd_status(a):
    st = tick(verbose=False) if a.tick else load()
    ps = procs(2.0)
    print(f"RAM free {free_mb()} / {total_mb()} MB (floor {MEM_FLOOR_MB}) | GPU {gpu()}")
    print("pid     MB   cpu/2s  name        cmd")
    for p in sorted(ps, key=lambda x: -x["ws"])[:12]:
        flag = "" if p["dcpu"] > 0.05 or p["ws"] < 100 else "  <-- IDLE holder (no CPU in 2 s)"
        print(f"{p['pid']:<7} {p['ws']:<5} {p['dcpu']:<7} {p['name']:<11} {(p.get('cmd') or '')[-90:]}{flag}")
    for j in sorted(st["jobs"], key=rank):
        print(f"#{j['id']} {j['status']:<8} {j['channel']:<12} {j['label']} pid={j.get('pid')} {j.get('wait', '') or j.get('note', '')}")


def cmd_add(a):
    st = load()
    st["seq"] += 1
    st["jobs"].append({"id": st["seq"], "channel": a.channel, "label": a.label, "cmd": a.cmd, "cwd": a.cwd, "mem": a.mem,
                       "gpu": a.gpu, "prio": a.prio, "done_file": a.done_file, "retries": a.retries, "status": "queued",
                       "added": time.strftime("%Y-%m-%d %H:%M:%S")})
    save(st)
    print("queued", st["seq"])


def cmd_adopt(a):
    st = load()
    st["seq"] += 1
    st["jobs"].append({"id": st["seq"], "channel": a.channel, "label": a.label, "pid": a.pid, "gpu": a.gpu, "foreign": True,
                       "status": "running", "started": time.strftime("%Y-%m-%d %H:%M:%S"), "added": time.strftime("%Y-%m-%d %H:%M:%S")})
    save(st)
    if a.gpu:
        GPU_LOCK.write_text(f"{a.pid} {st['seq']} {a.channel}")
    print("adopted", st["seq"])


def cmd_cancel(a):
    st = load()
    for j in st["jobs"]:
        if j["id"] == a.id:
            if j["status"] == "queued":
                j["status"] = "cancelled"
            elif j["status"] == "running" and not j.get("foreign"):
                subprocess.run(["taskkill", "/PID", str(j["pid"]), "/T", "/F"], capture_output=True)
                j["status"] = "cancelled"
                GPU_LOCK.unlink(missing_ok=True)
            else:
                print("not mine, refusing to touch it")
    save(st)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    s = p.add_subparsers(dest="c", required=True)
    x = s.add_parser("status"); x.add_argument("--tick", action="store_true"); x.set_defaults(f=cmd_status)
    x = s.add_parser("tick"); x.set_defaults(f=lambda a: tick())
    x = s.add_parser("daemon"); x.add_argument("--every", type=int, default=60)
    x.set_defaults(f=lambda a: [(tick(), time.sleep(a.every)) for _ in iter(int, 1)])
    x = s.add_parser("add"); x.add_argument("channel"); x.add_argument("label"); x.add_argument("--cmd", required=True)
    x.add_argument("--cwd"); x.add_argument("--mem", type=int, default=1500); x.add_argument("--gpu", action="store_true")
    x.add_argument("--prio", type=int, default=5); x.add_argument("--done-file"); x.add_argument("--retries", type=int, default=2)
    x.set_defaults(f=cmd_add)
    x = s.add_parser("adopt"); x.add_argument("pid", type=int); x.add_argument("channel"); x.add_argument("label")
    x.add_argument("--gpu", action="store_true"); x.set_defaults(f=cmd_adopt)
    x = s.add_parser("cancel"); x.add_argument("id", type=int); x.set_defaults(f=cmd_cancel)
    a = p.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    a.f(a)


if __name__ == "__main__":
    main()
