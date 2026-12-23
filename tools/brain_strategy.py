"""Brain strategy screen data (local, no Claude). Writes rocky/brain_strategy.json + rocky/brain_screen.html.
  python -m tools.brain_strategy          refresh numbers/predictions (actions/watchlist are kept)
  python -m tools.brain_strategy act "<what I did>" "<why>" "<expected>" "<check date>"
The Rocky Call main screen / Status page should show brain_strategy.json (see CALL-FIX TODO in rocky/notes.md)."""
from __future__ import annotations
import csv, json, sys, html
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "rocky" / "brain_strategy.json"
HTML = ROOT / "rocky" / "brain_screen.html"
TARGET = 1500


def _rows():
    p = ROOT / "rocky" / "metrics.csv"
    rows = [r for r in csv.reader(p.open(encoding="utf-8")) if r and r[0][:2] == "20"] if p.exists() else []
    return [r for r in rows if len(r) >= 6 and float(r[5] or 0) >= 10 and float(r[2] or 0) > 0]


FOCUS = (("deepspace", "Deep Space"), ("barrelbrief", "Barrel Brief"), ("ratedesk", "Rate Desk"))


def paused_state(stats: dict) -> tuple[list[str], list[str]]:
    """Luxury ads are off: show that, and the real distance to monetisation (500 subs + 3,000 hours) on the others."""
    lines = ["Luxury Lane ads are OFF: it earns Rs0 now. YouTube refused the appeal on 22 Dec; reapply from about 21 March 2027."]
    for key, name in FOCUS:
        c = (stats.get("channels") or {}).get(key) or {}
        show = lambda v: "not read" if v is None else f"{round(v):,}"
        lines.append(f"{name}: {show(c.get('subs'))} of 500 subscribers, {show(c.get('hours'))} of 3,000 watch hours "
                     f"(read {c.get('as_of') or 'never'}).")
    plan = ["1. Get Deep Space, Barrel Brief and Rate Desk to monetisation: keep videos scheduled ahead, never lower quality.",
            "2. Deep Space watch hours: 2-hour films plus shorter news videos.",
            "3. Barrel Brief and Rate Desk: one fixed chart format, better topics and openings; test title and thumbnail."]
    return lines, plan


def refresh() -> dict:
    old = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else {}
    nums = {}
    try:
        nums = json.loads((ROOT / "work/keepbusy/numbers_run3.json").read_text(encoding="utf-8"))["results"][0]
    except Exception:
        pass
    rows = _rows()
    last = rows[-1] if rows else None
    views_day = (nums.get("views28") or 0) / 28 or None
    rev_day = 821  # Studio 28 d channel revenue / 28 (read 2026-12-20); updated by the Studio reader when it works
    long_rev_wk = float(last[2]) if last else 0
    long_views_wk = float(last[1]) if last else 0
    long_rpm = round(1000 * long_rev_wk / long_views_wk) if long_views_wk else None   # Rs per 1,000 long views
    short_rev_day = max(rev_day - long_rev_wk / 7, 0)
    short_views_day = max((views_day or 0) - long_views_wk / 7, 1)
    short_rpm = round(1000 * short_rev_day / short_views_day, 1)
    st = {
        "updated": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "target_rs_day": TARGET,
        "now": {"rev_day": rev_day, "pct_target": round(100 * rev_day / TARGET), "views_day": round(views_day or 0),
                "subs": nums.get("subs"), "long_rpm_per_1k": long_rpm, "short_rpm_per_1k": short_rpm,
                "long_rev_per_week": long_rev_wk},
        "predictions": [
            f"Same course: about Rs{rev_day}/day = Rs{rev_day*30:,}/month (no change expected without a hit).",
            f"A long view earns ~Rs{long_rpm}/1K vs a Short view ~Rs{short_rpm}/1K = 1 long view is worth ~{round((long_rpm or 0)/max(short_rpm,0.1))} Shorts views.",
            f"Last 7 longs together earn only Rs{long_rev_wk:.0f}/week: ordinary longs cannot reach Rs{TARGET}/day; only HIT longs can (one 75K-view long = Rs7,146 = ~9 days of today's total).",
            f"To reach Rs{TARGET}/day at today's mix the channel needs ~{round(TARGET/rev_day*(views_day or 0)/1000)}K views/day (now {round((views_day or 0)/1000)}K) or ~{round(TARGET/rev_day,1)}x revenue per view.",
        ],
        "strategy": [
            "1. Money is made by HIT longs (world/India-hook, first-ever Dubai projects, rescue/family stories), not by volume of ordinary longs: fewer, stronger longs; hunt outliers daily (competitors' 90-day outlier videos, rule 59).",
            "2. Shorts are the audience engine (subs, 53K views/day) but pay ~Rs15/1K: keep them cheap; point them at the newest long.",
            "3. Raise revenue per view: world/India-hook longs (77% of long revenue), 8:15+ min for mid-rolls, test longer films.",
            "4. Monetise the other channels: track subs + public hours weekly; DS = 2 h calm films, BB/RD = chart format daily.",
        ],
        "actions": old.get("actions", []),
        "watchlist": old.get("watchlist", ["competitor outlier scan (Dubai/Hamdan/royals, 90 days)", "Studio reader fix (Luxury channel switch)", "per-type Shorts views", "long topic -> views/revenue table"]),
    }
    if (ROOT / "rocky" / "luxury_paused").exists():   # never show the old 28-day earnings as if they were current
        try:
            stats = json.loads((ROOT / "rocky" / "channel_stats.json").read_text(encoding="utf-8"))
        except Exception:
            stats = {}
        st["predictions"], st["strategy"] = paused_state(stats)
        st["now"].update(rev_day=0, pct_target=0, paused=True)
    OUT.write_text(json.dumps(st, ensure_ascii=False, indent=1), encoding="utf-8")
    render(st)
    sync_status(st)
    return st


def headline(n: dict, target: int) -> str:
    if n.get("paused"):
        return "Luxury ads are off: Rs0/day. Working to monetise Deep Space, Barrel Brief and Rate Desk."
    return f"Rs{n['rev_day']}/day = {n['pct_target']}% of target Rs{target}, {n['views_day']:,} views/day"


def sync_status(st: dict) -> None:
    """Show the brain on the EXISTING Rocky Call status page (no server change): BRAIN rows at the top of status_notes.json 'jobs'."""
    p = ROOT / "rocky" / "status_notes.json"
    try:
        d = json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return
    n = st["now"]
    rows = [{"who": "BRAIN", "name": "NOW: " + headline(n, st["target_rs_day"]), "state": "running", "pct": n["pct_target"], "eta": "target"}]
    rows += [{"who": "BRAIN PREDICTS", "name": x, "state": "running", "pct": 0, "eta": ""} for x in st["predictions"]]
    rows += [{"who": "BRAIN STRATEGY", "name": x, "state": "running", "pct": 0, "eta": ""} for x in st["strategy"]]
    rows += [{"who": "BRAIN DID " + a["time"], "name": f"{a['what']} | why: {a['why']} | expect: {a['expected']}", "state": "done", "pct": 100, "eta": a["check"]} for a in st["actions"][-6:][::-1]]
    rows += [{"who": "BRAIN WATCHING", "name": w, "state": "running", "pct": 0, "eta": ""} for w in st["watchlist"]]
    d["jobs"] = rows + [j for j in d.get("jobs", []) if not (isinstance(j, dict) and str(j.get("who", "")).startswith("BRAIN")) or not isinstance(j, dict)]
    p.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")


def render(st: dict) -> None:
    e = html.escape
    li = lambda xs: "".join(f"<li>{e(str(x))}</li>" for x in xs)
    acts = "".join(f"<li><b>{e(a['time'])}</b> {e(a['what'])}<br><i>why:</i> {e(a['why'])} <i>expect:</i> {e(a['expected'])} <i>check:</i> {e(a['check'])}</li>" for a in st["actions"][-12:][::-1])
    n = st["now"]
    HTML.write_text(f"""<meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1"><meta http-equiv=refresh content=120>
<body style="font-family:sans-serif;background:#111;color:#eee;padding:12px"><h2>BRAIN</h2>
<p>{e(headline(n, st['target_rs_day']))} | updated {e(st['updated'])}</p>
<h3>Predictions</h3><ul>{li(st['predictions'])}</ul><h3>Strategy</h3><ul>{li(st['strategy'])}</ul>
<h3>Actions taken</h3><ul>{acts}</ul><h3>Always working on</h3><ul>{li(st['watchlist'])}</ul></body>""", encoding="utf-8")


def act(what, why, expected, check):
    st = refresh()
    st["actions"].append({"time": datetime.now().strftime("%m-%d %H:%M"), "what": what, "why": why, "expected": expected, "check": check})
    OUT.write_text(json.dumps(st, ensure_ascii=False, indent=1), encoding="utf-8")
    render(st)
    sync_status(st)


if __name__ == "__main__":
    if len(sys.argv) == 6 and sys.argv[1] == "act":
        act(*sys.argv[2:])
    else:
        print(json.dumps(refresh(), ensure_ascii=False, indent=1)[:1500])
