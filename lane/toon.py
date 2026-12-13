"""Animated story Shorts: a narrated cartoon made entirely in code (owner's reference format, rule 53 / experiment E9).

Why: Shorts cut from real footage ran dry (no new videos of him, long face scans, days with 2-10 Shorts instead of
30). A cartoon Short needs NO footage at all: a true script (hand-written bank in assets/toon_shorts.yaml, or the
AI writer working only from the official article of an event) is read by the channel's narrator, and each sentence
gets its own cartoon scene (lane/toon_art.py) with moving characters, pop-in props, a slow camera and the usual
word-by-word captions. Everything on screen is our own original animation and narration, so nothing is reused
content. Rules kept: true facts only, rumours never presented as facts, no years/dates (Luxury Lane rule), no text
cards, respectful drawing of real people.

Try one locally (no upload):   python -m lane.toon --id fazza_name --out work/toon_test
"""
from __future__ import annotations

import hashlib
import logging
import math
import random
import re
from pathlib import Path

import cv2
import numpy as np
import yaml
from PIL import Image

from . import audio, qa, toon_art as art
from .captions import build_ass
from .config import ASSETS_DIR
from .render import finish_encoder, start_encoder
from .voice import synthesize

log = logging.getLogger("lane.toon")

W, H = art.W, art.H
FPS = 30
TAIL = 0.9
FEET_Y = 1585
CAPTION_Y = 1300
BANK = ASSETS_DIR / "toon_shorts.yaml"
DEFAULTS = {"enabled": True, "share": 0.35, "max_per_day": 18, "bank_rest_days": 120, "min_seconds": 14.0,
            "max_seconds": 58.0, "auto": True, "auto_words": (46, 62)}
MOVING = {"wave", "cheer", "point", "hold", "write", "shrug", "fall"}
DATE_RE = re.compile(r"\b(1[89]\d\d|20\d\d)\b|\b(January|February|March|April|June|July|August|September|October|"
                     r"November|December)\b|\byears? ago\b|\b\d+(st|nd|rd|th) of\b", re.I)
ENDINGS = ["What do you think? Tell us in the comments.", "Did you know this about him? Tell us below.",
           "Which part surprised you most? Comment below.", "Would you have guessed that? Tell us in the comments."]


class ToonError(Exception):
    pass


def settings(cfg: dict) -> dict:
    sc = cfg.get("short", {})
    return {k: sc.get(f"toon_{k}", v) for k, v in DEFAULTS.items()}


def bank() -> list[dict]:
    if not BANK.exists():
        return []
    return yaml.safe_load(BANK.read_text(encoding="utf-8")).get("shorts", [])


# ---- storyboard: a scene for every sentence ------------------------------------------------------------------
# (words in the sentence) -> place, people [who, pose, mood], props. First match wins; Hamdan is "h".
RULES = [
    (r"falcon", "desert", [("hamdan", "hold", "proud"), ("falcon",)], []),
    (r"moon|rover|space ?cent|rocket|lander|planet|far side", "desert_night", [("hamdan", "point", "determined")],
     ["star", "sparkle"]),
    (r"air taxi|flying taxi|taxi with no pilot", "sky", [("hamdan", "point", "happy")], ["plane"]),
    (r"endurance|horse|rider|riding|equestrian|saddle|stable|gallop|race\b|racing", "track",
     [("horse", "rider")], ["star"]),
    (r"gold|medal|champion|won\b|wins\b|winner|trophy|award|prize|first place", "stage", [("hamdan", "cheer", "happy")], ["trophy"]),
    (r"poem|poet|poetry|verse|pen name|writes", "desert_night", [("poet", "write", "thinking")], ["scroll"]),
    (r"skydiv|parachute|jump|free ?fall", "sky", [("skydiver", "fall", "happy")], ["parachute"]),
    (r"dive|diving|scuba|underwater|sea\b|ocean|fish|turtle|reef|coral", "sea", [("diver", "fall", "happy")], []),
    (r"camel|desert|dune|bedouin|camp\b|heritage", "desert", [("hamdan", "point", "happy")], []),
    (r"sandhurst|cadet|academy|military|army|soldier|defence|defense|officer|graduat|recruit", "academy",
     [("cadet", "salute", "determined")], ["star"]),
    (r"taxi|\bcars?\b|driverless|driver|mercedes|tunnel", "road", [("hamdan", "point", "happy")], []),
    (r"run\b|running|fitness|cycling|ride\b|marathon|30 ?x ?30|\bsports?\b|athlete|challenge", "road",
     [("runner", "cheer", "happy"), ("runner2", "wave", "happy")], []),
    (r"photo|camera|picture|instagram|followers|film", "skyline", [("hamdan", "hold", "happy")], ["camera"]),
    (r"father|sheikh mohammed|ruler|his dad", "palace", [("elder", "stand", "proud"), ("hamdan", "heart", "happy")], ["heart"]),
    (r"son\b|sons|daughter|twins|children|child|kids|boy\b|girl\b|student|school|family|families", "palace",
     [("hamdan", "wave", "happy"), ("boy", "cheer", "happy"), ("girl", "wave", "happy")], ["heart"]),
    (r"people|citizen|crowd|worker|volunteer|elder|visit|greet|met\b|meets|welcome|guest|majlis|iftar|ramadan|eid", "majlis",
     [("hamdan", "wave", "happy"), ("man", "wave", "happy")], []),
    (r"plane|flight|airport|airline|fly\b|flying|travel|aviation", "skyline", [("hamdan", "point", "happy")], ["plane"]),
    (r"world|countries|global|international|president|king\b|minister|delegation|trade", "office",
     [("hamdan", "stand", "proud"), ("man2", "wave", "happy")], ["globe"]),
    (r"build|project|tower|metro|road\b|bridge|billion|million|plan\b|city|future|launch|approv|technology|digital|\bai\b",
     "skyline", [("hamdan", "point", "determined")], ["crane"]),
    (r"crown prince|council|chairman|leader|lead\b|decision|government|deputy|law\b", "office", [("hamdan", "crossed", "proud")], ["flag"]),
    (r"name|called|means|why\b|secret|nobody|few people|\?", "skyline", [("hamdan", "think", "thinking")], ["question"]),
    (r"think|comment|tell us|you\b", "palace", [("hamdan", "shrug", "happy")], ["question", "question"]),
]
FALLBACK = [("skyline", [("hamdan", "wave", "happy")], ["sparkle"]), ("palace", [("hamdan", "stand", "proud")], []),
            ("desert", [("hamdan", "point", "happy")], []), ("majlis", [("hamdan", "heart", "happy")], ["heart"]),
            ("office", [("hamdan", "crossed", "proud")], ["flag"])]
SHOTS = ["wide", "mid", "close", "mid"]


def sentences(script: str) -> list[str]:
    parts = [p.strip() for p in re.split(r"(?<=[.!?])\s+", script.strip()) if p.strip()]
    out: list[str] = []
    for p in parts:
        if out and len(out[-1].split()) < 5:        # a very short line shares the scene of the next one
            out[-1] = f"{out[-1]} {p}"
        else:
            out.append(p)
    if len(out) > 1 and len(out[-1].split()) < 4:
        out[-2:] = [f"{out[-2]} {out[-1]}"]
    return out


def storyboard(script: str, seed: int) -> list[dict]:
    """Automatic scenes for a script: every sentence gets the place and people its words ask for, never the same
    place or the same camera twice in a row."""
    rng = random.Random(seed)
    scenes, recent, fb = [], [], rng.randrange(len(FALLBACK))
    for i, text in enumerate(sentences(script)):
        pick = None
        for pattern, bg, cast, props in RULES:
            if re.search(pattern, text, re.I) and bg not in recent:
                pick = (bg, cast, props)
                break
        if pick is None:
            for _ in range(len(FALLBACK)):
                fb = (fb + 1) % len(FALLBACK)
                if FALLBACK[fb][0] not in recent:
                    break
            pick = FALLBACK[fb]
        bg, cast, props = pick
        recent = (recent + [bg])[-2:]
        n = len(cast)
        people = []
        for j, c in enumerate(cast):
            x = 0.5 if n == 1 else (0.3 + 0.4 * j if n == 2 else 0.2 + 0.3 * j)
            if c[0] == "horse":
                people.append({"who": "horse", "rider": c[1], "x": 0.5, "run": True})
            elif c[0] == "falcon":
                people.append({"who": "falcon", "x": 0.74, "y": 0.58, "at": 0.15})
            else:
                people.append({"who": c[0], "pose": c[1], "mood": c[2], "x": x})
        scenes.append({"say": text, "bg": bg, "shot": SHOTS[(i + seed) % len(SHOTS)] if n == 1 else "wide",
                       "cast": people,
                       "props": [{"kind": k, "x": 0.76 - 0.5 * j, "y": 0.2 + 0.03 * j, "at": 0.25 + 0.2 * j}
                                 for j, k in enumerate(props)]})
    return scenes


# ---- animation -----------------------------------------------------------------------------------------------
def _ease(p: float) -> float:
    p = min(1.0, max(0.0, p))
    return 1 - (1 - p) ** 3


def _pop(p: float) -> float:
    """0 -> a little too big -> 1 (things pop into the scene)."""
    p = min(1.0, max(0.0, p))
    return 1.18 * _ease(p / 0.7) if p < 0.7 else 1.18 - 0.18 * (p - 0.7) / 0.3


def _paste(frame: Image.Image, sprite: Image.Image, anchor: tuple[int, int], x: float, y: float, k: float = 1.0) -> None:
    if k <= 0.02:
        return
    if abs(k - 1.0) > 0.01:
        sprite = sprite.resize((max(1, int(sprite.width * k)), max(1, int(sprite.height * k))), Image.BILINEAR)
        anchor = (int(anchor[0] * k), int(anchor[1] * k))
    frame.paste(sprite, (int(x - anchor[0]), int(y - anchor[1])), sprite)


def _actor(frame: Image.Image, a: dict, t: float, dur: float, idx: int) -> None:
    at = float(a.get("at", 0.0)) * dur
    if t < at:
        return
    lt = t - at
    scale = float(a.get("scale", 1.22))
    x = float(a.get("x", 0.5)) * W
    y = float(a.get("y", FEET_Y / H)) * H
    if "to" in a:                                             # walks across during the scene
        p = _ease(lt / max(0.6, (dur - at) * 0.8))
        x += (float(a["to"]) * W - x) * p
        if p < 1:
            y -= abs(math.sin(lt * 9)) * 16
    enter = a.get("enter", "pop" if at > 0 else "")
    k = 1.0
    if enter in ("left", "right"):
        off = (-W * 0.7 if enter == "left" else W * 0.7) * (1 - _ease(lt / 0.45))
        x += off
        if abs(off) > 8:
            y -= abs(math.sin(lt * 14)) * 14
    elif enter == "pop":
        k = _pop(lt / 0.32)
    elif enter == "drop":
        y -= (1 - _ease(lt / 0.5)) * H * 0.6
    who = a.get("who", "hamdan")
    flip = bool(a.get("flip", False))
    wob = idx * 1.7
    if who == "horse":
        run = bool(a.get("run"))
        ph = int(t * 7) % 2 if run else 0
        bob = math.sin(t * 14 + wob) * 12 if run else math.sin(t * 2 + wob) * 3
        if a.get("rider"):
            rs, ranch = art.person(a["rider"], "ride", a.get("mood", "determined"), False, 0, scale * 0.78, flip)
            _paste(frame, rs, ranch, x + (-20 if not flip else 20) * scale, y - 318 * scale + bob, k)
        hs, hanch = art.horse(ph, scale, tuple(a.get("colour", (150, 96, 52))), flip)
        _paste(frame, hs, hanch, x, y + bob * 0.6, k)
        return
    if who == "falcon":
        fs, fanch = art.falcon(int(t * 5) % 2 if a.get("fly") else 0, scale, flip)
        _paste(frame, fs, fanch, x, y + math.sin(t * 2.4 + wob) * 6, k)
        return
    pose = a.get("pose", "stand")
    blink = (t + wob) % 2.9 < 0.13
    phase = int(lt * 3.2) % 2 if pose in MOVING else 0
    bob = math.sin(t * 2.3 + wob) * 4
    if a.get("float"):                                         # skydiver / diver: drifts instead of standing
        y += math.sin(t * 1.6 + wob) * 26
        x += math.sin(t * 1.1 + wob) * 18
    if a.get("hop"):
        y -= abs(math.sin(lt * 6.5)) * 34
    sp, anch = art.person(who, pose, a.get("mood", "happy"), blink, phase, scale, flip)
    _paste(frame, sp, anch, x, y + bob, k)


def _prop(frame: Image.Image, p: dict, t: float, dur: float, idx: int) -> None:
    at = float(p.get("at", 0.2)) * dur
    until = float(p.get("until", 1.01)) * dur
    if t < at or t > until:
        return
    lt = t - at
    sp, anch = art.prop(p["kind"], str(p.get("text", "")), float(p.get("scale", 1.0)))
    k = _pop(lt / 0.3) if not p.get("drift") else 1.0
    if p["kind"] == "heart" or p.get("pulse"):
        k *= 1 + 0.07 * math.sin(lt * 7)
    x = float(p.get("x", 0.75)) * W + float((p.get("drift") or [0, 0])[0]) * W * (t / max(dur, 0.1))
    y = float(p.get("y", 0.25)) * H + float((p.get("drift") or [0, 0])[1]) * H * (t / max(dur, 0.1))
    y += math.sin(t * 2.6 + idx * 2.1) * 12
    _paste(frame, sp, anch, x, y, k)


def _camera(scene: dict, p: float, lt: float, i: int) -> tuple[float, float, float]:
    """zoom and the point of the scene kept in the middle of the screen."""
    shot = scene.get("shot", "wide")
    cast = scene.get("cast") or [{}]
    lead = cast[int(scene.get("focus", 0)) % len(cast)]
    fx = float(lead.get("to", lead.get("x", 0.5))) * W if shot != "wide" else W / 2
    feet = float(lead.get("y", FEET_Y / H)) * H
    s = float(lead.get("scale", 1.22)) * art.PEOPLE.get(lead.get("who", ""), {"scale": 1.0})["scale"]
    if shot == "close":
        z0, z1, fy = 1.42, 1.52, feet - 560 * s
    elif shot == "mid":
        z0, z1, fy = 1.14, 1.22, feet - 470 * s
    else:
        z0, z1, fy = (1.0, 1.07, H / 2) if i % 2 == 0 else (1.07, 1.0, H / 2)
    z = z0 + (z1 - z0) * p
    if lt < 0.2 and i > 0:
        z *= 1 + 0.07 * (1 - lt / 0.2) ** 2                    # little punch-in on every cut
    return z, fx, fy


def _view(frame: Image.Image, z: float, fx: float, fy: float) -> np.ndarray:
    fx = min(max(fx, W / (2 * z)), W - W / (2 * z))
    fy = min(max(fy, H / (2 * z)), H - H / (2 * z))
    m = np.float32([[z, 0, W / 2 - z * fx], [0, z, H / 2 - z * fy]])
    img = cv2.warpAffine(np.asarray(frame), m, (W, H), flags=cv2.INTER_LINEAR if z < 1.25 else cv2.INTER_CUBIC)
    return cv2.cvtColor(img, cv2.COLOR_RGB2BGR)


def scene_frame(scene: dict, t: float, dur: float, i: int = 0, seed: int = 0) -> np.ndarray:
    """One finished frame (BGR) of a scene at `t` seconds into it."""
    frame = art.place(scene.get("bg", "skyline"), seed % 3).copy()
    back = [p for p in scene.get("props") or [] if p.get("behind")]
    front = [p for p in scene.get("props") or [] if not p.get("behind")]
    for j, p in enumerate(back):
        _prop(frame, p, t, dur, j)
    cast = sorted(enumerate(scene.get("cast") or []), key=lambda c: float(c[1].get("y", FEET_Y / H)))
    for j, a in cast:
        _actor(frame, a, t, dur, j)
    for j, p in enumerate(front):
        _prop(frame, p, t, dur, j + 3)
    z, fx, fy = _camera(scene, t / max(dur, 0.01), t, i)
    return _view(frame, z, fx, fy)


# ---- a finished Short ----------------------------------------------------------------------------------------
def _scene_times(scenes: list[dict], words: list[dict], duration: float) -> list[tuple[float, float]]:
    counts = [max(1, len(s["say"].split())) for s in scenes]
    total = sum(counts)
    starts, acc = [], 0
    for c in counts:
        idx = min(len(words) - 1, int(round(acc / total * len(words))))
        starts.append(0.0 if acc == 0 else max(0.0, words[idx]["start"] - 0.1))
        acc += c
    ends = starts[1:] + [duration]
    return list(zip(starts, ends))


def clean_script(text: str) -> str:
    """Luxury Lane rule: no years or dates in a script. A sentence that carries one is dropped."""
    keep = [s for s in sentences(text) if not DATE_RE.search(s)]
    return " ".join(keep)


def produce(entry: dict, cfg: dict, work: Path, seed: int) -> dict:
    """entry: {id, title, hook?, scenes: [{say, bg?, cast?, props?, shot?}] or script} -> finished Short.
    Returns the same dict the other Shorts makers return (path, plan, unit, ranges, music, work, ...)."""
    work.mkdir(parents=True, exist_ok=True)
    tc = settings(cfg)
    scenes = entry.get("scenes") or storyboard(entry["script"], seed)
    auto = storyboard(" ".join(s["say"] for s in scenes), seed)
    for i, s in enumerate(scenes):                            # a scene written without a picture gets the automatic one
        if not s.get("bg") and i < len(auto):
            s.update({k: v for k, v in auto[i].items() if k != "say"})
    script = " ".join(s["say"].strip() for s in scenes)
    if DATE_RE.search(script):
        raise ToonError("script carries a year or date (Luxury Lane rule)")
    narr = None
    for faster in (0, 1, 2):
        narr = synthesize(script, cfg["voice"], work / "voice.wav", faster=faster)
        if narr.duration <= tc["max_seconds"] - TAIL:
            break
    if narr is None or not narr.words or narr.duration > tc["max_seconds"] - TAIL:
        raise ToonError("narration missing or longer than a Short")
    duration = round(narr.duration + TAIL, 2)
    if duration < tc["min_seconds"]:
        raise ToonError(f"narration only {narr.duration:.1f}s")
    times = _scene_times(scenes, narr.words, duration)

    sfx = [(0.0, audio.impact(seed), -11.0)]
    for i, (a, _) in enumerate(times[1:]):
        sfx.append((a - 0.2, audio.whoosh(seed + i, 0.36), -17.0))
    music, music_name = audio.music_bed(duration, seed, entry.get("mood", random.Random(seed).choice(
        ["arabian", "elegant", "modern", "epic"])))
    mix = work / "mix.wav"
    audio.mix(narr.wav, duration, sfx, music, cfg.get("music", {}), mix, work)

    ass = work / "captions.ass"
    build_ass(ass, words=narr.words, script=script, emphasis=entry.get("emphasis", []), hook=entry.get("hook", ""),
              watermark=cfg["channel"].get("watermark", ""), duration=duration, caption_y=CAPTION_Y, hook_y=300)
    out = work / "short.mp4"
    enc, errlog = start_encoder(work, ass, mix, out, (W, H), FPS, duration)
    total = int(round(duration * FPS))
    si = 0
    try:
        for f in range(total):
            t = f / FPS
            while si + 1 < len(times) and t >= times[si][1]:
                si += 1
            a, b = times[si]
            enc.stdin.write(np.ascontiguousarray(scene_frame(scenes[si], t - a, b - a, si, seed)).tobytes())
    except (BrokenPipeError, OSError) as e:
        enc.kill()
        errlog.close()
        raise ToonError(f"encoder stopped: {e}") from e
    finish_encoder(enc, errlog, work)
    problems = qa.check(out, tc["min_seconds"], tc["max_seconds"])
    if problems:
        raise ToonError("quality check failed: " + "; ".join(problems))
    plan = {"title": entry["title"][:95], "description": entry.get("description", ""), "tags": entry.get("tags", []),
            "hook_text": entry.get("hook", ""), "script": script, "shots": [],
            "scenes": [{"say": s["say"], "bg": s.get("bg"), "start": round(a, 2)} for s, (a, _) in zip(scenes, times)]}
    return {"path": out, "plan": plan, "unit": f"toon|{entry['id']}", "ranges": [], "music": music_name, "work": work,
            "photo_only": False, "voiced": True, "toon_id": entry["id"], "event": entry.get("event"),
            "duration": duration}


# ---- supply: which story next ----------------------------------------------------------------------------------
def supply(cursors: dict, events: dict, usage: dict, cfg: dict, day: str) -> dict:
    """How many animated Shorts can still be made: bank stories not told recently + events with an official article
    that never had an animated Short."""
    tc = settings(cfg)
    used = cursors.get("toon_used", {})
    rest = _days_before(day, int(tc["bank_rest_days"]))
    free_bank = [e for e in bank() if used.get(e["id"], "") <= rest]
    free_events = [k for k, ev in events.items() if ev.get("news_id") and not (usage.get(k) or {}).get("toon")
                   and not (usage.get(k) or {}).get("rejected")] if tc["auto"] else []
    return {"bank": len(free_bank), "events": len(free_events)}


def _days_before(day: str, n: int) -> str:
    from datetime import date, timedelta
    return (date.fromisoformat(day) - timedelta(days=n)).isoformat()


def next_entry(cfg: dict, cursors: dict, events: dict, usage: dict, day: str, seed: int, *, voiceover=None,
               article=None, recent_titles: list[str] | None = None, facts=None) -> dict | None:
    """The next story for an animated Short. Hand-written bank stories first (each rests `bank_rest_days`); then an
    automatic one: the AI writer tells an event ONLY from its official article (same writer and rule as the narrated
    footage Shorts), dates are removed, and a closing question is added."""
    tc = settings(cfg)
    rng = random.Random(seed)
    used = cursors.get("toon_used", {})
    rest = _days_before(day, int(tc["bank_rest_days"]))
    free = [e for e in bank() if used.get(e["id"], "") <= rest]
    if free:
        never = [e for e in free if e["id"] not in used]
        return dict(rng.choice(never or free))
    if not tc["auto"] or voiceover is None or article is None:
        return None
    from .moments import moment_description, moment_tags, moment_title
    keys = [k for k, ev in events.items() if ev.get("news_id") and not (usage.get(k) or {}).get("toon")
            and not (usage.get(k) or {}).get("rejected") and (usage.get(k) or {}).get("toon_fails", 0) < 2]
    keys.sort(key=lambda k: events[k].get("date") or "", reverse=True)
    for key in keys[:6]:
        ev = events[key]
        brief, text = article(ev)
        if not (text or brief):
            usage.setdefault(key, {})["toon_fails"] = 2
            continue
        lo, hi = tc["auto_words"]
        script = clean_script(voiceover(facts(2, rng) if facts else [], text or brief, ev.get("title", ""),
                                        rng.randint(int(lo), int(hi))) or "")
        if len(script.split()) < 28:
            u = usage.setdefault(key, {})
            u["toon_fails"] = u.get("toon_fails", 0) + 1
            continue
        script = f"{script} {rng.choice(ENDINGS)}"
        return {"id": "ev-" + hashlib.md5(key.encode("utf-8")).hexdigest()[:10], "event": key, "script": script,
                "title": moment_title(ev.get("title", ""), recent_titles or [], rng),
                "description": moment_description(ev, rng), "tags": moment_tags(ev)}
    return None


def main() -> None:
    import argparse
    from .config import load_config
    ap = argparse.ArgumentParser(description="Make one animated Short locally (never uploads).")
    ap.add_argument("--id", help="story id from assets/toon_shorts.yaml")
    ap.add_argument("--out", default="work/toon_test")
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--stills", action="store_true", help="only one picture per scene (fast look at the drawing)")
    a = ap.parse_args()
    logging.basicConfig(level=logging.INFO)
    entries = {e["id"]: e for e in bank()}
    if a.id not in entries:
        raise SystemExit("ids: " + ", ".join(entries))
    entry = entries[a.id]
    out = Path(a.out) / a.id
    out.mkdir(parents=True, exist_ok=True)
    if a.stills:
        scenes = entry.get("scenes") or storyboard(entry["script"], a.seed)
        tiles = [cv2.resize(scene_frame(s, 2.2, 3.0, i, a.seed), (270, 480)) for i, s in enumerate(scenes)]
        cv2.imwrite(str(out / "stills.jpg"), np.hstack(tiles))
        print(out / "stills.jpg")
        return
    item = produce(entry, load_config(), out, a.seed)
    print(item["path"], item["duration"], item["plan"]["title"])


if __name__ == "__main__":
    main()
