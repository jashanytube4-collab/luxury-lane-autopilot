"""Length gate for factory script packs (keepbusy 2026-12-02).

Found 2026-12-02: 9 engine packs were ~200-260 words (abyssarchive x3, leviathanlore x3, hiddenmarkets x3 -> 1.9 min
videos) and the other engine packs 400-650 words (3-4.5 min), while FACTORY_PLAN asks ~1,300 words and every reference
channel runs 5.6-45 min (median 10-18). A 2-minute 'long' video is below the 8-minute mid-roll line and loses to the
reference on watch time, so short packs are not queued for render and not staged for upload until they are expanded.
Docu voices read ~2.3 words/s (capone-ledger 1,125 words = 9.2 min), so 1,100 words is about 8 minutes.
"""
import json
from pathlib import Path

MIN_WORDS = 1100


def pack_words(pack: dict) -> int:
    return sum(len(str(b.get("text") or "").split()) for b in pack.get("beats") or [])


def too_short(pack_path) -> int:
    """0 if the pack is long enough (or is a _test engine pack), else its word count."""
    p = Path(pack_path)
    if p.stem.startswith("_"):
        return 0
    n = pack_words(json.loads(p.read_text(encoding="utf-8")))
    return n if n < MIN_WORDS else 0


def reason(words: int) -> str:
    return (f"too short: {words} words (~{words / 2.3 / 60:.1f} min); a long video needs >= {MIN_WORDS} words "
            f"(~8 min, mid-roll ads) - expand the script pack first")


if __name__ == "__main__":
    root = Path(__file__).resolve().parents[2] / "factory" / "scripts"
    short = [(p.parent.name, p.stem, too_short(p)) for p in sorted(root.glob("*/*.json")) if too_short(p)]
    for ch, slug, n in short:
        print(f"SHORT {ch}/{slug}: {n} words")
    print(f"{len(short)} packs below {MIN_WORDS} words")
