"""Deep Space Files community-Post pack builder (rule 79: DS posts daily with a subscribe nudge).

    python -m tools.ds_posts            # next 3 days, 2 posts/day -> work/ds_posts/manifest.json + <date>_<n>.txt

With factory/posts/<channel>.yaml present, the manifest comes from that hand-written, fact-checked file instead.

Local, no Claude, no network. Captions are questions about topics already in factory/topics/deepspace.yaml
(slug/title only, no new facts), each ending with a subscribe line. Scheduling into Studio is a separate Studio job
(the Studio browser is shared, one job at a time); the manifest lists date, time (IST), caption and optional image.
"""
from __future__ import annotations

import json
import re
import sys
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TOPICS = ROOT / "factory" / "topics" / "deepspace.yaml"
OUT = ROOT / "work" / "ds_posts"
TIMES = ("09:30", "19:30")          # IST, two posts a day
CTA = "Subscribe for a new deep-space mystery every night."
QUESTIONS = (
    "Would you watch a full two-hour calm journey on this: {t}? Tell us in the comments.",
    "Poll: which one pulls you in more tonight? A) {t}  B) {u}",
    "Tonight's question: {t} What is your guess?",
)


def titles(path: Path = TOPICS) -> list[str]:
    """title_a of every topic that is not yet used (status line starts with 'ready' or 'chosen')."""
    out = []
    if not path.exists():
        return out
    cur: dict = {}
    for line in path.read_text(encoding="utf-8").splitlines() + ["- slug: _end"]:
        m = re.match(r"-\s+slug:\s*(\S+)", line)
        if m:
            if cur.get("title") and re.match(r"(ready|chosen)", cur.get("status", "")):
                out.append(cur["title"])
            cur = {}
            continue
        m = re.match(r"\s+title_a:\s*\"(.+)\"", line)
        if m:
            cur["title"] = m.group(1)
        m = re.match(r"\s+status:\s*(.+)", line)
        if m:
            cur["status"] = m.group(1).strip()
    return out


def slug_titles(path: Path) -> list[str]:
    """Topic files without title_a (Rate Desk / Barrel Brief): readable phrase from the id of every ready/chosen topic."""
    out, cur = [], None
    for line in path.read_text(encoding="utf-8").splitlines() + ["  - id: _end"]:
        m = re.match(r"\s{2}-\s+id:\s*(\S+)", line)
        if m:
            if cur and cur[1] and re.match(r"(ready|chosen)", cur[1]) and cur[0] not in out:
                out.append(cur[0])
            cur = [m.group(1).replace("-", " "), ""]
            continue
        m = re.match(r"\s{4}status:\s*(.+)", line)
        if m and cur is not None and not cur[1]:
            cur[1] = m.group(1).strip().strip("'\"")
    return out


FIN_QUESTIONS = (
    "Should our next chart be about {t}? Tell us in the comments.",
    "Poll: which one do you want explained with real data next? A) {t}  B) {u}",
    "Quick question: how much does {t} matter for your money? Tell us below.",
)

CHANNELS = {
    "deepspace": ("Deep Space", "Subscribe for a new deep-space mystery every night."),
    "ratedesk": ("Rate Desk", "Subscribe for plain-English rate and money charts every week."),
    "barrelbrief": ("Barrel Brief", "Subscribe for the oil and energy numbers explained every week."),
}


def build(days: int = 3, per_day: int = 2, start: date | None = None, topics: list[str] | None = None,
          questions: tuple[str, ...] | None = None) -> list[dict]:
    questions = questions or QUESTIONS
    topics = topics if topics is not None else titles()
    if not topics:
        return []
    start = start or date.today()
    posts, k = [], 0
    for d in range(days):
        for n in range(per_day):
            t = topics[k % len(topics)]
            u = topics[(k + 1) % len(topics)]
            body = questions[k % len(questions)].format(t=t, u=u)
            posts.append({"date": (start + timedelta(days=d)).isoformat(), "time": TIMES[n % len(TIMES)],
                          "caption": f"{body}\n\n{CTA}", "image": None})
            k += 1
    return posts


def curated(path: Path, today: date | None = None) -> list[dict]:
    """Hand-written, fact-checked posts (factory/posts/<channel>.yaml: date, time, text) from today on.
    Refuses a repeated text or slot, and a post without its subscribe line."""
    import yaml
    today = today or date.today()
    rows = yaml.safe_load(path.read_text(encoding="utf-8")) or []
    seen: set[str] = set()
    slots: set[tuple[str, str]] = set()
    posts = []
    for r in rows:
        text, slot = str(r["text"]).strip(), (str(r["date"]), str(r["time"]))
        key = " ".join(text.rsplit("\n\n", 1)[0].lower().split())
        if key in seen or slot in slots:
            raise ValueError(f"{path.name}: repeated post or slot at {slot}")
        if "subscribe" not in text.rsplit("\n\n", 1)[-1].lower():
            raise ValueError(f"{path.name}: no subscribe line at {slot}")
        seen.add(key)
        slots.add(slot)
        if slot[0] >= today.isoformat():
            posts.append({"date": slot[0], "time": slot[1], "caption": text, "image": r.get("image")})
    return posts


def write(posts: list[dict], out: Path = OUT) -> Path:
    out.mkdir(parents=True, exist_ok=True)
    for i, p in enumerate(posts):
        (out / f"{p['date']}_{i}.txt").write_text(p["caption"], encoding="utf-8")
    mf = out / "manifest.json"
    mf.write_text(json.dumps(posts, indent=1), encoding="utf-8")
    return mf


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    ch = argv[argv.index("--channel") + 1] if "--channel" in argv else "deepspace"
    if ch not in CHANNELS:
        print("channel must be one of", ", ".join(CHANNELS))
        return 2
    hand = ROOT / "factory" / "posts" / f"{ch}.yaml"
    if hand.exists():                  # fact-checked posts win; the question templates below only repeat titles
        posts = curated(hand)
        out = OUT if ch == "deepspace" else ROOT / "work" / f"{ch}_posts"
    elif ch == "deepspace":
        posts = build()
        out = OUT
    else:
        global CTA
        CTA = CHANNELS[ch][1]
        posts = build(topics=slug_titles(ROOT / "factory" / "topics" / f"{ch}.yaml"), questions=FIN_QUESTIONS)
        out = ROOT / "work" / f"{ch}_posts"
    if not posts:
        print(f"no ready {CHANNELS[ch][0]} topics")
        return 1
    print(f"wrote {len(posts)} posts -> {write(posts, out)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
