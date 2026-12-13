"""Send the newest finished candidate video of each factory channel to the owner on Telegram (small preview, never publishes).
Usage: python -m tools.send_candidates_tg   (hidden background job; 1 ffmpeg at a time, 2 threads)"""
import json
import subprocess
import time
from pathlib import Path

import requests

from tools.factory.notify_ready import _creds, _preview

ROOT = Path(__file__).resolve().parents[1]
# channel -> (folder, caption note). Newest non-test render per channel, picked by hand from factory/out.
PICKS = [
    ("Abyss Archive", "abyssarchive/giant-squid", "all checks passed except upload"),
    ("Barrel Brief", "barrelbrief/oil-below-zero", "all checks passed except upload"),
    ("Boardroom Wars", "boardroomwars/panic-1907-morgan-library", "OLD render; a better cut is on a footage hold"),
    ("Byte Odyssey", "byteodyssey/ariane-5-37-seconds", "all checks passed except upload"),
    ("Empire Chronicle", "empirechronicle/midway-what-really-happened", "older render (Nov), checks passed except upload"),
    ("Frontline Atlas", "frontlineatlas/hormuz-20-percent", "all checks passed except upload"),
    ("Hidden Markets", "hiddenmarkets/cobalt-drc", "all checks passed except upload"),
    ("Leviathan Lore", "leviathanlore/blue-whale-orcas", "all checks passed except upload"),
    ("Manhunt Files", "manhuntfiles/karpis-canal-street", "older render (Nov), checks passed except upload"),
    ("Mindforge Arc", "mindforgearc/habit-66-days", "all checks passed except upload"),
    ("Page Remedy", "pageremedy/meditations-anxiety", "all checks passed except upload"),
]
DONE = ROOT / "work" / "send_candidates_done.json"


def main() -> None:
    tok, cid = _creds()
    done = json.loads(DONE.read_text()) if DONE.exists() else {}
    for name, rel, note in PICKS:
        if rel in done:
            continue
        src = ROOT / "factory" / "out" / rel / "final.mp4"
        if not src.exists():
            continue
        dst = src.with_name("preview_tg.mp4")
        pv = _preview(src, dst)
        cap = f"{name}: {rel.split('/')[1]}\nStatus: {note}. Preview is low quality. NOT published. Tell me yes / what to change."
        if pv:
            with open(pv, "rb") as f:
                r = requests.post(f"https://api.telegram.org/bot{tok}/sendVideo", data={"chat_id": cid, "caption": cap[:1000],
                                  "supports_streaming": "true"}, files={"video": f}, timeout=900)
        else:
            r = requests.post(f"https://api.telegram.org/bot{tok}/sendMessage", data={"chat_id": cid, "text": cap + " (preview too big)"}, timeout=30)
        if r.ok:
            done[rel] = time.strftime("%Y-%m-%d %H:%M")
            DONE.write_text(json.dumps(done, indent=1))
    requests.post(f"https://api.telegram.org/bot{tok}/sendMessage", data={"chat_id": cid, "text": f"Candidate videos sent: {len(done)} of {len(PICKS)} channels. Rate Desk has no finished render yet."}, timeout=30)


if __name__ == "__main__":
    main()
