"""Start a Studio 'Test and compare' THUMBNAIL test on a video (owner rule 66: A/B test the thumbnail of every long).

    python -m tools.ab_thumb <video id> <thumb2.jpg> [<thumb3.jpg>] [--dry]
    python -m tools.ab_thumb <video id> --title "Title 2" ["Title 3"] [--dry]     TITLE test instead (Title only)

Thumbnail 1 is the video's current thumbnail (Studio fills it in). Runs in the hidden Studio browser (never a window on
the owner's screen). --dry fills the dialog and screenshots it but does not press Set test / Save. Studio picks the
winner by watch time after the test (~7-14 days); read it with `python -m tools.studio_tool video <id>`.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

def sync_playwright():  # lazy: CI self-test has no playwright
    from playwright.sync_api import sync_playwright as _sp
    return _sp()


from tools.studio_tool import SHOTS, _go, _open


def _entry(page):
    """The button under the title that opens the test dialog: 'A/B Testing', renamed 'Experiments' (seen 2026-12-22)."""
    return page.get_by_text(re.compile(r"^\s*(A/B Testing|Experiments)\s*$")).locator("visible=true").first


def _open_dialog(page) -> None:
    """Open the A/B test dialog. Since 2026-12-22 the button first offers 'Dynamic Thumbnails' or 'A/B test'."""
    _entry(page).click(timeout=10000)
    page.wait_for_timeout(4000)
    dlg = page.locator("tp-yt-paper-dialog, ytcp-dialog").last
    pick = dlg.get_by_role("button", name="Select")
    if pick.count() > 1:                  # the second card is 'A/B test' (one winner for everyone)
        pick.last.click(timeout=10000)
        page.wait_for_timeout(3000)


def _check(paths: list[Path]) -> None:
    from PIL import Image
    for p in paths:
        if not p.is_file():
            raise SystemExit(f"thumbnail not found: {p}")
        if p.stat().st_size > 2 * 1024 * 1024:
            raise SystemExit(f"thumbnail over 2 MB (YouTube limit): {p}")
        w, h = Image.open(p).size
        if w < 1280 or abs(w / h - 16 / 9) > 0.02:
            raise SystemExit(f"thumbnail must be 16:9 and >=1280 px wide: {p} is {w}x{h}")


def run(vid: str, thumbs: list[Path], dry: bool = False) -> str:
    _check(thumbs)
    SHOTS.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        ctx, page = _open(p)
        try:
            _go(page, f"https://studio.youtube.com/video/{vid}/edit", 9000)
            _open_dialog(page)
            page.get_by_text("Thumbnail only", exact=True).first.click(timeout=10000)
            page.wait_for_timeout(3000)
            for t in thumbs:                       # 'Add thumbnail' boxes = thumbnail 2, then 3 (1 is the current one)
                with page.expect_file_chooser(timeout=15000) as fc:
                    page.locator("text=Add thumbnail >> visible=true").first.click(timeout=10000)
                fc.value.set_files(str(t))
                page.wait_for_timeout(6000)
            page.screenshot(path=str(SHOTS / f"abthumb_{vid}_filled.png"))
            dlg = page.locator("tp-yt-paper-dialog, ytcp-dialog").last.inner_text()
            if "2nd thumbnail is required" in dlg:
                raise SystemExit(f"upload did not land (see {SHOTS / f'abthumb_{vid}_filled.png'})")
            if dry:
                return f"dry run: dialog filled, nothing saved ({SHOTS / f'abthumb_{vid}_filled.png'})"
            page.get_by_role("button", name="Set test").click(timeout=10000)
            page.wait_for_timeout(6000)
            page.get_by_role("button", name="Save").first.click(timeout=10000)   # the test only starts after Save
            page.wait_for_timeout(8000)
            page.screenshot(path=str(SHOTS / f"abthumb_{vid}.png"))
            _go(page, f"https://studio.youtube.com/video/{vid}/edit", 9000)      # reload: is a test now attached?
            page.screenshot(path=str(SHOTS / f"abthumb_{vid}_after.png"))
            body = page.locator("body").inner_text()
            ok = "Running" in body               # the Thumbnail box shows the A/B split + 'Running...' (seen 2026-12-14)
            if not ok:                           # scheduled (not yet public) videos: the report says the test waits
                _entry(page).click()
                page.wait_for_timeout(5000)
                body = page.locator("body").inner_text()
                page.screenshot(path=str(SHOTS / f"abthumb_{vid}_report.png"))
                if "started yet" in body or "will start once" in body:
                    return f"test set, starts when the video goes public (check {SHOTS / f'abthumb_{vid}_report.png'})"
            return ("test set" if ok else "saved, but no running-test text found") + \
                f" (check {SHOTS / f'abthumb_{vid}_after.png'})"
        finally:
            ctx.close()


def run_title(vid: str, titles: list[str], dry: bool = False) -> str:
    """Title-only test: title 1 is the video's current title; titles 2 (and 3) are typed into the dialog."""
    for t in titles:
        if not t.strip() or len(t) > 100:
            raise SystemExit(f"title must be 1-100 characters: {t!r}")
    SHOTS.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        ctx, page = _open(p)
        try:
            _go(page, f"https://studio.youtube.com/video/{vid}/edit", 9000)
            _open_dialog(page)
            page.get_by_text("Title only", exact=True).first.click(timeout=10000)
            page.wait_for_timeout(3000)
            dlg = page.locator("tp-yt-paper-dialog, ytcp-dialog").last
            for i, t in enumerate(titles, start=2):       # boxes 'Add title 2' / 'Add title 3' (seen 2026-12-15)
                box = dlg.locator(f"#textbox[aria-label='Add title {i}']").first
                box.click(timeout=10000)
                box.fill(t)
                page.wait_for_timeout(1500)
            page.screenshot(path=str(SHOTS / f"abtitle_{vid}_filled.png"))
            if "2nd title is required" in dlg.inner_text():
                raise SystemExit(f"title 2 did not land (see {SHOTS / f'abtitle_{vid}_filled.png'})")
            if dry:
                return f"dry run: dialog filled, nothing saved ({SHOTS / f'abtitle_{vid}_filled.png'})"
            page.get_by_role("button", name="Set test").click(timeout=10000)
            page.wait_for_timeout(6000)
            page.get_by_role("button", name="Save").first.click(timeout=10000)   # the test only starts after Save
            page.wait_for_timeout(8000)
            _go(page, f"https://studio.youtube.com/video/{vid}/edit", 9000)
            page.screenshot(path=str(SHOTS / f"abtitle_{vid}_after.png"))
            body = page.locator("body").inner_text()
            ok = "A/B Testing titles" in body and all(t in body for t in titles)
            return ("title test set" if ok else "saved, but the title test is not visible") + \
                f" (check {SHOTS / f'abtitle_{vid}_after.png'})"
        finally:
            ctx.close()


def run_both(vid: str, title: str, thumb: Path, dry: bool = False) -> str:
    """'Title and thumbnail' test: variant 1 is what the video has now, variant 2 is the new title with the new picture."""
    if not title.strip() or len(title) > 100:
        raise SystemExit(f"title must be 1-100 characters: {title!r}")
    _check([thumb])
    SHOTS.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        ctx, page = _open(p)
        try:
            _go(page, f"https://studio.youtube.com/video/{vid}/edit", 9000)
            _open_dialog(page)
            page.get_by_text("Title and thumbnail", exact=True).first.click(timeout=10000)
            page.wait_for_timeout(3000)
            dlg = page.locator("tp-yt-paper-dialog, ytcp-dialog").last
            box = dlg.locator("#textbox[aria-label*='itle 2']").first
            box.click(timeout=10000)
            box.fill(title)
            page.wait_for_timeout(1500)
            with page.expect_file_chooser(timeout=15000) as fc:
                dlg.locator("text=Add thumbnail >> visible=true").first.click(timeout=10000)
            fc.value.set_files(str(thumb))
            page.wait_for_timeout(6000)
            page.screenshot(path=str(SHOTS / f"abboth_{vid}_filled.png"))
            if dry:
                return f"dry run: dialog filled, nothing saved ({SHOTS / f'abboth_{vid}_filled.png'})"
            page.get_by_role("button", name="Set test").click(timeout=10000)
            page.wait_for_timeout(6000)
            page.get_by_role("button", name="Save").first.click(timeout=10000)   # the test only starts after Save
            page.wait_for_timeout(8000)
            _go(page, f"https://studio.youtube.com/video/{vid}/edit", 9000)
            page.screenshot(path=str(SHOTS / f"abboth_{vid}_after.png"))
            body = page.locator("body").inner_text()
            ok = "A/B Testing" in body and title in body
            return ("test set" if ok else "saved, but the test is not visible") + f" (check {SHOTS / f'abboth_{vid}_after.png'})"
        finally:
            ctx.close()


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if a != "--dry"]
    if len(args) >= 4 and args[1] == "--both":
        print(run_both(args[0], args[2], Path(args[3]), dry="--dry" in sys.argv))
        raise SystemExit(0)
    if len(args) >= 3 and args[1] == "--title":
        print(run_title(args[0], args[2:4], dry="--dry" in sys.argv))
        raise SystemExit(0)
    if len(args) < 2:
        raise SystemExit(__doc__)
    print(run(args[0], [Path(a) for a in args[1:3]], dry="--dry" in sys.argv))
