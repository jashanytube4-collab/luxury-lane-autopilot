"""Market scout: permanent 'new channel idea' machine. Local, no Claude calls.

- scan <handle...>: reads public channel tabs with tools.arena_data._flat (yt-dlp), computes the outlier ratio of every
  video (views / channel median) and records the best outliers as case stubs.
- add: append a hand/WebSearch-researched case (JSON string) with the standard fields.
- score: demand/supply gap + copy-with-value-add difficulty are computed from the fields, so cases are comparable.
- render: writes rocky/market/cases.md (top cases by score + daily idea slot).
Files: rocky/market/cases.json, cases.md (rocky/ is notebook, never committed).
Run: python -m tools.market_scout scan <handle> ... | add '<json>' | render | status
"""
from __future__ import annotations

import json
import statistics
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DIR = ROOT / "rocky" / "market"
CASES = DIR / "cases.json"
MD = DIR / "cases.md"

FIELDS = ("niche", "format", "title_formula", "thumb_style", "trend_hook", "cadence", "est_revenue_month_usd",
          "demand", "supply", "copy_difficulty", "compute", "evidence", "source")


def load() -> list[dict]:
    try:
        return json.loads(CASES.read_text("utf-8"))
    except (OSError, ValueError):
        return []


def save(cases: list[dict]) -> None:
    DIR.mkdir(parents=True, exist_ok=True)
    CASES.write_text(json.dumps(cases, indent=1, ensure_ascii=False), "utf-8")


def gap_score(c: dict) -> float:
    """demand and supply are 1-5 (5 = huge demand / crowded supply). Gap = demand - supply, scaled 0-10."""
    d, s = float(c.get("demand", 3)), float(c.get("supply", 3))
    return round(max(0.0, min(10.0, (d - s + 4) * 1.25)), 1)


def difficulty(c: dict) -> int:
    """1 easy .. 5 hard to copy with value-add (copy_difficulty field, default 3)."""
    return max(1, min(5, int(c.get("copy_difficulty", 3))))


def priority(c: dict) -> float:
    """Extra owner-lesson flags (bool/0-1 in the case): no_competitor_timing (upload when trend/episode drops, nothing
    related to suggest), long_form_rpm (compilation/long = higher RPM), sustainable (operator can keep it up, no burnout),
    original (own script+visuals). reused_content=True is a hard penalty (rule 66: reuse/re-upload = copyright + demonetisation)."""
    rev = float(c.get("est_revenue_month_usd") or 0)
    bonus = sum(0.8 for k in ("no_competitor_timing", "long_form_rpm", "sustainable", "volume_fit") if c.get(k))
    p = gap_score(c) + min(rev, 5000) / 1000 - difficulty(c) * 0.7 + bonus
    if c.get("reused_content"):
        p -= 6
    return round(p, 2)


def outliers(rows: list[dict], min_ratio: float = 3.0, top: int = 5) -> list[dict]:
    """rows from arena_data._flat. Returns videos whose views >= min_ratio x channel median."""
    views = [r["views"] for r in rows if r.get("views") is not None]
    if len(views) < 8:
        return []
    med = max(1, statistics.median(views))
    out = [dict(r, ratio=round(r["views"] / med, 1)) for r in rows if r["views"] / med >= min_ratio]
    return sorted(out, key=lambda r: -r["ratio"])[:top]


def scan(handles: list[str], per: int = 60) -> int:
    from tools import arena_data
    cases = load()
    have = {c.get("id") for c in cases}
    n = 0
    for h in handles:
        rows = arena_data._flat(h, per)
        for o in outliers(rows):
            cid = f"yt:{o['id']}"
            if cid in have:
                continue
            cases.append({"id": cid, "auto": True, "channel": h, "title": o["title"], "views": o["views"],
                          "outlier_ratio": o["ratio"], "dur_s": o["dur"], "added": time.strftime("%Y-%m-%d"),
                          "demand": 3, "supply": 3, "copy_difficulty": 3, "note": "auto stub: fill niche/thumb/hook"})
            n += 1
    save(cases)
    print(f"scan: {n} new outlier stubs, {len(cases)} cases total")
    return n


def add(js: str) -> None:
    c = json.loads(js)
    c.setdefault("id", "case:" + str(len(load()) + 1))
    c.setdefault("added", time.strftime("%Y-%m-%d"))
    cases = [x for x in load() if x.get("id") != c["id"]] + [c]
    save(cases)
    print("added", c["id"])


def render() -> None:
    cases = sorted(load(), key=lambda c: -priority(c))
    L = [f"# MARKET SCOUT cases ({time.strftime('%Y-%m-%d')}, {len(cases)} cases, ranked by priority)", ""]
    L.append("priority = gap score + min(rev,5000)/1000 - 0.7 x copy difficulty. Revenue figures are third-party estimates, unverified.")
    for i, c in enumerate(cases, 1):
        name = c.get("name") or c.get("channel") or c["id"]
        L.append(f"\n## {i}. {name} (prio {priority(c)}, gap {gap_score(c)}/10, difficulty {difficulty(c)}/5)")
        for k in FIELDS:
            if c.get(k) not in (None, ""):
                L.append(f"- {k}: {c[k]}")
        if c.get("title"):
            L.append(f"- top video: {c['title']} ({c.get('views')} views, {c.get('outlier_ratio')}x median)")
    DIR.mkdir(parents=True, exist_ok=True)
    MD.write_text("\n".join(L) + "\n", "utf-8")
    print("wrote", MD)


def main(argv=None) -> int:
    a = list(sys.argv[1:] if argv is None else argv)
    cmd = a[0] if a else "status"
    if cmd == "scan":
        scan(a[1:])
    elif cmd == "add":
        add(a[1])
    elif cmd == "render":
        render()
    else:
        cs = load()
        print(f"{len(cs)} cases; top: {[c.get('name') or c.get('channel') for c in sorted(cs, key=lambda c: -priority(c))[:3]]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
