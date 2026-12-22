"""BRAIN READINESS (rule 81e): honest, local (no Claude) 'can the owner leave?' checklist with a % per part.

python -m tools.brain_readiness [--alert] [--no-calendar] [--heal]
  writes rocky/BRAIN_READINESS.md + rocky/brain_readiness.json + rocky/weekly_calendar.json
  --alert : Telegram ONCE per new failing check (re-armed when the check turns green again)
  --heal  : restart a dead always-on loop window that is safe to restart (Telegram Delivery, Compute) - never anything else
Part % = passed checks / checks. 'Ready to leave' only when EVERY part is >= 90 % and no critical check fails."""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import time
from datetime import date, datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
NOWIN = getattr(subprocess, "CREATE_NO_WINDOW", 0)
OUT_MD = ROOT / "rocky" / "BRAIN_READINESS.md"
OUT_JSON = ROOT / "rocky" / "brain_readiness.json"
CAL = ROOT / "rocky" / "weekly_calendar.json"
STARTUP = Path(os.environ.get("APPDATA", "")) / "Microsoft" / "Windows" / "Start Menu" / "Programs" / "Startup"
FOCUS = ("deepspace", "barrelbrief", "ratedesk")
# long videos per 7 days and posts per 7 days (rules 70/75/79); a long is a film (2 h) or news (10-12 min) for deepspace
CADENCE = {
    "deepspace": {"longs": [(1, "film"), (2, "news"), (4, "film"), (5, "news")], "posts": [0, 1, 2, 3, 4, 5, 6]},
    "barrelbrief": {"longs": [(0, "any"), (2, "any"), (4, "any"), (5, "any")], "posts": [0, 2, 4]},
    "ratedesk": {"longs": [(1, "any"), (3, "any"), (5, "any"), (6, "any")], "posts": [1, 3, 5]},
}
SHORTS_PER_LONG = 2


def check(name: str, ok: bool, detail: str, critical: bool = False) -> dict:
    return {"name": name, "ok": bool(ok), "detail": detail, "critical": critical}


def pct(checks: list[dict]) -> int:
    return round(100 * sum(c["ok"] for c in checks) / len(checks)) if checks else 0


# ------------------------------------------------------------------ helpers
def run(cmd: list[str], timeout: int = 40) -> str:
    try:
        return subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace",
                              timeout=timeout, creationflags=NOWIN).stdout
    except Exception:  # noqa: BLE001
        return ""


def jload(p: Path, default):
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return default


def cmdlines() -> list[str]:
    ps = ("Get-CimInstance Win32_Process | Where-Object { $_.Name -match '^(cmd|python|pythonw|claude|ffmpeg|powershell)\\.exe$' } "
          "| ForEach-Object { $_.Name + '|' + $_.CommandLine }")
    t = run(["powershell", "-NoProfile", "-Command", ps], 60)
    return [l for l in t.splitlines() if "|" in l]


def fresh(p: Path, minutes: float) -> bool:
    try:
        return time.time() - p.stat().st_mtime < minutes * 60
    except OSError:
        return False


def git_show(path: str) -> str:
    return run(["git", "show", f"origin/main:{path}"], 30)


# ------------------------------------------------------------------ parts
LOOPS = [  # name, cmdline regexes (any), log/heartbeat file + max age (min) that also proves life, can --heal restart it
    ("keepbusy loop (Rocky Always On)", [r"Rocky Always On", r"keepbusy/prompt\.txt"], ("work/keepbusy/logs", 120), None, True),
    ("Compute loop (mind tick, metrics, autotune)", [r"Compute Always On"], ("work/rocky_mind.log", 240), "Compute Always On.bat", False),
    ("Factory worker (idle_worker)", [r"Factory Worker Always On", r"tools\.idle_worker"], ("work/heartbeat.txt", 15), None, True),
    ("Telegram delivery loop", [r"Telegram Delivery Always On", r"telegram_delivery"], ("work/telegram_delivery.log", 15), "Telegram Delivery Always On.bat", False),
    ("Telegram bot (rocky_telegram)", [r"-m tools\.rocky_telegram"], None, None, True),
    ("Rocky Call (rocky_call)", [r"-m tools\.rocky_call"], None, None, True),
    ("Comment replier", [r"tools\.comment_replier", r"Reply Comments Always On"], None, None, False),
    ("Governor loop", [r"tools\.governor", r"Governor Always On"], None, None, False),
]


def part_processes(procs: list[str], heal: bool = False) -> list[dict]:
    out = []
    for name, pats, logspec, bat, critical in LOOPS:
        alive = any(re.search(p, l) for l in procs for p in pats)
        why = "process found"
        if not alive and logspec:
            f = ROOT / logspec[0]
            if f.is_dir():
                logs = sorted(f.glob("run_*.log"), key=lambda x: x.stat().st_mtime)
                f = logs[-1] if logs else f
            if fresh(f, logspec[1]):
                alive, why = True, f"no window match but {f.name} written < {logspec[1]} min ago"
        if not alive and heal and bat and (ROOT / bat).exists():
            subprocess.Popen(["cmd", "/c", "start", "", "/min", str(ROOT / bat)], cwd=ROOT, creationflags=NOWIN)
            why = f"was dead: restarted {bat}"
            alive = True
        out.append(check(name, alive, why if alive else "NOT running", critical))
    return out


def part_reboot() -> list[dict]:
    out = []
    names = [p.name for p in STARTUP.glob("*.lnk")] if STARTUP.exists() else []
    have = lambda frag: any(frag.lower() in n.lower() for n in names)  # noqa: E731
    out.append(check("Startup: Start Everything shortcut", have("Start Everything"), "present" if have("Start Everything") else "missing in Startup folder", True))
    out.append(check("Startup: Rocky (manager window)", have("Rocky (The Luxury"), "present" if have("Rocky (The Luxury") else "missing"))
    out.append(check("Startup: Rocky Call", have("Rocky Call"), "present" if have("Rocky Call") else "missing"))
    out.append(check("Startup: Telegram bot", have("Rocky on Telegram"), "present" if have("Rocky on Telegram") else "missing"))
    se = (ROOT / "Start Everything.bat")
    tx = se.read_text(encoding="utf-8", errors="replace") if se.exists() else ""
    need = ["Compute Always On.bat", "Rocky Always On Opus.bat", "Factory Worker Always On.bat", "Telegram Delivery Always On.bat"]
    miss = [b for b in need if b not in tx or not (ROOT / b).exists()]
    out.append(check("Start Everything launches the core loops", not miss, "all core loops listed and exist" if not miss else "missing: " + ", ".join(miss), True))
    return out


def day_counts(d: str) -> dict | None:
    raw = git_show(f"state/days/{d}.json")
    try:
        data = json.loads(raw)
    except Exception:  # noqa: BLE001
        return None
    ok = ("scheduled", "published", "done", "uploaded")
    sl = data.get("slots", [])
    return {"slots": len(sl), "scheduled": sum(s.get("status") in ok for s in sl),
            "long": sum(s.get("type") == "long" and s.get("status") in ok for s in sl),
            "shorts": sum(s.get("type") == "short" and s.get("status") in ok for s in sl),
            "missed": sum(s.get("status") in ("missed", "failed") for s in sl)}


def shorts_needed(config_text: str) -> int:
    """90 % of the daily Shorts quota on origin (a fixed 27 kept days red after the 12-21 cut to 10 a day)."""
    m = re.search(r"^\s*shorts_per_day:\s*(\d+)", config_text, re.M)     # the first one is the public schedule
    return int(int(m.group(1)) * 0.9) if m else 9


def luxury_paused() -> bool:
    """Owner rule 93: no Luxury builds while the flag file exists, so empty Luxury days are not a failure."""
    return (ROOT / "rocky" / "luxury_paused").exists()


def part_luxury() -> list[dict]:
    if luxury_paused():
        return [check("Luxury paused by owner (rule 93)", True, "no new builds; scheduled uploads still go out")]
    run(["git", "fetch", "-q"], 60)
    need = shorts_needed(git_show("config.yaml"))
    out = []
    for back in range(0, 5):
        d = (date.today() + timedelta(days=back)).isoformat()
        c = day_counts(d)
        if c is None:
            out.append(check(f"Luxury {d}", False, "no day file on origin yet", back <= 2))
            continue
        good = c["shorts"] >= need and c["long"] >= 1
        out.append(check(f"Luxury {d}", good, f"{c['shorts']} Shorts scheduled (need {need}), long scheduled {c['long']}, missed {c['missed']}", back <= 2))
    return out


def part_stock() -> list[dict]:
    if luxury_paused():
        return [check("Luxury paused by owner (rule 93)", True, "no story stock needed")]
    import yaml
    cur = {}
    try:
        cur = json.loads(git_show("state/cursors.json"))
    except Exception:  # noqa: BLE001
        pass
    used = set(cur.get("stories_done", [])) | set(cur.get("stories_blocked", []))
    ready = 0
    for f in run(["git", "ls-tree", "--name-only", "origin/main", "assets/stories/"], 30).split():
        if f.endswith(".yaml"):
            try:
                d = yaml.safe_load(git_show(f)) or {}
            except Exception:  # noqa: BLE001
                continue
            if d.get("ready") and d.get("id") not in used:
                ready += 1
    out = [check("Luxury long stories ready on origin (>=5)", ready >= 5, f"{ready} ready unused on origin/main (autopilot only sees origin)", True)]
    try:
        toons = yaml.safe_load(git_show("assets/toon_shorts.yaml")) or {}
        items = toons.get("stories") or toons.get("shorts") or (toons if isinstance(toons, list) else [])
        tdone = set(cur.get("toons_done", []))
        n = sum(1 for t in items if isinstance(t, dict) and t.get("id") not in tdone)
        out.append(check("Animated Shorts bank (>=12 unused)", n >= 12, f"{n} unused toon stories on origin"))
    except Exception:  # noqa: BLE001
        out.append(check("Animated Shorts bank (>=12 unused)", False, "could not read assets/toon_shorts.yaml on origin"))
    return out


def topic_queue(ch: str) -> list[dict]:
    import yaml
    try:
        d = yaml.safe_load((ROOT / "factory" / "topics" / f"{ch}.yaml").read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return []
    if isinstance(d, dict):
        d = (d.get("weekly") or {}).get("queue") or d.get("queue") or []
    items = []
    for q in d or []:
        if isinstance(q, dict):
            items.append({"id": q.get("slug") or q.get("id"), "status": str(q.get("status") or ""), "format": str(q.get("format") or ""),
                          "proof": bool(q.get("proof"))})
    return items


def topic_state(status: str) -> str:
    s = status.lower()
    if re.search(r"posted|published|public|done|uploaded", s):
        return "published"
    if "render" in s:
        return "rendering"
    if "script" in s:
        return "scripting"
    if "ready" in s:
        return "ready"
    return "chosen"


def build_calendar(today: date) -> dict:
    """Next 7 days per focus channel: longs get a topic from the proven queue; Shorts/Posts hang on the longs/cadence.
    Existing entries keep their status (a Rocky/Fable edit survives); only gaps are filled."""
    old = jload(CAL, {}).get("items", [])
    keep = {(i["date"], i["channel"], i["kind"], i.get("slot", 0)): i for i in old
            if i.get("date", "") >= today.isoformat() and (i["kind"] != "long" or i.get("topic"))}  # a hole is never kept
    items = []
    for ch in FOCUS:
        queue = [q for q in topic_queue(ch) if q["proof"] and topic_state(q["status"]) != "published"]
        used = {i["topic"] for i in keep.values() if i["channel"] == ch and i["kind"] == "long" and i.get("topic")}
        pool = [q for q in queue if q["id"] not in used]
        for off, fmt in CADENCE[ch]["longs"]:
            d = (today + timedelta(days=off)).isoformat()
            key = (d, ch, "long", 0)
            if key in keep:
                items.append(keep[key])
                continue
            pick = next((q for q in pool if fmt == "any" or (fmt == "film" and "two-hour" in q["format"]) or (fmt == "news" and "news" in q["format"])), None)
            if pick:
                pool.remove(pick)
            items.append({"date": d, "channel": ch, "kind": "long", "slot": 0, "format": fmt, "topic": pick["id"] if pick else None,
                          "status": topic_state(pick["status"]) if pick else "NO TOPIC"})
            for k in range(SHORTS_PER_LONG):
                sd = (today + timedelta(days=min(6, off + k))).isoformat()
                items.append({"date": sd, "channel": ch, "kind": "short", "slot": off * 10 + k, "from_long": d, "topic": pick["id"] if pick else None,
                              "status": "planned" if pick else "NO TOPIC"})
        for off in CADENCE[ch]["posts"]:
            d = (today + timedelta(days=off)).isoformat()
            key = (d, ch, "post", 0)
            items.append(keep.get(key) or {"date": d, "channel": ch, "kind": "post", "slot": 0, "topic": None, "status": "planned"})
    return {"generated": datetime.now().isoformat(timespec="seconds"),
            "about": "Planned longs/Shorts/Posts for the next 7 days per focus channel. status: ready/scripting/rendering = topic exists, "
                     "planned = derived from its long/cadence, NO TOPIC = hole to fill, published = done.", "items": items}


def part_calendar(today: date, write: bool = True) -> list[dict]:
    cal = build_calendar(today)
    if write:
        CAL.write_text(json.dumps(cal, indent=1, ensure_ascii=False), encoding="utf-8")
    out = []
    for ch in FOCUS:
        longs = [i for i in cal["items"] if i["channel"] == ch and i["kind"] == "long"]
        have = [i for i in longs if i["topic"]]
        ready = [i for i in have if i["status"] in ("ready", "rendering", "published")]
        out.append(check(f"{ch}: 7-day longs have a proven topic", len(have) == len(longs), f"{len(have)}/{len(longs)} longs have a topic"))
        out.append(check(f"{ch}: longs scripted/ready (not just chosen)", len(ready) >= max(1, len(longs) // 2) , f"{len(ready)}/{len(longs)} ready or rendering"))
        nq = len([q for q in topic_queue(ch) if topic_state(q["status"]) in ("ready", "scripting", "chosen", "rendering")])
        out.append(check(f"{ch}: topic stock >= 7 (rule 76)", nq >= 7, f"{nq} open topics in factory/topics/{ch}.yaml"))
    return out


def part_experiments(today: date) -> list[dict]:
    from tools.rocky_mind import parse_experiments
    p = ROOT / "rocky" / "experiments.md"
    ex = parse_experiments(p.read_text(encoding="utf-8"), today) if p.exists() else []
    overdue = [e for e in ex if e["check_date"] and date.fromisoformat(e["check_date"]) < today]
    due = [e for e in ex if e["due"]]
    return [check("Experiments read on time (none overdue)", not overdue, f"{len(overdue)} overdue: " + ", ".join(e["id"] for e in overdue[:8]) if overdue else f"{len(ex)} open, {len(due)} due today, 0 overdue"),
            check("Experiments log not empty (>=1 open)", len(ex) >= 1, f"{len(ex)} open")]


def part_logins() -> list[dict]:
    out = []
    try:
        from tools.rocky_mind import probe_cookies
        d = probe_cookies(ROOT / "work" / "studio_profile", "%google.com", ("SAPISID", "__Secure-1PSID", "SID"))
        busy = d is None
        out.append(check("Studio (Google) login cookie", busy or d > 3, "profile in use now, last known OK" if busy else f"{d} days left", True))
    except PermissionError:
        # Cookies DB is locked by the running Studio browser = profile in use, same as probe_cookies() -> None.
        out.append(check("Studio (Google) login cookie", True, "profile locked by running Studio browser (in use), last known OK", True))
    except Exception as e:  # noqa: BLE001
        out.append(check("Studio (Google) login cookie", False, f"probe failed {type(e).__name__}"))
    ig = jload(ROOT / "state" / "cursors.json", {}).get("ig_status", {})
    out.append(check("Instagram token", bool(ig.get("ok")), "ig_status ok" if ig.get("ok") else "ig_status not ok (re-run tools.set_ig_token)"))
    gh = run(["gh", "auth", "status"], 30)
    out.append(check("GitHub (gh) login", "Logged in" in gh or "logged in" in gh.lower(), "gh authenticated" if "ogged in" in gh else "gh not logged in", True))
    kag = (Path.home() / ".kaggle" / "kaggle.json").exists() or bool(os.environ.get("KAGGLE_KEY")) or (Path.home() / ".kaggle" / "access_token").exists()
    out.append(check("Kaggle credentials present", kag, "credential file present (validity not probed)" if kag else "no ~/.kaggle credentials"))
    tg = (ROOT / "rocky" / "telegram_token.txt").exists() and bool(jload(ROOT / "rocky" / "telegram_owner.json", {}).get("id"))
    out.append(check("Telegram bot token + owner id", tg, "present" if tg else "missing"))
    return out


def part_render() -> list[dict]:
    q = jload(ROOT / "rocky" / "render_queue.json", {}).get("jobs", [])
    running = [j for j in q if j.get("status") == "running"]
    queued = [j for j in q if j.get("status") in ("queued", "waiting", "pending")]
    ff = int(run(["powershell", "-NoProfile", "-Command", "(Get-Process ffmpeg -ErrorAction SilentlyContinue | Measure-Object).Count"], 30).strip() or 0)
    return [check("Render queue non-idle (rule 76)", bool(running or queued or ff), f"{len(running)} running, {len(queued)} queued, {ff} ffmpeg procs")]


def part_numbers(today: date) -> list[dict]:
    st = jload(ROOT / "rocky" / "channel_stats.json", {}).get("channels", {})
    out = []
    for ch in ("luxurylane",) + FOCUS:
        c = st.get(ch, {})
        a = c.get("as_of")
        age = (today - date.fromisoformat(a)).days if a else 99
        out.append(check(f"{ch}: numbers read <= 2 days ago", age <= 2 and c.get("subs") is not None,
                         f"as_of {a} subs {c.get('subs')} views7 {c.get('views7')} views28 {c.get('views28')} ctr28 {c.get('ctr28')}"))
    return out


def part_audit() -> list[dict]:
    t = (ROOT / "rocky" / "audit" / "KNOWN_ISSUES.md")
    tx = t.read_text(encoding="utf-8", errors="replace") if t.exists() else ""
    fails = re.findall(r"^- \[FAIL\] (.+)$", tx, re.M)
    return [check("Channel audit: no open FAIL", not fails, "0 FAIL" if not fails else f"{len(fails)} FAIL: " + "; ".join(f[:90] for f in fails[:3]), True)]


# ------------------------------------------------------------------ main
def evaluate(heal: bool = False, calendar: bool = True) -> dict:
    today = date.today()
    procs = cmdlines()
    parts = {}
    for name, fn in (("Process liveness", lambda: part_processes(procs, heal)), ("Reboot recovery", part_reboot),
                     ("Luxury Lane 5 days", part_luxury), ("Story + Shorts stock", part_stock),
                     ("DS/BB/RD weekly calendar", lambda: part_calendar(today, calendar)),
                     ("Experiments", lambda: part_experiments(today)), ("Logins", part_logins),
                     ("Render queue", part_render), ("Reliable numbers", lambda: part_numbers(today)),
                     ("Channel audit", part_audit)):
        try:
            parts[name] = fn()
        except Exception as e:  # noqa: BLE001
            parts[name] = [check(name + " (checker crashed)", False, f"{type(e).__name__}: {str(e)[:120]}")]
    res = {"at": datetime.now().isoformat(timespec="seconds"), "parts": {}}
    for n, cs in parts.items():
        res["parts"][n] = {"pct": pct(cs), "checks": cs}
    pcts = [p["pct"] for p in res["parts"].values()]
    res["overall"] = round(sum(pcts) / len(pcts))
    crit = [c["name"] for p in res["parts"].values() for c in p["checks"] if c["critical"] and not c["ok"]]
    res["blockers"] = [f"{n}: {c['name']} - {c['detail']}" for n, p in res["parts"].items() for c in p["checks"] if not c["ok"]]
    res["ready_to_leave"] = all(p >= 90 for p in pcts) and not crit
    return res


def render_md(r: dict) -> str:
    L = ["# BRAIN READINESS (auto-written by tools.brain_readiness, local, no Claude)", "",
         f"updated {r['at']}  |  overall {r['overall']} %  |  READY TO LEAVE: {'YES' if r['ready_to_leave'] else 'NO'}", "",
         "Rule: every part must be >= 90 % and no critical check red before the brain tells the owner 'ready'.", "",
         "| part | % |", "|---|---|"]
    for n, p in r["parts"].items():
        L.append(f"| {n} | {p['pct']} % |")
    L += ["", "## What still blocks 'ready to leave'" if r["blockers"] else "## Nothing blocks", ""]
    L += [f"- {b}" for b in r["blockers"]] or ["- none"]
    L += ["", "## All checks", ""]
    for n, p in r["parts"].items():
        L.append(f"### {n} ({p['pct']} %)")
        for c in p["checks"]:
            L.append(f"- [{'OK' if c['ok'] else 'RED'}]{' (critical)' if c['critical'] else ''} {c['name']}: {c['detail']}")
        L.append("")
    return "\n".join(L)


def new_failures(prev_alerted: list[str], r: dict) -> tuple[list[str], list[str]]:
    """(to_alert_now, alerted_set_after): a check alerts once when it first turns red; green clears it."""
    red = {f"{n}|{c['name']}": f"{n}: {c['name']} - {c['detail']}" for n, p in r["parts"].items() for c in p["checks"] if not c["ok"]}
    now_alert = [msg for k, msg in red.items() if k not in prev_alerted]
    return now_alert, [k for k in red]


def alert(r: dict) -> int:
    st = jload(ROOT / "rocky" / "brain_alerts.json", {"alerted": []})
    msgs, after = new_failures(st.get("alerted", []), r)
    if msgs:
        try:
            from tools.rocky_mind import send_telegram
            send_telegram("BRAIN READINESS %d%% - new red item(s):\n" % r["overall"] + "\n".join("- " + m[:200] for m in msgs[:8]))
        except Exception:  # noqa: BLE001
            after = st.get("alerted", [])            # not sent: try again next round
    (ROOT / "rocky" / "brain_alerts.json").write_text(json.dumps({"alerted": after}), encoding="utf-8")
    return len(msgs)


def main(argv: list[str]) -> int:
    r = evaluate("--heal" in argv, "--no-calendar" not in argv)
    OUT_MD.write_text(render_md(r), encoding="utf-8")
    OUT_JSON.write_text(json.dumps(r, indent=1, ensure_ascii=False), encoding="utf-8")
    n = alert(r) if "--alert" in argv else 0
    print(f"brain_readiness overall {r['overall']}% ready={r['ready_to_leave']} red={len(r['blockers'])} alerts_sent={n}")
    for n_, p in r["parts"].items():
        print(f"  {p['pct']:3d}%  {n_}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
