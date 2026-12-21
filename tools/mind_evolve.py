"""The Mind's self-development: organs (own tools), weakness detection, chess-style decision ledger. Local, no Claude at runtime.
python -m tools.mind_evolve weaknesses | propose | organs | register <name> <path> "<purpose>" "<metric>" | review
                            ledger add <type> "<decision>" "<expected>" <check YYYY-MM-DD> | ledger close <id> win|loss|draw "<what happened>" | playbook
GUARDRAILS (a new organ must obey): new file only under tools/ (never edit rocky_call.*, rocky_status*, .git state, config secrets); a test for pure
parts; run only its own tests; reversible (retire = rename to .retired, no deletion); logged in mind_log; reviewed after its check date and
retired if it produced nothing."""
import json
import re
import sys
import time
from collections import defaultdict
from pathlib import Path

from tools import brain_tasks, mind_log

ROOT = Path(__file__).resolve().parent.parent
D = ROOT / "rocky" / "mind"
ORG, LED = D / "organs.json", D / "ledger.json"
SEED = [("mind_log", "tools/mind_log.py", "memory of what the brain studied/decided/learned", "entries per day"),
        ("mind_study", "tools/mind_study.py", "reads competitors + breakout small channels", "breakouts found/week"),
        ("brain_tasks", "tools/brain_tasks.py", "gives itself work from data", "tasks done/day"),
        ("market_scout", "tools/market_scout.py", "case studies + new-channel blueprints", "cases that became channels/videos"),
        ("brain_strategy", "tools/brain_strategy.py", "predictions + strategy actions", "decisions logged/day"),
        ("render_scheduler", "tools/render_scheduler.py", "keeps the laptop busy within RAM", "render hours/day"),
        ("autotune", "tools/autotune.py", "bandit that tunes Luxury Shorts levers", "views per Short trend"),
        ("hit_scorer", "tools/hit_scorer.py", "weak topic scoring", "predicted vs actual views"),
        ("trend_feed", "tools/trend_feed.py", "relevant rising topics per channel", "topics used in videos"),
        ("hit_model", "tools/hit_model.py", "xgboost forecast of which topic works", "forecast error")]


def _j(p, d):
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return d


def _w(p, v):
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(v, indent=1, ensure_ascii=False), encoding="utf-8")


def organs():
    o = _j(ORG, [])
    have = {x["name"] for x in o}
    for n, path, purpose, metric in SEED:
        if n not in have:
            o.append({"name": n, "path": path, "purpose": purpose, "metric": metric, "born": time.strftime("%Y-%m-%d"), "status": "alive"})
    for x in o:
        x["exists"] = (ROOT / x["path"]).exists()
    _w(ORG, o)
    return o


def register(name, path, purpose, metric):
    o = [x for x in organs() if x["name"] != name]
    o.append({"name": name, "path": path, "purpose": purpose, "metric": metric, "born": time.strftime("%Y-%m-%d"), "status": "alive",
              "review_by": time.strftime("%Y-%m-%d", time.localtime(time.time() + 7 * 86400))})
    _w(ORG, o)
    mind_log.log("learn", f"New organ born: {name}", purpose, f"Trigger: weakness found > Decision: build {name} > Expected: improves {metric} > Check: {o[-1]['review_by']}")


def weaknesses():
    w = []
    acts = mind_log.recent(300)
    errs = [a for a in acts if "error" in a["title"].lower()]
    if len(errs) >= 3:
        w.append(("fix-errors", f"{len(errs)} recent brain errors in the activity log (e.g. {errs[0]['title'][:60]})", 85))
    old = [t for t in brain_tasks.load() if t["status"] == "pending" and t.get("created", "9") < time.strftime("%Y-%m-%d %H:%M", time.localtime(time.time() - 3 * 86400))]
    if old:
        w.append(("stale-tasks", f"{len(old)} self-assigned tasks untouched for 3+ days: the brain creates work faster than it finishes it - build an executor/auto-closer", 80))
    for o in organs():
        if not o["exists"]:
            w.append(("missing-organ", f"organ {o['name']} is registered but its file {o['path']} does not exist", 70))
    led = _j(LED, [])
    open_due = [x for x in led if x["status"] == "open" and x["check"] <= time.strftime("%Y-%m-%d")]
    if open_due:
        w.append(("unread-results", f"{len(open_due)} decisions are past their check date with no result read - the brain is not learning from them", 90))
    if not [a for a in acts if a["kind"] == "study" and a["t"][:10] == time.strftime("%Y-%m-%d")]:
        w.append(("not-studying", "no market study logged today", 60))
    if not w:
        w.append(("grow", "no defect found: invent one NEW capability that raises revenue or monetisation speed (new data source, forecast, automation)", 40))
    return sorted(w, key=lambda x: -x[2])


def propose():
    n = 0
    for kind, text, prio in weaknesses()[:2]:
        tid = f"evolve-{kind}-{time.strftime('%m%d')}"
        if tid in {t["id"] for t in brain_tasks.load()}:
            continue
        t = brain_tasks.load()
        t.append({"id": tid, "prio": prio, "status": "pending", "created": time.strftime("%Y-%m-%d %H:%M"),
                  "title": f"EVOLVE: {text}", "why": "self-development: build/repair an organ (tool under tools/, test, register with python -m tools.mind_evolve register, review in 7 days)",
                  "goal": "$30-40K/month plan"})
        brain_tasks.save(t)
        mind_log.log("task", "Self-development task: " + text[:90], "the brain found its own weakness", "Trigger: weakness scan > Decision: build/repair an organ > Expected: fewer defects, faster learning > Check: 7 days")
        n += 1
    return n


def ledger_add(typ, decision, expected, check):
    led = _j(LED, [])
    i = len(led) + 1
    led.append({"id": i, "type": typ, "decision": decision, "expected": expected, "check": check, "status": "open", "made": time.strftime("%Y-%m-%d")})
    _w(LED, led)
    return i


def ledger_close(i, result, note):
    led = _j(LED, [])
    for x in led:
        if x["id"] == i:
            x.update(status=result, result_note=note, closed=time.strftime("%Y-%m-%d"))
            mind_log.log("learn", f"Move {i} ({x['type']}): {result.upper()}", f"{x['decision']} -> {note}")
    _w(LED, led)


def playbook():
    """chess record: win rate per decision type, with shrinkage so 1 win is not '100%'"""
    st = defaultdict(lambda: [0, 0, 0])
    for x in _j(LED, []):
        if x["status"] in ("win", "loss", "draw"):
            st[x["type"]][{"win": 0, "loss": 1, "draw": 2}[x["status"]]] += 1
    out = []
    for t, (w, l, d) in st.items():
        n = w + l + d
        out.append({"type": t, "wins": w, "losses": l, "draws": d, "score": round((w + 0.5 * d + 1) / (n + 2), 2)})  # Laplace-smoothed
    return sorted(out, key=lambda r: -r["score"])


def review():
    for o in organs():
        rb = o.get("review_by")
        if rb and rb <= time.strftime("%Y-%m-%d") and o["status"] == "alive":
            used = sum(1 for a in mind_log.recent(600) if o["name"] in (a["title"] + a["detail"] + a["chain"]))
            mind_log.log("learn", f"Organ review: {o['name']}", f"mentioned {used}x in activity since birth; metric = {o['metric']}. "
                         f"{'KEEP' if used else 'RETIRE candidate: produced nothing'}")


if __name__ == "__main__":
    a = sys.argv[1:] or ["organs"]
    c = a[0]
    if c == "weaknesses":
        [print(p, k, t) for k, t, p in weaknesses()]
    elif c == "propose":
        print("new self-development tasks:", propose())
    elif c == "organs":
        [print(o["name"], "OK" if o["exists"] else "MISSING", "-", o["purpose"]) for o in organs()]
    elif c == "register":
        register(*a[1:5])
    elif c == "review":
        review()
    elif c == "ledger" and a[1] == "add":
        print("move", ledger_add(a[2], a[3], a[4], a[5]))
    elif c == "ledger" and a[1] == "close":
        ledger_close(int(a[2]), a[3], a[4] if len(a) > 4 else "")
    elif c == "playbook":
        [print(r) for r in playbook()]
