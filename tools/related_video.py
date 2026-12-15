"""Shorts -> long funnel: set the Studio 'Related video' link of scheduled Luxury Lane Shorts to a long video.

    python -m tools.related_video --to <long id> --days 2026-12-15,2026-12-16 [--every 2] [--dry]

A Short with a Related video shows a tappable link to that long under the Short (Studio, Details, right column).
The Shorts are read from origin's state/days/<day>.json (scheduled Shorts with a video id). --every 2 links every
second Short by publish time (the others are the control group for experiment E13 in rocky/experiments.md).
Done Shorts are remembered in work/related/done.json and never touched twice. Only the Related video box is
changed; it never deletes anything. Runs in the hidden Studio browser (tools.studio_tool)."""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DONE = ROOT / "work" / "related" / "done.json"


def day_shorts(day: str, ref: str = "origin/main") -> list[dict]:
    """Scheduled Shorts (with a video id) of one day file, read from git `ref` (origin holds the autopilot's state)."""
    try:
        txt = subprocess.run(["git", "show", f"{ref}:state/days/{day}.json"], cwd=ROOT, capture_output=True,
                             text=True, encoding="utf-8", check=True).stdout
    except subprocess.CalledProcessError:
        return []
    return [s for s in json.loads(txt).get("slots", [])
            if s.get("type") == "short" and s.get("status") == "scheduled" and s.get("video_id")]


def pick(shorts: list[dict], every: int) -> tuple[list[dict], list[dict]]:
    """(linked, control): Shorts sorted by publish time, every `every`-th one (starting with the first) is linked."""
    shorts = sorted(shorts, key=lambda s: s.get("at", ""))
    linked = [s for i, s in enumerate(shorts) if i % max(every, 1) == 0]
    return linked, [s for s in shorts if s not in linked]


def _box(page) -> str:
    return page.locator("ytcp-dropdown-trigger", has_text="Related video").first.inner_text()


def state_title(long_id: str, ref: str = "origin/main") -> str:
    """Title of a long from the day files (the autopilot writes it when it schedules the long); '' if not found."""
    try:
        names = subprocess.run(["git", "ls-tree", "--name-only", f"{ref}:state/days"], cwd=ROOT, capture_output=True,
                               text=True, encoding="utf-8", check=True).stdout.split()
    except subprocess.CalledProcessError:
        return ""
    for name in sorted(names, reverse=True)[:40]:          # newest days first
        try:
            txt = subprocess.run(["git", "show", f"{ref}:state/days/{name}"], cwd=ROOT, capture_output=True,
                                 text=True, encoding="utf-8", check=True).stdout
            slots = json.loads(txt).get("slots", [])
        except (subprocess.CalledProcessError, ValueError):
            continue
        for s in slots:
            if s.get("type") == "long" and s.get("video_id") == long_id and s.get("title"):
                return s["title"]
    return ""


def long_title(page, long_id: str) -> str:
    """The long's title. From the day files first: with a Studio title A/B test running the title box is gone and the
    old selector read the DESCRIPTION instead (2026-12-15: 0 Shorts linked to IoCSXww7xZs)."""
    t = state_title(long_id)
    if t:
        return t
    from tools.studio_tool import _go
    _go(page, f"https://studio.youtube.com/video/{long_id}/edit", 9000)
    t = page.locator("#title-textarea #textbox").first.inner_text(timeout=10000).strip()
    if not t or len(t) > 100:
        raise RuntimeError(f"could not read the title of {long_id}")
    return t


def link(page, short_id: str, title: str) -> str:
    """Set the Related video of one Short to the long with `title`; returns 'set', 'already' or raises."""
    from tools.studio_tool import _go
    _go(page, f"https://studio.youtube.com/video/{short_id}/edit", 9000)
    key = title[:24]
    if key in _box(page):
        return "already"
    page.locator("ytcp-dropdown-trigger", has_text="Related video").first.click()
    page.wait_for_timeout(3000)
    page.locator("input#search-yours").fill(" ".join(title.split()[:5]))
    page.keyboard.press("Enter")
    page.wait_for_timeout(4000)
    page.locator("ytcp-video-pick-dialog-contents ytcp-entity-card", has_text=key).first.click()
    page.wait_for_timeout(2500)
    if key not in _box(page):
        raise RuntimeError(f"{short_id}: picked card did not land in the Related video box")
    page.get_by_role("button", name="Save").first.click(timeout=10000)
    page.wait_for_timeout(5000)
    _go(page, f"https://studio.youtube.com/video/{short_id}/edit", 8000)      # verify by reopening
    if key not in _box(page):
        raise RuntimeError(f"{short_id}: Related video not saved")
    return "set"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--to", required=True, help="long video id")
    ap.add_argument("--days", required=True, help="comma-separated YYYY-MM-DD")
    ap.add_argument("--every", type=int, default=2)
    ap.add_argument("--dry", action="store_true")
    a = ap.parse_args(argv)
    shorts = [s for d in a.days.split(",") for s in day_shorts(d.strip())]
    linked, control = pick(shorts, a.every)
    done = json.loads(DONE.read_text(encoding="utf-8")) if DONE.exists() else {}
    todo = [s for s in linked if s["video_id"] not in done]
    print(f"{len(shorts)} scheduled Shorts: {len(linked)} linked group ({len(todo)} to do), {len(control)} control")
    if a.dry:
        for s in todo:
            print("  ", s["at"], s["video_id"], str(s.get("title"))[:60])
        return 0
    from playwright.sync_api import sync_playwright
    from tools.studio_tool import _open
    DONE.parent.mkdir(parents=True, exist_ok=True)
    fails = 0
    with sync_playwright() as p:
        ctx, page = _open(p)
        try:
            title = long_title(page, a.to)
            print("long:", title)
            for s in todo:
                r = None
                for attempt in range(2):                     # Studio pages sometimes load slowly: one retry
                    try:
                        r = link(page, s["video_id"], title)
                        break
                    except Exception as e:                   # one bad page must not stop the batch
                        err = e
                if r is None:
                    fails += 1
                    print("FAIL", s["video_id"], str(err)[:160])
                    continue
                done[s["video_id"]] = {"to": a.to, "at": s["at"], "result": r}
                DONE.write_text(json.dumps(done, indent=1), encoding="utf-8")
                print(r, s["at"], s["video_id"])
        finally:
            ctx.close()
    ctrl = json.loads((DONE.parent / "control.json").read_text(encoding="utf-8")) if (DONE.parent / "control.json").exists() else {}
    ctrl.update({s["video_id"]: s["at"] for s in control if s["video_id"] not in done})
    ctrl = {k: v for k, v in ctrl.items() if k not in done}
    (DONE.parent / "control.json").write_text(json.dumps(ctrl, indent=1), encoding="utf-8")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
