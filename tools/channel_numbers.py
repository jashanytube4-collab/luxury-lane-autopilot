"""Read REAL numbers of the four focus channels from Studio (hidden browser) and write rocky/channel_stats.json.

python -m tools.channel_numbers [--no-write] [--ram-wait SEC] [name ...]
  names default: Deep Space Files, Barrel Brief, Rate Desk, The Luxury Lane

Reliability (rule 81a):
  * RAM precondition: >= MIN_RAM_GB free, else wait up to --ram-wait (default 120 s) and then EXIT 'deferred' (never hang,
    never load Studio into swap); the previous numbers stay untouched and the next keepbusy round retries.
  * hard wall-clock timeout: the browser work runs in a worker process killed after WALL_S (< 5 min); channels finished
    before the kill are kept (worker appends each channel to a partial file).
  * screenshot fallback: a number that cannot be parsed keeps the page text + a PNG in work/channel_numbers/ (read by Claude).
  * per channel: subs, public watch hours (365 d), views 7/28 d, impressions + CTR (28 d). Switches Studio back to The Luxury Lane.
Read-only: never changes a setting. One Studio job at a time (shared profile, tools/studio_lock)."""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import time
from datetime import date, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
NAMES = ["Deep Space Files", "Barrel Brief", "Rate Desk", "The Luxury Lane"]
SLUG = {"Deep Space Files": "deepspace", "Barrel Brief": "barrelbrief", "Rate Desk": "ratedesk", "The Luxury Lane": "luxurylane"}
MIN_RAM_GB = 2.0
WALL_S = 280                      # parent kills the worker after this (< 5 min)
SHOTS = ROOT / "work" / "channel_numbers"
STATS = ROOT / "rocky" / "channel_stats.json"
PARTIAL = SHOTS / "partial.jsonl"
NOWIN = getattr(subprocess, "CREATE_NO_WINDOW", 0)


# ------------------------------------------------------------------ pure helpers (unit-tested)
def num(s: str) -> float:
    s = s.replace(",", "").strip()
    if s.endswith("Cr"):                       # Indian grouping used by Studio in en-IN: L = lakh, Cr = crore
        return float(s[:-2]) * 10000000
    mult = 1000 if s[-1:] in ("K", "k") else 1000000 if s[-1:] in ("M", "m") else 100000 if s[-1:] == "L" else 1
    return float(s.rstrip("KkMmL%")) * mult


def parse_overview(t: str) -> dict:
    out = {}
    m = re.search(r"Current subscribers\s*\n\s*([\d.,]+(?:Cr|[KML])?)", t)
    out["subs"] = int(num(m.group(1))) if m else None
    m = re.search(r"Views\s*\t?\s*\n?\s*([\d.,]+(?:Cr|[KML])?)", t)
    out["views"] = int(num(m.group(1))) if m else None
    m = re.search(r"Estimated revenue\s*\n?\s*[₹$]\s*([\d.,]+(?:Cr|[KML])?)", t)
    out["revenue"] = int(num(m.group(1))) if m else None          # money lines: rocky_mind alarm uses channel-level revenue, not 'last 7 longs'
    return out


def parse_reach(t: str) -> dict:
    out = {"impressions": None, "ctr": None}
    m = re.search(r"(?:Thumbnail impressions|Impressions)\s*(?:\t|\n)\s*([\d.,]+(?:Cr|[KML])?)", t)
    if m:
        out["impressions"] = int(num(m.group(1)))
    m = re.search(r"click-through rate\s*(?:\t|\n)\s*([\d.,]+)\s*%", t, re.I)
    if m:
        out["ctr"] = float(m.group(1).replace(",", ""))
    return out


def parse_hours(t: str) -> dict:
    out = {"hours": None, "earn_data_as_of": None}
    m = re.search(r"([\d.,]+(?:Cr|[KML])?)\s*qualified watch hours", t)
    if m:
        out["hours"] = num(m.group(1))
    m = re.search(r"Showing data as of:\s*([A-Za-z]+ \d+, \d{4})", t)
    if m:
        out["earn_data_as_of"] = m.group(1)
    return out


def free_ram_gb() -> float:
    try:
        import psutil
        return psutil.virtual_memory().available / 2 ** 30
    except Exception:  # noqa: BLE001
        return 99.0


def wait_for_ram(max_wait: float, need: float = MIN_RAM_GB, sleep=time.sleep, ram=free_ram_gb) -> tuple[bool, float]:
    """(ok, last_free_gb). Polls every 10 s up to max_wait seconds; never blocks longer."""
    t0 = time.time()
    while True:
        r = ram()
        if r >= need:
            return True, r
        if time.time() - t0 >= max_wait:
            return False, r
        sleep(min(10, max(0.0, max_wait - (time.time() - t0))))


def merge_stats(stats: dict, results: list[dict], today: str) -> dict:
    """Write the numbers of this read into the dashboard file (only fields that were read; history +1 per day)."""
    chans = stats.setdefault("channels", {})
    for r in results:
        slug = SLUG.get(r.get("name", ""))
        if not slug or r.get("error") or r.get("subs") is None:
            continue
        c = chans.setdefault(slug, {"history": []})
        c["subs"] = r["subs"]
        if r.get("hours") is not None:
            c["hours"] = r["hours"]
        for k in ("views7", "views28", "revenue28", "impressions28", "ctr28"):
            c[k] = r.get(k)                      # a fresh snapshot: unknown stays null, never an older channel's number
        c["as_of"] = today
        c["source"] = f"Studio read {today} (tools.channel_numbers: dashboard subs, Earn hours as of {r.get('earn_data_as_of') or '?'}, analytics 7/28 d)"
        hist = c.setdefault("history", [])
        row = {"date": today, "subs": c["subs"], "hours": c.get("hours")}
        if hist and hist[-1].get("date") == today:
            hist[-1] = row
        else:
            hist.append(row)
    return stats


# ------------------------------------------------------------------ browser worker
def _wait_text(page, pattern: str, timeout_s: float = 25) -> str:
    t0 = time.time()
    t = ""
    while time.time() - t0 < timeout_s:
        try:
            t = page.locator("body").inner_text()
        except Exception:  # noqa: BLE001
            t = ""
        if re.search(pattern, t):
            return t
        page.wait_for_timeout(1500)
    return t


def name_shown(text: str, want: str) -> bool:
    """Studio left panel/header says 'Channel\\n<name>' (managed) or 'Your channel\\n<name>' (own channel)."""
    return re.search(r"(?:Your channel|Channel)\s*\n\s*" + re.escape(want) + r"\b", text[:1200]) is not None


def _shown_name(page, want: str, tries: int = 6) -> str:
    for _ in range(tries):
        if name_shown(page.locator("body").inner_text(), want):
            return want
        page.wait_for_timeout(2500)
    return ""


IDS = SHOTS / "ids.json"
KNOWN_IDS = {"The Luxury Lane": "UCkpQ81nmE2JAjW3qcpn-zkQ", "Deep Space Files": "UCMS6FKbJTtbwM_hKOeKEMDQ",
             "Rate Desk": "UCWsm0T2xHYnAMtRDZgcRImg"}


def channel_id(name: str) -> str:
    try:
        cache = json.loads(IDS.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        cache = {}
    return cache.get(name) or KNOWN_IDS.get(name, "")


def _remember_id(name: str, url: str) -> None:
    m = re.search(r"/channel/(UC[\w-]{22})", url)
    if not m:
        return
    try:
        cache = json.loads(IDS.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        cache = {}
    if cache.get(name) != m.group(1):
        cache[name] = m.group(1)
        SHOTS.mkdir(parents=True, exist_ok=True)
        IDS.write_text(json.dumps(cache), encoding="utf-8")


def switch(page, name: str) -> None:
    # fast paths: direct Studio URL of a managed channel (the account switcher page now often redirects to /account), then 'already shown'
    cid = channel_id(name)
    try:
        page.goto("https://studio.youtube.com/" + (f"channel/{cid}" if cid else ""), wait_until="domcontentloaded", timeout=60000)
        page.wait_for_timeout(3500)
        if "accounts.google.com" in page.url:
            raise SystemExit("Studio is signed out: stop")
        if _shown_name(page, name, tries=9) == name:
            _remember_id(name, page.url)
            return
    except SystemExit:
        raise
    except Exception:  # noqa: BLE001
        pass
    for _ in range(2):
        page.goto("https://www.youtube.com/channel_switcher?next=%2Faccount&feature=settings", wait_until="domcontentloaded")
        page.wait_for_timeout(3500)
        try:
            page.locator("ytd-account-item-renderer").filter(has_text=name).first.click(timeout=10000)
        except Exception:  # noqa: BLE001
            continue
        page.wait_for_timeout(5000)
        page.goto("https://studio.youtube.com/", wait_until="domcontentloaded", timeout=60000)
        page.wait_for_timeout(4000)
        if "accounts.google.com" in page.url:
            raise SystemExit("Studio is signed out: stop")
        if _shown_name(page, name) == name:
            _remember_id(name, page.url)
            return
    raise RuntimeError(f"could not switch to {name}")


def _shot(page, tag: str, text: str) -> str:
    SHOTS.mkdir(parents=True, exist_ok=True)
    png = SHOTS / f"{tag}.png"
    try:
        page.screenshot(path=str(png), full_page=False)
        (SHOTS / f"{tag}.txt").write_text(text[:6000], encoding="utf-8")
    except Exception:  # noqa: BLE001
        return ""
    return str(png.relative_to(ROOT))


def read(page, name: str) -> dict:
    slug = SLUG.get(name, re.sub(r"\W+", "", name).lower())
    out = {"name": name}
    cid = channel_id(name) or (re.search(r"/channel/(UC[\w-]{22})", page.url) or [None, ""])[1]
    page.goto("https://studio.youtube.com/" + (f"channel/{cid}" if cid else ""), wait_until="domcontentloaded", timeout=60000)
    t = _wait_text(page, r"Current subscribers", 18)
    base = page.url.split("?")[0].rstrip("/")
    if not name_shown(t, name):
        raise RuntimeError(f"Studio shows another channel, not {name}")
    ov = parse_overview(t)
    out["subs"] = ov["subs"]
    if ov["subs"] is None:
        out["screenshot_dashboard"] = _shot(page, f"{slug}_dashboard", t)
    page.goto(base + "/analytics/tab-overview/period-default", wait_until="domcontentloaded", timeout=60000)
    t = _wait_text(page, r"Views\s*\n\s*\d", 25)
    _ov28 = parse_overview(t)
    out["views28"], out["revenue28"] = _ov28["views"], _ov28["revenue"]
    if out["views28"] is None:
        out["screenshot_views28"] = _shot(page, f"{slug}_views28", t)
    try:
        try:
            page.get_by_text("7 days", exact=True).first.click(timeout=4000)
        except Exception:  # noqa: BLE001  own channels show a 'Last 28 days' dropdown instead of tabs
            page.get_by_text(re.compile(r"^Last 28 days$")).first.click(timeout=4000)
            page.wait_for_timeout(800)
            page.get_by_text(re.compile(r"^Last 7 days$")).first.click(timeout=4000)
        page.wait_for_timeout(3500)
        t = _wait_text(page, r"Views\s*\n\s*\d", 10)
        out["views7"] = parse_overview(t)["views"]
    except Exception:  # noqa: BLE001
        out["views7"] = None
    if out["views7"] is None:
        out["screenshot_views7"] = _shot(page, f"{slug}_views7", t)
    page.goto(base + "/analytics/tab-reach_viewers/period-default", wait_until="domcontentloaded", timeout=60000)
    t = _wait_text(page, r"Thumbnail click-through rate\s*\n\s*\d", 18)
    rc = parse_reach(t)
    out["impressions28"], out["ctr28"] = rc["impressions"], rc["ctr"]
    if rc["impressions"] is None:
        if "Key metrics" in t and "Thumbnail" not in t:
            out["reach_note"] = "no impressions card on this channel (Shorts-only or too new)"
        else:
            out["screenshot_reach"] = _shot(page, f"{slug}_reach", t)
    page.goto(base + "/monetization/overview", wait_until="domcontentloaded", timeout=60000)
    t = _wait_text(page, r"qualified watch hours|Showing data as of", 18)
    h = parse_hours(t)
    out["hours"], out["earn_data_as_of"] = h["hours"], h["earn_data_as_of"]
    if h["hours"] is None:
        out["screenshot_hours"] = _shot(page, f"{slug}_hours", t)
    return out


def worker(names: list[str]) -> None:
    from playwright.sync_api import sync_playwright
    from tools.studio_tool import _open
    SHOTS.mkdir(parents=True, exist_ok=True)
    PARTIAL.write_text("", encoding="utf-8")
    t0 = time.time()
    needs_restore = any(n != "The Luxury Lane" for n in names)
    with sync_playwright() as p:
        ctx, page = _open(p)
        page.set_default_timeout(20000)
        try:
            for n in names:
                if time.time() - t0 > WALL_S - 70:      # not enough time left for another channel: leave it for the next round
                    rec = {"name": n, "error": "deferred: out of time budget"}
                else:
                    try:
                        t1 = time.time()
                        switch(page, n)
                        rec = read(page, n)
                        rec["secs"] = round(time.time() - t1)
                    except SystemExit as e:
                        rec = {"name": n, "error": str(e)[:200]}
                        with PARTIAL.open("a", encoding="utf-8") as f:
                            f.write(json.dumps(rec) + "\n")
                        break
                    except Exception as e:  # noqa: BLE001
                        rec = {"name": n, "error": str(e)[:200]}
                with PARTIAL.open("a", encoding="utf-8") as f:
                    f.write(json.dumps(rec, ensure_ascii=False) + "\n")
        finally:
            if needs_restore and time.time() - t0 < WALL_S - 45:
                try:
                    switch(page, "The Luxury Lane")
                except Exception:  # noqa: BLE001
                    pass
            ctx.close()


def _kill_tree(pid: int) -> None:
    subprocess.run(["taskkill", "/T", "/F", "/PID", str(pid)], capture_output=True, creationflags=NOWIN)


def order_names(names: list[str], stats: dict) -> list[str]:
    """Luxury first (Studio already sits on it: no switch), then the channels whose last read is OLDEST, so a time-boxed
    run that cannot reach everybody still rotates fairly across rounds."""
    chans = stats.get("channels", {})
    def key(n):
        if n == "The Luxury Lane":
            return ("", "")
        return ("1", str(chans.get(SLUG.get(n, ""), {}).get("as_of") or ""))
    return sorted(names, key=key)


def main(names: list[str], ram_wait: float = 120, write: bool = True) -> dict:
    ok, free = wait_for_ram(ram_wait)
    if not ok:
        return {"status": "deferred", "reason": f"only {free:.2f} GB RAM free (< {MIN_RAM_GB} GB): retry next round", "results": []}
    SHOTS.mkdir(parents=True, exist_ok=True)
    try:
        names = order_names(names, json.loads(STATS.read_text(encoding="utf-8")))
    except Exception:  # noqa: BLE001
        pass
    proc = subprocess.Popen([sys.executable, "-X", "utf8", "-m", "tools.channel_numbers", "--worker", *names], cwd=ROOT,
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=NOWIN)
    status = "ok"
    try:
        proc.wait(timeout=WALL_S)
    except subprocess.TimeoutExpired:
        _kill_tree(proc.pid)
        status = f"timeout after {WALL_S}s (partial results kept)"
    results = []
    try:
        results = [json.loads(ln) for ln in PARTIAL.read_text(encoding="utf-8").splitlines() if ln.strip()]
    except Exception:  # noqa: BLE001
        pass
    good = [r for r in results if r.get("subs") is not None and not r.get("error")]
    if write and good:
        try:
            stats = json.loads(STATS.read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001
            stats = {"channels": {}}
        merge_stats(stats, good, date.today().isoformat())
        STATS.write_text(json.dumps(stats, indent=1, ensure_ascii=False), encoding="utf-8")
    if not good and status == "ok":
        status = "no_numbers (see screenshots in work/channel_numbers/)"
    return {"status": status, "at": datetime.now().isoformat(timespec="seconds"), "results": results}


if __name__ == "__main__":
    a = sys.argv[1:]
    if a and a[0] == "--worker":
        worker(a[1:] or NAMES)
        sys.exit(0)
    write = "--no-write" not in a
    rw = 120.0
    if "--ram-wait" in a:
        i = a.index("--ram-wait")
        rw = float(a[i + 1])
        del a[i:i + 2]
    names = [x for x in a if not x.startswith("--")] or NAMES
    print(json.dumps(main(names, rw, write), indent=1, ensure_ascii=False))
