"""Keeps Codex (ChatGPT) working on the 16 non-Luxury channels non-stop (owner 2026-12-07: 'work must never stop').
Called every ~5 min from tools/idle_worker.py (Factory Worker Always On). If no 'codex' process is running and the
'Codex Always On' loop is not alive (or has been silent > 15 min), it starts the loop again, hidden, and tells the owner
on Telegram once per restart. Never raises."""
import json
import subprocess
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LOG = ROOT / "work" / "codex" / "always.log"
BAT = ROOT / "Codex Always On.bat"
FLAGS = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def _ps(cmd: str) -> str:
    return subprocess.run(["powershell", "-NoProfile", "-Command", cmd], capture_output=True, text=True, timeout=60,
                          creationflags=FLAGS).stdout


def _tg(text: str) -> None:
    try:
        import requests
        tok = (ROOT / "rocky" / "telegram_token.txt").read_text().strip()
        o = json.loads((ROOT / "rocky" / "telegram_owner.json").read_text())
        requests.post(f"https://api.telegram.org/bot{tok}/sendMessage", timeout=30,
                      data={"chat_id": o.get("id") or o.get("chat_id"), "text": text})
    except Exception:
        pass


def check() -> None:
    try:
        codex_running = bool(_ps("Get-Process codex -ErrorAction SilentlyContinue | Select -First 1 | % Id").strip())
        loop_alive = bool(_ps("Get-CimInstance Win32_Process | ? { $_.CommandLine -like '*Codex Always On*' } | Select -First 1 | % ProcessId").strip())
        silent = (time.time() - LOG.stat().st_mtime) / 60 if LOG.exists() else 999
        if codex_running or (loop_alive and silent < 15 + 120):   # a round can legitimately take long; loop waits 2 min between
            if not codex_running and loop_alive and silent > 20:
                pass
            return
        if loop_alive:   # alive but silent for 2 h+ and no codex: kill the stuck loop
            _ps("Get-CimInstance Win32_Process | ? { $_.CommandLine -like '*Codex Always On*' } | % { Stop-Process -Id $_.ProcessId -Force }")
        subprocess.Popen(["cmd", "/c", str(BAT)], cwd=str(ROOT), creationflags=FLAGS | 0x00000008)
        (ROOT / "rocky" / "notes.md").open("a", encoding="utf-8").write(
            f"\n{time.strftime('%Y-%m-%d %H:%M')} (watchdog) Codex was not running (loop_alive={loop_alive}); restarted 'Codex Always On'.\n")
        _tg("Rocky watchdog: ChatGPT/Codex had stopped; I restarted it. Work on the 16 channels continues.")
    except Exception as e:  # noqa: BLE001
        print("codex_watchdog failed:", type(e).__name__, str(e)[:100])


if __name__ == "__main__":
    check()
