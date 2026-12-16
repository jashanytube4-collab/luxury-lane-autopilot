"""Laptop idle worker: keeps useful NO-CLAUDE work flowing so the laptop and GitHub never sit idle.
python -m tools.idle_worker      (called by 'Compute Always On.bat' in its loop; safe to run repeatedly)

Order of work each call (one heavy job at a time; RAM is only 7.4 GB):
 1. factory script packs with no finished video yet -> queue them (max 2 waiting) and run the next job
    (GitHub render first = free, parallel, frees the laptop; automatic laptop fallback inside queue.py).
 2. otherwise return, and the caller runs the footage tagger.
Never publishes anything. Output videos land in factory/out/<channel>/<slug>/ for a frame check by Rocky.
"""
import json
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PY = sys.executable
QUEUE = ROOT / "factory" / "queue.json"
MAX_WAITING = 2


def _queue() -> list:
    try:
        q = json.loads(QUEUE.read_text(encoding="utf-8"))
    except Exception:
        return []
    return q if isinstance(q, list) else q.get("jobs", [])


def _run(*args: str, timeout: int = 4 * 3600) -> int:
    p = subprocess.run([PY, "-X", "utf8", "-m", "tools.factory.queue", *args], cwd=ROOT, timeout=timeout)
    return p.returncode


def _lock_alive() -> bool:
    """queue.py holds factory/queue.lock for the whole run-next; without it a github/local job is an orphan."""
    lock = ROOT / "factory" / "queue.lock"
    return lock.exists() and time.time() - lock.stat().st_mtime < 6 * 3600


def _is_pack(p: Path) -> bool:
    """A real script pack: not '_private', not a backup copy like 'slug.pre_r5.json' / 'slug.bak.json'."""
    return not p.stem.startswith("_") and "." not in p.stem


def _packs_fair(jobs: list) -> list:
    """Unrendered packs, channels with the fewest finished videos first (all channels progress, not A-Z)."""
    out = ROOT / "factory" / "out"
    done = {}
    for f in out.glob("*/*/final.mp4"):
        if not f.parent.name.startswith("_"):
            done[f.parent.parent.name] = done.get(f.parent.parent.name, 0) + 1
    rank, seen = [], {}
    # 2026-12-17: a backup 'giant-squid-v3.pre_r5.json' was queued as a new pack and re-rendered old content into the live
    # giant-squid-v3 folder while the real render assembled (corrupt final). Dotted stems are backups, never packs.
    for p in sorted(p for p in (ROOT / "factory" / "scripts").glob("*/*.json") if _is_pack(p)):
        ch = p.parent.name
        k = 0 if (out / ch / p.stem / "final.mp4").exists() else seen.setdefault(ch, 0)
        if not (out / ch / p.stem / "final.mp4").exists():
            seen[ch] += 1
        rank.append((done.get(ch, 0) + k, ch, p.stem, p))   # interleave: 1st new pack of every channel, then 2nd, ...
    return [r[3] for r in sorted(rank, key=lambda r: r[:3])]


def main() -> int:
    try:
        from tools import codex_watchdog
        codex_watchdog.check()   # owner 2026-12-07: Codex must never stay stopped
    except Exception:
        pass
    jobs = _queue()
    known = {(j.get("channel"), j.get("slug")) for j in jobs if isinstance(j, dict)}
    # 2026-12-02: two orphaned jobs (state github/local from runs that died on 21-22 Nov) filled both slots, so 22 packs
    # were never queued and the worker printed 'nothing to render' for 10 days. Only a live lock makes them 'waiting'.
    active = ("queued", "github", "local") if _lock_alive() else ("queued",)
    waiting = [j for j in jobs if isinstance(j, dict) and j.get("state") in active]
    for pack in _packs_fair(jobs):
        if len(waiting) >= MAX_WAITING:
            break
        ch, slug = pack.parent.name, pack.stem
        if (ch, slug) in known or (ROOT / "factory" / "out" / ch / slug / "final.mp4").exists():
            continue
        from tools.factory.length import too_short   # 2026-12-02: 2-minute packs are not long videos
        if too_short(pack):
            continue
        print(f"queue add {ch}/{slug}", flush=True)
        if _run("add", ch, slug, timeout=300) == 0:
            waiting.append({"channel": ch, "slug": slug})
    if waiting:
        print("run-next", flush=True)
        _run("run-next", "--timeout-min", "150")
    else:
        print("nothing to render", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
