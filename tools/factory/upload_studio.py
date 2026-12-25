"""Factory uploader: upload ONE staged video (factory/upload/<channel>/<slug>/meta.json) to its channel as PRIVATE via Studio.
Never publishes. No Claude needed.

  python -m tools.factory.upload_studio <channel> <slug>          dry run: prints what would be uploaded + checks
  python -m tools.factory.upload_studio <channel> <slug> --go     upload PRIVATE, then verify on the video's edit page
  python -m tools.factory.upload_studio <channel> <slug> --fix-tags   re-type the tags on an uploaded video + verify

Rules: meta must be ready + thumbnail_reviewed, no 'uploaded' entry yet (never uploads twice). The video id is written into
meta.json ('uploaded') as soon as Studio shows it. Title, description, tags, thumbnail, not-made-for-kids, altered content
(meta.altered_content truthy -> Yes) are set in the upload dialog. Comments cannot be pinned on a PRIVATE video: credits_full.txt
must be pinned when the owner makes it public (meta 'pin_on_publish'). Afterwards Studio is switched back to The Luxury Lane
(studio_tool.ensure_luxury: Studio keeps ONE active channel and other tools read the wrong list otherwise).
Screenshots: factory/upload/<channel>/<slug>/studio_*.png."""
import json
import re
import sys
import time
from pathlib import Path

sys.path.insert(0, ".")
ROOT = Path("factory/upload")


def load(ch: str, slug: str) -> tuple[Path, dict]:
    d = ROOT / ch / slug
    return d, json.loads((d / "meta.json").read_text(encoding="utf-8"))


REGISTRY = Path("factory/registry.json")


def frozen(ch: str) -> str:
    """Rule 92: factory channels hosted on the old Google account (registry account 1) get nothing new. Returns why, or ''."""
    for r in json.loads(REGISTRY.read_text(encoding="utf-8")):
        if r.get("key") == ch and r.get("account") == 1:
            return f"{ch} is frozen (rule 92: hosted on Google account 1, make it on a channel of another account)"
    return ""


PICTURE_GATED = ("scamautopsy", "empirechronicle")  # archive footage: grey or soft stretches must not go out


def picture_gate(ch: str, video: str) -> str:
    """Owner 2026-12-22: no black-and-white / soft archive videos. Returns why the video is refused, or ''."""
    if ch not in PICTURE_GATED:
        return ""
    from tools import picture_qa
    rep = picture_qa.judge(picture_qa.measure(video))
    if rep["pass"]:
        return ""
    return f"picture quality FAIL: grey {rep['grey_share']:.0%}, soft {rep['soft_share']:.0%} (python -m tools.picture_qa \"{video}\")"


def problems(m: dict) -> list[str]:
    out = []
    if not m.get("ready"):
        out.append("meta not ready")
    if not m.get("thumbnail_reviewed"):
        out.append("thumbnail not reviewed")
    if m.get("uploaded"):
        out.append(f"already uploaded: {m['uploaded']}")
    if m.get("visibility") != "private":
        out.append("visibility must be private")
    for k in ("video", "thumbnail"):
        if not Path(m.get(k, "")).exists():
            out.append(f"{k} file missing")
    if len(m.get("title", "")) > 100 or not m.get("title"):
        out.append("title empty or > 100 chars")
    if len(m.get("description", "")) > 5000:
        out.append("description > 5000 chars")
    if re.search(r"[<>]", m.get("title", "") + m.get("description", "")):
        out.append("< or > in title/description (Studio rejects them)")
    if sum(len(t) + 1 for t in m.get("tags", [])) > 480:
        out.append("tags > 480 chars")
    if not str(m.get("channel_id", "")).startswith("UC"):
        out.append("no channel_id")
    return out


def dlg(page) -> str:
    try:
        return page.locator("ytcp-uploads-dialog").inner_text()[:4000]
    except Exception:
        return ""


def set_tags(page, tags: list[str], scope: str) -> int:
    """Type tags key by key (fill()/insert_text leave plain text that Studio never turns into tags: 0/500, 2026-12-02).
    Returns the number of tag chips Studio shows afterwards."""
    tag = page.locator(f"{scope} #tags-container input, {scope} input[aria-label*='Tags' i]").first
    for _ in range(60):    # remove existing chips first (a re-run must not keep wrong/merged tags)
        x = page.locator(f"{scope} #tags-container ytcp-chip #delete-icon, {scope} #tags-container ytcp-chip tp-yt-iron-icon").first
        if not x.count():
            break
        x.click(); page.wait_for_timeout(120)
    tag.click()
    page.keyboard.press("Control+A"); page.keyboard.press("Backspace")
    for t in tags:
        page.keyboard.type(t, delay=15); page.keyboard.press("Comma"); page.wait_for_timeout(150)
    page.wait_for_timeout(1000)
    return page.evaluate(f"() => document.querySelectorAll('{scope} #tags-container ytcp-chip, {scope} ytcp-chip-bar ytcp-chip').length")


def fix_tags(d: Path, m: dict) -> None:
    """Set the tags on an already uploaded video's edit page (Save), then verify after reload."""
    from playwright.sync_api import sync_playwright
    import tools.studio_tool as st
    vid = m["uploaded"]["id"]
    with sync_playwright() as p:
        ctx, page = st._open(p)
        try:
            st._go(page, f"https://studio.youtube.com/video/{vid}/edit", 15000)
            page.get_by_text("Show more", exact=True).first.click(); page.wait_for_timeout(2500)
            print("chips before save:", set_tags(page, m.get("tags", []), "ytcp-video-metadata-editor"))
            page.get_by_role("button", name="Save").first.click(); page.wait_for_timeout(6000)
            st._go(page, f"https://studio.youtube.com/video/{vid}/edit", 15000)
            page.get_by_text("Show more", exact=True).first.click(); page.wait_for_timeout(2500)
            n = page.evaluate("() => document.querySelectorAll('ytcp-video-metadata-editor #tags-container ytcp-chip').length")
            print(f"VERIFY tags after reload: {n}/{len(m.get('tags', []))}")
            page.screenshot(path=str(d / "studio_tags.png"), full_page=True)
        finally:
            try:
                st._ensured = False; st.ensure_luxury(page); print("studio switched back to The Luxury Lane")
            except Exception as e:
                print("ENSURE_LUXURY FAILED:", str(e)[:150])
            ctx.close()


def upload(d: Path, m: dict) -> str:
    from playwright.sync_api import sync_playwright
    import tools.studio_tool as st
    shot = lambda page, n: page.screenshot(path=str(d / f"studio_{n}.png"), full_page=True)
    vid = ""
    from tools import studio_account
    main_profile = studio_account.use_for(m.get("channel", ""))
    with sync_playwright() as p:
        ctx, page = st._open(p)
        page.set_default_timeout(30000)
        try:
            st._go(page, f"https://studio.youtube.com/channel/{m['channel_id']}/videos/upload?d=ud", 12000)
            page.wait_for_timeout(3000)
            page.locator("input[type=file]").first.set_input_files(m["video"])
            page.locator("#title-textarea #textbox").wait_for(timeout=180000)
            page.wait_for_timeout(3000)
            if "Daily upload limit reached" in dlg(page):
                raise RuntimeError(f"DAILY UPLOAD LIMIT on {m.get('channel')}: retry 24 h after the first upload of the day")
            t = page.locator("#title-textarea #textbox"); t.click(); page.keyboard.press("Control+A")
            page.keyboard.insert_text(m["title"])
            ds = page.locator("#description-textarea #textbox"); ds.click(); page.keyboard.press("Control+A")
            page.keyboard.insert_text(m["description"])
            try:
                page.locator("input#file-loader").set_input_files(m["thumbnail"]); page.wait_for_timeout(5000)
                # not proof: a channel MANAGER cannot set custom thumbnails, Studio then ignores the file silently
                print("thumb file given (confirm on the edit page)")
            except Exception as e:
                print("THUMB NOT SET:", str(e)[:120])
            page.locator("tp-yt-paper-radio-button[name='VIDEO_MADE_FOR_KIDS_NOT_MFK']").click()
            try:
                page.locator("ytcp-uploads-dialog #toggle-button").first.click(); page.wait_for_timeout(2000)
            except Exception as e:
                print("show more failed:", str(e)[:100])
            alt = "VIDEO_HAS_ALTERED_CONTENT_YES" if m.get("altered_content") else "VIDEO_HAS_ALTERED_CONTENT_NO"
            r = page.locator(f"tp-yt-paper-radio-button[name='{alt}']")
            if r.count():
                r.first.click(); print("altered content:", alt.rsplit("_", 1)[-1])
            else:
                print("ALTERED RADIO NOT FOUND (set it on the video page)")
            try:
                print("tags set:", set_tags(page, m.get("tags", []), "ytcp-uploads-dialog"))
            except Exception as e:
                print("TAGS NOT SET:", str(e)[:120])
            shot(page, "details")
            for _ in range(3):
                page.locator("#next-button").click(); page.wait_for_timeout(2500)
            page.locator("tp-yt-paper-radio-button[name='PRIVATE']").click(); page.wait_for_timeout(1500)
            # the link can read "Creating link..." for a while; closing before it exists loses the upload (ds181-tabby)
            for _ in range(60):
                mm = re.search(r"(?:youtu\.be/|youtube\.com/shorts/)([\w-]{11})", dlg(page))   # Shorts show /shorts/<id>
                if mm:
                    break
                page.wait_for_timeout(3000)
            vid = mm.group(1) if mm else ""
            print("video id:", vid or "?")
            if vid:
                m["uploaded"] = {"id": vid, "when": time.strftime("%Y-%m-%d %H:%M"), "visibility": "private"}
                m["pin_on_publish"] = "credits_full.txt" if (d / "credits_full.txt").exists() else ""
                (d / "meta.json").write_text(json.dumps(m, indent=1, ensure_ascii=False), encoding="utf-8")
            shot(page, "visibility")
            t0 = time.time()
            while time.time() - t0 < 5400:
                u = re.search(r"Uploading[^\n]*", dlg(page))
                if not u:
                    break
                print(u.group(0)[:60], flush=True); page.wait_for_timeout(20000)
            print("upload state:", re.sub(r"\s+", " ", dlg(page))[:200].encode("ascii", "replace").decode())
            page.locator("#done-button").click(); page.wait_for_timeout(8000)
            shot(page, "done")
            if vid:   # verify on the edit page
                st._go(page, f"https://studio.youtube.com/video/{vid}/edit", 15000)
                txt = page.locator("body").inner_text()
                ok_title = m["title"][:40] in txt
                ok_priv = "Private" in txt
                print(f"VERIFY title={ok_title} private={ok_priv}")
                shot(page, "verify")
        except Exception:
            try:    # a popup over the dialog is invisible in the log: keep the picture
                page.screenshot(path=str(d / "studio_error.png"))
            except Exception:  # noqa: BLE001
                pass
            raise
        finally:
            try:
                if main_profile:
                    st._ensured = False
                    st.ensure_luxury(page)
                    print("studio switched back to The Luxury Lane")
            except Exception as e:
                print("ENSURE_LUXURY FAILED:", str(e)[:150])
            ctx.close()
    return vid


def main() -> None:
    a = [x for x in sys.argv[1:] if not x.startswith("--")]
    if len(a) != 2:
        raise SystemExit(__doc__)
    if "--fix-tags" not in sys.argv and frozen(a[0]):   # before the meta is even read
        raise SystemExit(frozen(a[0]))
    d, m = load(*a)
    if "--fix-tags" in sys.argv:
        return fix_tags(d, m)
    pr = problems(m)
    if not pr:
        why = picture_gate(a[0], m["video"])
        pr = [why] if why else []
    print(f"{a[0]}/{a[1]} -> {m.get('channel_id')} | {m.get('title')}\n  tags {len(m.get('tags', []))}, "
          f"desc {len(m.get('description', ''))} chars, problems: {pr or 'none'}")
    if pr:
        raise SystemExit(1)
    if "--go" not in sys.argv:
        print("dry run (add --go to upload PRIVATE)")
        return
    print("uploaded:", upload(d, m) or "NO ID")


if __name__ == "__main__":
    main()
