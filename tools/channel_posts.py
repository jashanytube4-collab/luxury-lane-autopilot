"""Schedules the text Post packs of Deep Space / Rate Desk / Barrel Brief (tools.ds_posts manifests) in YouTube's scheduler.

    python -m tools.channel_posts deepspace --dry     # fill the next post in, do not press Schedule
    python -m tools.channel_posts deepspace           # schedule every unscheduled post of the manifest
    python -m tools.channel_posts ratedesk | barrelbrief

One Studio job at a time (tools.studio_lock). Switches the signed-in account to the channel, schedules, and always
switches Studio back to The Luxury Lane afterwards. Scheduled posts are remembered in work/channel_posts_done.json.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import datetime, timedelta
from pathlib import Path

from tools.time_jitter import FMT, jitter

ROOT = Path(__file__).resolve().parent.parent
DONE = ROOT / "work" / "channel_posts_done.json"
CHANNELS = {"deepspace": ("Deep Space Files", "work/ds_posts"), "ratedesk": ("Rate Desk", "work/ratedesk_posts"),
            "barrelbrief": ("Barrel Brief", "work/barrelbrief_posts")}


def load_manifest(key: str) -> list[dict]:
    return json.loads((ROOT / CHANNELS[key][1] / "manifest.json").read_text(encoding="utf-8"))


def pending(key: str, now: datetime | None = None, days: int = 3) -> list[tuple[datetime, dict]]:
    now = now or datetime.now()
    try:
        done = set(json.loads(DONE.read_text(encoding="utf-8")))
    except (OSError, ValueError):
        done = set()
    out = []
    for p in load_manifest(key):
        when = datetime.fromisoformat(f"{p['date']}T{p['time']}")
        pid = f"{key}:{p['date']}_{p['time']}"
        if pid not in done and now + timedelta(minutes=30) < when < now + timedelta(days=days + 1):
            # rule 98: not the same clock time daily; the post picker only offers quarter hours
            moved = jitter(when.strftime(FMT), now=now, step=15)
            out.append((datetime.strptime(moved, FMT), p))
    return sorted(out, key=lambda x: x[0])


def picture(post: dict) -> Path | None:
    """The post's picture as an absolute path (None = text post). A named but missing file stops the run."""
    if not post.get("image"):
        return None
    p = ROOT / post["image"]
    if not p.is_file():
        raise FileNotFoundError(f"post picture missing: {p}")
    return p


def schedule_text(page, when: datetime, caption: str, dry: bool, posts_url: str, image: Path | None = None) -> None:
    from tools.post_helper import _time_label
    page.goto(posts_url, wait_until="domcontentloaded")
    box = page.locator("ytd-backstage-post-dialog-renderer").first
    editor = box.locator("#contenteditable-root:visible").first
    try:
        editor.wait_for(timeout=15000)
    except Exception as _e:
        if type(_e).__name__ != "TimeoutError":
            raise                              # the box starts collapsed: click "What's on your mind?"
        bb = box.bounding_box()
        page.mouse.click(bb["x"] + 120, bb["y"] + 78)
        editor.wait_for(timeout=15000)
    if image:
        box.locator("#image-button button:visible").first.click()
        page.locator("input[type=file]").last.set_input_files(str(image))
        box.get_by_role("button", name="Edit preview").first.wait_for(timeout=60000)   # the picture has uploaded
    editor.click()
    for i, line in enumerate(caption.strip().split("\n")):
        if i:
            page.keyboard.press("Shift+Enter")
        if line:
            page.keyboard.insert_text(line)
    box.get_by_role("button", name="Action menu").first.click()
    page.locator("ytd-menu-service-item-renderer:visible", has_text="Schedule post").first.click()
    page.locator("#date-picker:visible").first.click()
    field = page.locator("input#textbox:visible").first
    field.fill(when.strftime("%b %d, %Y").replace(" 0", " "))
    field.press("Enter")
    page.locator("#time-picker:visible").first.click()
    page.locator("tp-yt-paper-item:visible").filter(has_text=_time_label(when)).first.click()
    shown_date = page.locator("#date-picker:visible").first.inner_text().strip()
    shown_time = page.locator("#time-picker:visible").first.inner_text().strip().replace("\u202f", " ")
    if shown_date != when.strftime("%b %d, %Y").replace(" 0", " ") or not _time_label(when).match(shown_time):
        raise RuntimeError(f"date/time did not stick: {shown_date} {shown_time}")
    if caption.strip().splitlines()[0][:20] not in editor.inner_text():
        raise RuntimeError("caption did not go in")
    if dry:
        page.screenshot(path=str(ROOT / "work" / "channel_posts_dry.png"))
        return
    box.locator("#submit-button button").first.click()
    page.wait_for_timeout(5000)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("channel", choices=sorted(CHANNELS))
    ap.add_argument("--dry", action="store_true")
    ap.add_argument("--days", type=int, default=3)
    a = ap.parse_args()
    name = CHANNELS[a.channel][0]
    todo = pending(a.channel, days=a.days)
    if a.dry:
        todo = todo[:1]
    print(f"{len(todo)} posts to schedule on {name}")
    if not todo:
        return
    from tools import studio_lock, studio_tool as st
    from tools.channel_numbers import switch, channel_id
    studio_lock.acquire("channel_posts", wait=1500)
    import atexit
    atexit.register(studio_lock.release)
    from playwright.sync_api import sync_playwright   # lazy: CI runner has no playwright
    with sync_playwright() as p:
        ctx, page = st._open(p)
        page.set_default_timeout(30000)
        try:
            switch(page, name)
            cid = channel_id(name)
            if not cid:
                sys.exit("channel id unknown after switch")
            url = f"https://www.youtube.com/channel/{cid}/posts"
            # the main site keeps its own active channel: switch it too (Studio's switch does not move it)
            page.goto("https://www.youtube.com/channel_switcher?next=%2Faccount&feature=settings", wait_until="domcontentloaded")
            page.wait_for_timeout(4000)
            try:
                page.locator("ytd-account-item-renderer").filter(has_text=name).first.click(timeout=10000)
                page.wait_for_timeout(5000)
            except Exception:  # noqa: BLE001
                page.screenshot(path=str(ROOT / "work" / "channel_posts_switch.png"))
                print("switcher click failed, see work/channel_posts_switch.png")
            for k, (when, post) in enumerate(todo, 1):
                try:
                    schedule_text(page, when, post["caption"], a.dry, url, picture(post))
                except Exception as e:  # noqa: BLE001
                    print(f"[{k}/{len(todo)}] {when:%a %d %b %H:%M} FAILED, stopping: {str(e)[:200]}")
                    page.screenshot(path=str(ROOT / "work" / "channel_posts_error.png"))
                    break
                if a.dry:
                    print(f"rehearsal OK for {when:%a %d %b %H:%M} (screenshot work/channel_posts_dry.png), nothing scheduled")
                    break
                try:
                    done = set(json.loads(DONE.read_text(encoding="utf-8")))
                except (OSError, ValueError):
                    done = set()
                done.add(f"{a.channel}:{post['date']}_{post['time']}")
                DONE.write_text(json.dumps(sorted(done)), encoding="utf-8")
                print(f"[{k}/{len(todo)}] scheduled {when:%a %d %b %H:%M} IST")
                time.sleep(3)
        finally:
            st._ensured = False
            try:
                st.ensure_luxury(page)
            except Exception:  # noqa: BLE001
                pass
            ctx.close()


if __name__ == "__main__":
    main()
