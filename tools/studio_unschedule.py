"""Unschedule the Luxury Lane Shorts that exceed the daily quota (they become Private; nothing is ever deleted).

Why: after the 2026-12-21 'generic or repetitive content' suspension the quota went to 10 a day, but ~30 a day were
already queued and would keep publishing while the appeal is under review. The API token may only upload and read, so
this uses Studio's bulk 'Visibility: Private' in the signed-in hidden browser.

    python -m tools.studio_unschedule plan              what would be kept / unscheduled (no browser)
    python -m tools.studio_unschedule probe             read-only look at the Scheduled list + screenshot
    python -m tools.studio_unschedule apply [--limit N] do it; verified IDs go to work/unschedule/done.json
    python -m tools.studio_unschedule mark <repo_dir>   write status 'unscheduled' into <repo_dir>/state/days
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
OUT = ROOT / "work" / "unschedule"
DONE = OUT / "done.json"
KEEP = 10
DAYS = 6
RANK = {"toon": 0, "narrated": 1, "montage": 2, "remix": 3, "moment": 4}
LUXURY_ID = "UCkpQ81nmE2JAjW3qcpn-zkQ"       # full ID in the URL: never acts on whichever channel is 'active'
LIST_URL = (f"https://studio.youtube.com/channel/{LUXURY_ID}/videos/short?filter=%5B%7B%22name%22%3A%22VISIBILITY%22%2C"
            "%22value%22%3A%5B%22HAS_SCHEDULE%22%5D%7D%5D"
            # soonest first: the Shorts about to publish are handled before the later ones
            "&sort=%7B%22columnType%22%3A%22date%22%2C%22sortOrder%22%3A%22ASCENDING%22%7D")


def _at(slot: dict) -> datetime:
    return datetime.fromisoformat(slot["at"])


def _spread(items: list[dict], n: int) -> list[dict]:
    """n items spaced evenly over the day (items are in time order)."""
    if n <= 0:
        return []
    if len(items) <= n:
        return list(items)
    step = len(items) / n
    return [items[int(step * i + step / 2)] for i in range(n)]


def choose(slots: list[dict], keep: int, now: datetime, lead: timedelta = timedelta(minutes=20)) -> list[dict]:
    """The scheduled Short slots of ONE day to unschedule. Already published (or imminent) ones count toward `keep`.
    Music-only 'moment' cuts always go (the appeal says every Short is voiced); animated (original art) fill half the
    day, the rest is narrated first, spread over the day, never the same title twice."""
    shorts = [s for s in slots if s.get("type") == "short" and s.get("status") == "scheduled" and s.get("video_id")]
    gone = [s for s in shorts if _at(s) <= now + lead]
    future = sorted((s for s in shorts if _at(s) > now + lead), key=_at)
    room = max(0, keep - len(gone))
    seen = {s.get("title", "").strip().lower() for s in gone}
    unique: list[dict] = []
    for s in future:
        t = s.get("title", "").strip().lower()
        if s.get("kind") != "moment" and t not in seen:
            seen.add(t)
            unique.append(s)
    toons = [s for s in unique if s.get("kind") == "toon"]
    kept = _spread(toons, min(room, max(0, keep // 2 - sum(s.get("kind") == "toon" for s in gone))))
    for kind in ("narrated", "montage", "remix"):
        kept += _spread([s for s in unique if s.get("kind") == kind], room - len(kept))
    ids = {s["video_id"] for s in kept}
    return [s for s in future if s["video_id"] not in ids]


def day_files() -> dict[str, dict]:
    subprocess.run(["git", "fetch", "-q"], cwd=ROOT, timeout=120)
    out = {}
    for i in range(DAYS):
        d = (date.today() + timedelta(days=i)).isoformat()
        r = subprocess.run(["git", "show", f"origin/main:state/days/{d}.json"], cwd=ROOT, capture_output=True,
                           text=True, encoding="utf-8", timeout=60)
        if r.returncode == 0:
            out[d] = json.loads(r.stdout)
    return out


def targets() -> list[tuple[str, dict]]:
    now = datetime.now(timezone.utc)
    done = set(load_done())
    return [(d, s) for d, plan in day_files().items() for s in choose(plan["slots"], KEEP, now)
            if s["video_id"] not in done]


def load_done() -> list[str]:
    return json.loads(DONE.read_text(encoding="utf-8")) if DONE.exists() else []


def save_done(ids: list[str]) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    DONE.write_text(json.dumps(sorted(set(load_done()) | set(ids)), indent=1), encoding="utf-8")


def mark(repo: Path) -> int:
    done, n = set(load_done()), 0
    for f in sorted((repo / "state" / "days").glob("*.json")):
        raw = f.read_bytes()
        plan = json.loads(raw)
        changed = 0
        for s in plan.get("slots", []):
            if s.get("video_id") in done and s.get("status") == "scheduled":
                s["status"] = "unscheduled"       # not 'open': the autopilot never refills or re-posts it
                changed += 1
        if changed:
            eol = "\r\n" if b"\r\n" in raw else "\n"
            text = json.dumps(plan, indent=1, ensure_ascii=False, sort_keys=True) + ("\n" if raw.endswith(b"\n") else "")
            f.write_bytes(text.replace("\n", eol).encode("utf-8"))
            n += changed
    return n


# ---- Studio -----------------------------------------------------------------------------------------------------
def _rows(page) -> list[tuple[str, str]]:
    """(video id, row text) of every row on the current page."""
    raw = page.eval_on_selector_all("ytcp-video-row", """rows => rows.map(r => {
        const a = r.querySelector("a[href*='/video/']");
        return [(a && a.getAttribute('href')) || '', r.innerText.replace(/\\s+/g, ' ')];
    })""")
    out = []
    for href, text in raw:
        m = re.search(r"/video/([\w-]{11})", href)
        if m:
            out.append((m.group(1), text))
    return out


def _next_page(page) -> bool:
    nxt = page.locator("#navigate-after")
    if not nxt.count() or nxt.first.get_attribute("aria-disabled") == "true":
        return False
    nxt.first.click()
    page.wait_for_timeout(5000)
    return True


def _open_list(page, wait: int = 9000) -> None:
    """Load the Scheduled list; Studio often times out while the laptop renders, so try a few times."""
    from tools import studio_lock
    for attempt in range(4):
        studio_lock.touch()
        try:
            page.goto(LIST_URL, wait_until="domcontentloaded", timeout=180000)
            if "accounts.google.com" in page.url:
                raise SystemExit("Studio is signed out: the owner must sign in once")
            page.locator("ytcp-video-row").first.wait_for(timeout=120000)
            page.wait_for_timeout(wait)
            return
        except Exception:  # noqa: BLE001
            if attempt == 3:
                raise
            page.wait_for_timeout(15000)


def complete(seen: int, footer: str) -> bool:
    """True only when the number of rows read equals Studio's own total ('91–116 of 116')."""
    m = re.search(r"of\s+(?:about\s+)?([\d,]+)\s*$", footer.strip())
    return bool(m) and int(m.group(1).replace(",", "")) == seen


def _scan(page) -> dict[str, str]:
    """Every row of the Scheduled list; stops the job if a page was missed, so nothing is recorded on a guess."""
    _open_list(page)
    seen: dict[str, str] = {}
    while True:
        seen.update(dict(_rows(page)))
        footer = page.locator("ytcp-table-footer").first.inner_text().replace("\n", " ")
        if not _next_page(page):
            break
    if not complete(len(seen), footer):
        raise SystemExit(f"read {len(seen)} rows but the footer says {footer!r}: nothing recorded")
    return seen


def _record(page, want: list[str]) -> list[str]:
    """Targets (future ones only, see targets()) that are no longer on the complete Scheduled list are done."""
    still = _scan(page)
    save_done([v for v in want if v not in still])
    return [v for v in want if v in still]


def _bulk_private(page, ids: list[str]) -> None:
    """Tick exactly these rows of the current page, then Edit > Visibility > Private > Update videos."""
    for vid in ids:
        row = page.locator("ytcp-video-row", has=page.locator(f"a[href*='/video/{vid}/']")).first
        row.locator("ytcp-checkbox-lit, #checkbox-container").first.click()
        page.wait_for_timeout(150)
    bar = page.locator("ytcp-bulk-actions").first
    text = bar.inner_text()
    if f"{len(ids)} selected" not in text:
        raise RuntimeError(f"selection mismatch: wanted {len(ids)}, bar says {text[:80]!r}; nothing changed")
    bar.get_by_text("Edit", exact=True).first.click()
    page.wait_for_timeout(1500)
    page.locator("tp-yt-paper-listbox tp-yt-paper-item, ytcp-text-menu tp-yt-paper-item").filter(
        has_text=re.compile(r"^\s*Visibility\s*$")).first.click()
    page.wait_for_timeout(2500)
    edit = re.sub(r"\s+", " ", bar.inner_text())
    if "Visibility Private" not in edit:          # Studio preselects Private; anything else = stop, change nothing
        raise RuntimeError(f"bulk Visibility is not Private ({edit[:120]!r}); nothing changed")
    page.screenshot(path=str(OUT / "before_update.png"))
    page.get_by_role("button", name="Update videos").first.click()
    page.wait_for_timeout(2500)
    dlg = page.locator("ytcp-confirmation-dialog").filter(has_text="Update videos")
    if dlg.count():
        dlg.locator("ytcp-checkbox-lit, #checkbox-container").first.click()
        page.wait_for_timeout(500)
        dlg.get_by_role("button", name="Update videos").first.click()
    page.wait_for_timeout(8000 + 700 * len(ids))


def studio(mode: str, limit: int) -> None:
    from playwright.sync_api import sync_playwright
    from tools import studio_lock, studio_tool as st
    OUT.mkdir(parents=True, exist_ok=True)
    want = [s["video_id"] for _, s in sorted(targets(), key=lambda t: _at(t[1]))][:limit]
    with sync_playwright() as p:
        ctx, page = st._open(p)
        page.set_default_timeout(75000)                      # renders share the CPU: 20 s clicks time out
        try:
            if mode == "probe":
                _open_list(page, 10000)
                rows = _rows(page)
                page.screenshot(path=str(OUT / "probe.png"))
                print(f"{len(rows)} rows on page 1; {len(set(want) & {r for r, _ in rows})} of them are targets")
                for vid, text in rows[:5]:
                    print(vid, text[:160])
                return
            todo = list(want)               # ones an interrupted run already did drop out at the first _record
            print(f"{len(todo)} to do, soonest first", flush=True)
            for batch in range(1, 21):
                if not todo:
                    break
                try:
                    _open_list(page)
                    while True:
                        here = [v for v, t in _rows(page) if v in todo and "Scheduled" in t]
                        if here or not _next_page(page):
                            break
                    if here:
                        _bulk_private(page, here)
                    left = _record(page, todo)
                except Exception as e:  # noqa: BLE001         a slow page: the next round re-reads the list anyway
                    print(f"batch {batch}: retrying after {type(e).__name__}", flush=True)
                    page.wait_for_timeout(20000)
                    continue
                print(f"batch {batch}: asked for {len(here)}, verified {len(todo) - len(left)}, {len(left)} left", flush=True)
                todo = left
            page.screenshot(path=str(OUT / "after.png"))
            print(f"verified unscheduled: {len(want) - len(todo)} of {len(want)}")
        finally:
            ctx.close()


def main() -> None:
    mode = sys.argv[1] if len(sys.argv) > 1 else "plan"
    limit = int(sys.argv[sys.argv.index("--limit") + 1]) if "--limit" in sys.argv else 10**6
    if mode == "plan":
        got = targets()
        now = datetime.now(timezone.utc)
        for d, plan in day_files().items():
            total = sum(s.get("type") == "short" and s.get("status") == "scheduled" for s in plan["slots"])
            drop = [s for x, s in got if x == d]
            kinds = {k: sum(s.get("kind") == k for s in drop) for k in RANK}
            print(f"{d}: {total} scheduled Shorts, unschedule {len(drop)} {kinds}, stays {total - len(drop)}")
        print(f"total to unschedule: {len(got)} (at {now:%H:%M} UTC)")
    elif mode in ("probe", "apply"):
        studio(mode, limit)
    elif mode == "mark":
        print(f"marked {mark(Path(sys.argv[2]))} slot(s) unscheduled")
    else:
        raise SystemExit(__doc__)


if __name__ == "__main__":
    main()
