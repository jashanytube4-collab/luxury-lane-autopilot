"""Self-tasking: when nobody gives the brain a job it creates its own from data. Local, no Claude.
python -m tools.brain_tasks refresh | next | done <id> "<result>" | list"""
import json
import subprocess
import sys
import time
from pathlib import Path

from tools import mind_log

ROOT = Path(__file__).resolve().parent.parent
R = ROOT / "rocky"
F = R / "mind" / "tasks.json"


def _j(p, d):
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return d


def load():
    return _j(F, [])


def save(t):
    F.parent.mkdir(parents=True, exist_ok=True)
    F.write_text(json.dumps(t, indent=1, ensure_ascii=False), encoding="utf-8")


def candidates():
    out = []
    goal = "$30-40K/month from ~20 channels"
    st = _j(R / "channel_stats.json", {}).get("channels", {})
    reg = _j(R / "channels" / "registry.json", {}).get("channels", [])
    worst = []
    for c in reg:
        if c.get("status") == "paused":
            continue
        s = st.get(c["key"], {})
        subs, hrs = s.get("subs") or 0, s.get("hours") or 0
        worst.append((min(subs / 500, 1) / 2 + min(hrs / 3000, 1) / 2, c))
    for pct, c in sorted(worst, key=lambda x: x[0])[:2]:
        out.append({"id": f"ypp-{c['key']}-{time.strftime('%m%d')}", "prio": 70,
                    "title": f"Read real subs + watch hours for {c['name']} and plan the next 7 days toward monetisation",
                    "why": f"it is at {int(pct*100)}% of the monetisation line (500 subs + 3,000 h)", "goal": goal})
    for e, v in _j(R / "experiments_status.json", {}).get("experiments", {}).items():
        if v.get("result") == "RUNNING":
            out.append({"id": f"exp-{e}-{time.strftime('%m%d')}", "prio": 60, "title": f"Read result of experiment {e}: {v.get('name','')}",
                        "why": f"check date {v.get('check','?')}; keep winners, undo losers", "goal": goal})
    cases = sorted(_j(R / "market" / "cases.json", []), key=lambda c: -(c.get("priority") or 0))
    for c in cases[:2]:
        if not c.get("proof"):
            out.append({"id": f"proof-{c['id']}", "prio": 65, "title": f"Write topic proof (demand evidence, fresh angle) for case: {c.get('name') or c.get('title','')[:60]}",
                        "why": "no channel/topic enters the queue without proof (rule 59)", "goal": goal})
    bs = _j(R / "brain_strategy.json", {})
    pct = (bs.get("now") or {}).get("pct_target", 100)
    if pct < 100:
        out.append({"id": f"hit-{time.strftime('%m%d')}", "prio": 90, "title": "Find one HIT angle for Luxury Lane from today's competitor outliers and queue it",
                    "why": f"revenue is {pct}% of target; only hit longs move it", "goal": goal})
    out.append({"id": f"trend-forecast-{time.strftime('%m%d')}", "prio": 85,
                "title": "Run trend_feed + forecast and queue the top topic (python -m tools.trend_feed refresh; python -m tools.hit_model forecast all)",
                "why": "owner order 2026-12-21: pick topics from real rising trends, ranked by predicted views (rocky/mind/topic_forecast.json)", "goal": goal})
    out.append({"id": f"idea-{time.strftime('%m%d')}", "prio": 50, "title": "DAILY IDEA: invent and start one new experiment (title, thumbnail, trend injection, new channel angle)",
                "why": "brain never idles; one new test per day", "goal": goal})
    return out


def refresh():
    t = load()
    have = {x["id"] for x in t}
    new = 0
    for c in candidates():
        if c["id"] not in have:
            c.update(status="pending", created=time.strftime("%Y-%m-%d %H:%M"))
            t.append(c)
            mind_log.log("task", "Self-assigned: " + c["title"], c["why"])
            new += 1
    save(t[-80:])
    return new


def pending():
    return sorted([x for x in load() if x["status"] == "pending"], key=lambda x: -x["prio"])


if __name__ == "__main__":
    a = sys.argv[1:] or ["list"]
    if a[0] == "refresh":
        print("new tasks:", refresh())
    elif a[0] == "next":
        refresh()
        p = pending()
        print(json.dumps(p[0], indent=1, ensure_ascii=False) if p else "none")
    elif a[0] == "done" and len(a) >= 2:
        t = load()
        for x in t:
            if x["id"] == a[1]:
                x.update(status="done", result=a[2] if len(a) > 2 else "", finished=time.strftime("%Y-%m-%d %H:%M"))
                mind_log.log("result", "Done: " + x["title"], x.get("result", ""))
        save(t)
    else:
        for x in pending():
            print(x["prio"], x["id"], x["title"])
