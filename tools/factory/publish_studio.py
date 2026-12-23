"""Factory publisher: make ONE already-uploaded PRIVATE factory video PUBLIC via Studio (owner yes must be on record).

  python -m tools.factory.publish_studio <channel> <slug>        sets visibility Public + Save, re-reads the edit page to verify
  python -m tools.factory.publish_studio <channel> <slug> --at "2026-12-23 18:30"   schedules it (laptop time) instead
Needs meta.json 'uploaded' (written by upload_studio). Switches Studio back to The Luxury Lane afterwards."""
import json
import re
import sys
import time
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, ".")
from tools.time_jitter import jitter, quarter  # noqa: E402


def studio_when(at: str, now: datetime | None = None) -> tuple[str, str]:
    """'2026-12-23 18:30' -> ('Dec 23, 2026', '6:30 PM'), the text Studio's date and time boxes take."""
    d = datetime.strptime(at, "%Y-%m-%d %H:%M")
    if d < (now or datetime.now()) + timedelta(minutes=20):
        raise SystemExit(f"{at} is not at least 20 minutes in the future")
    return f"{d:%b} {d.day}, {d.year}", f"{d.hour % 12 or 12}:{d:%M} {d:%p}"


def scheduled_ok(text: str, date_text: str, time_text: str, saved_date: str, saved_time: str) -> bool:
    """The edit page must read Scheduled, and the reopened popup must hold the day and time asked for."""
    flat = lambda v: re.sub(r"\s+", "", v).upper()
    return "Scheduled" in text and flat(saved_date) == flat(date_text) and flat(saved_time) == flat(time_text)


def _pick_time(page, at: str) -> None:
    """Inside the open visibility popup: expand Schedule and type the date and time."""
    date_text, time_text = studio_when(at)
    trigger = page.locator("#datepicker-trigger").first
    if not trigger.is_visible():          # an already scheduled video opens expanded: clicking again would close it
        page.locator("#second-container-expand-button, #second-container").first.click(); page.wait_for_timeout(2000)
    trigger.click(); page.wait_for_timeout(1500)
    box = page.locator("ytcp-date-picker input").first
    box.fill(date_text); box.press("Enter"); page.wait_for_timeout(1500)
    clock = page.locator("#time-of-day-container input").first
    clock.click(); clock.fill(time_text); clock.press("Enter"); page.wait_for_timeout(1500)


def publish(vid: str, channel: str = "", at: str = "") -> bool:
    from playwright.sync_api import sync_playwright
    import tools.studio_tool as st
    shots = Path("work/studio_tool"); shots.mkdir(parents=True, exist_ok=True)
    ok = False
    from tools import studio_account
    main_profile = studio_account.use_for(channel)
    with sync_playwright() as p:
        ctx, page = st._open(p)
        page.set_default_timeout(30000)
        try:
            st._go(page, f"https://studio.youtube.com/video/{vid}/edit", 15000)
            page.locator("ytcp-video-metadata-visibility").first.click(); page.wait_for_timeout(2500)
            if at:
                _pick_time(page, at)
                page.screenshot(path=str(shots / f"{vid}_schedule_popup.png"))
                page.get_by_role("button", name=re.compile(r"^(Schedule|Done)$")).last.click(); page.wait_for_timeout(2500)
            else:
                page.locator("tp-yt-paper-radio-button[name='PUBLIC']").first.click(); page.wait_for_timeout(1500)
                page.get_by_role("button", name="Done").last.click(); page.wait_for_timeout(2500)
            page.get_by_role("button", name="Save", exact=True).first.click(); page.wait_for_timeout(8000)
            for b in ("Publish", "Done", "Close"):   # confirmation dialogs, if any
                try:
                    btn = page.get_by_role("button", name=b, exact=True).last
                    if btn.is_visible():
                        btn.click(); page.wait_for_timeout(4000)
                except Exception:
                    pass
            st._go(page, f"https://studio.youtube.com/video/{vid}/edit", 12000)
            txt = page.locator("ytcp-video-metadata-visibility").first.inner_text()
            page.screenshot(path=str(shots / f"{vid}_{'scheduled' if at else 'public'}.png"))
            if at:
                page.locator("ytcp-video-metadata-visibility").first.click(); page.wait_for_timeout(2500)
                trigger = page.locator("#datepicker-trigger").first
                if not trigger.is_visible():
                    page.locator("#second-container-expand-button, #second-container").first.click(); page.wait_for_timeout(2000)
                day = trigger.inner_text().strip()
                clock = page.locator("#time-of-day-container input").first.input_value()
                page.screenshot(path=str(shots / f"{vid}_scheduled_popup.png"))
                page.keyboard.press("Escape"); page.wait_for_timeout(1000)
                ok = scheduled_ok(txt, *studio_when(at), day, clock)
                txt = f"{txt} | saved: {day} {clock}"
            else:
                ok = "Public" in txt
            word = "scheduled" if at else "public"
            print((f"OK {word}: " if ok else "CHECK FAILED: ") + re.sub(r"\s+", " ", txt)[:200])
        finally:
            try:
                if main_profile:
                    st._ensured = False; st.ensure_luxury(page)
            except Exception as e:
                print("ENSURE_LUXURY FAILED:", str(e)[:120])
            ctx.close()
    return ok


def main() -> None:
    ch, slug = sys.argv[1:3]
    at = sys.argv[sys.argv.index("--at") + 1] if "--at" in sys.argv else ""
    if at:
        studio_when(at)      # refuse a bad time before any browser opens
    from tools.factory.upload_studio import frozen
    if frozen(ch):
        raise SystemExit(frozen(ch))
    f = Path("factory/upload") / ch / slug / "meta.json"
    m = json.loads(f.read_text(encoding="utf-8"))
    up = m.get("uploaded") or {}
    if not up.get("id"):
        raise SystemExit("not uploaded yet")
    ok = False
    if at:                   # rule 98: never the same or a round time
        at = jitter(at)
        ok = publish(up["id"], ch, at)
        if not ok:           # a fresh upload is often still being checked and refuses to save: wait, same odd minute again
            time.sleep(120)
            ok = publish(up["id"], ch, at)
        if not ok:           # Studio did not keep the odd minute: use the quarter hour just before it
            at = quarter(at)
    if ok or publish(up["id"], ch, at):
        if at:
            up["visibility"] = "scheduled"; up["scheduled_for"] = at
        else:
            up["visibility"] = "public"; up["published"] = time.strftime("%Y-%m-%d %H:%M")
        m["uploaded"] = up
        f.write_text(json.dumps(m, indent=1, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    main()
