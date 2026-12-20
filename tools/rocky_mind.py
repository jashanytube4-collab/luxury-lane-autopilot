"""THE MIND (rule 61): permanent local 360-degree channel-manager loop. Works with no Claude chat open.

  python -m tools.rocky_mind scan            local only (no Claude, no network except `gh run list`), < 60 s, low RAM
  python -m tools.rocky_mind act             apply SAFE reversible fixes (whitelisted config knobs), review old decisions,
                                             and for judgement issues write rocky/mind/tasks/<id>.md + ONE `claude -p` call
  python -m tools.rocky_mind report [--force] [--dry]   one Telegram message per morning (08:00 Dubai)
  python -m tools.rocky_mind tick            what the Always-On loop calls: scan+act every ~2 h, report at 08:00 Dubai
Output: rocky/mind/scan-YYYY-MM-DD-HHMM.md, rocky/mind/issues.json, rocky/mind/decisions.jsonl (every change with
WHY/EXPECTED/CHECK-DATE and a revert record), rocky/mind/tasks/*.md.  Never touches rocky/ work/ james/ in git."""
from __future__ import annotations

import csv
import json
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MIND = ROOT / "rocky" / "mind"
DUBAI = timezone(timedelta(hours=4))
CLAUDE = Path(os.environ.get("USERPROFILE", "")) / ".local" / "bin" / "claude.exe"
NOWIN = getattr(subprocess, "CREATE_NO_WINDOW", 0)

MIN_STORIES = 5
SHORTS_PER_DAY = 31
TARGET_REV_DAY = 1500            # rule 58: Rs1,500/day, then Rs3,333/day (= Rs1 lakh/month)
TARGET_REV_DAY_2 = 3333
CHANNEL_TARGET_WEEK = 2          # rule 60: 2 videos/week on every channel
SCAN_EVERY_H = 2.0
CLAUDE_GAP_H = 3.0
LIMIT_WORDS = ("hit your limit", "session limit", "usage limit", "limit reached", "rate limit",
               "out of extra usage", "limit will reset", "resets at")

# config knobs the Mind may move by itself: dotted key -> (min, max, step). Everything else is judgement (Claude/owner).
KNOB_WHITELIST = {
    "short.toon_share": (0.0, 0.6, 0.1),
    "short.recycle_after_days": (3, 14, 1),
    "short.cooldown_days": (0, 3, 1),
}


# ----------------------------------------------------------------------------- small helpers
def now_dubai() -> datetime:
    return datetime.now(DUBAI)


def _read_json(p: Path, default):
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return default


def issue(area: str, severity: str, evidence: str, hypothesis: str, fix: str, safe: bool = False,
          action: dict | None = None, key: str | None = None) -> dict:
    slug = re.sub(r"[^a-z0-9]+", "-", (key or f"{area}-{hypothesis}").lower()).strip("-")[:48]
    d = {"id": f"{area}-{slug}" if not slug.startswith(area) else slug, "area": area, "severity": severity,
         "evidence": evidence, "root_cause_hypothesis": hypothesis, "proposed_fix": fix, "safe_to_autofix": safe}
    if action:
        d["action"] = action
    return d


# ----------------------------------------------------------------------------- pure functions (unit tested)
def parse_experiments(text: str, today: date) -> list[dict]:
    """Parse rocky/experiments.md into open experiments: id, started, check_date, due (check date reached)."""
    results = set(m.group(1).upper() for m in re.finditer(r"RESULT\s+([A-Za-z0-9][\w-]*)", text))
    out = []
    for line in text.splitlines():
        m = re.match(r"^(?:(\d{4}-\d{2}-\d{2})\s+)?((?:E|EXP-|FACTORY-|DSF-)[\w-]*)\b", line)
        if not m or "RESULT" in line.split("|")[0][:40] or re.match(r"^\d{4}-\d{2}-\d{2} RESULT", line):
            continue
        eid = m.group(2).upper()
        if "IMPLEMENTED" in line.upper()[:40]:
            continue
        sd = re.search(r"\b(\d{4}-\d{2}-\d{2})\b", line)
        start = date.fromisoformat(sd.group(1)) if sd else None
        check = None
        mc = re.search(r"[Cc]heck(?: date)?\s*[:=]?\s*(?:\w+\s+)?(\d{4}-)?(\d{2})-(\d{2})\b", line)
        if mc and start:
            try:
                yr = int(mc.group(1)[:4]) if mc.group(1) else start.year
                check = date(yr, int(mc.group(2)), int(mc.group(3)))
                if check < start:
                    check = date(yr + 1, int(mc.group(2)), int(mc.group(3)))
            except ValueError:
                check = None
        if check is None and start:
            mp = re.search(r"\+\s*(\d+)\s*(h|d)?\b", line)
            if mp:
                n = int(mp.group(1))
                check = start + timedelta(days=max(1, n // 24) if mp.group(2) == "h" else n)
        done = eid in results or bool(re.search(r"\|\s*(done|kept|undone|inconclusive)\b", line, re.I))
        if done:
            continue
        out.append({"id": eid, "started": start.isoformat() if start else None,
                    "check_date": check.isoformat() if check else None,
                    "due": bool(check and check <= today), "line": line[:160]})
    return out


def slot_stats(day: dict, now: datetime | None = None) -> dict:
    """Shorts planned/scheduled/missed/open from one state/days/<date>.json (all slots, or only past ones for missed)."""
    c = {"planned": 0, "scheduled": 0, "missed": 0, "open": 0, "long": 0, "long_scheduled": 0}
    for s in day.get("slots", []):
        st = s.get("status")
        if s.get("type") == "long":
            c["long"] += 1
            c["long_scheduled"] += st in ("scheduled", "published", "done")
            continue
        if s.get("type") != "short":
            continue
        c["planned"] += 1
        if st in ("scheduled", "published", "done"):
            c["scheduled"] += 1
        elif st == "missed":
            c["missed"] += 1
        else:
            c["open"] += 1
    return c


def revenue_line(rows: list[list[str]]) -> dict:
    """rows from rocky/metrics.csv (date, long_views_last7, long_rev_last7_inr, n_long, short_views_last20, n_short).
    Partial rows (a Studio read that saw <5 longs or <15 Shorts, e.g. 2026-12-20 561 views / Rs0 / 2 Shorts) are ignored:
    they made the alarm show -96 % that day and hid the real trend (2026-12-20 owner: 'flag low earnings yourself')."""
    data = [r for r in rows if r and re.match(r"\d{4}-", r[0]) and len(r) >= 6]
    if not data:
        return {}
    def num(r, i):
        try:
            return float(r[i])
        except ValueError:
            return 0.0
    good_l = [r for r in data if num(r, 3) >= 5 and num(r, 1) > 0 and num(r, 2) > 0]
    good_s = [r for r in data if num(r, 5) >= 15 and num(r, 4) > 0]
    if not good_l:
        return {}
    last = good_l[-1]
    rev_day = num(last, 2) / 7.0
    prev = good_l[-8] if len(good_l) >= 8 else good_l[0]
    peak_l = max(good_l, key=lambda r: num(r, 1))
    views, pviews = num(last, 1), num(prev, 1)
    out = {"date": last[0], "rev_per_day": round(rev_day), "target": TARGET_REV_DAY, "target2": TARGET_REV_DAY_2,
           "pct_of_target": round(100 * rev_day / TARGET_REV_DAY), "long_views_7": int(views),
           "long_views_change_pct": round(100 * (views - pviews) / pviews) if pviews else 0,
           "long_views_vs_peak_pct": round(100 * (views - num(peak_l, 1)) / num(peak_l, 1)) if num(peak_l, 1) else 0,
           "long_peak_date": peak_l[0], "short_views_20": 0, "short_views_change_pct": 0, "short_views_vs_peak_pct": 0}
    if good_s:
        sl = good_s[-1]
        sp = good_s[-8] if len(good_s) >= 8 else good_s[0]
        peak_s = max(good_s, key=lambda r: num(r, 4))
        sv, psv = num(sl, 4), num(sp, 4)
        out.update({"short_views_20": int(sv), "short_views_change_pct": round(100 * (sv - psv) / psv) if psv else 0,
                    "short_views_vs_peak_pct": round(100 * (sv - num(peak_s, 4)) / num(peak_s, 4)),
                    "short_peak_date": peak_s[0]})
    return out


def cookie_expiry_days(expiries_utc: list[int], now: float | None = None) -> float | None:
    """Chrome expires_utc (microseconds since 1601) -> days left of the LONGEST persistent cookie; None if none persistent."""
    now = time.time() if now is None else now
    ex = [(e / 1e6) - 11644473600 for e in expiries_utc if e and e > 0]
    return round((max(ex) - now) / 86400, 1) if ex else None


def channel_week_counts(queue: list[dict], now: datetime, days: int = 7) -> dict[str, int]:
    """Videos finished (queue state done) in the last N days per channel (distinct slugs, last log stamp)."""
    seen: dict[str, set] = {}
    for e in queue:
        if e.get("state") != "done" or not e.get("log"):
            continue
        try:
            t = datetime.strptime(e["log"][-1][:19], "%Y-%m-%d %H:%M:%S")
        except ValueError:
            continue
        if (now.replace(tzinfo=None) - t) <= timedelta(days=days):
            seen.setdefault(e["channel"], set()).add(e.get("slug"))
    return {k: len(v) for k, v in seen.items()}


def stalled_queue(queue: list[dict], now: datetime, hours: float = 3) -> list[str]:
    out = []
    for e in queue:
        if e.get("state") in ("done", "failed", "held", "superseded", "published"):
            continue
        try:
            t = datetime.strptime(e["log"][-1][:19], "%Y-%m-%d %H:%M:%S")
        except (ValueError, KeyError, IndexError):
            continue
        if (now.replace(tzinfo=None) - t) > timedelta(hours=hours):
            out.append(f"{e.get('channel')}/{e.get('slug')} state={e.get('state')} last log {e['log'][-1][:19]}")
    return out


def get_knob(text: str, dotted: str):
    sec, key = dotted.split(".", 1)
    insec = False
    for ln in text.splitlines():
        if re.match(r"^\S", ln) and not ln.startswith("#"):
            insec = ln.startswith(sec + ":")
            continue
        m = re.match(rf"^\s+{re.escape(key)}:\s*([^\s#]+)", ln)
        if insec and m:
            v = m.group(1)
            try:
                return float(v) if "." in v else int(v)
            except ValueError:
                return v
    return None


def set_knob(text: str, dotted: str, value) -> str:
    """Replace one scalar in a top-level section, keeping comments/layout. Raises KeyError if not found."""
    sec, key = dotted.split(".", 1)
    lines, insec, hit = text.split("\n"), False, False
    for i, ln in enumerate(lines):
        if re.match(r"^\S", ln) and not ln.startswith("#"):
            insec = ln.startswith(sec + ":")
            continue
        m = re.match(rf"^(\s+{re.escape(key)}:\s*)([^\s#]+)(.*)$", ln)
        if insec and m and not hit:
            lines[i] = f"{m.group(1)}{value}{m.group(3)}"
            hit = True
    if not hit:
        raise KeyError(dotted)
    return "\n".join(lines)


def clamp_step(dotted: str, cur, direction: int):
    lo, hi, step = KNOB_WHITELIST[dotted]
    new = min(hi, max(lo, cur + direction * step))
    return round(new, 2) if isinstance(step, float) else int(new)


# ----------------------------------------------------------------------------- local probes
_PROCS: list | None = None


def process_list(fresh: bool = False) -> list[tuple[str, str]]:
    """(name, commandline) of chrome/claude/ffmpeg/python processes. wmic first (9 s under load; PowerShell WMI took 45 s+),
    PowerShell as fallback. Cached for the rest of this run (scan + act share one listing)."""
    global _PROCS
    if _PROCS is not None and not fresh:
        return _PROCS
    out: list[tuple[str, str]] = []
    try:
        w = subprocess.run(["wmic", "process", "where",
                            "name='chrome.exe' or name='claude.exe' or name='ffmpeg.exe' or name='python.exe'",
                            "get", "name,commandline", "/format:csv"], capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=40, creationflags=NOWIN).stdout
        for l in w.splitlines():
            if "," in l and not l.startswith("Node,"):
                body = l.split(",", 1)[1]
                cmd, _, name = body.rpartition(",")
                if name.strip().lower().endswith(".exe"):
                    out.append((name.strip(), cmd))
    except Exception:  # noqa: BLE001
        pass
    if not out:
        ps = ("Get-CimInstance Win32_Process -Filter \"name='chrome.exe' or name='claude.exe' or name='ffmpeg.exe' or "
              "name='python.exe'\" | ForEach-Object { $_.Name + '|' + $_.CommandLine }")
        try:
            t = subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True, text=True,
                               encoding="utf-8", errors="replace", timeout=60, creationflags=NOWIN).stdout
            out = [tuple(l.split("|", 1)) for l in t.splitlines() if "|" in l]  # type: ignore[misc]
        except Exception:  # noqa: BLE001
            out = []
    _PROCS = out
    return out


def profile_held(procs, folder: str) -> bool:
    f = folder.lower().replace("/", "\\")
    return any(n.lower() == "chrome.exe" and f in c.lower().replace("/", "\\") for n, c in procs)


def probe_cookies(profile: Path, host_like: str, names: tuple[str, ...] | None = None) -> float | None:
    """Days of login left, from a COPY of the profile's cookie file (no browser started, nothing changed)."""
    db = profile / "Default" / "Network" / "Cookies"
    if not db.exists():
        return None
    tmp = Path(tempfile.gettempdir()) / f"mind_cookies_{os.getpid()}.db"
    try:
        shutil.copy2(db, tmp)
        con = sqlite3.connect(f"file:{tmp.as_posix()}?mode=ro", uri=True)
        q = "select expires_utc from cookies where host_key like ?"
        args: list = [host_like]
        if names:
            q += " and name in (%s)" % ",".join("?" * len(names))
            args += list(names)
        rows = [r[0] for r in con.execute(q, args)]
        con.close()
    finally:
        tmp.unlink(missing_ok=True)
    return cookie_expiry_days(rows) if rows else -999.0


# ----------------------------------------------------------------------------- scan
def scan() -> dict:
    t0 = time.time()
    now = now_dubai()
    today = now.date()
    issues: list[dict] = []
    facts: dict = {"time": now.isoformat(timespec="minutes")}

    def safe(name, fn):
        try:
            fn()
        except Exception as e:  # noqa: BLE001
            issues.append(issue("mind", "low", f"{name} probe crashed: {type(e).__name__}: {e}"[:200],
                                "probe bug or unreadable file", "fix rocky_mind probe", key=f"probe-{name}"))

    procs = process_list()
    facts["procs"] = {"chrome": sum(n.lower() == "chrome.exe" for n, _ in procs),
                      "ffmpeg": sum(n.lower() == "ffmpeg.exe" for n, _ in procs),
                      "claude": sum(n.lower() == "claude.exe" for n, _ in procs)}

    # (1) supply: story stock
    def stock():
        import yaml
        cur = _read_json(ROOT / "state" / "cursors.json", {})
        sys.path.insert(0, str(ROOT))
        from tools.story_stock_guard import _tag
        used = set(cur.get("stories_done", [])) | set(cur.get("stories_blocked", []))
        posted = set(cur.get("posted_units", []))
        ready, unready = [], []
        for p in sorted((ROOT / "assets" / "stories").glob("*.yaml")):
            d = yaml.safe_load(p.read_text(encoding="utf-8")) or {}
            if d.get("id") in used or _tag(f"story:{d.get('id')}") in posted:
                continue
            (ready if d.get("ready") else unready).append(d.get("id"))
        facts["stories_ready"], facts["stories_unready"] = len(ready), unready
        sup = cur.get("shorts_supply", {})
        facts["footage_days"] = sup.get("days")
        if len(ready) < MIN_STORIES:
            issues.append(issue("supply", "high" if len(ready) <= 1 else "medium",
                                f"{len(ready)} ready stories (need {MIN_STORIES}); unready live: {unready}",
                                "written stories not produced ahead (long videos are story-limited, ready_only=true)",
                                "write/ready 5 stories (topic = world-news/'first ever' per E7), gate each", False,
                                key="story-stock"))
        if sup.get("days") is not None and sup["days"] < 3:
            issues.append(issue("supply", "high", f"unused footage covers only {sup['days']} days ({sup.get('events')} events)",
                                "footage library exhausted", "recycle older footage (recycle_after_days down), more toons",
                                True, {"knob": "short.recycle_after_days", "dir": -1}, key="footage-low"))
    safe("stock", stock)

    # Shorts planned / scheduled / missed per day
    def shorts():
        per = {}
        for back in range(0, 3):
            d = today - timedelta(days=back)
            p = ROOT / "state" / "days" / f"{d.isoformat()}.json"
            if p.exists():
                per[d.isoformat()] = slot_stats(_read_json(p, {}))
        facts["days"] = per
        for k, c in per.items():
            if k != today.isoformat() and c["planned"] and c["missed"] / c["planned"] >= 0.3:
                issues.append(issue("shorts", "high", f"{k}: {c['missed']}/{c['planned']} Shorts missed, {c['scheduled']} scheduled",
                                    "autopilot runs missed slots (no footage, failing run, or laptop/runner down)",
                                    "raise animated (toon) share which needs no footage; check gh runs",
                                    True, {"knob": "short.toon_share", "dir": +1, "metric": "missed_per_day"},
                                    key=f"shorts-missed-{k}"))
        tc = per.get(today.isoformat())
        if tc and tc["long"] and not tc["long_scheduled"]:
            issues.append(issue("shorts", "high", f"today's long slot is not scheduled ({tc})",
                                "no ready story", "see story stock", False, key="long-slot-empty"))
    safe("shorts", shorts)

    # (2) health: autopilot runs
    def runs():
        out = subprocess.run(["gh", "run", "list", "--limit", "20", "--json", "workflowName,conclusion,status,createdAt"],
                             capture_output=True, text=True, encoding="utf-8", timeout=30, cwd=ROOT, creationflags=NOWIN)
        if out.returncode != 0:
            issues.append(issue("health", "high", f"gh run list failed: {out.stderr.strip()[:150]}",
                                "GitHub login expired or offline", "gh auth login (owner) / check network", False, key="gh-login"))
            return
        rr = json.loads(out.stdout or "[]")
        byw: dict[str, list] = {}
        for r in rr:
            byw.setdefault(r["workflowName"], []).append(r)
        facts["runs"] = {w: [x.get("conclusion") or x["status"] for x in v[:3]] for w, v in byw.items()}
        for w, v in byw.items():
            done = [x for x in v if x.get("conclusion")]
            if len(done) >= 3 and all(x["conclusion"] == "failure" for x in done[:3]):
                issues.append(issue("health", "high", f"workflow '{w}' failed its last 3 runs (latest {done[0]['createdAt']})",
                                    "code/secret/quota error in the workflow", f"gh run view --log-failed for '{w}'", False,
                                    key=f"run-fail-{w}"))
    safe("runs", runs)

    # stalled work
    def stalled():
        hb = ROOT / "work" / "heartbeat.txt"
        if hb.exists():
            age = (time.time() - hb.stat().st_mtime) / 3600
            facts["heartbeat_h"] = round(age, 1)
            if age > 1.5:
                issues.append(issue("health", "high" if age > 4 else "medium", f"heartbeat {age:.1f} h old",
                                    "Always-On loop stopped / laptop asleep or off", "run 'Start Everything.bat'", False, key="heartbeat"))
        q = _read_json(ROOT / "factory" / "queue.json", [])
        for s in stalled_queue(q, now):
            issues.append(issue("health", "medium", s, "render job stuck (no log line > 3 h)", "unblock/restart job", False,
                                key="stalled-" + s[:30]))
        lk = ROOT / "factory" / "queue.lock"
        if lk.exists() and (time.time() - lk.stat().st_mtime) > 4 * 3600 and not facts["procs"]["ffmpeg"]:
            issues.append(issue("health", "medium", f"factory/queue.lock {((time.time() - lk.stat().st_mtime) / 3600):.1f} h old, no ffmpeg running",
                                "stale lock blocks the factory queue", "remove stale lock after checking owner", False, key="stale-lock"))
        facts["queue"] = q
    safe("stalled", stalled)

    # logins (cookie files only; never starts or touches a browser, skipped when a browser holds the profile)
    def logins():
        spec = {"studio": (ROOT / "work" / "studio_profile", "%google.com", ("SAPISID", "__Secure-1PSID", "SID")),
                "fourthwall": (ROOT / "work" / "store_profile", "%fourthwall%", None)}
        res = {}
        for name, (prof, host, names) in spec.items():
            if profile_held(procs, prof.name):
                res[name] = "in use (skipped)"
                continue
            days = probe_cookies(prof, host, names)
            res[name] = "no profile" if days is None else (f"{days} d left" if days > -900 else "no login cookie")
            if days is not None and days < 3:
                issues.append(issue("health", "high", f"{name} login: {res[name]}",
                                    "session expired or about to", "owner re-login (Studio Sign In.bat / store sign-in)", False,
                                    key=f"login-{name}"))
        ig = _read_json(ROOT / "state" / "cursors.json", {}).get("ig_status", {})
        res["instagram"] = "ok" if ig.get("ok") else f"FAILED ({ig})"
        if not ig.get("ok"):
            issues.append(issue("health", "medium", f"Instagram status {ig}", "token expired (~90 d)", "re-run set_ig_token", False, key="login-ig"))
        facts["logins"] = res
    safe("logins", logins)

    # (3) performance / revenue
    def money():
        p = ROOT / "rocky" / "metrics.csv"
        rl = revenue_line(list(csv.reader(p.open(encoding="utf-8")))) if p.exists() else {}
        facts["revenue"] = rl
        try:                                    # channel-level truth (Studio 28 d, tools.channel_numbers) beats the 'last 7 longs' proxy
            lux = (_read_json(ROOT / "rocky" / "channel_stats.json", {}).get("channels", {}) or {}).get("luxurylane", {})
            if lux.get("revenue28") and lux.get("views28"):
                rl["channel_rev_per_day"] = round(lux["revenue28"] / 28)
                rl["channel_views_per_day"] = round(lux["views28"] / 28)
                rl["channel_pct_of_target"] = round(100 * rl["channel_rev_per_day"] / TARGET_REV_DAY)
        except Exception:  # noqa: BLE001
            pass
        if rl and rl["pct_of_target"] < 100:
            issues.append(issue("performance", "medium" if rl["pct_of_target"] >= 50 else "high",
                                (f"CHANNEL (Studio 28 d): Rs{rl['channel_rev_per_day']}/day = {rl['channel_pct_of_target']}% of target, {rl['channel_views_per_day']} views/day. " if rl.get("channel_rev_per_day") else "")
                                + f"Longs proxy Rs{rl['rev_per_day']}/day vs target Rs{rl['target']} ({rl['pct_of_target']}%); long views(7) {rl['long_views_7']} "
                                f"({rl['long_views_change_pct']:+d}% vs 7 reads ago, {rl['long_views_vs_peak_pct']:+d}% vs peak {rl.get('long_peak_date','')}), "
                                f"Shorts views(20) {rl['short_views_20']} ({rl['short_views_change_pct']:+d}%, {rl['short_views_vs_peak_pct']:+d}% vs peak {rl.get('short_peak_date','')})",
                                "revenue follows world-project/first-ever topics (E7); human/poet topics earn Rs57-132",
                                "bias next stories to world-hook topics; test titles", False, key="revenue-gap"))
        if rl and (rl["short_views_change_pct"] <= -30 or rl["long_views_change_pct"] <= -30):
            try:
                chg = subprocess.run(["git", "log", "--since=14 days ago", "--format=%h %ad %s", "--date=short", "--", "config.yaml"],
                                     cwd=ROOT, capture_output=True, text=True, timeout=30).stdout.strip().splitlines()[:8]
            except Exception:
                chg = []
            issues.append(issue("performance-drop", "high",
                                f"VIEWS FELL: Shorts(20) {rl['short_views_change_pct']:+d}%, long(7) {rl['long_views_change_pct']:+d}% vs 7 days ago",
                                "suspect the settings changed just before the fall: " + " | ".join(chg),
                                "DIAGNOSE NOW (per-type views, studio screenshot), undo the newest suspect change, log DECIDED/LEARN; "
                                "a round may NOT say 'nothing to fix' while this issue is open", False, key="views-drop"))
        if rl and (rl["short_views_change_pct"] <= -30 or rl["long_views_change_pct"] <= -30):
            try:
                chg = subprocess.run(["git", "log", "--since=14 days ago", "--format=%h %ad %s", "--date=short", "--", "config.yaml"],
                                     cwd=ROOT, capture_output=True, text=True, timeout=30).stdout.strip().splitlines()[:8]
            except Exception:
                chg = []
            issues.append(issue("performance-drop", "high",
                                f"VIEWS FELL: Shorts(20) {rl['short_views_change_pct']:+d}%, long(7) {rl['long_views_change_pct']:+d}% vs 7 days ago",
                                "suspect the settings changed just before the fall: " + " | ".join(chg),
                                "DIAGNOSE NOW (per-type views, studio screenshot), undo the newest suspect change, log DECIDED/LEARN; "
                                "a round may NOT say 'nothing to fix' while this issue is open", False, key="views-drop"))
    safe("money", money)

    # (4) experiments
    def exps():
        p = ROOT / "rocky" / "experiments.md"
        ex = parse_experiments(p.read_text(encoding="utf-8"), today) if p.exists() else []
        facts["experiments_open"] = len(ex)
        due = [e for e in ex if e["due"]]
        facts["experiments_due"] = [e["id"] for e in due]
        if due:
            issues.append(issue("experiments", "medium", "due for reading: " + ", ".join(f"{e['id']}({e['check_date']})" for e in due[:10]),
                                "results not read yet", "read via tools.daily_metrics/studio_tool, log RESULT+LEARN, keep/undo", False,
                                key="experiments-due"))
    safe("exps", exps)

    # (6) 17 channels vs 2/week
    def channels():
        reg = _read_json(ROOT / "factory" / "registry.json", [])
        counts = channel_week_counts(facts.get("queue", []), now)
        up = {}
        for p in (ROOT / "factory" / "upload_ok").glob("*.txt"):
            up[p.stem] = datetime.fromtimestamp(p.stat().st_mtime).date().isoformat()
        lux_week = 0
        for back in range(7):
            p = ROOT / "state" / "days" / f"{(today - timedelta(days=back)).isoformat()}.json"
            if p.exists():
                lux_week += slot_stats(_read_json(p, {}))["long_scheduled"]
        table = {}
        for r in reg:
            k = r["key"]
            n = lux_week if k == "luxurylane" else counts.get(k, 0)
            table[k] = {"name": r["name"], "videos_7d": n, "uploaded_marker": up.get(k)}
        facts["channels"] = table
        low = [f"{v['name']}={v['videos_7d']}" for v in table.values() if v["videos_7d"] < CHANNEL_TARGET_WEEK]
        if low:
            issues.append(issue("channels", "medium" if len(low) < 8 else "high",
                                f"{len(low)}/{len(table)} channels below {CHANNEL_TARGET_WEEK} finished videos/week: " + ", ".join(low),
                                "factory output limited by footage/QA (Codex lane); unpublished until owner/QA yes",
                                "Codex claim list in rocky/TEAM.md; stock requests", False, key="channels-2pw"))
    safe("channels", channels)

    facts.pop("queue", None)
    facts["seconds"] = round(time.time() - t0, 1)
    order = {"high": 0, "medium": 1, "low": 2}
    issues.sort(key=lambda i: order[i["severity"]])
    MIND.mkdir(parents=True, exist_ok=True)
    (MIND / "issues.json").write_text(json.dumps({"scanned": facts["time"], "issues": issues}, indent=1, ensure_ascii=False), encoding="utf-8")
    (MIND / f"scan-{now.strftime('%Y-%m-%d-%H%M')}.md").write_text(render_md(facts, issues), encoding="utf-8")
    st = _read_json(MIND / "state.json", {})
    st["last_scan"] = now.isoformat()
    (MIND / "state.json").write_text(json.dumps(st, indent=1), encoding="utf-8")
    return {"facts": facts, "issues": issues}


def render_md(facts: dict, issues: list[dict]) -> str:
    L = [f"# Mind scan {facts['time']} ({facts['seconds']} s)", ""]
    rv = facts.get("revenue") or {}
    if rv:
        L.append(f"Revenue ~Rs{rv['rev_per_day']}/day ({rv['pct_of_target']}% of Rs{rv['target']}); long views(7) {rv['long_views_7']}, Shorts(20) {rv['short_views_20']}")
    L.append(f"Stories ready {facts.get('stories_ready')}, footage days {facts.get('footage_days')}, heartbeat {facts.get('heartbeat_h')} h, "
             f"logins {facts.get('logins')}, runs {facts.get('runs')}, procs {facts.get('procs')}")
    L.append(f"Days {facts.get('days')}")
    L += ["", "## Channels (finished videos in 7 d, target 2)"]
    for k, v in (facts.get("channels") or {}).items():
        L.append(f"- {v['name']}: {v['videos_7d']}" + ("" if v["videos_7d"] >= CHANNEL_TARGET_WEEK else "  LOW"))
    L += ["", "## Issues"]
    for i in issues:
        L.append(f"- [{i['severity']}] {i['id']} ({'auto' if i['safe_to_autofix'] else 'judgement'}): {i['evidence']}\n  cause: {i['root_cause_hypothesis']}\n  fix: {i['proposed_fix']}")
    return "\n".join(L) + "\n"


# ----------------------------------------------------------------------------- act
def log_decision(rec: dict) -> None:
    MIND.mkdir(parents=True, exist_ok=True)
    with (MIND / "decisions.jsonl").open("a", encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")


def read_decisions() -> list[dict]:
    p = MIND / "decisions.jsonl"
    return [json.loads(l) for l in p.read_text(encoding="utf-8").splitlines() if l.strip()] if p.exists() else []


def write_decisions(recs: list[dict]) -> None:
    (MIND / "decisions.jsonl").write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in recs), encoding="utf-8")


def missed_per_day(today: date, n: int = 2) -> float | None:
    vals = []
    for back in range(1, n + 1):
        p = ROOT / "state" / "days" / f"{(today - timedelta(days=back)).isoformat()}.json"
        if p.exists():
            vals.append(slot_stats(_read_json(p, {}))["missed"])
    return sum(vals) / len(vals) if vals else None


def git(*a, timeout=120):
    return subprocess.run(["git", *a], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace",
                          timeout=timeout, creationflags=NOWIN)


def apply_knob(iss: dict, today: date) -> dict | None:
    a = iss["action"]
    knob = a["knob"]
    if knob not in KNOB_WHITELIST:
        return None
    cfg = ROOT / "config.yaml"
    text = cfg.read_text(encoding="utf-8")
    cur = get_knob(text, knob)
    if cur is None:
        return None
    new = clamp_step(knob, cur, a["dir"])
    if new == cur:
        return None
    if any(d["knob"] == knob and d["status"] == "open" for d in read_decisions() if d.get("knob")):
        return None                                              # one open change per knob; wait for its reading
    dirty = git("diff", "--quiet", "HEAD", "--", "config.yaml").returncode != 0
    cfg.write_text(set_knob(text, knob, new), encoding="utf-8")
    rec = {"ts": now_dubai().isoformat(timespec="minutes"), "id": iss["id"], "knob": knob, "old": cur, "new": new,
           "WHY": iss["evidence"] + " | " + iss["root_cause_hypothesis"],
           "EXPECTED": "missed Shorts per day fall" if a.get("metric") == "missed_per_day" else "supply days rise",
           "CHECK_DATE": (today + timedelta(days=2)).isoformat(), "metric": a.get("metric"),
           "baseline": missed_per_day(today) if a.get("metric") == "missed_per_day" else None,
           "revert": f"set {knob} back to {cur} in config.yaml", "status": "open", "pushed": False}
    if not dirty:                                               # config had no other uncommitted edits: ship only this change
        py = ROOT / ".venv" / "Scripts" / "python.exe"
        t = subprocess.run([str(py if py.exists() else sys.executable), "-m", "pytest", "-q", "-x"], cwd=ROOT,
                           capture_output=True, text=True, timeout=900, creationflags=NOWIN)
        if t.returncode == 0:
            git("add", "config.yaml")
            if git("commit", "-m", f"Mind: {knob} {cur}->{new} ({iss['id']})\n\nCo-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>", "--", "config.yaml").returncode == 0:
                git("pull", "--rebase", timeout=300)
                rec["pushed"] = git("push", timeout=300).returncode == 0
        else:
            rec["note"] = "pytest failed, change kept local only"
    else:
        rec["note"] = "config.yaml has other uncommitted edits: applied locally only, not pushed"
    log_decision(rec)
    return rec


def review_decisions(today: date) -> list[dict]:
    """At CHECK_DATE: keep if the metric improved, else undo; LEARN line to rocky/progress.md."""
    recs, changed, results = read_decisions(), False, []
    for r in recs:
        if r.get("status") != "open" or r.get("CHECK_DATE", "9") > today.isoformat():
            continue
        cur = missed_per_day(today) if r.get("metric") == "missed_per_day" else None
        base = r.get("baseline")
        if cur is None or base is None:
            verdict = "kept (no metric to compare)"
        elif cur < base:
            verdict = f"KEEP (missed/day {base} -> {cur})"
        else:
            verdict = f"UNDO (missed/day {base} -> {cur})"
            try:
                cfg = ROOT / "config.yaml"
                cfg.write_text(set_knob(cfg.read_text(encoding="utf-8"), r["knob"], r["old"]), encoding="utf-8")
            except Exception as e:  # noqa: BLE001
                verdict += f" revert failed: {e}"
        r["status"], r["result"] = "reviewed", verdict
        changed = True
        line = f"- {today.isoformat()} LEARN (Mind) {r['knob']} {r['old']}->{r['new']}: {verdict}. WHY was: {r['WHY'][:120]}"
        with (ROOT / "rocky" / "progress.md").open("a", encoding="utf-8") as f:
            f.write("\n" + line + "\n")
        results.append(r)
    if changed:
        write_decisions(recs)
    return results


def claude_budget_ok(st: dict, procs) -> tuple[bool, str]:
    now = now_dubai()
    if st.get("claude_blocked_until") and now.isoformat() < st["claude_blocked_until"]:
        return False, f"limit reached, waiting until {st['claude_blocked_until']}"
    if st.get("last_claude") and (now - datetime.fromisoformat(st["last_claude"])) < timedelta(hours=CLAUDE_GAP_H):
        return False, "last Claude call < 3 h ago"
    if any(n.lower() == "claude.exe" for n, _ in procs):
        return False, "another Claude process is running (keepbusy/telegram/chat)"
    if not CLAUDE.exists():
        return False, "claude.exe missing"
    return True, ""


def act(scan_result: dict | None = None, use_claude: bool = True) -> dict:
    today = now_dubai().date()
    res = scan_result or {"issues": _read_json(MIND / "issues.json", {}).get("issues", [])}
    applied, tasks = [], []
    reviewed = review_decisions(today)
    for iss in res["issues"]:
        if iss.get("safe_to_autofix") and iss.get("action", {}).get("knob"):
            rec = apply_knob(iss, today)
            if rec:
                applied.append(rec)
    judgement = [i for i in res["issues"] if not i.get("safe_to_autofix") and i["severity"] in ("high", "medium")
                 and i["area"] in ("supply", "performance", "experiments", "shorts", "channels")]
    (MIND / "tasks").mkdir(parents=True, exist_ok=True)
    called = None
    st = _read_json(MIND / "state.json", {})
    for iss in judgement[:3]:
        p = MIND / "tasks" / f"{iss['id']}.md"
        if not p.exists() or (time.time() - p.stat().st_mtime) > 24 * 3600:
            p.write_text(f"# {iss['id']} ({iss['severity']})\nEvidence: {iss['evidence']}\nCause: {iss['root_cause_hypothesis']}\n"
                         f"Fix: {iss['proposed_fix']}\nDo it, then append DECISION/WHY/EXPECTED/CHECK-DATE to rocky/progress.md "
                         "(rule 60). Commit tools/ tests/ only.\n", encoding="utf-8")
            tasks.append(p.name)
    if use_claude and judgement and tasks:
        ok, why = claude_budget_ok(st, process_list())
        if ok:
            top = MIND / "tasks" / tasks[0]
            prompt = (f"Rocky Mind task: read {top.relative_to(ROOT).as_posix()} and rocky/ROCKY.md rules 60-61, fix this one issue "
                      "now (reversible, quality never lowered), log DECISION/WHY/EXPECTED/CHECK-DATE in rocky/progress.md. Keep it short.")
            env = {k: v for k, v in os.environ.items() if k not in ("CLAUDECODE", "CLAUDE_CODE_ENTRYPOINT")}
            try:
                p = subprocess.run([str(CLAUDE), "-p", prompt, "--permission-mode", "auto", "--allowedTools",
                                    "Bash", "PowerShell", "Read", "Write", "Edit", "Glob", "Grep", "WebSearch"],
                                   capture_output=True, text=True, encoding="utf-8", errors="replace", cwd=ROOT, env=env,
                                   timeout=40 * 60, creationflags=NOWIN)
                out = (p.stdout or "") + (p.stderr or "")
                st["last_claude"] = now_dubai().isoformat()
                if any(w in out.lower() for w in LIMIT_WORDS):
                    st["claude_blocked_until"] = (now_dubai() + timedelta(hours=2)).isoformat()
                called = {"task": tasks[0], "rc": p.returncode}
            except Exception as e:  # noqa: BLE001
                called = {"task": tasks[0], "error": str(e)[:100]}
            (MIND / "state.json").write_text(json.dumps(st, indent=1), encoding="utf-8")
        else:
            called = {"skipped": why}
    return {"applied": applied, "reviewed": reviewed, "tasks": tasks, "claude": called}


# ----------------------------------------------------------------------------- report
def build_report(now: datetime) -> str:
    iss = _read_json(MIND / "issues.json", {})
    sc = sorted(MIND.glob("scan-*.md"))
    L = [f"Rocky Mind {now.strftime('%d %b %H:%M')} Dubai"]
    rl = revenue_line(list(csv.reader((ROOT / "rocky" / "metrics.csv").open(encoding="utf-8")))) if (ROOT / "rocky" / "metrics.csv").exists() else {}
    if rl:
        L.append(f"Luxury: Rs{rl['rev_per_day']}/day ({rl['pct_of_target']}% of Rs{rl['target']}), long views(7) {rl['long_views_7']} ({rl['long_views_change_pct']:+d}%), Shorts views(20) {rl['short_views_20']} ({rl['short_views_change_pct']:+d}%)")
    ydt = (now.date() - timedelta(days=1)).isoformat()
    p = ROOT / "state" / "days" / f"{ydt}.json"
    if p.exists():
        c = slot_stats(_read_json(p, {}))
        L.append(f"Shorts yesterday: {c['scheduled']}/{c['planned']} scheduled, {c['missed']} missed; long scheduled {c['long_scheduled']}/{c['long']}")
    if sc:
        txt = sc[-1].read_text(encoding="utf-8")
        ch = re.findall(r"^- (.+?): (\d+)( +LOW)?$", txt.split("## Channels")[-1].split("## Issues")[0], re.M)
        if ch:
            L.append("Channels (videos/7d, target 2): " + ", ".join(f"{n} {c}" for n, c, _ in ch))
    decs = [d for d in read_decisions() if d["ts"][:10] >= ydt]
    for d in decs:
        L.append(f"DECIDED {d['knob']} {d['old']}->{d['new']} | WHY {d['WHY'][:140]} | EXPECTED {d['EXPECTED']} | CHECK {d['CHECK_DATE']}")
    for d in read_decisions():
        if d.get("status") == "reviewed" and d.get("CHECK_DATE", "") >= ydt:
            L.append(f"RESULT {d['knob']}: {d.get('result')}")
    for i in (iss.get("issues") or [])[:5]:
        L.append(f"ISSUE [{i['severity']}] {i['area']}: {i['evidence'][:170]}")
    return "\n".join(L)


def send_telegram(text: str) -> bool:
    import requests
    tok = (ROOT / "rocky" / "telegram_token.txt").read_text(encoding="utf-8").strip()
    chat = _read_json(ROOT / "rocky" / "telegram_owner.json", {}).get("id")
    if not tok or not chat:
        return False
    r = requests.post(f"https://api.telegram.org/bot{tok}/sendMessage", data={"chat_id": chat, "text": text[:3900]}, timeout=30)
    return r.ok


def report(force: bool = False, dry: bool = False) -> str | None:
    now = now_dubai()
    st = _read_json(MIND / "state.json", {})
    if not force and (now.hour < 8 or st.get("last_report") == now.date().isoformat()):
        return None
    text = build_report(now)
    if dry:
        return text
    if send_telegram(text):
        st["last_report"] = now.date().isoformat()
        (MIND / "state.json").write_text(json.dumps(st, indent=1), encoding="utf-8")
    return text


# ----------------------------------------------------------------------------- tick (Always-On hook)
def tick() -> int:
    MIND.mkdir(parents=True, exist_ok=True)
    lock = MIND / "mind.lock"
    if lock.exists() and time.time() - lock.stat().st_mtime < 50 * 60:
        return 0                                                  # another tick still working (claude call can take long)
    lock.write_text(str(os.getpid()))
    try:
        st = _read_json(MIND / "state.json", {})
        last = datetime.fromisoformat(st["last_scan"]) if st.get("last_scan") else None
        if last is None or (now_dubai() - last) >= timedelta(hours=SCAN_EVERY_H):
            r = scan()
            a = act(r)
            print("mind:", len(r["issues"]), "issues;", len(a["applied"]), "applied;", a["claude"])
        if report():
            print("mind: morning report sent")
    finally:
        lock.unlink(missing_ok=True)
    return 0


def main(argv: list[str]) -> int:
    cmd = argv[0] if argv else "scan"
    if cmd == "scan":
        r = scan()
        print(render_md(r["facts"], r["issues"]))
    elif cmd == "act":
        print(json.dumps(act(use_claude="--no-claude" not in argv), indent=1, ensure_ascii=False, default=str))
    elif cmd == "report":
        print(report(force="--force" in argv, dry="--dry" in argv))
    elif cmd == "tick":
        return tick()
    else:
        print(__doc__)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
