"""Small targets toward USD 20-30K/month: 30/60/90-day + weekly checks computed from real numbers. Local, no Claude.
python -m tools.mind_targets status | tasks"""
import json
import sys
import time
from pathlib import Path

from tools import brain_tasks, mind_log

ROOT = Path(__file__).resolve().parent.parent
R = ROOT / "rocky"
# metric: (label, current-getter key, target, deadline)
T = [
    ("lux_rev", "Luxury revenue Rs/day", 1500, "2027-01-21"), ("lux_rev", "Luxury revenue Rs/day", 2500, "2027-03-21"),
    ("lux_rev", "Luxury revenue Rs/day", 5000, "2027-06-21"),
    ("deepspace_subs", "Deep Space subscribers", 250, "2027-01-21"), ("deepspace_subs", "Deep Space subscribers", 1000, "2027-03-21"),
    ("deepspace_hours", "Deep Space public watch hours (365 d)", 1000, "2027-01-21"), ("deepspace_hours", "Deep Space public watch hours (365 d)", 4000, "2027-03-21"),
    ("barrelbrief_subs", "Barrel Brief subscribers", 500, "2027-01-21"), ("barrelbrief_subs", "Barrel Brief subscribers", 1000, "2027-03-21"),
    ("ratedesk_subs", "Rate Desk subscribers", 150, "2027-01-21"), ("ratedesk_subs", "Rate Desk subscribers", 1000, "2027-03-21"),
    ("monetised", "Channels monetised (ads on)", 1, "2027-02-21"), ("monetised", "Channels monetised (ads on)", 3, "2027-03-21"),
    ("monetised", "Channels monetised (ads on)", 8, "2027-09-21"),
    ("total_usd", "Total income, USD/month (all channels)", 2000, "2027-03-21"), ("total_usd", "Total income, USD/month (all channels)", 8000, "2027-09-21"),
    ("total_usd", "Total income, USD/month (all channels)", 20000, "2028-06-21"),
]


def _j(p, d):
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return d


def current():
    cs = _j(R / "channel_stats.json", {}).get("channels", {})
    now = _j(R / "brain_strategy.json", {}).get("now", {})
    reg = _j(R / "channels" / "registry.json", {}).get("channels", [])
    rev = now.get("rev_day", 0)
    c = {"lux_rev": rev, "total_usd": round(rev * 30 / 84)}
    for k in ("deepspace", "barrelbrief", "ratedesk"):
        c[k + "_subs"] = (cs.get(k) or {}).get("subs") or 0
        c[k + "_hours"] = (cs.get(k) or {}).get("hours") or 0
    c["monetised"] = sum(1 for x in reg if x.get("monetised")) or 1
    return c


def status():
    cur = current()
    today = time.strftime("%Y-%m-%d")
    rows = []
    for key, label, target, dl in T:
        v = cur.get(key, 0)
        days_left = max(0, (time.mktime(time.strptime(dl, "%Y-%m-%d")) - time.time()) / 86400)
        pct = min(100, int(v / target * 100))
        rows.append({"key": key, "label": label, "now": v, "target": target, "deadline": dl, "pct": pct, "days_left": int(days_left),
                     "need_per_week": round(max(0, target - v) / max(days_left / 7, 1), 1)})
    return [r for r in rows if r["deadline"] >= today]


def tasks():
    n = 0
    t = brain_tasks.load()
    have = {x["id"] for x in t}
    near = sorted([r for r in status() if r["pct"] < 100], key=lambda r: r["days_left"])[:6]
    for r in near:
        tid = f"target-{r['key']}-{r['deadline']}-{time.strftime('%m%d')}"
        if tid in have or r["days_left"] > 45:
            continue
        t.append({"id": tid, "prio": 88, "status": "pending", "created": time.strftime("%Y-%m-%d %H:%M"),
                  "title": f"TARGET BEHIND: {r['label']} {r['now']} of {r['target']} by {r['deadline']} - needs +{r['need_per_week']}/week; pick the lever that moves it this week",
                  "why": "small targets toward $20-30K/month (rule 88)", "goal": "$20-30K/month"})
        mind_log.log("task", f"Target behind: {r['label']}", f"{r['now']}/{r['target']} by {r['deadline']}")
        n += 1
    brain_tasks.save(t[-100:])
    return n


if __name__ == "__main__":
    a = sys.argv[1:] or ["status"]
    if a[0] == "tasks":
        print("new target tasks:", tasks())
    else:
        for r in status():
            print(f"{r['pct']:3d}% {r['label']}: {r['now']}/{r['target']} by {r['deadline']} (+{r['need_per_week']}/wk)")


# ---------------------------------------------------------------- 10-day cycles (owner 2026-12-21)
START = "2026-12-21"
DELIVER = {  # outputs the brain must ship every 10-day window (published, QA-passed)
    "Luxury Lane": "10 long videos (1/day), 8 with title/thumbnail test, 25 posts, E21 drama-true test on 3",
    "Deep Space": "1 two-hour film live + 3 normal longs + 20 Shorts pointing to the longs + 15 community posts",
    "Barrel Brief": "3 chart longs + 10 Shorts + 10 posts",
    "Rate Desk": "3 chart longs + 10 Shorts + 10 posts",
    "Gulf Megaprojects": "channel live + 4 videos (first 2 within 5 days) + branding done",
    "Bharat Biz Files": "channel live + 4 videos + branding done",
}


def baseline():
    f = R / "mind" / "baseline.json"
    b = _j(f, None)
    if not b:
        b = {"date": START, **current()}
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(json.dumps(b, indent=1), encoding="utf-8")
    return b


def window(today=None):
    """current 10-day window index, its end date, and linear targets at that end date toward each next milestone"""
    t0 = time.mktime(time.strptime(START, "%Y-%m-%d"))
    now = time.mktime(time.strptime(today or time.strftime("%Y-%m-%d"), "%Y-%m-%d"))
    i = int((now - t0) // (10 * 86400)) + 1
    end = time.strftime("%Y-%m-%d", time.localtime(t0 + i * 10 * 86400))
    return i, end


def cycle_rows():
    b, cur = baseline(), current()
    i, end = window()
    t0 = time.mktime(time.strptime(b["date"], "%Y-%m-%d"))
    tend = time.mktime(time.strptime(end, "%Y-%m-%d"))
    rows = []
    seen = set()
    for key, label, target, dl in sorted(T, key=lambda x: x[3]):
        if key in seen or dl < time.strftime("%Y-%m-%d"):
            continue
        seen.add(key)
        tm = time.mktime(time.strptime(dl, "%Y-%m-%d"))
        frac = min(1, (tend - t0) / max(tm - t0, 1))
        want = round(b.get(key, 0) + (target - b.get(key, 0)) * frac, 1)
        v = cur.get(key, 0)
        ok = v >= want * 0.9 or v >= target
        rows.append({"label": label, "now": v, "want": want, "ok": ok, "end": end, "window": i})
    return rows


def check():
    """run at each 10-day checkpoint (and any time): behind -> a decision task per metric; on-track -> log"""
    rows = cycle_rows()
    t = brain_tasks.load()
    have = {x["id"] for x in t}
    n = 0
    for r in rows:
        if r["ok"]:
            continue
        tid = f"cycle{r['window']}-{r['label'][:20].replace(' ', '_')}"
        if tid in have:
            continue
        t.append({"id": tid, "prio": 92, "status": "pending", "created": time.strftime("%Y-%m-%d %H:%M"),
                  "title": f"OFF TRAJECTORY (10-day window {r['window']}, ends {r['end']}): {r['label']} is {r['now']}, needs {r['want']}. Diagnose the cause with data, pick the lever, act today, log DECISION/WHY/EXPECTED/CHECK",
                  "why": "owner rule 2026-12-21: every 10 days check the trajectory and correct it", "goal": "$20-30K/month"})
        mind_log.log("task", f"Off trajectory: {r['label']}", f"{r['now']} vs needed {r['want']} by {r['end']}",
                     f"Trigger: 10-day check behind > Decision: diagnose + change one lever > Expected: back on line by next check > Check: {r['end']}")
        n += 1
    brain_tasks.save(t[-120:])
    return n


if __name__ == "__main__" and len(sys.argv) > 1 and sys.argv[1] in ("cycle", "check"):
    if sys.argv[1] == "check":
        print("off-trajectory tasks:", check())
    for r in cycle_rows():
        print(("OK  " if r["ok"] else "BEHIND"), r["label"], r["now"], "needed by", r["end"], ":", r["want"])


# ---------------------------------------------------------------- monthly roadmap to USD 30K/month by Dec 2028 (owner 2026-12-21)
# (month, Luxury Rs/month, channels live, channels monetised, total USD/month, main move). PLAN LINE = target, not a prediction (odds in progress.md).
ROADMAP = [
    ("2026-12", 30000, 6, 1, 360, "Fix Luxury Shorts/longs, Deep Space 2h #1, create 2 new channels"),
    ("2027-01", 40000, 6, 1, 500, "Hit attempts on all longs, DS 2h #2, BB/RD 3 longs per 10 days"),
    ("2027-02", 50000, 8, 2, 700, "First extra channel monetised, 2 more channels open"),
    ("2027-03", 65000, 8, 3, 1200, "3 channels earning; drop what failed the 60-day check"),
    ("2027-04", 80000, 10, 4, 1800, "Scale the 2 best formats to 1 long per day"),
    ("2027-05", 90000, 10, 5, 2500, "Memberships + store on winners"),
    ("2027-06", 100000, 12, 6, 3500, "Luxury Rs1 lakh/month; 12 channels live"),
    ("2027-07", 110000, 12, 7, 4500, "Second hit wave; Shorts funnel into longs"),
    ("2027-08", 120000, 12, 8, 5500, "Raise RPM: longer videos, better countries"),
    ("2027-09", 130000, 13, 9, 6500, "Mid-point review: keep top 6, fix the rest"),
    ("2027-10", 140000, 14, 10, 8000, "Brand deals via James on the biggest channels"),
    ("2027-11", 150000, 14, 11, 9500, "Q4 ad-rate peak: maximum uploads on winners"),
    ("2027-12", 160000, 15, 12, 11000, "Year-end: USD 11K/month"),
    ("2028-01", 170000, 15, 12, 12500, "Plan 2028: copy the 3 best formats into new niches"),
    ("2028-02", 180000, 16, 13, 14000, "New channels from proven formats"),
    ("2028-03", 190000, 16, 13, 15500, "Raise spend only if income covers it"),
    ("2028-04", 200000, 17, 14, 17000, "Second Hindi/English split tests"),
    ("2028-05", 210000, 18, 15, 18500, "Automation hardening: zero idle days"),
    ("2028-06", 220000, 18, 15, 20000, "USD 20K/month"),
    ("2028-07", 230000, 19, 16, 21500, "Scale winners to 2 longs/day"),
    ("2028-08", 240000, 19, 17, 23000, "Retire bottom 3 channels"),
    ("2028-09", 250000, 20, 17, 25000, "20 channels live"),
    ("2028-10", 270000, 20, 18, 27000, "Q4 push"),
    ("2028-11", 290000, 20, 18, 29000, "Q4 peak"),
    ("2028-12", 300000, 20, 19, 30000, "TARGET: USD 30K/month"),
]


def roadmap_rows():
    cur = current()
    m = time.strftime("%Y-%m")
    return [dict(month=a, lux=b, live=c, mon=d, usd=e, move=f, now=(a == m), past=(a < m)) for a, b, c, d, e, f in ROADMAP], cur


def month_check():
    rows, cur = roadmap_rows()
    r = next((x for x in rows if x["now"]), None)
    return r, cur
