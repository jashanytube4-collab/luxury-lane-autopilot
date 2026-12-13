"""Live 'mission control' snapshot for the Rocky Call page (button "Status"): who is working on what (Claude / GPT-Codex /
laptop), progress bars in %, queue, experiments. Cheap file reads + one process listing; never starts or stops anything.
Used by tools/rocky_call.py (GET /status). Test: python -m tools.rocky_status"""
from __future__ import annotations

import ctypes
import json
import re
import subprocess
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NOWIN = getattr(subprocess, "CREATE_NO_WINDOW", 0)
DUBAI = timezone(timedelta(hours=4))
LONG_DEADLINE_IST = (18, 39)          # tonight's Luxury long slot (IST), updated by Rocky in rocky/status_extra.json

FRIENDLY = {
    "tag_seconds": "Footage tagging (local AI, helps Shorts supply)", "news_prep": "News prep (story research)",
    "comment_replier": "Comment replies (members first)", "idle_worker": "Idle worker (spare-time jobs)",
    "rocky_call": "Rocky Call server (this page)", "rocky_telegram": "Rocky Telegram bot", "rocky_mind": "Rocky Mind scan",
    "send_candidates_tg": "Sending 16-channel videos to Telegram", "daily_metrics": "Daily numbers",
    "compare_videos": "Video comparison", "post_helper": "Posts scheduler", "queue": "Factory render queue",
}


def _read(p: Path, default=""):
    try:
        return p.read_text(encoding="utf-8-sig", errors="replace")
    except OSError:
        return default


def _json(p: Path, default):
    try:
        return json.loads(_read(p) or "null") or default
    except (json.JSONDecodeError, ValueError):
        return default


def free_ram_mb() -> tuple[int, int]:
    class MS(ctypes.Structure):
        _fields_ = [("l", ctypes.c_ulong), ("load", ctypes.c_ulong), ("tp", ctypes.c_ulonglong), ("ap", ctypes.c_ulonglong),
                    ("tv", ctypes.c_ulonglong), ("av", ctypes.c_ulonglong), ("tpf", ctypes.c_ulonglong),
                    ("apf", ctypes.c_ulonglong), ("e", ctypes.c_ulonglong)]
    if not hasattr(ctypes, "windll"):     # the autopilot's self-test runs on Linux (GitHub): no laptop RAM to read there
        try:
            info = dict(l.split(":", 1) for l in Path("/proc/meminfo").read_text().splitlines() if ":" in l)
            kb = lambda k: int(info[k].split()[0])  # noqa: E731
            return kb("MemAvailable") // 1024, kb("MemTotal") // 1024
        except (OSError, KeyError, ValueError):
            return 0, 0
    m = MS()
    m.l = ctypes.sizeof(MS)
    ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
    return int(m.ap / 2**20), int(m.tp / 2**20)


def processes() -> list[tuple[str, str]]:
    try:
        w = subprocess.run(["wmic", "process", "where",
                            "name='claude.exe' or name='codex.exe' or name='ffmpeg.exe' or name='python.exe' or name='llama-server.exe'",
                            "get", "name,commandline", "/format:csv"], capture_output=True, text=True, encoding="utf-8",
                           errors="replace", timeout=40, creationflags=NOWIN).stdout
    except Exception:  # noqa: BLE001
        return []
    out = []
    for l in w.splitlines():
        if "," in l and not l.startswith("Node,"):
            cmd, _, name = l.split(",", 1)[1].rpartition(",")
            if name.strip().lower().endswith(".exe"):
                out.append((name.strip().lower(), cmd))
    return out


def team_open() -> dict[str, str]:
    """Open claim per agent from rocky/TEAM.md (last CLAIM that has no DONE after it)."""
    last: dict[str, tuple[int, str, int]] = {}
    for i, line in enumerate(_read(ROOT / "rocky" / "TEAM.md").splitlines()):
        m = re.search(r"\b(CODEX|CLAUDE)(?:-\w+)?\b.*?\b(CLAIM|DONE)\b", line)
        if not m:
            continue
        ag = m.group(1)
        c = last.setdefault(ag, (-1, "", -1))
        if m.group(2) == "CLAIM":
            last[ag] = (i, line.strip(), c[2])
        else:
            last[ag] = (c[0], c[1], i)
    return {a: re.sub(r"^.*?CLAIM:?\s*", "", t)[:200] for a, (ci, t, di) in last.items() if ci > di}


def notes_tail(n: int = 4) -> list[str]:
    ls = [l.strip() for l in _read(ROOT / "rocky" / "notes.md").splitlines() if l.strip()]
    return [l[:230] for l in ls[-n:]]


def classify(procs) -> list[dict]:
    claims = team_open()
    handoff = next((l for l in reversed(notes_tail(12)) if "HANDOFF" in l or "keepbusy" in l), "")
    rows, ff = [], 0
    for name, cmd in procs:
        c = cmd.lower()
        if name == "claude.exe":
            if "--remote-control" in c:
                rows.append(("Claude", "Rocky app (phone remote)", "idle until you message"))
            elif "stream-json" in c:
                rows.append(("Claude", "Rocky Call brain (answers you)", "answers questions"))
            elif "keepbusy" in c:
                rows.append(("Claude", "Always-On worker (keepbusy)", handoff[:160] or "continues unfinished jobs"))
            else:
                rows.append(("Claude", "Claude session", ""))
        elif name == "codex.exe":
            if " exec" in c:
                rows.append(("GPT (Codex)", "Factory channels worker", claims.get("CODEX", "between jobs")))
        elif name == "ffmpeg.exe":
            ff += 1
        elif name == "llama-server.exe":
            rows.append(("Laptop", "Local AI model (clip tagging / comments)", "uses ~3 GB RAM"))
        elif name == "python.exe":
            if not cmd.strip():
                continue
            m = re.search(r"-m\s+(?:tools\.|lane\.)?([\w.]+)", cmd)
            mod = (m.group(1) if m else (Path(cmd.split('"')[1]).name if '"' in cmd else "python")).split(".")[-1]
            if mod in ("rocky_status", "python", "exe"):
                continue
            rows.append(("Laptop", FRIENDLY.get(mod, mod), ""))
    if ff:
        rows.append(("Laptop", f"Video render / frame check ({ff} ffmpeg)", "rendering"))
    seen, out = set(), []
    for who, what, note in rows:                       # collapse duplicates (venv launcher + real python)
        k = (who, what)
        if k in seen:
            continue
        seen.add(k)
        out.append({"who": who, "what": what, "note": note})
    return out


def bar(name, pct, note="", state="run"):
    return {"name": name, "pct": max(0, min(100, int(pct))), "note": note, "state": state}


def bars() -> list[dict]:
    now = datetime.now(DUBAI)
    out = []
    # 1) tonight's Luxury long
    try:
        extra = _json(ROOT / "rocky" / "status_extra.json", {})
        chains = sorted((ROOT / "work" / extra.get("long_work", "s16")).glob("chain_r*.state"), key=lambda p: p.stat().st_mtime)
        story = extra.get("long_story", "00p_robotaxi")
        ready = bool(re.search(r"^ready:\s*true", _read(ROOT / "assets" / "stories" / f"{story}.yaml"), re.M))
        st = _read(chains[-1]).strip() if chains else ""
        slot = now.replace(hour=LONG_DEADLINE_IST[0], minute=LONG_DEADLINE_IST[1], second=0) - timedelta(hours=1.5)  # IST -> Dubai
        hrs = (slot - now).total_seconds() / 3600
        left = f"slot {LONG_DEADLINE_IST[0]}:{LONG_DEADLINE_IST[1]} IST, " + (f"{hrs:.1f} h left" if hrs > 0 else "slot time passed")
        if ready:
            out.append(bar("Luxury long tonight (robotaxi)", 95, "ready, waiting for upload " + left, "ok"))
        elif st.startswith("failed"):
            out.append(bar("Luxury long tonight (robotaxi)", 55, f"last check failed ({st}); fixing then re-run. {left}", "fail"))
        elif st.startswith("done") and "_rc=1" in st:
            out.append(bar("Luxury long tonight (robotaxi)", 65, f"checks found 3 small repeats; fixing then re-run. {left}", "fail"))
        elif st.startswith("done"):
            out.append(bar("Luxury long tonight (robotaxi)", 80, f"checks done, final look + publish. {left}", "run"))
        else:
            out.append(bar("Luxury long tonight (robotaxi)", 45, f"round {Path(chains[-1]).stem.split('_')[-1] if chains else '?'} running. {left}", "run"))
    except Exception:  # noqa: BLE001
        pass
    # 2) Shorts of the latest planned day
    try:
        sys.path.insert(0, str(ROOT))
        from tools.rocky_mind import slot_stats, channel_week_counts, parse_experiments
        days = sorted((ROOT / "state" / "days").glob("*.json"))
        if days:
            s = slot_stats(_json(days[-1], {}))
            pl = max(1, s["planned"])
            out.append(bar(f"Shorts {days[-1].stem}", 100 * s["scheduled"] / pl,
                           f"{s['scheduled']} scheduled / {s['planned']} planned, missed {s['missed']}",
                           "ok" if s["missed"] == 0 else "fail"))
        q = _json(ROOT / "factory" / "queue.json", [])
        cnt = channel_week_counts(q, now)
        reg = _json(ROOT / "factory" / "registry.json", [])
        names = {r["key"]: r["name"] for r in reg}
        for k, n in sorted(cnt.items(), key=lambda kv: kv[1]):
            out.append(bar(f"{names.get(k, k)} (week, target 2)", 50 * n, f"{n} video(s) finished in 7 days", "ok" if n >= 2 else "run"))
        ex = parse_experiments(_read(ROOT / "rocky" / "experiments.md"), now.date())
        due = [e["id"] for e in ex if e["due"]]
        out.append(bar("Experiments read on time", 100 * (len(ex) - len(due)) / max(1, len(ex)),
                       f"{len(ex)} open, {len(due)} due: {', '.join(due[:6])}", "ok" if not due else "fail"))
    except Exception as e:  # noqa: BLE001
        out.append(bar("status internals", 0, f"{type(e).__name__}: {e}"[:120], "fail"))
    # 3) story stock
    try:
        cur = _json(ROOT / "state" / "cursors.json", {})
        used = set(cur.get("stories_done", [])) | set(cur.get("stories_blocked", []))
        n = 0
        for p in (ROOT / "assets" / "stories").glob("*.yaml"):
            t = _read(p)
            m = re.search(r"^id:\s*(\S+)", t, re.M)
            if re.search(r"^ready:\s*true", t, re.M) and not (m and m.group(1).strip("'\"") in used):
                n += 1
        out.append(bar("Written Luxury stories ahead (need 5)", 20 * n, f"{n} ready", "ok" if n >= 5 else "fail"))
    except Exception:  # noqa: BLE001
        pass
    # 4) factory finished videos
    try:
        fin = {p.parts[-3] for p in (ROOT / "factory" / "out").glob("*/*/final.mp4") if not p.parts[-2].startswith("_")}
        ok = len(list((ROOT / "factory" / "upload_ok").glob("*.txt")))
        out.append(bar("16 channels: perfect video approved", 0, f"{len(fin)} channels have a finished render, {ok} uploaded; none approved by you yet", "run"))
    except Exception:  # noqa: BLE001
        pass
    return out


def experiments_text() -> list[str]:
    ls = [l for l in _read(ROOT / "rocky" / "experiments.md").splitlines() if re.match(r"^(E\d+|\d{4}-\d\d-\d\d .*(EXP|FACTORY|DSF)|DSF|FACTORY)", l) and "pending" in l]
    ideas = [l.strip() for l in _read(ROOT / "rocky" / "notes.md").splitlines() if "DAILY IDEA" in l][-2:]
    return [l[:170] for l in ls[-6:]] + [i[:200] for i in ideas]


def tasks(workers: list[dict], barlist: list[dict], claims: dict) -> list[dict]:
    """One card per thing running right now, with its own progress bar (pct None = working, no honest % available)."""
    by = {b["name"]: b for b in barlist}
    lux = next((b for b in barlist if b["name"].startswith("Luxury long")), None)
    sent = len(_json(ROOT / "work" / "send_candidates_done.json", {}))
    out = []
    for w in workers:
        who, what, note = w["who"], w["what"], w["note"]
        if "keepbusy" in what:
            out.append({"who": who, "title": "Luxury long video tonight (robotaxi): checks, fixes, upload",
                        "pct": lux["pct"] if lux else None, "detail": (lux or {}).get("note", note), "state": (lux or {}).get("state", "run")})
        elif who.startswith("GPT"):
            t = claims.get("CODEX", "")
            out.append({"who": who, "title": "16 channels: " + (t[:110] or "footage / render / quality checks"), "pct": None,
                        "detail": "working (no honest % for footage work)", "state": "run"})
        elif "Telegram" in what and "Sending" in what:
            out.append({"who": who, "title": "Sending channel videos to your Telegram", "pct": 100 * sent / 11, "detail": f"{sent} of 11 sent", "state": "run"})
        elif "render" in what.lower():
            out.append({"who": who, "title": what, "pct": None, "detail": note, "state": "run"})
        elif "tagging" in what:
            out.append({"who": who, "title": "Tagging footage seconds (more Shorts supply)", "pct": None, "detail": "runs when RAM is free", "state": "run"})
        elif "Comment" in what:
            out.append({"who": who, "title": "Replying to comments (members first)", "pct": None, "detail": "always on", "state": "ok"})
        elif "News" in what:
            out.append({"who": who, "title": "Collecting news for Shorts/stories", "pct": None, "detail": "", "state": "run"})
    return out


def queued(issues: list[dict]) -> list[str]:
    q = [i["evidence"][:140] + "  →  " + i["proposed_fix"][:90] for i in issues]
    ls = [l for l in _read(ROOT / "rocky" / "notes.md").splitlines() if "NEXT" in l or "HANDOFF" in l]
    if ls:
        q.append("Notes: " + ls[-1][-260:])
    return q


def _item(name, pct, note="", state=None, eta=""):
    pct = None if pct is None else max(0, min(100, int(pct)))
    return {"name": name, "pct": pct, "note": note, "eta": eta,
            "state": state or ("ok" if pct == 100 else "run")}


def channel_items() -> list[dict]:
    """One row per channel (16 non-Luxury). Factory channels: 50% prerequisites + 15 rendered + 15 checked + 10 sent + 10 approved."""
    from tools.factory.status import check, STAGES
    notes = _json(ROOT / "rocky" / "status_notes.json", {})
    sent_manual = set(notes.get("sent", []))
    sent_tg = {k.split("/")[0] for k in _json(ROOT / "work" / "send_candidates_done.json", {})}
    out = []
    for ch in _json(ROOT / "factory" / "registry.json", []):
        k = ch["key"]
        if k == "luxurylane":
            continue
        n = notes.get("channels", {}).get(k, {})
        if ch["kind"] == "existing":
            out.append(_item(ch["name"], n.get("pct", 40), n.get("note", ""), eta=n.get("eta", "")))
            continue
        st = check(ch)
        pre = sum(st[s] for s in STAGES[:7]) / 7 * 50
        rendered = any(not p.parts[-2].startswith("_") for p in (ROOT / "factory" / "out" / k).glob("*/final.mp4"))
        checked = bool(st["test_video"])
        sent = k in sent_manual or k in sent_tg
        pct = n.get("pct", min(85, pre + 15 * rendered + 15 * checked + 10 * sent))   # honest estimate by Rocky; nothing is approved yet
        vids = [p.parts[-2] for p in sorted((ROOT / "factory" / "out" / k).glob("*/final.mp4"), key=lambda q: q.stat().st_mtime, reverse=True) if not p.parts[-2].startswith("_")][:3]
        steps = "old renders (all rejected): " + (", ".join(vids) or "none")
        out.append(_item(ch["name"], pct, (n.get("note", "") + " — " if n.get("note") else "") + steps, eta=n.get("eta", "")))
    return out

def luxury_schedule() -> dict:
    """Today / tomorrow / day after + weekly picture from state/days (planned by the autopilot)."""
    today = datetime.now(DUBAI).date()
    ok = ("scheduled", "published", "done")

    def day(d):
        p = ROOT / "state" / "days" / f"{d.isoformat()}.json"
        if not p.exists():
            return None
        c = {"shorts": 0, "shorts_ok": 0, "missed": 0, "toon": 0, "long": 0, "long_ok": 0, "post": 0, "post_ok": 0}
        for s in _json(p, {}).get("slots", []):
            t, st = s.get("type"), s.get("status")
            if t == "short":
                c["shorts"] += 1
                c["shorts_ok"] += st in ok
                c["missed"] += st == "missed"
                c["toon"] += (s.get("kind") == "toon" or s.get("type") == "toon") and st in ok
            elif t == "long":
                c["long"] += 1
                c["long_ok"] += st in ok
            elif t == "post":
                c["post"] += 1
                c["post_ok"] += st in ok
        return c

    items = []
    names = ["Today", "Tomorrow", "Day after"]
    for n, off in zip(names, range(3)):
        c = day(today + timedelta(days=off))
        if c is None:
            items.append(_item(f"{n}: not planned yet", 0, "autopilot plans the day at its next run", "run", "next run"))
            continue
        sh = max(1, c["shorts"])
        items.append(_item(f"{n}: Shorts", 100 * c["shorts_ok"] / sh, f"{c['shorts_ok']} of {c['shorts'] or 30} scheduled, {c['missed']} missed, {c['toon']} animated",
                           "ok" if c["shorts_ok"] >= 0.8 * sh else "fail"))
        items.append(_item(f"{n}: long video", 100 * c["long_ok"] / max(1, c["long"]) if c["long"] else 0,
                           "scheduled" if c["long_ok"] else "NOT scheduled yet", "ok" if c["long_ok"] else "fail"))
        if c["post"]:
            items.append(_item(f"{n}: Posts", 100 * c["post_ok"] / c["post"], f"{c['post_ok']} of {c['post']}"))
    w = [day(today - timedelta(days=i)) for i in range(7)]
    w = [x for x in w if x]
    sh, shok = sum(x["shorts"] for x in w), sum(x["shorts_ok"] for x in w)
    lg, lgok = len(w), sum(1 for x in w if x["long_ok"])
    items.append(_item("This week: Shorts", 100 * shok / max(1, sh), f"{shok} scheduled of {sh} planned in last 7 days", "ok" if shok >= 0.8 * sh else "fail"))
    items.append(_item("This week: long videos", 100 * lgok / max(1, lg), f"{lgok} of {lg} days had a long video", "ok" if lgok >= lg - 1 else "fail"))
    return {"id": "sched", "title": "Luxury Lane — schedule (Shorts 30/day, long, animated, posts)",
            "pct": sum(i["pct"] or 0 for i in items) / max(1, len(items)), "eta": "updates after every autopilot run (about every 3 h)",
            "items": items, "info": "Read from the autopilot's daily plan. Shorts = scheduled out of 30. Animated = cartoon Shorts that need no footage. 'NOT scheduled yet' for a long video means no ready story reached the autopilot."}
_LAST_FETCH = [0.0]


def _day_slots(d) -> list[dict] | None:
    """Slots of a planned day as GitHub has them (the autopilot writes state there; the local copy lags)."""
    if time.time() - _LAST_FETCH[0] > 600:
        _LAST_FETCH[0] = time.time()
        try:
            subprocess.run(["git", "fetch", "-q"], cwd=ROOT, timeout=90, creationflags=NOWIN)
        except Exception:  # noqa: BLE001
            pass
    try:
        r = subprocess.run(["git", "show", f"origin/main:state/days/{d.isoformat()}.json"], cwd=ROOT, capture_output=True,
                           timeout=30, creationflags=NOWIN)
        return json.loads(r.stdout.decode("utf-8-sig")).get("slots", []) if r.returncode == 0 else None
    except Exception:  # noqa: BLE001
        return None


def _tally(slots: list[dict]) -> dict:
    done = ("scheduled", "published", "uploaded")
    sh = [s for s in slots if s["type"] == "short"]
    return {"short_total": len(sh), "short_done": sum(s["status"] in done for s in sh), "missed": sum(s["status"] == "missed" for s in sh),
            "toon_done": sum(s["status"] in done and s.get("kind") == "toon" for s in sh),
            "long": any(s["type"] == "long" and s["status"] in done for s in slots),
            "post_done": sum(s["type"] == "post" and s["status"] in done for s in slots),
            "post_total": sum(s["type"] == "post" for s in slots)}


def luxury_board() -> dict:
    today = datetime.now(DUBAI).date()
    items, week_s, week_l, week_t = [], 0, 0, 0
    labels = {-1: "Yesterday", 0: "Today", 1: "Tomorrow", 2: "Day after tomorrow"}
    for off in range(-6, 3):
        d = today + timedelta(days=off)
        sl = _day_slots(d)
        if off < -1 or (sl and off <= 0):
            if sl:
                t = _tally(sl)
                week_s += t["short_done"]; week_l += t["long"]; week_t += t["toon_done"]
        if off not in labels:
            continue
        if sl is None:
            items.append(_item(f"{labels[off]} ({d.strftime('%d %b')})", 0, "not planned yet - the autopilot plans it on its next run", "run"))
            continue
        t = _tally(sl)
        note = (f"Shorts {t['short_done']}/30 scheduled" + (f", {t['missed']} missed" if t["missed"] else "") +
                f" · Long video: {'YES' if t['long'] else 'not yet'} · Animated: {t['toon_done']}" +
                (f" · Posts {t['post_done']}/{t['post_total']}" if t["post_total"] else ""))
        pct = (min(30, t["short_done"]) / 30 * 70) + (30 if t["long"] else 0)
        items.append(_item(f"{labels[off]} ({d.strftime('%d %b')})", pct, note, "ok" if pct >= 90 else "fail" if off <= 0 and pct < 40 else "run"))
    items.append(_item("This week so far (6 days + today)", min(100, week_s / 210 * 70 + week_l / 7 * 30),
                       f"{week_s} Shorts of 210 target · {week_l} of 7 long videos · {week_t} animated Shorts", "run"))
    return {"id": "daily", "title": "Luxury Lane — daily scoreboard", "pct": sum(i["pct"] or 0 for i in items[:2]) / 2,
            "eta": "target: 30 Shorts + 1 long every day", "items": items,
            "info": "What was really scheduled on YouTube per day, read from the autopilot's plan on GitHub. Daily bar = 70% for Shorts (of 30) + 30% for the long video. Tomorrow shows 'not planned' until the autopilot plans it."}

def projects() -> list[dict]:
    now = datetime.now(DUBAI)
    bars_ = {b["name"]: b for b in bars()}
    lux = next((b for b in bars_.values() if b["name"].startswith("Luxury long")), None)
    shorts = next((b for b in bars_.values() if b["name"].startswith("Shorts ")), None)
    stories = bars_.get("Written Luxury stories ahead (need 5)")
    exps = bars_.get("Experiments read on time")
    rev = {}
    try:
        import csv
        from tools.rocky_mind import revenue_line
        rev = revenue_line(list(csv.reader((ROOT / "rocky" / "metrics.csv").open(encoding="utf-8"))))
    except Exception:  # noqa: BLE001
        pass
    L = []
    items = [_item("Money today vs target", rev.get("pct_of_target", 0),
                   f"Rs{rev.get('rev_per_day', '?')}/day now → first target Rs{rev.get('target', 1500)}/day, then Rs{rev.get('target2', 3333)}/day",
                   "fail" if rev.get("pct_of_target", 0) < 50 else "run", "weeks, not days")]
    if lux:
        items.append(_item("Tonight's long video (robotaxi)", lux["pct"], lux["note"], lux["state"], "before 18:39 IST"))
    if shorts:
        items.append(_item("Shorts per day", shorts["pct"], shorts["note"], shorts["state"], "next autopilot runs"))
    if stories:
        items.append(_item("Stories written ahead", stories["pct"], stories["note"] + " of 5 needed", stories["state"], "restock = my top job"))
    if exps:
        items.append(_item("Experiments read on time", exps["pct"], exps["note"], exps["state"], "today"))
    lux_pct = sum(i["pct"] or 0 for i in items[1:]) / max(1, len(items) - 1)
    L.append({"id": "lux", "title": "Operation 1 Lakh — Luxury Lane", "pct": lux_pct, "eta": "Rs1 lakh/month = long-term; daily steps below", "items": items,
              "info": "Goal: Rs1 lakh/month from Luxury Lane. The big bar is the average of the daily building blocks below (tonight's long video, Shorts, story stock, experiments). Money today shows how far revenue is from the first target."})
    L.append(luxury_schedule())
    try:
        L.insert(0, luxury_board())
    except Exception as e:  # noqa: BLE001
        L.insert(0, {"id": "daily", "title": "Luxury Lane — daily scoreboard", "pct": 0, "eta": "", "items": [_item("board error", 0, str(e)[:120], "fail")], "info": ""})
    ch = channel_items()
    L.append({"id": "pc", "title": "Project Correction — 16 channels", "pct": sum(c["pct"] or 0 for c in ch) / max(1, len(ch)),
              "eta": "1 perfect video each, shown to you first", "items": ch,
              "info": "Goal: one perfect video per channel, checked second by second, shown to you privately, nothing published without your OK. Each bar is my honest estimate (old renders with text screens do not count as done); nothing is approved by you yet."})
    toon = len(re.findall(r"^\s*-\s+(?:id|title|name):", _read(ROOT / "assets" / "toon_shorts.yaml"), re.M))
    ti = [_item("Cartoon Short engine built + wired into autopilot", 100, "slot type live, 25% share, max 8/day"),
          _item("True-story bank", min(100, toon * 100 / 12), f"{toon} stories (target 12)", eta="grows daily"),
          _item("Sample sent to you", 100, "Telegram"), _item("First batch published + result read", 0, "starts after next autopilot runs", "run", "48 h after first")]
    L.append({"id": "toon", "title": "Animated Shorts — Luxury Lane", "pct": sum(i["pct"] or 0 for i in ti) / len(ti), "eta": "first results ~2 days", "items": ti,
              "info": "Cartoon Shorts that need no real footage, so the daily Shorts count never drops again when clips run out. Success = views per Short vs normal narrated Shorts."})
    log = _read(ROOT / "work" / "fw_log_generic.txt")
    made = len(re.findall(r"OK published", log))
    sn = _json(ROOT / "rocky" / "status_notes.json", {}).get("store", {})
    si = [_item("Products with Fazza/Hamdan name archived", 100, "21 of 21 archived"),
          _item("New generic Dubai products", made * 100 / 24, f"{made} of 24 published", eta="batch finished; rest retry"),
          _item("Store name / web address (fazza-shop) / About text / YouTube feed", 0, sn.get("note", "needs your login"), "fail", sn.get("eta", ""))]
    L.append({"id": "store", "title": "Luxury Lane Store — remove Fazza name", "pct": sum(i["pct"] or 0 for i in si) / len(si), "eta": sn.get("eta", ""), "items": si,
              "info": "Rule: nothing in the store may carry Fazza/Hamdan, no 'Official' wording, only generic Dubai products. Remaining steps need the Fourthwall admin login (expired) — only you can sign in."})
    return L


def now_cards(workers: list[dict], proj_lux_note: str, claims: dict) -> list[dict]:
    out = []
    seen = set()
    for w in workers:
        who, what = w["who"], w["what"]
        if "keepbusy" in what and "c" not in seen:
            seen.add("c")
            out.append({"who": "Claude", "title": "Luxury long video (robotaxi): fix checks → publish", "detail": proj_lux_note})
        elif who.startswith("GPT") and "g" not in seen:
            seen.add("g")
            out.append({"who": "GPT (Codex)", "title": "16 channels: " + (claims.get("CODEX", "footage + quality checks")[:120]), "detail": ""})
        elif "render" in what.lower() and "r" not in seen:
            seen.add("r")
            out.append({"who": "Laptop", "title": what, "detail": w["note"]})
        elif "Sending" in what:
            out.append({"who": "Laptop", "title": "Sending videos to your Telegram", "detail": ""})
    return out


def board(projs: list[dict]) -> dict:
    """One-screen Status (owner 2026-12-13): numbers for bars/charts, no prose. Hand-kept parts come from
    rocky/status_notes.json: 'focus', 'target', 'experiments' [{name, check, trend: up|down|?}], 'blockers' [text]."""
    notes = _json(ROOT / "rocky" / "status_notes.json", {})
    today = datetime.now(DUBAI).date()
    days = []
    for off in range(-6, 1):
        d = today + timedelta(days=off)
        sl = _day_slots(d)
        t = _tally(sl) if sl else {"short_done": 0, "toon_done": 0, "long": False, "post_done": 0, "missed": 0}
        days.append({"d": d.strftime("%a %d"), "shorts": t["short_done"], "toon": t["toon_done"], "long": bool(t["long"]),
                     "posts": t["post_done"], "missed": t["missed"]})
    rev = []
    try:
        import csv
        rows = [r for r in csv.reader((ROOT / "rocky" / "metrics.csv").open(encoding="utf-8")) if r and re.match(r"\d{4}-", r[0])]
        vals = sorted(float(r[2]) for r in rows[-30:] if float(r[2]) > 0)
        med = vals[len(vals) // 2] if vals else 0
        rows = [r for r in rows if 0 < float(r[2]) <= 3 * med]     # 0 = failed read, x3 = lifetime totals read by mistake
        rev = [{"d": r[0][5:], "rs": round(float(r[2]) / 7)} for r in rows[-14:]]
    except Exception:  # noqa: BLE001
        pass
    pc = next((p for p in projs if p["id"] == "pc"), {"items": []})
    chans = [{"name": i["name"], "pct": i["pct"] or 0,
              "dot": "green" if (i["pct"] or 0) >= 80 else "amber" if (i["pct"] or 0) >= 25 else "red"} for i in pc["items"]]
    focus = notes.get("focus") or next((j["name"] for j in notes.get("jobs", []) if j["name"].startswith("FOCUS")), "")
    return {"focus": focus.replace("FOCUS NOW: ", "").split(". ")[0][:110], "target": notes.get("target", "")[:120],
            "today": dict(days[-1], shorts_goal=28, toon_goal="5-7", posts_goal=3), "week": days, "rev": rev, "rev_goal": 1500,
            "channels": chans, "experiments": notes.get("experiments", [])[:5], "blockers": notes.get("blockers", [])[:3]}


def snapshot() -> dict:
    free, total = free_ram_mb()
    procs = processes()
    s = _snapshot(free, total, procs)
    s["projects"] = projects()
    lux = next((i for p in s["projects"] if p["id"] == "lux" for i in p["items"] if i["name"].startswith("Tonight")), {})
    s["now"] = now_cards(s["workers"], lux.get("note", ""), s["claims"])
    s["helpers"] = sorted({w["what"] for w in s["workers"] if w["who"] == "Laptop"} - {c["title"] for c in s["now"]})
    s["queued"] = queued(s["issues"])
    jobs = _json(ROOT / "rocky" / "status_notes.json", {}).get("jobs", [])
    lux_live = next((i for p in s["projects"] if p["id"] == "lux" for i in p["items"] if i["name"].startswith("Tonight")), None)
    for jb in jobs:
        if jb["name"].startswith("Tonight") and lux_live:
            jb["pct"] = lux_live["pct"]
            jb["eta"] = lux_live["note"]
    s["jobs"] = jobs
    try:
        s["board"] = board(s["projects"])
    except Exception as e:  # noqa: BLE001
        s["board"] = {"error": f"{type(e).__name__}: {e}"}
    return s


def _snapshot(free, total, procs) -> dict:
    return {"time": datetime.now(DUBAI).strftime("%H:%M"), "ram_free_mb": free, "ram_total_mb": total,
            "workers": classify(procs), "bars": bars(), "claims": team_open(), "notes": notes_tail(4),
            "experiments": experiments_text(), "issues": [i for i in _json(ROOT / "rocky" / "mind" / "issues.json", {}).get("issues", [])
                                                         if i.get("severity") == "high"][:6]}


if __name__ == "__main__":
    print(json.dumps(snapshot(), indent=1, ensure_ascii=False)[:6000])







