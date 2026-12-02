"""Upload staging for the documentary channels (laptop only, no Claude, NOTHING is uploaded or published).

    python -m tools.factory.upload_pack <channel> [slug ...]      # all CHECKED videos of the channel when no slug is given
    python -m tools.factory.upload_pack --all

For every rendered + frame-checked video it writes factory/upload/<channel>/<slug>/:
    meta.json    title (<=100 chars), description (hook + chapter list + credits + disclosure), tags, thumbnail path,
                 target channel id + Google account index (from the profile), visibility = "private" (owner decides publishing)
    thumb.jpg    the channel-profile thumbnail (tools.factory.thumb; never repeats an older one of the channel)
    final.mp4    NOT copied (path in meta.json) to save disk
and runs readiness checks (CHECKED.txt, resolution, title length, description length, credits present, thumbnail exists).
A channel's 'upload' stage (factory/upload_ok/<channel>.txt) is written ONLY by `--mark-tested <channel>` after the owner has
approved a real private test upload, so status.py never reports an upload path that was not tested.
"""
import html
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

DISCLOSURE = ("Narration is a synthetic (text-to-speech) voice. Images and footage are public-domain or freely licensed "
              "archive material, credited below. This video is a retelling for education and entertainment.")
# Engines that draw every frame themselves (no downloaded images/footage -> nothing to credit). maps adds the public-domain
# Natural Earth base map as a courtesy line.
DRAWN_ENGINES = {"flat", "tech", "mind", "maps"}
VOICE_SENTENCE_RE = re.compile(r"Narration is a synthetic \(text-to-speech\) voice\. ")
DISCLOSURE_DRAWN = ("Narration is a synthetic (text-to-speech) voice. All animations, maps and graphics are original and made "
                    "for this channel. This video is for education and entertainment.")


def _profile(channel):
    return json.loads((ROOT / "factory" / "profiles" / f"{channel}.json").read_text(encoding="utf-8"))


def _credits(out):
    f = out / "credits.txt"
    if not f.exists():
        return []
    seen, res = set(), []
    for ln in f.read_text(encoding="utf-8").splitlines():
        t = re.sub(r"\s+", " ", html.unescape(html.unescape(ln))).strip()   # Commons API gives &amp;amp;
        t = t.replace("<", "(").replace(">", ")")                            # Studio rejects < >
        if t and t not in seen:
            seen.add(t)
            res.append(t)
    return res[:60]


def _thumb_credit(channel, thumb):
    """Credit line of the photo used in the staged thumbnail (factory/thumbs/<channel>/index.json), '' if none/own."""
    idx = ROOT / "factory" / "thumbs" / channel / "index.json"
    if not idx.exists():
        return ""
    for h in reversed(json.loads(idx.read_text(encoding="utf-8"))):
        if Path(h.get("file", "")).resolve() == Path(thumb).resolve():
            return re.sub(r"\s+", " ", html.unescape(html.unescape(h.get("credit") or ""))).strip()
    return ""


def _chapters(pack):
    """Chapter lines from the beats that open a fix/step (card text starting with FIX/STEP/WEEK ...), without timestamps (timings
    are exact only after the final render; add them in Studio if wanted)."""
    res = []
    for b in pack["beats"]:
        for v in b.get("v", []):
            t = v.get("text") or ""
            if v.get("t") == "card" and re.match(r"^(FIX|STEP) \d", t):
                res.append(t.title().replace("Step", "Step").replace("Fix", "Fix"))
    return res


STOP = set("the a an and or of to in on at for with from by is are was were be been that this these those it its "
           "only make makes made why how what who when where which says say real really something different "
           "everyone nobody never ever just than then into your you they their them our away days happened went "
           "feared true story behind years most country last found took turned million minutes fixes hunted aimed "
           "carries fifth world's almost lost changed could would after before inside".split())


def _tags(pack, prof):
    """Pack tags first (topic words a viewer searches), then title keywords without filler words, then channel."""
    own = [t.strip().lower() for t in (pack.get("tags") or pack.get("keywords") or []) if t.strip()]
    words = re.findall(r"[A-Za-z][A-Za-z']+", pack["title"])
    base = [w.lower() for w in words if len(w) > 3 and w.lower() not in STOP
            and not any(w.lower() in t or t in w.lower() for t in own)][:6]   # no repeats of pack tags
    if len(own) >= 5:      # enough real topic tags: single title words ('down', 'agent', 'forgotten') only add noise
        base = []
    return list(dict.fromkeys(own + base + [prof.get("name", "").lower(), pack["channel"]]))[:15]


def stage(channel, slug):
    pack = json.loads((ROOT / "factory" / "scripts" / channel / f"{slug}.json").read_text(encoding="utf-8"))
    prof = _profile(channel)
    out = ROOT / "factory" / "out" / channel / slug
    dest = ROOT / "factory" / "upload" / channel / slug
    dest.mkdir(parents=True, exist_ok=True)
    problems = []
    if not (out / "CHECKED.txt").exists():
        problems.append("no CHECKED.txt (render + frame check first)")
    final = out / "final.mp4"
    if not final.exists():
        problems.append("final.mp4 missing")
    from tools.factory.length import pack_words, MIN_WORDS, reason
    if pack_words(pack) < MIN_WORDS:
        problems.append(reason(pack_words(pack)))
    title = pack["title"].strip()
    if len(title) > 100:
        problems.append(f"title {len(title)} chars (max 100)")
    th = pack.get("thumb", {})
    thumb = dest / "thumb.jpg"
    old = json.loads((dest / "meta.json").read_text(encoding="utf-8")) if (dest / "meta.json").exists() else {}
    reviewed = bool(old.get("thumbnail_reviewed")) and thumb.exists()   # a new thumb needs a new look
    if not thumb.exists():
        try:
            from tools.factory.thumb import make_thumb
            make_thumb(channel, th.get("words") or th.get("text") or title.split(":")[0],   # packs use words/face_q (docu)
                       th.get("face_q") or th.get("query") or title, str(thumb),          # or text/query (engines)
                       prefer=th.get("photo"), layout=th.get("layout"))                                           # optional picked photo id
        except Exception as e:  # noqa: BLE001
            problems.append(f"thumbnail failed: {str(e)[:120]}")
    hook = pack["beats"][0]["text"]
    ch = _chapters(pack)
    desc = [hook, ""]
    if ch:
        desc += ["In this video:"] + [f"- {c}" for c in ch] + [""]
    eng = prof.get("engine")
    cr = _credits(out)
    tc = _thumb_credit(channel, thumb)
    if tc:                                  # thumbnail credit first: it must never be the line that gets cut
        cr = ["Thumbnail photo: " + tc] + [c for c in cr if c != tc]
    if eng == "maps":
        cr = cr + ["Base map: Natural Earth (naturalearthdata.com) - public domain"]
    if eng in DRAWN_ENGINES and (out / "credits.txt").exists() and not _credits(out):
        desc += [DISCLOSURE_DRAWN, ""]
    elif eng == "charts" and (out / "credits.txt").exists() and all(c.startswith("Data: ") for c in _credits(out)):
        desc += [DISCLOSURE_DRAWN, ""]     # charts draws every frame; its credits are data sources, not footage
    else:
        desc += [DISCLOSURE, ""]
    if prof.get("no_ai_words"):            # owner NO-AI-MENTION rule (Barrel Brief, Rate Desk): no 'synthetic'/'AI' words in
        desc = [VOICE_SENTENCE_RE.sub("", x) for x in desc]   # public text; the Studio altered-content box is the disclosure
    if prof.get("disclaimer"):             # e.g. finance channels: 'Education only. Not financial advice.'
        desc += [prof["disclaimer"], ""]
    if cr:
        description, _dropped = _fit_credits(desc, cr)
        (dest / "credits_full.txt").write_text("Credits:\n" + "\n".join(cr) + "\n", encoding="utf-8")
        if description is None:
            problems.append("CC credits alone exceed 5000 chars (shorten the film list)")
            description = "\n".join(desc)[:4990]
    else:
        if eng not in DRAWN_ENGINES:
            problems.append("no credits.txt lines (CC attribution)")
        description = "\n".join(desc)[:4990]
    meta = dict(channel=channel, slug=slug, title=title, description=description, tags=_tags(pack, prof),
                thumbnail=str(thumb) if thumb.exists() else None, video=str(final),
                channel_id=prof.get("channel_id"), account=prof.get("account"), visibility="private",
                made_for_kids=False, altered_content="synthetic voice (disclose in Studio: realistic altered/synthetic = yes for voice)",
                problems=problems, ready=not problems, thumbnail_reviewed=reviewed)
    for k in ("uploaded", "pin_on_publish"):   # re-staging must never forget an upload (uploader refuses a 2nd upload)
        if old.get(k):
            meta[k] = old[k]
    (dest / "meta.json").write_text(json.dumps(meta, indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"{channel}/{slug}: {'READY' if not problems else 'PROBLEMS: ' + '; '.join(problems)}")
    return meta


def _is_free_pd(line):
    """Public-domain / CC0 lines need no attribution (CC BY / BY-SA lines do)."""
    return bool(re.search(r"public domain|\bCC0\b", line, re.I)) and "CC BY" not in line


def _fit_credits(desc, cr, limit=5000):
    """Description + credits within YouTube's 5000-char limit WITHOUT cutting attribution (was: hard cut at 4990, which dropped
    CC BY/BY-SA lines and the thumbnail credit at the end - found 02 Dec on 7 staged videos). Order: thumbnail, CC lines,
    public-domain lines; public-domain lines are dropped first (note -> pinned comment = credits_full.txt).
    Returns (text, n_dropped); text None if the required lines alone do not fit."""
    thumb = [c for c in cr if c.startswith("Thumbnail photo: ")]
    rest = [c for c in cr if c not in thumb]
    req = thumb + [c for c in rest if not _is_free_pd(c)]
    pd = [c for c in rest if _is_free_pd(c)]
    head = "\n".join(desc + ["Credits:"])
    for keep in range(len(pd), -1, -1):
        lines = req + pd[:keep]
        if keep < len(pd):
            lines = lines + [f"+ {len(pd) - keep} more public-domain sources (full list in the pinned comment)"]
        text = head + "\n" + "\n".join(lines)
        if len(text) <= limit:
            return text, len(pd) - keep
    return None, len(pd)


def main():
    a = sys.argv[1:]
    if a[:1] == ["--mark-tested"]:
        d = ROOT / "factory" / "upload_ok"
        d.mkdir(exist_ok=True)
        (d / f"{a[1]}.txt").write_text("owner-approved private test upload verified\n", encoding="utf-8")
        return
    sdir = ROOT / "factory" / "scripts"
    chans = [p.name for p in sdir.iterdir() if p.is_dir()] if a[:1] == ["--all"] else [x for x in a if (sdir / x).is_dir()]
    slugs_given = [x for x in a if not (sdir / x).is_dir() and x != "--all"]
    for ch in chans:
        slugs = slugs_given if (slugs_given and len(chans) == 1) else [
            p.name for p in (ROOT / "factory" / "out" / ch).glob("*") if (p / "CHECKED.txt").exists() and
            not p.name.startswith("_") and                      # _test_* packs are engine tests, never uploads
            (sdir / ch / f"{p.name}.json").exists()] if (ROOT / "factory" / "out" / ch).exists() else []
        for s_ in slugs:
            stage(ch, s_)


if __name__ == "__main__":
    main()
