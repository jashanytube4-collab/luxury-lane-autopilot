"""Turn a Fable shot plan (factory/plans/<channel>/<slug>.yaml) into a renderable maps script pack.

python -m tools.factory.plan_apply <plan.yaml> [--timing narration-timing.json] [--request stock_request.yaml] [--beats N] [--write]

Each plan shot becomes one scene of its beat: footage -> {"clip", "start", "label", "w", "cut_sfx"}, map -> the plan scene plus a
"camera_from" so the camera moves for the whole shot. Prints a preflight: footage files still missing and shots outside 3-5.5 s.
Without --write nothing is saved. With --write the pack goes to factory/scripts/<channel>/<slug>-v2.json, and only if no footage
is missing inside the chosen beats (a pack with holes must never reach the renderer)."""
import json
import math
import re
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
SFX = {"whoosh": "whoosh", "thud": "m_thud", "ping": "m_ping", "riser": "whoosh"}
LONG, SHORT, CAP = 5.5, 2.5, 5.0


def unmerc(x, y):
    return math.degrees(2 * math.atan(math.exp((0.5 - y) * 2 * math.pi)) - math.pi / 2), x * 360.0 - 180.0


def camera_from(view, cam, split=False, fit=None):
    """Start camera for a map shot, from the plan's free-text `cam` line: push = start wider, pull = start closer, else drift."""
    if fit is None:
        from .maps import fit
    x, y, ww = fit(view, split)
    lat, lon = unmerc(x, y)
    span = ww * 360.0
    c = (cam or "").lower()
    if re.search(r"pull|zoom out|zoom-out", c):
        return {"lat": round(lat, 3), "lon": round(lon, 3), "span": round(span * 0.6, 3)}
    if re.search(r"push|zoom in|fly|follow", c):
        return {"lat": round(lat, 3), "lon": round(lon - span * 0.06, 3), "span": round(span * 1.5, 3)}
    return {"lat": round(lat, 3), "lon": round(lon - span * 0.12, 3), "span": round(span * 1.08, 3)}


def weights(shots, beat_dur):
    """Seconds per shot: fixed `dur` values, `rest` takes what is left; fixed shots stretch (max CAP) when the rest would run long."""
    fixed = [float(s["dur"]) if s["dur"] != "rest" else None for s in shots]
    n_rest = fixed.count(None)
    if not n_rest:
        k = beat_dur / sum(fixed)
        return [f * k for f in fixed]
    rest = (beat_dur - sum(f for f in fixed if f)) / n_rest
    if rest > CAP and len(shots) > n_rest:
        room = sum(CAP - f for f in fixed if f)
        take = min(room, (rest - CAP) * n_rest)
        fixed = [f + (CAP - f) / room * take if f else None for f in fixed] if room > 0 else fixed
        rest = (beat_dur - sum(f for f in fixed if f)) / n_rest
    return [f if f else rest for f in fixed]


def stock_files(request):
    """shot id -> licensed file path, from the batch request's full_batch.items rows [id, theme, desc, shot]."""
    out = {}
    if not request:
        return out
    doc = yaml.safe_load(Path(request).read_text(encoding="utf-8")) or {}
    channel = doc.get("channel", "")
    for sid, theme, desc, shot in (doc.get("full_batch") or {}).get("items", []):
        out[str(shot)] = f"factory/stock/{channel}/{theme}/sb_{sid}_{desc}.mp4"
    return out


def beat_seconds(plan, timing):
    """Narration length per beat; beats whose text changed since the timing was made are scaled by word count."""
    tm = {t["i"]: t for t in timing} if timing else {}
    out = []
    for b in plan["beats"]:
        words = len(b["text"].split())
        t = tm.get(b["i"])
        if t:
            out.append(t["duration"] * words / max(len(t["words"]), 1) + 0.35)
        else:
            out.append(words / 2.6 + 0.35)
    return out


def convert(plan, timing=None, files=None, root=ROOT, fit=None, length=None):
    files = files or {}
    beats, missing, cadence = [], [], []
    for b, secs in zip(plan["beats"], beat_seconds(plan, timing)):
        ws = weights(b["shots"], secs)
        scenes = []
        for s, w in zip(b["shots"], ws):
            if not SHORT <= w <= LONG:
                cadence.append((s["id"], round(w, 1)))
            cut = [SFX[k] for k in SFX if k in str(s.get("sfx", ""))][:2]
            if s["kind"] == "footage":
                src = str(s["src"])
                path = files.get(str(s["id"]), "") if src.startswith("sb:") else src
                if not path or not (Path(root) / path).exists():
                    missing.append((s["id"], path or src[:70]))
                label = str(s.get("label") or "")
                label = "" if label.lower() == "none" or len(label.split()) > 4 else label
                note = re.search(r"use (\d+(?:\.\d+)?)\s*-", str(s.get("clip", "")))
                start = float(s.get("start", note.group(1) if note else 0.0))
                if length and path and (Path(root) / path).exists():
                    start = max(0.0, min(start, length(str(Path(root) / path)) - w - 0.15))
                sc = {"clip": str(Path(root) / path) if path else "", "start": round(start, 2), "label": label,
                      "credit": "Storyblocks", "cut_sfx": cut or ["whoosh"]}
            else:
                sc = dict(s["scene"])
                sc["camera_from"] = camera_from(sc["view"], s.get("cam", ""), bool(sc.get("panel")), fit)
            sc["w"] = round(w, 3)
            scenes.append(sc)
        beat = {"text": b["text"], "scene": scenes}
        if b.get("chapter"):
            beat["chapter"] = True
        beats.append(beat)
    return beats, missing, cadence


def main(argv):
    plan_path = Path(argv[0])
    opt = {argv[i]: argv[i + 1] for i in range(1, len(argv) - 1) if argv[i].startswith("--") and not argv[i + 1].startswith("--")}
    plan = yaml.safe_load(plan_path.read_text(encoding="utf-8"))
    timing = json.loads(Path(opt["--timing"]).read_text(encoding="utf-8")) if "--timing" in opt else None
    from .core import probe
    beats, missing, cadence = convert(plan, timing, stock_files(opt.get("--request")), length=lambda f: probe(f)[2])
    n = int(opt.get("--beats", 0)) or len(beats)
    ids = {s["id"] for b in plan["beats"][:n] for s in b["shots"]}
    missing = [m for m in missing if m[0] in ids]
    cadence = [c for c in cadence if c[0] in ids]
    print(f"{plan['channel']}/{plan['slug']}: {n} beats, {len(ids)} shots, footage missing {len(missing)}, outside 3-5.5 s {len(cadence)}")
    for sid, what in missing:
        print(f"  MISSING {sid}: {what}")
    for sid, secs in cadence:
        print(f"  CADENCE {sid}: {secs} s")
    if "--write" in argv:
        if missing:
            print("NOT written: footage missing")
            return 1
        base = json.loads((ROOT / "factory" / "scripts" / plan["channel"] / f"{plan['slug']}.json").read_text(encoding="utf-8"))
        base.update(slug=f"{plan['slug']}-v2", title=plan["title"], beats=beats[:n])
        out = ROOT / "factory" / "scripts" / plan["channel"] / f"{plan['slug']}-v2.json"
        out.write_text(json.dumps(base, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"written {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
