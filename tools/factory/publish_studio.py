"""Factory publisher: make ONE already-uploaded PRIVATE factory video PUBLIC via Studio (owner yes must be on record).

  python -m tools.factory.publish_studio <channel> <slug>        sets visibility Public + Save, re-reads the edit page to verify
Needs meta.json 'uploaded' (written by upload_studio). Switches Studio back to The Luxury Lane afterwards."""
import json
import re
import sys
import time
from pathlib import Path

sys.path.insert(0, ".")


def publish(vid: str) -> bool:
    from playwright.sync_api import sync_playwright
    import tools.studio_tool as st
    shots = Path("work/studio_tool"); shots.mkdir(parents=True, exist_ok=True)
    ok = False
    with sync_playwright() as p:
        ctx, page = st._open(p)
        page.set_default_timeout(30000)
        try:
            st._go(page, f"https://studio.youtube.com/video/{vid}/edit", 15000)
            page.locator("ytcp-video-metadata-visibility").first.click(); page.wait_for_timeout(2500)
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
            page.screenshot(path=str(shots / f"{vid}_public.png"))
            ok = "Public" in txt
            print(("OK public: " if ok else "CHECK FAILED: ") + re.sub(r"\s+", " ", txt)[:200])
        finally:
            try:
                st._ensured = False; st.ensure_luxury(page)
            except Exception as e:
                print("ENSURE_LUXURY FAILED:", str(e)[:120])
            ctx.close()
    return ok


def main() -> None:
    ch, slug = sys.argv[1:3]
    from tools.factory.upload_studio import frozen
    if frozen(ch):
        raise SystemExit(frozen(ch))
    f = Path("factory/upload") / ch / slug / "meta.json"
    m = json.loads(f.read_text(encoding="utf-8"))
    up = m.get("uploaded") or {}
    if not up.get("id"):
        raise SystemExit("not uploaded yet")
    if publish(up["id"]):
        up["visibility"] = "public"; up["published"] = time.strftime("%Y-%m-%d %H:%M"); m["uploaded"] = up
        f.write_text(json.dumps(m, indent=1, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    main()
