"""Shared activity log of the brain (what it studied, decided, learned). Local, no Claude.
python -m tools.mind_log add <kind> "<title>" "<detail>" ["<chain: trigger > decision > expected effect > check date>"]
kinds: study | decision | learn | task | result"""
import json
import sys
import time
from pathlib import Path

F = Path(__file__).resolve().parent.parent / "rocky" / "mind" / "activity.jsonl"


def log(kind, title, detail="", chain=""):
    F.parent.mkdir(parents=True, exist_ok=True)
    with F.open("a", encoding="utf-8") as f:
        f.write(json.dumps({"t": time.strftime("%Y-%m-%d %H:%M:%S"), "kind": kind, "title": title, "detail": detail, "chain": chain},
                           ensure_ascii=False) + "\n")


def recent(n=40, kinds=None):
    if not F.exists():
        return []
    rows = []
    for ln in F.read_text(encoding="utf-8", errors="ignore").splitlines()[-600:]:
        try:
            r = json.loads(ln)
        except ValueError:
            continue
        if not kinds or r.get("kind") in kinds:
            rows.append(r)
    return rows[-n:][::-1]


if __name__ == "__main__":
    a = sys.argv[1:]
    if a and a[0] == "add" and len(a) >= 3:
        log(a[1], a[2], a[3] if len(a) > 3 else "", a[4] if len(a) > 4 else "")
        print("logged")
