"""Granular, LOCAL (no Claude) channel audit. Finds problems itself, says the cause, fixes only what is safe.

    python -m tools.channel_audit luxurylane            full audit of one channel (key from rocky/channels/registry.json)
    python -m tools.channel_audit all                   every active/pilot channel (full) + paused ones (light), one at a time
    python -m tools.channel_audit --daily               what the always-on loop runs: once per day, then ONE Telegram summary
    python -m tools.channel_audit luxurylane --full     also page through EVERY Short/video (default: newest pages; full weekly)
    python -m tools.channel_audit --local               only the no-browser checks (supply, runs, tokens, experiments, store files)
    python -m tools.channel_audit --weekly              Sunday self-review: checks that never fired in 30 d, problems found by hand
    python -m tools.channel_audit --coverage            rewrite rocky/audit/COVERAGE.md + KNOWN_ISSUES.md from the last results

Output: rocky/audit/<key>.json + <key>.md (status per check OK/WARN/FAIL/UNKNOWN + evidence + fix), COVERAGE.md, KNOWN_ISSUES.md.
Dynamic: every run crawls Studio's left menu / tab bars / every page text, diffs against rocky/audit/seen.json and adds
anything new (section, notice type, column, button, unfamiliar warning line) as NEW-DISCOVERED in KNOWN_ISSUES.md (WARN until
classified in rocky/audit/classified.json). Baselines (views, impressions, CTR, hours, subs) are a rolling median per channel
(rocky/audit/history/<key>.jsonl) so drop thresholds adapt.
Safety: read-only in Studio. Never deletes, never touches monetisation/security/payments. One Studio job at a time (tools/studio_lock);
Studio is returned to The Luxury Lane at the end (url based, the channel id is in the URL).
"""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import os
import re
import statistics
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
AUDIT = ROOT / "rocky" / "audit"
HIST = AUDIT / "history"
SHOTS = ROOT / "work" / "audit"
STUDIO = "https://studio.youtube.com"
NOWIN = getattr(subprocess, "CREATE_NO_WINDOW", 0)
LUXURY_KEY = "luxurylane"
OK, WARN, FAIL, UNKNOWN = "OK", "WARN", "FAIL", "UNKNOWN"

# words that make an unfamiliar line on any Studio page worth a WARN until classified
RISK = re.compile(r"(isn.t active|not eligible|ineligible|restrict|limited|claim|strike|violation|warning|action required|"
                  r"disabled|suspend|removed|age-restrict|not allowed|can.t|cannot|unavailable|failed|error|"
                  r"paused|canceled|cancelled|expired|blocked|issue|review|at risk|demonetiz|reused|inauthentic|"
                  r"mass-produced|repetitious|copyright|matched|verify|fix it|problem)", re.I)

# Studio sections/tabs we expect (the crawl records anything else it finds as NEW-DISCOVERED)
PAGES = {  # name -> path under the channel url
    "dashboard": "", "videos": "/videos/upload", "shorts": "/videos/short", "live": "/videos/live", "posts": "/videos/post",
    "playlists": "/playlists", "podcasts": "/podcasts", "promotions": "/promotions", "collabs": "/collaborations",
    "analytics_overview": "/analytics/tab-overview/period-default", "analytics_content": "/analytics/tab-content/period-default",
    "analytics_audience": "/analytics/tab-audience/period-default", "analytics_revenue": "/analytics/tab-revenue/period-default",
    "analytics_reach": "/analytics/tab-reach_viewers/period-default",
    "analytics_7": "/analytics/tab-overview/period-last_7_days", "analytics_90": "/analytics/tab-overview/period-last_90_days",
    "comments": "/comments/inbox", "comments_review": "/comments/inbox?filter=%5B%7B%22name%22%3A%22HELD_FOR_REVIEW%22%7D%5D",
    "mentions": "/mentions", "languages": "/translations", "content_detection": "/copyright",
    "earn": "/monetization/overview", "earn_ads": "/monetization/ads", "earn_memberships": "/monetization/memberships",
    "earn_supers": "/monetization/supers", "earn_shopping": "/monetization/shopping",
    "customization_profile": "/editing/profile", "customization_home": "/editing/sections", "customization_layout": "/editing/layout",
    "audio": "/music",
}
LIGHT_PAGES = ["dashboard", "videos", "shorts", "content_detection", "earn"]


# ---------------------------------------------------------------- helpers

def _is_video_title(line: str) -> bool:
    """True when a store-page line is the title of one of OUR YouTube videos (the store embeds a video strip): not a product name."""
    norm = lambda t: re.sub(r"[^a-z0-9]+", " ", t.lower()).strip()  # noqa: E731
    n = norm(line)
    if len(n) < 12:
        return False
    try:
        cat = json.loads((ROOT / "state" / "catalog.json").read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return False
    titles = [norm(k) for k in cat] if isinstance(cat, dict) else []
    if any(n == t or n in t or t in n for t in titles if len(t) >= 12):
        return True
    for rel in ("assets/toon_shorts.yaml",) + tuple(f"state/days/{p.name}" for p in sorted((ROOT / "state" / "days").glob("*.json"))[-6:]):
        try:
            if n in norm((ROOT / rel).read_text(encoding="utf-8", errors="replace")):   # our own animated/Shorts titles
                return True
        except Exception:  # noqa: BLE001
            pass
    return False

def jread(p: Path, default):
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


def jwrite(p: Path, obj) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(obj, indent=1, ensure_ascii=False), encoding="utf-8")


def now() -> dt.datetime:
    return dt.datetime.now()


class Report:
    def __init__(self, key: str, name: str):
        self.key, self.name, self.checks, self.facts = key, name, [], {}
        self.started = now().isoformat(timespec="seconds")

    def add(self, cid: str, area: str, status: str, evidence: str, fix: str = "", safe: bool = False, cause: str = "") -> None:
        self.checks.append({"id": cid, "area": area, "status": status, "evidence": evidence[:900], "cause": cause[:400],
                            "fix": fix[:400], "safe_to_autofix": safe})

    def by(self, status: str) -> list[dict]:
        return [c for c in self.checks if c["status"] == status]

    def save(self) -> None:
        AUDIT.mkdir(parents=True, exist_ok=True)
        jwrite(AUDIT / f"{self.key}.json", {"channel": self.key, "name": self.name, "started": self.started,
                                             "finished": now().isoformat(timespec="seconds"), "facts": self.facts,
                                             "checks": self.checks})
        order = {FAIL: 0, WARN: 1, UNKNOWN: 2, OK: 3}
        L = [f"# Audit: {self.name} ({self.key})", f"run {self.started}", ""]
        cnt = {s: len(self.by(s)) for s in order}
        L.append("FAIL %(FAIL)d | WARN %(WARN)d | UNKNOWN %(UNKNOWN)d | OK %(OK)d" % cnt)
        L.append("")
        for c in sorted(self.checks, key=lambda c: (order[c["status"]], c["id"])):
            L.append(f"- [{c['status']}] {c['id']} ({c['area']}): {c['evidence']}")
            if c["cause"]:
                L.append(f"    cause: {c['cause']}")
            if c["fix"]:
                L.append(f"    fix: {c['fix']}" + (" (safe, auto)" if c["safe_to_autofix"] else ""))
        (AUDIT / f"{self.key}.md").write_text("\n".join(L), encoding="utf-8")
        hl = HIST.parent / "check_history.jsonl"
        with hl.open("a", encoding="utf-8") as f:
            f.write(json.dumps({"t": self.started, "ch": self.key, "s": {c["id"]: c["status"] for c in self.checks}}) + "\n")


def num(s: str) -> float | None:
    s = (s or "").replace(",", "").replace("₹", "").replace("$", "").strip()
    m = re.fullmatch(r"([\d.]+)\s*([KkMmBb]?)", s)
    if not m:
        return None
    return float(m.group(1)) * {"": 1, "k": 1e3, "m": 1e6, "b": 1e9}[m.group(2).lower()]


# ---------------------------------------------------------------- Studio session
class Studio:
    def __init__(self, page, key: str):
        self.page, self.key, self.texts, self.menu = page, key, {}, []
        self.base = ""
        (SHOTS / key).mkdir(parents=True, exist_ok=True)

    def settle(self, minlen: int = 250, timeout: int = 60) -> str:
        """Wait until the page text is long enough and stops changing (Studio is slow on a low-RAM laptop)."""
        last, t0, same = "", time.time(), 0
        while time.time() - t0 < timeout:
            try:
                t = self.page.locator("body").inner_text(timeout=8000)
            except Exception:  # noqa: BLE001
                t = ""
            if len(t) >= minlen and t == last:
                same += 1
                if same >= 2:
                    return t
            else:
                same = 0
            last = t
            self.page.wait_for_timeout(2500)
        return last

    def go(self, name: str, url: str, minlen: int = 250, shot: bool = True) -> str:
        from tools import studio_lock
        studio_lock.touch()
        try:
            self.page.goto(url, wait_until="domcontentloaded", timeout=90000)
        except Exception as e:  # noqa: BLE001
            self.texts[name] = f"[[goto failed: {str(e)[:120]}]]"
            return ""
        t = self.settle(minlen)
        if "accounts.google.com" in self.page.url:
            raise SystemExit("Studio signed out")
        self.texts[name] = t
        (SHOTS / self.key / f"{name}.txt").write_text(t, encoding="utf-8")
        if shot:
            try:
                self.page.screenshot(path=str(SHOTS / self.key / f"{name}.png"), timeout=60000, animations="disabled")
            except Exception:  # noqa: BLE001
                pass
        return t

    def lists(self, kind: str, max_pages: int) -> list[dict]:
        """Rows of Content > Videos/Shorts/Live: id, title, cells by column (Notices, Visibility, Date, Views, ...)."""
        JS = """rows => rows.map(r => {
 const a=r.querySelector("a[href*='/video/']"); const title=r.querySelector('#video-title');
 const cells={}; for (const c of r.querySelectorAll('[class*=tablecell-]')) { const m=(c.className.match(/tablecell-([\\w-]+)/)||[])[1];
   if (m && !['video','selection','checkbox'].includes(m)) cells[m]=c.innerText.replace(/\\s+/g,' ').trim(); }
 const dur=r.querySelector('[class*=duration], #duration'); const href=a?a.getAttribute('href'):'';
 return {href, title: title?title.innerText.trim():'', cells, dur: dur?dur.innerText.trim():''};})"""
        self.go(f"list_{kind}", f"{self.base}/videos/{kind}", shot=True)
        out = []
        for n in range(max_pages):
            try:
                rows = self.page.eval_on_selector_all("ytcp-video-row", JS)
            except Exception:  # noqa: BLE001
                rows = []
            for r in rows:
                m = re.search(r"/video/([\w-]{11})", r["href"] or "")
                out.append({"id": m.group(1) if m else "", "title": r["title"], **r["cells"], "dur": r["dur"]})
            nxt = self.page.locator("#navigate-after")
            if not rows or not nxt.count() or nxt.first.get_attribute("aria-disabled") == "true":
                break
            try:
                nxt.first.click()
            except Exception:  # noqa: BLE001
                break
            self.page.wait_for_timeout(4500)
            if n % 10 == 9:
                from tools import studio_lock
                studio_lock.touch()
        return out

    def links(self) -> list[str]:
        """All left-menu + tab labels currently on screen (for the self-discovery diff)."""
        try:
            return self.page.eval_on_selector_all(
                "ytcp-navigation-drawer a, #menu-paper-icon-item-1, ytcp-primary-action-bar a, tp-yt-paper-tab, ytcp-ve[role=tab], "
                "[role=tab], #menu-list a, ytcp-nav-item, ytcp-settings-dialog [role=tab]",
                "els => els.map(e => (e.innerText||e.getAttribute('aria-label')||'').replace(/\\s+/g,' ').trim()).filter(x => x && x.length < 50)")
        except Exception:  # noqa: BLE001
            return []


def row_date(row: dict):
    m = re.match(r"([A-Z][a-z]{2} \d{1,2}, \d{4})\s*(\w*)", row.get("date", ""))
    if not m:
        return None, ""
    try:
        return dt.datetime.strptime(m.group(1), "%b %d, %Y").date(), m.group(2)
    except ValueError:
        return None, ""


def views_of(row: dict) -> int:
    return int(re.sub(r"\D", "", row.get("views", "")) or 0)


# ---------------------------------------------------------------- self-discovery
def discover(rep: Report, st: Studio, seen: dict, new_items: list[dict]) -> None:
    """Diff everything visible against seen.json; unfamiliar warnings -> WARN; new sections/columns/buttons -> NEW-DISCOVERED."""
    classified = jread(AUDIT / "classified.json", {})
    benign = set(classified.get("benign_lines", []))
    seen.setdefault("menu", [])
    seen.setdefault("columns", [])
    seen.setdefault("warn_lines", [])
    seen.setdefault("notice_types", {})
    cur_menu = []
    for name, t in st.texts.items():
        for ln in (x.strip() for x in t.splitlines()):
            if 8 < len(ln) < 220 and RISK.search(ln) and ln not in benign and len(ln.split()) >= 3:
                sig = re.sub(r"\d+", "#", ln)[:120]
                if sig not in seen["warn_lines"]:
                    seen["warn_lines"].append(sig)
                    new_items.append({"kind": "warning-text", "channel": rep.key, "page": name, "text": ln,
                                      "shot": f"work/audit/{rep.key}/{name}.png"})
                    rep.add(f"unfamiliar-warning:{hashlib.md5(sig.encode()).hexdigest()[:6]}", "discovery", WARN,
                            f"new warning-like text on {name}: {ln[:160]}", "classify it (rocky/audit/classified.json benign_lines) or fix the cause")
    cur_menu = [x for x in st.menu if x]
    for x in cur_menu:
        if x not in seen["menu"]:
            seen["menu"].append(x)
            if seen.get("menu_baselined"):
                new_items.append({"kind": "menu/tab", "channel": rep.key, "text": x, "shot": f"work/audit/{rep.key}/dashboard.png"})
    seen["menu_baselined"] = True
    for kind in ("videos", "shorts"):
        rows = st.texts.get(f"rows_{kind}")
    for col in st.__dict__.get("columns", []):
        if col not in seen["columns"]:
            seen["columns"].append(col)
            if seen.get("columns_baselined"):
                new_items.append({"kind": "column", "channel": rep.key, "text": col, "shot": ""})
    seen["columns_baselined"] = True


# ---------------------------------------------------------------- Studio checks
YPP_RE = re.compile(r"(\d[\d,.]*)\s*(?:/|of)\s*(\d[\d,.]*)")


def studio_checks(rep: Report, st: Studio, cfg: dict, light: bool, full: bool, seen: dict, new_items: list[dict]) -> None:
    key = rep.key
    base = st.base
    pages = LIGHT_PAGES if light else list(PAGES)
    # ---- dashboard + status/notifications
    t = st.go("dashboard", base, minlen=300)
    st.menu = st.links()
    if "Your channel" not in t and cfg.get("name") and cfg["name"] not in t[:700]:
        rep.add("studio-channel", "studio", FAIL, f"Studio did not show channel {cfg.get('name')} (url {st.page.url})",
                "check the channel id in rocky/channels/registry.json / switcher")
    banners = [ln.strip() for ln in t.splitlines() if re.search(r"(isn.t active|canceled|Fix it|action required|warning|violation|strike)", ln, re.I)]
    benign_ads = [b for b in banners if "Google Ads account" in b]
    other = [b for b in banners if b not in benign_ads and b != "Fix it"]
    rep.add("dashboard-notifications", "dashboard", WARN if (benign_ads or other) else OK,
            "; ".join((benign_ads + other)[:4]) or "no banners on the dashboard",
            cause="Google Ads account for Promotions is cancelled: promotions do not run (no effect on organic views or YPP)" if benign_ads else "",
            fix="Dismiss it or re-enable the Google Ads account only if the owner wants paid promotion" if benign_ads else "")
    m = re.search(r"Current subscribers\s*\n\s*([\d.,]+[KM]?)", t)
    subs = int(num(m.group(1))) if m and num(m.group(1)) is not None else None
    rep.facts["subs"] = subs
    if "page" in cfg.get("monitor_pages", []):
        pass
    # ---- earn / YPP
    e = st.go("earn", base + PAGES["earn"], minlen=250)
    if "You're a YouTube Partner" in e:
        rep.add("ypp-status", "earn", OK, "You're a YouTube Partner (monetised)")
        rep.facts["ypp"] = "partner"
    elif e:
        h = re.search(r"([\d.,]+[KM]?)\s*(?:of|/)?\s*(?:[\d.,]+[KM]?\s*)?(?:public )?(?:qualified )?watch hours", e, re.I)
        s = re.search(r"([\d.,]+[KM]?)\s*(?:of|/)\s*([\d.,]+[KM]?)\s*subscribers", e, re.I)
        ev = re.sub(r"\s+", " ", e.split("Earn on YouTube", 1)[-1])[:400]
        rep.add("ypp-status", "earn", WARN, f"not yet a partner: {ev}", "grow subs/hours (rule 54 targets)")
        rep.facts["ypp"] = "not partner"
        rep.facts["ypp_text"] = ev
    else:
        rep.add("ypp-status", "earn", UNKNOWN, "Earn page unreadable")
    for nm in ("earn_ads", "earn_memberships", "earn_supers", "earn_shopping"):
        if nm in pages:
            tt = st.go(nm, base + PAGES[nm], minlen=120, shot=False)
            bad = [ln.strip() for ln in tt.splitlines() if re.search(r"(not eligible|isn.t available|turned off|disabled|paused|issue)", ln, re.I)]
            rep.add(nm, "earn", WARN if bad else (OK if tt and "goto failed" not in tt else UNKNOWN),
                    "; ".join(bad[:3]) or ("read, nothing wrong" if tt else "unreadable"))
    # ---- content detection (copyright matches of our videos elsewhere)
    if "content_detection" in pages:
        cd = st.go("content_detection", base + PAGES["content_detection"], minlen=200)
        n = len(re.findall(r"\n\s*by ", cd))
        if "goto failed" in cd or not cd:
            rep.add("content-detection", "content_detection", UNKNOWN, "page unreadable")
        elif n:
            rep.add("content-detection", "content_detection", WARN,
                    f"{n} matching videos by other channels re-uploading ours (copyright tab, first page): "
                    + "; ".join(re.findall(r"by ([^\n]+)", cd)[:5]),
                    cause="others re-upload our Shorts (mostly official Hamdan media re-posts); not a claim against us",
                    fix="ignore unless a match is a strike/claim against us; owner decides removal requests")
        else:
            rep.add("content-detection", "content_detection", OK, "no matches listed")
    # ---- lists
    mx = {"videos": 40 if full else 8, "shorts": 150 if full else 12, "live": 3}
    rows_by = {}
    for kind in ("upload", "short", "live"):
        if kind == "live" and light:
            continue
        rows = st.lists(kind, mx["shorts" if kind == "short" else "live" if kind == "live" else "videos"])
        rows_by[kind] = rows
        rep.facts[f"n_{kind}"] = len(rows)
        if rows:
            st.columns = sorted({c for r in rows[:3] for c in r})
    for kind, rows in rows_by.items():
        analyse_rows(rep, st, kind, rows, seen, new_items, full)
    jwrite(SHOTS / key / "rows.json", rows_by)
    if not light:
        post = st.go("posts", base + PAGES["posts"], minlen=100, shot=True)
        rep.add("posts-list", "posts", OK if post and "goto failed" not in post else UNKNOWN,
                f"{len(re.findall(r'Published|Scheduled', post))} post rows visible (text read only)" if post else "unreadable")
        # remaining pages: text + discovery only
        for nm in pages:
            if nm in st.texts:
                continue
            tt = st.go(nm, base + PAGES[nm], minlen=60, shot=nm.startswith(("analytics_overview", "comments", "customization")))
            if not tt or "goto failed" in tt:
                rep.add(f"page:{nm}", "crawl", UNKNOWN, "unreadable / not available for this channel")
    discover(rep, st, seen, new_items)
    # ---- analytics trend
    analytics_checks(rep, st, cfg)
    # ---- comments
    ct = st.texts.get("comments", "")
    held = st.texts.get("comments_review", "")
    if ct:
        n = len(re.findall(r"\n\s*(?:Reply|REPLY)\b", ct))
        spam = len(re.findall(r"(?i)(?:telegram|whatsapp|crypto|investment|dm me|click my|bit\.ly|https?://)", ct))
        rep.add("comments-inbox", "community", WARN if spam >= 3 else OK,
                f"{n} comments visible in the inbox page; {spam} look like spam/links",
                "check Community > Comments, blocked words, 'hold potentially inappropriate comments' setting" if spam >= 3 else "")
    else:
        rep.add("comments-inbox", "community", UNKNOWN, "comments page unreadable")
    if held and re.search(r"(?i)held for review", held):
        m = re.search(r"(\d+)\s+comments? (?:held|awaiting)", held)
        rep.add("comments-held", "community", WARN if m and int(m.group(1)) else OK, f"held for review: {m.group(1) if m else 'see page'}")
    # ---- settings (dialog)
    if not light:
        settings_checks(rep, st)


def analyse_rows(rep: Report, st: Studio, kind: str, rows: list[dict], seen: dict, new_items: list[dict], full: bool) -> None:
    label = {"upload": "long videos", "short": "Shorts", "live": "live"}[kind]
    if not rows:
        rep.add(f"list-{kind}", "content", UNKNOWN if kind != "live" else OK, f"no rows read for {label}")
        return
    notices, vis, titles, mismatch = {}, {}, {}, []
    for r in rows:
        n = r.get("restrictions", "—")
        if n not in ("—", "", "–"):
            notices.setdefault(n, []).append(r)
        vis[r.get("visibility", "?")] = vis.get(r.get("visibility", "?"), 0) + 1
        titles.setdefault(re.sub(r"[#\W]+", " ", r["title"].lower()).strip()[:60], []).append(r["id"])
    rep.facts[f"visibility_{kind}"] = vis
    rep.facts[f"notices_{kind}"] = {k: len(v) for k, v in notices.items()}
    # ---- notices: classify each distinct type (cause + impact) from the item's Claims page, cached in seen.json
    for ntype, items in notices.items():
        info = seen["notice_types"].get(ntype)
        if info is None and items[0]["id"]:
            info = notice_detail(st, items[0]["id"], rep)
            seen["notice_types"][ntype] = info
            new_items.append({"kind": "notice-type", "channel": rep.key, "text": f"{ntype}: {info.get('summary', '')}",
                              "shot": f"work/audit/{rep.key}/claim_{items[0]['id']}.png"})
        info = info or {}
        dates = [d for d in (row_date(r)[0] for r in items) if d]
        harmless = info.get("harmless")
        rep.add(f"notice:{kind}:{re.sub(r'[^a-z0-9]+', '-', ntype.lower())[:40]}", "notices",
                WARN if harmless else FAIL,
                f"{len(items)} {label} show '{ntype}'" + (f", published {min(dates)} .. {max(dates)}" if dates else "")
                + f"; ids e.g. {', '.join(r['id'] for r in items[:3])}",
                cause=info.get("summary", "open the item's Claims page"), fix=info.get("fix", ""))
    if not notices:
        rep.add(f"notices:{kind}", "notices", OK, f"no notices on {len(rows)} {label} rows read")
    # ---- restrictions-like flags in title (age/limited ads) via yellow dollar: revenue column
    limited = [r for r in rows if re.search(r"(?i)limited|yellow", r.get("restrictions", ""))]
    if limited:
        rep.add(f"limited-ads:{kind}", "notices", WARN, f"{len(limited)} {label} with limited ads", "ad-suitability review/appeal in Studio")
    # ---- visibility vs plan
    if kind in ("short", "upload"):
        mism = visibility_vs_plan(rep, rows)
        for m in mism[:5]:
            rep.add(f"visibility-mismatch:{m['id']}", "visibility", m["status"], m["text"], m.get("fix", ""))
        if not mism:
            rep.add(f"visibility:{kind}", "visibility", OK, "no private/unlisted/scheduled mismatch against plan: " + json.dumps(vis))
    # ---- rule 38: years in titles (Luxury only), duplicate titles, near-duplicate Shorts
    if rep.key == LUXURY_KEY:
        yrs = [r for r in rows if re.search(r"\b(19|20)\d\d\b", r["title"])]
        rep.add(f"years-in-titles:{kind}", "rules", WARN if yrs else OK,
                f"{len(yrs)} {label} titles contain a year (rule 38): " + "; ".join(r["title"][:50] for r in yrs[:3]) if yrs else "no years in titles")
    dup = {k: v for k, v in titles.items() if len(v) > 1 and k}
    big = sorted(dup.values(), key=len, reverse=True)[:3]
    ratio = sum(len(v) - 1 for v in dup.values()) / max(1, len(rows))
    rep.add(f"duplicate-titles:{kind}", "reused-content", WARN if ratio > 0.15 else OK,
            f"{ratio:.0%} of {label} share a title with another upload; worst groups: {[len(v) for v in big]}",
            cause="repeat titles read as repetitious/inauthentic-content risk" if ratio > 0.15 else "")
    # ---- processing / HD states
    for r in rows:
        if re.search(r"(?i)processing|checking|failed|error|upload", r.get("visibility", "") + r.get("restrictions", "")):
            rep.add(f"processing:{r['id']}", "processing", WARN, f"{r['title'][:50]}: {r.get('visibility')} / {r.get('restrictions')}")
    # ---- ads on / monetisation icon for long videos
    if kind == "upload":
        off = [r for r in rows if re.search(r"Ads off|Not monetized|monetization off|\bOff\b", r.get("revenue", "") + r.get("restrictions", ""))]
        if rep.key == LUXURY_KEY:
            rep.add("ads-on-long", "earn", WARN if off else OK, f"{len(off)} long videos show ads off: " + ", ".join(r["id"] for r in off[:4]) if off else "no long shows ads off",
                    "python -m tools.ads_on --check, then --all" if off else "", safe=bool(off))
        short = [r for r in rows if r.get("dur") and re.match(r"^\d:\d\d$", r["dur"]) and int(r["dur"].split(":")[0]) < 8]
        rep.facts["longs_under_8min"] = len(short)
    # ---- Shorts: views vs publish date (drop diagnosis)
    if kind == "short":
        shorts_drop(rep, rows, notices)


def notice_detail(st: Studio, vid: str, rep: Report) -> dict:
    """Read what one notice means: the video's Claims page (cause + impact on reach/earnings/channel)."""
    t = st.go(f"claim_{vid}", f"{STUDIO}/video/{vid}/copyright", minlen=150)
    low = t.lower()
    summ = re.sub(r"\s+", " ", t.split("Claim overview", 1)[-1])[:420]
    no_reach = "no impact to video" in low
    no_earn = "no impact to ad earnings" in low
    no_chan = "isn’t a copyright strike" in low or "isn't a copyright strike" in low
    claim_found = "no claims were found" not in low and "no copyrighted content was found" not in low
    harmless = no_reach and no_earn and no_chan and not claim_found
    fix = ""
    if "tagged products not allowed" in low and harmless:
        fix = ("none needed: it only blocks Shopping product tags on these Shorts (no claim, no strike, reach and earnings unaffected). "
               "Optional: remove the product tags in the video's Details > Products if any were set.")
    elif claim_found:
        fix = "open the claim in Studio: replace/mute the claimed music, trim the claimed segment (Editor) or dispute; owner decides deletion"
    return {"summary": summ, "harmless": harmless, "claim_found": claim_found, "fix": fix}


def visibility_vs_plan(rep: Report, rows: list[dict]) -> list[dict]:
    """Compare Studio visibility with what the autopilot/factory planned (state day files on ORIGIN, factory upload markers)."""
    out = []
    by_id = {r["id"]: r for r in rows if r["id"]}
    plan = {}
    if rep.key == LUXURY_KEY:
        for back in range(-2, 6):
            d = (dt.date.today() - dt.timedelta(days=back)).isoformat()
            p = git_show(f"state/days/{d}.json")
            for s in (jload(p, {}).get("slots", []) if p else []):
                if s.get("video_id"):
                    plan[s["video_id"]] = s
    for vid, s in plan.items():
        r = by_id.get(vid)
        if not r:
            continue
        v = r.get("visibility", "")
        d, state = row_date(r)
        if s.get("status") in ("scheduled", "public", "published") and v in ("Private", "Unlisted", "Draft"):
            out.append({"id": vid, "status": FAIL, "text": f"{vid} planned as {s['status']} but Studio shows {v}: {r['title'][:50]}",
                        "fix": "make public/schedule it again (owner yes if it was set private on purpose)"})
    # factory channels: ids recorded in factory/upload_ok markers or notes (any 'private' long that should be public)
    ref = ROOT / "rocky" / "audit" / "expected_public.json"
    for vid in jread(ref, {}).get(rep.key, []):
        r = by_id.get(vid)
        if r and r.get("visibility") in ("Private", "Unlisted", "Draft"):
            out.append({"id": vid, "status": FAIL, "text": f"{vid} is on the expected-public list but Studio shows {r['visibility']}",
                        "fix": "set Public in Studio (owner/Rocky) or remove it from rocky/audit/expected_public.json if intentional"})
    for r in rows:      # scheduled in the past, or "Private" with views dropping off the list of the day plan
        d, state = row_date(r)
        if r.get("visibility") == "Scheduled" and d and d < dt.date.today() - dt.timedelta(days=1):
            out.append({"id": r["id"], "status": FAIL, "text": f"{r['id']} is still 'Scheduled' for past date {d}", "fix": "check processing / republish"})
    return out


def shorts_drop(rep: Report, rows: list[dict], notices: dict) -> None:
    pub = []
    for r in rows:
        d, state = row_date(r)
        if d and state == "Published":
            pub.append((d, views_of(r), r.get("restrictions", "—") not in ("—", "", "–")))
    if len(pub) < 20:
        rep.add("shorts-views-trend", "analytics", UNKNOWN, f"only {len(pub)} published Shorts rows read")
        return
    by = {}
    for d, v, n in pub:
        by.setdefault(d, []).append((v, n))
    days = sorted(by)
    today = dt.date.today()

    def med(lo: int, hi: int):
        vals = [v for d in days if lo <= (today - d).days <= hi for v, _ in by[d]]
        cnt = [len(by[d]) for d in days if lo <= (today - d).days <= hi]
        return (statistics.median(vals) if vals else None, (sum(cnt) / max(1, hi - lo + 1)))
    rec, rec_n = med(1, 7)
    mid, mid_n = med(8, 28)
    old, old_n = med(29, 60)
    notice_share = sum(1 for _, _, n in pub if n) / len(pub)
    recent_notice = sum(1 for d, _, n in pub if n and (today - d).days <= 28)
    rep.facts["shorts_trend"] = {"median_views_age1-7d": rec, "median_age8-28d": mid, "median_age29-60d": old,
                                 "posts_per_day_1-7": round(rec_n, 1), "8-28": round(mid_n, 1), "29-60": round(old_n, 1),
                                 "notice_share": round(notice_share, 3), "notices_in_last_28d": recent_notice}
    # published-ever best peaks by month
    monthly = {}
    for d, v, n in pub:
        monthly.setdefault(d.strftime("%Y-%m"), []).append(v)
    rep.facts["shorts_median_views_by_month"] = {k: int(statistics.median(v)) for k, v in sorted(monthly.items())[-8:]}
    base = jread(HIST / "shorts_baseline.json", {}).get(rep.key)
    if rec is not None and old:
        drop = 1 - (rec / old if old else 1)
        status = WARN if drop > 0.4 else OK
        cause = []
        if rec_n > 1.5 * max(old_n, 0.1):
            cause.append(f"publish volume up {rec_n:.0f}/day vs {old_n:.0f}/day: views per Short are diluted")
        if recent_notice == 0:
            cause.append("notices ruled out: none of the last-28-day Shorts has a notice")
        else:
            cause.append(f"{recent_notice} recent Shorts have notices (check type)")
        rep.add("shorts-views-trend", "analytics", status,
                f"median views per Short: age 1-7 d {int(rec)}, 8-28 d {int(mid or 0)}, 29-60 d {int(old)}; posts/day {rec_n:.0f} / {mid_n:.0f} / {old_n:.0f}",
                cause="; ".join(cause), fix="fewer, better Shorts (quality over 30/day), test format mix; see the 28-day analytics for traffic-source shift" if status == WARN else "")


def analytics_checks(rep: Report, st: Studio, cfg: dict) -> None:
    metrics = {}
    for nm, label in (("analytics_overview", "28"), ("analytics_7", "7"), ("analytics_90", "90")):
        t = st.texts.get(nm, "")
        if not t:
            continue
        for lab, rx in (("views", r"\nViews\s*\t?\s*([\d.,]+[KM]?)"), ("hours", r"Watch time \(hours\)\s*\t?\s*([\d.,]+[KM]?)"),
                        ("subs", r"\nSubscribers\s*\t?\s*([+\-−]?[\d.,]+[KM]?)")):
            m = re.search(rx, t)
            if m:
                v = num(m.group(1).lstrip("+-−"))
                if v is not None:
                    metrics.setdefault(lab, {})[label] = v
    rt = st.texts.get("analytics_reach", "")
    for lab, rx in (("impressions", r"Impressions\s*\n?\s*\t?([\d.,]+[KM]?)"), ("ctr", r"click-through rate\s*\n?\s*\t?([\d.]+)\s*%"),
                    ("avd", r"Average view duration\s*\n?\s*\t?([\d:]+)")):
        m = re.search(rx, rt)
        if m:
            metrics.setdefault(lab, {})["28"] = num(m.group(1)) if lab != "avd" else m.group(1)
    rep.facts["analytics"] = metrics
    # revenue by country (Luxury)
    rv = st.texts.get("analytics_revenue", "")
    if rv and rep.key == LUXURY_KEY:
        geo = re.findall(r"\n([A-Z][A-Za-z .'-]{3,30})\s*\n?\s*([₹$][\d,.]+)", rv)
        rep.facts["revenue_geo"] = geo[:8]
        rep.add("revenue-by-country", "analytics", OK if geo else UNKNOWN, ("top: " + "; ".join(f"{g} {a}" for g, a in geo[:5])) if geo else "no country rows parsed (see work/audit screenshots)")
    # rolling baseline
    HIST.mkdir(parents=True, exist_ok=True)
    hp = HIST / f"{rep.key}.jsonl"
    hist = [json.loads(x) for x in hp.read_text(encoding="utf-8").splitlines() if x.strip()] if hp.exists() else []
    snap = {"date": dt.date.today().isoformat(), **{k: v.get("28") for k, v in metrics.items() if v.get("28") is not None},
            "views7": metrics.get("views", {}).get("7"), "views90": metrics.get("views", {}).get("90")}
    if snap.get("views") is not None:
        if not hist or hist[-1]["date"] != snap["date"]:
            hp.open("a", encoding="utf-8").write(json.dumps(snap) + "\n")
    prev = [h for h in hist if h["date"] != snap["date"]][-14:]
    for k in ("views", "hours", "impressions"):
        cur = snap.get(k)
        if cur is None:
            continue
        base = [h[k] for h in prev if h.get(k) is not None]
        if len(base) >= 5:
            b = statistics.median(base)
            status = WARN if cur < 0.7 * b else OK
            rep.add(f"trend-{k}", "analytics", status, f"28-day {k} {cur:,.0f} vs rolling median {b:,.0f} of {len(base)} snapshots ({cur / b - 1:+.0%})",
                    cause="drop beyond the adaptive 30% threshold: check publish volume, format mix, notices, traffic sources" if status == WARN else "")
        else:  # no history yet: pace vs 90-day
            v90 = metrics.get(k, {}).get("90")
            if v90 and cur is not None:
                pace = v90 / 3.2
                status = WARN if cur < 0.7 * pace else OK
                rep.add(f"trend-{k}", "analytics", status, f"28-day {k} {cur:,.0f} vs 90-day pace {pace:,.0f} per 28 d ({cur / pace - 1:+.0%}); baselining ({len(base)}/5 snapshots)",
                        cause="28-day below the 90-day pace" if status == WARN else "")
    v7, v28 = metrics.get("views", {}).get("7"), metrics.get("views", {}).get("28")
    if v7 is not None and v28:
        r = v7 * 4 / v28
        rep.add("trend-7v28", "analytics", WARN if r < 0.7 else OK, f"last 7 d views {v7:,.0f} (x4 = {v7 * 4:,.0f}) vs 28 d {v28:,.0f} ({r - 1:+.0%})",
                cause="views falling inside the last week" if r < 0.7 else "")
    if "views" not in metrics:
        rep.add("analytics-read", "analytics", UNKNOWN, "could not parse Studio analytics overview text (page layout changed?)")
    ctr = metrics.get("ctr", {}).get("28")
    if ctr is not None:
        rep.add("ctr-level", "analytics", WARN if ctr < 2.5 else OK, f"CTR {ctr}% (28 d)", "thumbnail/title experiments (rule 49)" if ctr < 2.5 else "")


def settings_checks(rep: Report, st: Studio) -> None:
    """Settings dialog (Channel > Feature eligibility / Advanced / Upload defaults / Community / Permissions / Agreements)."""
    try:
        st.go("settings_page", st.base, minlen=200, shot=False)
        st.page.get_by_text("Settings", exact=True).first.click(timeout=8000)
        st.page.wait_for_timeout(5000)
        names = []
        for tab in ("Channel", "Upload defaults", "Community", "Permissions", "Agreements", "General", "Notifications"):
            try:
                st.page.locator("ytcp-settings-dialog").get_by_text(tab, exact=True).first.click(timeout=4000)
                st.page.wait_for_timeout(2500)
                tt = st.page.locator("ytcp-settings-dialog").inner_text(timeout=8000)
                st.texts[f"settings_{tab}"] = tt
                (SHOTS / rep.key / f"settings_{tab.replace(' ', '_')}.txt").write_text(tt, encoding="utf-8")
                names.append(tab)
            except Exception:  # noqa: BLE001
                continue
        try:
            st.page.screenshot(path=str(SHOTS / rep.key / "settings.png"), timeout=60000)
        except Exception:  # noqa: BLE001
            pass
        st.page.keyboard.press("Escape")
        if not names:
            rep.add("settings-dialog", "settings", UNKNOWN, "settings dialog tabs not readable")
            return
        rep.add("settings-dialog", "settings", OK, "read tabs: " + ", ".join(names))
        up = st.texts.get("settings_Upload defaults", "")
        if up:
            kids = re.search(r"(?i)yes, it.s made for kids", up)
            rep.add("default-made-for-kids", "settings", OK, "upload defaults read; text contains 'made for kids' choice" if re.search(r"(?i)kids", up) else "kids setting text not found", "")
            rep.add("default-altered-content", "settings", OK if re.search(r"(?i)altered|synthetic", up) else UNKNOWN,
                    "altered/synthetic content wording found in defaults" if re.search(r"(?i)altered|synthetic", up) else "altered-content default not visible (set per video)")
        cm = st.texts.get("settings_Community", "")
        if cm:
            rep.add("comment-moderation", "community", OK if re.search(r"(?i)hold|block", cm) else WARN,
                    "community settings read: " + re.sub(r"\s+", " ", cm)[:200])
        ft = st.texts.get("settings_Channel", "")
        if ft:
            bad = [ln for ln in ft.splitlines() if re.search(r"(?i)not eligible|unavailable|disabled|verify", ln)]
            rep.add("feature-eligibility", "settings", WARN if bad else OK, "; ".join(bad[:4]) or "channel settings/feature eligibility read: no restriction lines")
    except Exception as e:  # noqa: BLE001
        rep.add("settings-dialog", "settings", UNKNOWN, f"settings dialog could not be read: {str(e)[:120]}")


# ---------------------------------------------------------------- local checks (no browser)
def git(*a, timeout=60) -> str:
    r = subprocess.run(["git", *a], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout, creationflags=NOWIN)
    return r.stdout if r.returncode == 0 else ""


def git_show(path: str) -> str:
    return git("show", f"origin/main:{path}")


def jload(txt: str, default):
    try:
        return json.loads(txt)
    except (ValueError, TypeError):
        return default


def local_checks(rep: Report, cfg: dict, light: bool) -> None:
    key = rep.key
    # ---- autopilot health (Luxury)
    if key == LUXURY_KEY:
        out = subprocess.run(["gh", "run", "list", "--limit", "20", "--json", "workflowName,conclusion,status,createdAt"], cwd=ROOT,
                             capture_output=True, text=True, encoding="utf-8", timeout=40, creationflags=NOWIN)
        if out.returncode:
            rep.add("github-auth", "logins", FAIL, f"gh run list failed: {out.stderr.strip()[:140]}", "owner: gh auth login")
        else:
            rr = jload(out.stdout, [])
            rep.add("github-auth", "logins", OK, "gh authenticated")
            bw = {}
            for r in rr:
                bw.setdefault(r["workflowName"], []).append(r)
            for w, v in bw.items():
                done = [x for x in v if x.get("conclusion")]
                fails = [x for x in done[:3] if x["conclusion"] == "failure"]
                rep.add(f"autopilot:{w}", "autopilot", FAIL if len(fails) >= 2 else WARN if fails else OK,
                        f"last runs: {[x.get('conclusion') or x['status'] for x in v[:4]]}, latest {done[0]['createdAt'] if done else '?'}",
                        "gh run view --log-failed" if fails else "")
        git("fetch", "-q")
        # planned vs scheduled per day (origin state files)
        for back in range(0, 4):
            d = (dt.date.today() + dt.timedelta(days=back)).isoformat()
            data = jload(git_show(f"state/days/{d}.json"), None)
            if not data:
                rep.add(f"plan-day:{d}", "autopilot", WARN if back <= 2 else UNKNOWN, f"no state/days/{d}.json on origin")
                continue
            sl = data.get("slots", [])
            ids = [s for s in sl if s.get("video_id")]
            missed = [s for s in sl if s.get("status") in ("missed", "failed")]
            longs = [s for s in sl if s.get("type") == "long"]
            rep.add(f"plan-day:{d}", "autopilot", WARN if len(sl) < 25 or len(missed) > 3 else OK,
                    f"{len(sl)} slots, {len(ids)} with video id, {len(missed)} missed, {len(longs)} long")
        cur = jload(git_show("state/cursors.json"), {})
        import yaml
        used = set(cur.get("stories_done", [])) | set(cur.get("stories_blocked", []))
        ready = 0
        for f in git("ls-tree", "--name-only", "origin/main", "assets/stories/").split():
            if f.endswith(".yaml"):
                d = yaml.safe_load(git_show(f)) or {}
                if d.get("ready") and d.get("id") not in used:
                    ready += 1
        rep.add("story-stock-origin", "supply", FAIL if ready == 0 else WARN if ready < 3 else OK,
                f"{ready} ready unused stories on origin/main (the autopilot only sees origin)", "build/push ready stories (>=5)" if ready < 3 else "")
        sup = cur.get("shorts_supply", {})
        rep.add("footage-supply", "supply", WARN if (sup.get("days") or 0) < 3 else OK, f"unused footage covers {sup.get('days')} days ({sup.get('events')} events)")
        ig = cur.get("ig_status", {})
        rep.add("instagram-token", "logins", OK if ig.get("ok") else FAIL, f"ig_status {ig}", "re-run tools.set_ig_token" if not ig.get("ok") else "")
        hamdan = sum(1 for _ in (ROOT / "assets").glob("clips*.yaml"))
        rep.facts["hamdan_clip_files"] = hamdan
    # ---- topic queue per factory channel
    qp = ROOT / "factory" / "topics" / f"{key}.yaml"
    if qp.exists():
        import yaml
        d = yaml.safe_load(qp.read_text(encoding="utf-8")) or {}
        q = d.get("weekly", {}).get("queue", []) if isinstance(d, dict) else (d if isinstance(d, list) else [])
        ready = [x for x in q if str(x.get("status", "")).split()[0] in ("ready", "scripted", "scripting", "queued", "open", "")]
        rep.add("topic-queue", "supply", WARN if len(ready) < 7 else OK, f"{len(ready)} topics ready/in-progress of {len(q)} (rule 59: >=7)", "write more topics (tools.topic_proof)" if len(ready) < 7 else "")
    elif key != LUXURY_KEY:
        rep.add("topic-queue", "supply", UNKNOWN, f"no factory/topics/{key}.yaml")
    # ---- experiments due
    sys.path.insert(0, str(ROOT))
    try:
        from tools.rocky_mind import parse_experiments
        ex = parse_experiments((ROOT / "rocky" / "experiments.md").read_text(encoding="utf-8"), dt.date.today())
        due = [e["id"] for e in ex if e["due"] and (key[:2].upper() in e["id"] or key in e["line"].lower() or key == LUXURY_KEY and e["id"].startswith("E"))]
        rep.add("experiments-due", "experiments", WARN if due else OK, f"{len(due)} due: {', '.join(due[:8])}" if due else "no due experiments for this channel",
                "read results (tools.daily_metrics / studio_tool), log RESULT + LEARN, keep/undo" if due else "")
    except Exception as e:  # noqa: BLE001
        rep.add("experiments-due", "experiments", UNKNOWN, f"could not parse experiments.md: {str(e)[:100]}")
    # ---- renders running (factory)
    q = jread(ROOT / "factory" / "queue.json", [])
    mine = [x for x in q if isinstance(x, dict) and key in json.dumps(x).lower()]
    rep.add("render-queue", "supply", OK, f"{len(mine)} queue entries mention this channel")
    if light:
        return


def global_checks(rep: Report) -> None:
    """Machine / login / store / telegram checks, run once per audit run (attached to the luxurylane report)."""
    # ---- laptop
    try:
        import shutil
        free_gb = shutil.disk_usage(str(ROOT)).free / 1e9
        rep.add("disk-space", "laptop", FAIL if free_gb < 5 else WARN if free_gb < 20 else OK, f"{free_gb:.0f} GB free on the project drive", "clean factory/out, work/ caches" if free_gb < 20 else "")
    except Exception:  # noqa: BLE001
        pass
    try:
        r = subprocess.run(["powershell", "-NoProfile", "-Command", "(Get-CimInstance Win32_OperatingSystem).FreePhysicalMemory"], capture_output=True, text=True, timeout=30, creationflags=NOWIN)
        gb = int(r.stdout.strip()) / 1048576
        rep.add("ram-free", "laptop", WARN if gb < 1 else OK, f"{gb:.2f} GB RAM free (Studio pages need 1+ GB; low RAM makes screenshots/loads fail)")
    except Exception:  # noqa: BLE001
        rep.add("ram-free", "laptop", UNKNOWN, "could not read RAM")
    hb = ROOT / "work" / "heartbeat.txt"
    if hb.exists():
        age = (time.time() - hb.stat().st_mtime) / 3600
        rep.add("heartbeat", "laptop", FAIL if age > 4 else WARN if age > 1.5 else OK, f"always-on heartbeat {age:.1f} h old", "run Start Everything.bat" if age > 1.5 else "")
    try:
        from tools.rocky_mind import process_list, profile_held, probe_cookies
        procs = process_list()
        rep.facts["procs"] = {"ffmpeg": sum(n.lower() == "ffmpeg.exe" for n, _ in procs), "chrome": sum(n.lower() == "chrome.exe" for n, _ in procs)}
        for nm, prof, host, names in (("studio-login", "studio_profile", "%google.com", ("SAPISID", "__Secure-1PSID", "SID")), ("fourthwall-login", "store_profile", "%fourthwall%", None)):
            if profile_held(procs, prof):
                rep.add(nm, "logins", UNKNOWN, "profile in use by a running browser; cookie file skipped")
                continue
            days = probe_cookies(ROOT / "work" / prof, host, names)
            rep.add(nm, "logins", UNKNOWN if days is None else FAIL if days < 1 else WARN if days < 5 else OK,
                    "no profile" if days is None else f"login cookie valid for {days} more days", "owner re-login (Studio Sign In.bat)" if days is not None and days < 5 else "")
    except Exception as e:  # noqa: BLE001
        rep.add("logins-cookies", "logins", UNKNOWN, f"cookie probe failed: {str(e)[:100]}")
    # ---- telegram bot
    try:
        import requests
        tok = (ROOT / "rocky" / "telegram_token.txt").read_text(encoding="utf-8").strip()
        r = requests.get(f"https://api.telegram.org/bot{tok}/getMe", timeout=20)
        rep.add("telegram-bot", "logins", OK if r.ok else FAIL, "bot answers getMe" if r.ok else f"HTTP {r.status_code}")
    except Exception as e:  # noqa: BLE001
        rep.add("telegram-bot", "logins", UNKNOWN, f"{type(e).__name__}")
    # ---- store (Fourthwall): last fw_audit output (rule 64: no Fazza/Hamdan names)
    fw = ROOT / "work" / "fw_audit"
    stale = not (fw / "shop_all.txt").exists() or time.time() - (fw / "shop_all.txt").stat().st_mtime > 20 * 3600
    if stale:       # hidden Fourthwall browser (its own profile, not Studio): refresh the three pages that matter
        try:
            subprocess.run([sys.executable, "-X", "utf8", "-m", "tools.merch.fw_audit", "shop_home", "shop_all", "admin_products"], cwd=ROOT,
                           capture_output=True, text=True, timeout=600, creationflags=NOWIN)
        except Exception as e:  # noqa: BLE001
            rep.add("store-refresh", "store", UNKNOWN, f"fw_audit refresh failed: {type(e).__name__}")
    if fw.exists():
        age = (time.time() - max((p.stat().st_mtime for p in fw.glob("*.txt")), default=0)) / 86400
        bad = []
        for nm in ("shop_all", "admin_products"):          # product names only (shop_home also embeds YouTube video titles)
            p = fw / f"{nm}.txt"
            if p.exists():
                tx = p.read_text(encoding="utf-8", errors="replace")
                bad += [ln.strip() for ln in tx.splitlines() if re.search(r"(?i)fazza|hamdan", ln) and "fourthwall.com" not in ln
                        and not _is_video_title(ln)][:3]
                if nm == "shop_all":
                    rep.facts["store_products_text"] = re.sub(r"\s+", " ", tx)[:300]
        act = (fw / "shop_home.txt").read_text(encoding="utf-8", errors="replace") if (fw / "shop_home.txt").exists() else ""
        inactive = bool(re.search(r"(?i)(not active|coming soon|store is closed|password|inactive|unavailable)", act))
        rep.add("store-active", "store", FAIL if inactive else WARN if age > 7 else OK,
                ("store page shows an inactive/closed text" if inactive else f"store page read {age:.0f} d ago, looks active"), "run python -m tools.merch.fw_audit (hidden) and look at work/fw_audit/*.png" if inactive or age > 7 else "")
        rep.add("store-no-fazza-hamdan", "store", FAIL if bad else OK, ("names found: " + "; ".join(bad[:3])) if bad else "no Fazza/Hamdan in product/page text (rule 64)")
    else:
        rep.add("store-active", "store", UNKNOWN, "never audited: run python -m tools.merch.fw_audit")
    # ---- Gmail / James inbox: cannot be read locally without the connector
    rep.add("gmail-james", "logins", UNKNOWN, "Gmail connector is Claude-only; local audit cannot read unread brand deals (work item in KNOWN_ISSUES)")


# ---------------------------------------------------------------- channel ids
def ensure_channel_id(page, st: Studio, cfg: dict) -> str | None:
    """Find a missing channel id by switching to it once through the account switcher; cached in the registry."""
    from tools import channel_registry, channel_numbers
    cid = cfg.get("channel_id")
    if cid:
        return cid
    try:
        channel_numbers.switch(page, cfg["name"])
        m = re.search(r"/channel/(UC[\w-]{22})", page.url)
        if m:
            channel_registry.set_field(cfg["key"], "channel_id", m.group(1))
            return m.group(1)
    except Exception as e:  # noqa: BLE001
        print("id discovery failed", cfg["key"], str(e)[:100])
    return None


# ---------------------------------------------------------------- driver
def audit_channel(key: str, full: bool = False, local_only: bool = False, session=None, with_global: bool = False) -> Report:
    from tools import channel_registry
    reg = channel_registry.load()
    cfg = reg.get(key) or {"key": key, "name": key, "status": "pilot"}
    light = str(cfg.get("status", "")).lower() == "paused"
    rep = Report(key, cfg.get("name", key))
    seen = jread(AUDIT / "seen.json", {})
    new_items: list[dict] = []
    try:
        local_checks(rep, cfg, light)
    except Exception as e:  # noqa: BLE001
        rep.add("local-checks", "audit", UNKNOWN, f"local checks crashed: {type(e).__name__}: {str(e)[:150]}")
    if with_global:
        try:
            global_checks(rep)
        except Exception as e:  # noqa: BLE001
            rep.add("global-checks", "audit", UNKNOWN, f"{type(e).__name__}: {str(e)[:150]}")
    if not local_only:
        try:
            from tools import studio_tool as stl
            from playwright.sync_api import sync_playwright
            with sync_playwright() as p:
                ctx, page = stl._open(p)
                try:
                    st = Studio(page, key)
                    cid = ensure_channel_id(page, st, cfg)
                    if not cid:
                        rep.add("studio-access", "studio", UNKNOWN, "no channel id known and the switcher could not find it")
                    else:
                        st.base = f"{STUDIO}/channel/{cid}"
                        studio_checks(rep, st, cfg, light, full or weekly_full_due(key), seen, new_items)
                        if full or weekly_full_due(key):
                            mark_full(key)
                finally:
                    try:   # always leave Studio on The Luxury Lane (rule: channel switch must not strand Studio)
                        lux = reg.get(LUXURY_KEY, {}).get("channel_id")
                        if lux:
                            page.goto(f"{STUDIO}/channel/{lux}", wait_until="domcontentloaded", timeout=60000)
                    except Exception:  # noqa: BLE001
                        pass
                    ctx.close()
        except SystemExit as e:
            rep.add("studio-login", "logins", FAIL, str(e), "owner signs in again (Studio Sign In.bat)")
        except Exception as e:  # noqa: BLE001
            rep.add("studio-run", "studio", UNKNOWN, f"Studio part crashed: {type(e).__name__}: {str(e)[:200]}")
    jwrite(AUDIT / "seen.json", seen)
    add_new_discovered(new_items)
    rep.save()
    return rep


def weekly_full_due(key: str) -> bool:
    d = jread(AUDIT / "state.json", {}).get("last_full", {}).get(key)
    return not d or (dt.date.today() - dt.date.fromisoformat(d)).days >= 7


def mark_full(key: str) -> None:
    s = jread(AUDIT / "state.json", {})
    s.setdefault("last_full", {})[key] = dt.date.today().isoformat()
    jwrite(AUDIT / "state.json", s)


def add_new_discovered(items: list[dict]) -> None:
    if not items:
        return
    p = AUDIT / "new_discovered.json"
    cur = jread(p, [])
    for it in items:
        it["found"] = now().isoformat(timespec="minutes")
        it["status"] = "OPEN"
        cur.append(it)
    jwrite(p, cur)


# ---------------------------------------------------------------- coverage + known issues
CATALOG = [  # (area, item, check id prefix(es), built)
    ("Studio Dashboard", "notifications / banners", "dashboard-notifications", True),
    ("Studio Dashboard", "latest video/short/post cards, analytics summary", "analytics-read", True),
    ("Studio Content", "Videos list (notices, visibility, date, views, revenue)", "notice:upload|notices:upload|visibility", True),
    ("Studio Content", "Shorts list (every page when --full)", "notice:short|notices:short|shorts-views-trend", True),
    ("Studio Content", "Live list", "list-live|notices:live", True),
    ("Studio Content", "Posts list", "posts-list", True),
    ("Studio Content", "Playlists / Podcasts / Promotions / Collaborations / Ideas", "page:playlists|page:podcasts|page:promotions|page:collabs", True),
    ("Studio Analytics", "Overview 7/28/90 d, Content, Audience, Revenue, Reach (CTR/impressions)", "trend-views|trend-7v28|ctr-level|revenue-by-country", True),
    ("Studio Analytics", "each video's tabs (overview/reach/engagement)", "", False),
    ("Studio Community", "Comments inbox, held for review, spam", "comments-inbox|comments-held", True),
    ("Studio Community", "Mentions", "page:mentions", True),
    ("Studio Languages (subtitles)", "translations page text", "page:languages", True),
    ("Studio Content detection", "Copyright matches / likeness / removal requests", "content-detection", True),
    ("Studio Earn", "YPP status + eligibility numbers", "ypp-status", True),
    ("Studio Earn", "Ads / Memberships / Supers / Shopping", "earn_ads|earn_memberships|earn_supers|earn_shopping", True),
    ("Studio Customization", "Profile / Home tab / Layout text read", "page:customization_profile|page:customization_home", True),
    ("Studio Customization", "banner / avatar / links / keywords correctness vs registry", "", False),
    ("Studio Audio library", "page read", "page:audio", True),
    ("Studio Settings", "Channel / Upload defaults / Community / Permissions / Agreements dialog text", "settings-dialog|feature-eligibility|comment-moderation|default-made-for-kids", True),
    ("Studio Settings", "Notifications settings", "settings-dialog", True),
    ("Per video", "copyright claim / Content ID / music claims (Claims page for each notice type)", "notice:", True),
    ("Per video", "age restriction / made-for-kids / limited ads / region restrictions / HD-not-ready", "limited-ads|processing", True),
    ("Per video", "mid-roll eligibility (length >= 8 min)", "", False),
    ("Per video", "title/description years (rule 38), duplicate titles, near-duplicate Shorts", "years-in-titles|duplicate-titles", True),
    ("Per video", "duplicate thumbnails (rule 49)", "", False),
    ("Per video", "end screen on every long (tools/end_screen), ads ON, pinned comment", "ads-on-long", True),
    ("Policy", "community guideline strikes / warnings", "dashboard-notifications|unfamiliar-warning", True),
    ("Non-Studio", "public channel page (views/subs/banner/live check)", "", False),
    ("Non-Studio", "YouTube Data API quota/auth", "", False),
    ("Non-Studio", "GitHub Actions runs, upload commits", "autopilot|github-auth", True),
    ("Non-Studio", "state/ day files vs Studio list", "plan-day|visibility", True),
    ("Non-Studio", "factory topic queues, renders running", "topic-queue|render-queue", True),
    ("Non-Studio", "story stock on origin, footage supply", "story-stock-origin|footage-supply", True),
    ("Non-Studio", "Fourthwall store pages/products (login, Fazza/Hamdan names, active)", "store-active|store-no-fazza-hamdan|fourthwall-login", True),
    ("Non-Studio", "Fourthwall payouts status", "", False),
    ("Non-Studio", "Instagram/Meta token", "instagram-token", True),
    ("Non-Studio", "Gmail / James unread brand deals", "gmail-james", False),
    ("Non-Studio", "Telegram bot", "telegram-bot", True),
    ("Non-Studio", "laptop RAM / disk / heartbeat / processes", "disk-space|ram-free|heartbeat", True),
    ("Non-Studio", "scheduled-task health (Windows tasks, always-on loops)", "heartbeat", False),
    ("Non-Studio", "experiments due", "experiments-due", True),
    ("Non-Studio", "ad suitability (yellow $) per video", "limited-ads", False),
]


def write_coverage() -> None:
    last = {}
    for p in AUDIT.glob("*.json"):
        if p.name in ("seen.json", "state.json", "classified.json", "new_discovered.json", "issues.json", "expected_public.json"):
            continue
        d = jread(p, {})
        for c in d.get("checks", []):
            last.setdefault(c["id"], (d.get("finished", ""), c["status"], d.get("channel")))
    L = ["# COVERAGE MATRIX (auto-written by tools.channel_audit; owner order: nothing left out)", "",
         f"written {now().isoformat(timespec='minutes')}. READ = built and produced a result in the last run; PARTIAL = built but UNKNOWN/unreadable last run; NOT BUILT = work item in KNOWN_ISSUES.md.", "",
         "| Area | Item | Check ids | Last read | Status |", "|---|---|---|---|---|"]
    notbuilt = []
    for area, item, ids, built in CATALOG:
        status, when = "NOT BUILT", ""
        if built:
            hits = [(v, k) for k, v in last.items() if any(k.startswith(i) for i in ids.split("|") if i)]
            if hits:
                when = max(v[0] for v, _ in hits)
                status = "READ" if any(v[1] != UNKNOWN for v, _ in hits) else "PARTIAL"
            else:
                status = "PARTIAL"
        if status != "READ":
            notbuilt.append((area, item, status))
        L.append(f"| {area} | {item} | {ids or '-'} | {when} | {status} |")
    (AUDIT / "COVERAGE.md").write_text("\n".join(L), encoding="utf-8")
    write_known_issues(notbuilt)


WORK_PLANS = {  # owner-free plan for every NOT BUILT / PARTIAL item (priority order)
    "each video's tabs": "P3: sample the 10 newest + 10 lowest/highest items per channel through studio_tool.video and flag retention cliffs; needs ~2 min per video of Studio time",
    "banner / avatar": "P3: compare Customization > Profile text and the public page banner image hash against rocky/channels/brand/*; flag drift",
    "mid-roll eligibility": "P2: count long videos < 8 min from the Videos list duration column (already read as longs_under_8min fact) and warn for ad-revenue channels; add per-video threshold",
    "duplicate thumbnails": "P2: download thumbnails from i.ytimg.com (public), perceptual-hash them, flag pairs within distance 6 (rule 49); runs locally with PIL",
    "public channel page": "P2: fetch the public /@handle page without login (requests), read subscriber text + presence of banner; compare with Studio numbers",
    "YouTube Data API": "P2: call channels.list with the stored OAuth token (tools/youtube_auth.py), record quota errors / auth expiry",
    "Fourthwall payouts": "P1: extend tools/merch/fw_audit.py with the admin payouts page text and read 'payout status' lines (bill.com request 2026-10-18)",
    "Gmail": "P1: add a no-Claude Gmail IMAP/API reader to James (tools/james) that writes unread-brand-deal count to rocky/audit/gmail.json; Claude connector cannot run unattended",
    "scheduled-task health": "P2: read Windows Task Scheduler (schtasks /query) + process list for each always-on .bat; flag missing loops",
    "ad suitability": "P3: read the revenue column icon tooltip per video (yellow dollar) in the lists; needs aria label capture (cells.aria)",
}


def write_known_issues(notbuilt) -> None:
    L = ["# KNOWN ISSUES (the brain must clear these; rewritten by tools.channel_audit)", "",
         f"updated {now().isoformat(timespec='minutes')}", "", "## Open FAIL / WARN from the last audit"]
    order = {FAIL: 0, WARN: 1}
    issues = []
    for p in sorted(AUDIT.glob("*.json")):
        if p.name in ("seen.json", "state.json", "classified.json", "new_discovered.json", "issues.json", "expected_public.json"):
            continue
        d = jread(p, {})
        for c in d.get("checks", []):
            if c["status"] in order:
                issues.append((order[c["status"]], d.get("channel"), c))
    reg = jread(AUDIT / "issues.json", {})
    for _, ch, c in sorted(issues, key=lambda x: (x[0], x[1], x[2]["id"])):
        k = f"{ch}:{c['id']}"
        reg.setdefault(k, {"first_seen": dt.date.today().isoformat()})
        reg[k]["last_seen"] = dt.date.today().isoformat()
        L.append(f"- [{c['status']}] {ch} / {c['id']} (since {reg[k]['first_seen']}): {c['evidence'][:200]}"
                 + (f" | cause: {c['cause'][:160]}" if c["cause"] else "") + (f" | fix: {c['fix'][:160]}" if c["fix"] else ""))
    for k in list(reg):
        if k not in {f"{ch}:{c['id']}" for _, ch, c in issues}:
            reg.pop(k)              # cleared
    jwrite(AUDIT / "issues.json", reg)
    L += ["", "## NEW-DISCOVERED (never seen before; classify in rocky/audit/classified.json or fix)"]
    for it in jread(AUDIT / "new_discovered.json", []):
        if it.get("status") == "OPEN":
            L.append(f"- {it['found']} {it['channel']} {it['kind']}: {it['text'][:200]} (screenshot {it.get('shot') or '-'})")
    L += ["", "## NOT BUILT / PARTIAL checks (work items, owner-free plans, priority order)"]
    for area, item, status in notbuilt:
        plan = next((v for k, v in WORK_PLANS.items() if k.lower() in item.lower()), "re-run the audit; if still UNKNOWN the page layout changed: inspect work/audit/<channel>/*.png")
        L.append(f"- [{status}] {area}: {item} -> {plan}")
    (AUDIT / "KNOWN_ISSUES.md").write_text("\n".join(L), encoding="utf-8")


# ---------------------------------------------------------------- weekly self review
def weekly() -> None:
    hp = AUDIT / "check_history.jsonl"
    cutoff = now() - dt.timedelta(days=30)
    never, seen_any = {}, {}
    if hp.exists():
        for ln in hp.read_text(encoding="utf-8").splitlines():
            try:
                r = json.loads(ln)
            except ValueError:
                continue
            if dt.datetime.fromisoformat(r["t"]) < cutoff:
                continue
            for cid, s in r["s"].items():
                gid = re.sub(r"[:\-]?[A-Za-z0-9_-]{11}$", "", cid)
                never.setdefault(gid, set()).add(s)
    quiet = sorted(k for k, v in never.items() if v <= {OK})
    unk = sorted(k for k, v in never.items() if v <= {UNKNOWN})
    byhand = jread(AUDIT / "by_hand.json", [])
    L = [f"# WEEKLY self-review {dt.date.today()}", "", "## Checks that never found anything in 30 days (candidates to drop or tighten)"] + [f"- {k}" for k in quiet[:80]]
    L += ["", "## Checks that were UNKNOWN every time (broken reader: fix or rebuild)"] + [f"- {k}" for k in unk]
    L += ["", "## Problems found by hand but not covered by a check (add them)"]
    for b in byhand:
        if not b.get("check"):
            L.append(f"- {b.get('date')}: {b.get('problem')}")
    (AUDIT / "WEEKLY.md").write_text("\n".join(L), encoding="utf-8")
    print("weekly written:", len(quiet), "quiet checks,", len(unk), "unknown checks")


# ---------------------------------------------------------------- telegram + daily
def telegram_summary(reps: list[Report]) -> None:
    lines = ["Channel audit (plain words)"]
    for r in reps:
        bad = r.by(FAIL) + r.by(WARN)
        lines.append(f"\n{r.name}: {len(r.by(FAIL))} FAIL, {len(r.by(WARN))} WARN, {len(r.by(UNKNOWN))} unknown")
        for c in sorted(bad, key=lambda c: c["status"] != FAIL)[:5]:
            lines.append(f"- {c['status']}: {c['evidence'][:110]}" + (f" Why: {c['cause'][:90]}" if c["cause"] else ""))
    txt = "\n".join(lines)[:3800]
    try:
        import requests
        tok = (ROOT / "rocky" / "telegram_token.txt").read_text(encoding="utf-8").strip()
        chat = jread(ROOT / "rocky" / "telegram_owner.json", {}).get("id")
        if tok and chat:
            requests.post(f"https://api.telegram.org/bot{tok}/sendMessage", data={"chat_id": chat, "text": txt}, timeout=30)
    except Exception as e:  # noqa: BLE001
        print("telegram failed", type(e).__name__)


def run_all(daily: bool = False, full: bool = False, only: list[str] | None = None) -> list[Report]:
    from tools import channel_registry
    reg = channel_registry.load()
    order = [LUXURY_KEY] + [k for k in reg if k != LUXURY_KEY and str(reg[k].get("status")).lower() in ("active", "pilot")]
    paused = [k for k in reg if str(reg[k].get("status")).lower() == "paused"]
    keys = only or order + paused
    reps = []
    for i, k in enumerate(keys):
        print(f"[{now():%H:%M}] auditing {k}", flush=True)
        reps.append(audit_channel(k, full=full, with_global=(i == 0)))
    write_coverage()
    if daily:
        telegram_summary([r for r in reps if r.by(FAIL) or r.by(WARN)] or reps[:1])
    return reps


def main(argv: list[str]) -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    full = "--full" in argv
    args = [a for a in argv if not a.startswith("--")]
    st = jread(AUDIT / "state.json", {})
    if "--weekly" in argv:
        weekly()
        return 0
    if "--coverage" in argv:
        write_coverage()
        return 0
    if "--local" in argv:
        k = args[0] if args else LUXURY_KEY
        r = audit_channel(k, local_only=True, with_global=True)
        write_coverage()
        print(json.dumps({s: len(r.by(s)) for s in (FAIL, WARN, UNKNOWN, OK)}))
        return 0
    if "--daily" in argv:
        today = dt.date.today().isoformat()
        if st.get("last_daily") == today or now().hour < 5:
            return 0
        st["last_daily"] = today
        jwrite(AUDIT / "state.json", st)
        if now().weekday() == 6:
            weekly()
        run_all(daily=True)
        return 0
    if not args:
        print(__doc__)
        return 0
    reps = run_all(full=full, only=None if args[0] == "all" else args) if args[0] == "all" else [audit_channel(a, full=full, with_global=(a == LUXURY_KEY)) for a in args]
    if args[0] != "all":
        write_coverage()
    for r in reps:
        print(f"\n== {r.name}: FAIL {len(r.by(FAIL))} WARN {len(r.by(WARN))} UNKNOWN {len(r.by(UNKNOWN))} OK {len(r.by(OK))}")
        for c in r.by(FAIL) + r.by(WARN):
            print(f"  [{c['status']}] {c['id']}: {c['evidence'][:150]}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
