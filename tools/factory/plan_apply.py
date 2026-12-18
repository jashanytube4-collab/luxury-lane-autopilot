"""Turn a Fable shot plan (factory/plans/<channel>/<slug>.yaml) into a renderable maps script pack.

python -m tools.factory.plan_apply <plan.yaml> [--timing narration-timing.json] [--request stock_request.yaml] [--beats N]
                                   [--without kind,kind] [--write]

Each plan shot becomes one scene of its beat: footage -> {"clip", "start", "label", "w", "cut_sfx"}, map -> the plan scene plus a
"camera_from" so the camera moves for the whole shot (a shot key `cam_from: {lat, lon, span}` is used as is, e.g. a globe dive).
--without lists scene kinds maps.py does not implement yet: those keys are dropped and the shot's `fallback` scene is merged in,
so a pack never relies on a key the renderer would silently ignore. Prints a preflight: footage files still missing, shots outside
3-5.5 s and the scene kinds the pack still needs from the engine. Without --write nothing is saved. With --write the pack goes to
factory/scripts/<channel>/<slug>-v2.json (or <slug>.json when the slug already ends in -vN), and only if no footage is missing
inside the chosen beats (a pack with holes must never reach the renderer)."""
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


ENGINE_KINDS = ("movers", "pulse", "icons", "grid", "chart", "diagram")
FF_CAM_KINDS = ("stage", "explainer", "doc", "portrait", "street", "crash", "zero_floor", "handoff", "trio", "apron", "queue", "station",
                "contract", "tankfarm", "calendar", "well", "power", "broker",
                "rate_rail", "rate_split", "rate_board", "fed_dial", "home_letter", "home_tv", "mystery", "mystery_path",
                "fed_ext", "fed_table", "fed_vote", "rate_quarter", "rate_steps",
                "bank_night", "calendar_rd", "short_loan", "coin_jar", "term_ribbon", "loan_office", "bond_bundle", "scale",
                "bond_card", "yield_desk", "surprise", "yield_line", "rate_stack", "payment_meter", "dot_plot", "outro",
                "anchor_strike", "strike_board", "anchorage", "sts")


def pack_paths(channel, slug, root=ROOT):
    """(base pack to copy metadata from, output pack). A slug that already ends in -vN writes <slug>.json and reads its base
    from the first existing of <slug>.json, <stem>-v2.json, <stem>.json (stem = slug without -vN)."""
    d = Path(root) / "factory" / "scripts" / channel
    m = re.match(r"^(.*)-v(\d+)$", slug)
    if not m:
        return d / f"{slug}.json", d / f"{slug}-v2.json"
    stem = m.group(1)
    for cand in (d / f"{slug}.json", d / f"{stem}-v2.json", d / f"{stem}.json"):
        if cand.exists():
            return cand, d / f"{slug}.json"
    return d / f"{stem}.json", d / f"{slug}.json"


def scene_for(shot, without=()):
    """The map scene as it must render: kinds in `without` are dropped and the shot's fallback takes their place."""
    sc = dict(shot["scene"])
    if without and any(k in sc for k in without):
        sc = {k: v for k, v in sc.items() if k not in without}
        sc.update(shot.get("fallback") or {})
    return sc


def cam_word(cam):
    """flat engine camera move from the plan's free-text `cam` line (first matching word wins in this order)."""
    c = str(cam or "").lower()
    for word, rx in (("fly", r"\bfly"), ("pan-l", r"pan-l|pan left"), ("pan-r", r"pan-r|pan right"), ("pull", r"pull|zoom out|zoom-out"),
                     ("push", r"push|zoom in|follow|drop")):
        if re.search(rx, c):
            return word
    return "push"


ECHO_KEYS = ("label", "pill", "cap", "title")


def strip_echo(sc, narration):
    """Drop every text key that repeats the beat's narration (owner 2026-12-14, all channels); depth marks too."""
    from .core import is_echo
    sc = dict(sc)
    for k in ECHO_KEYS:
        if sc.get(k) and is_echo(str(sc[k]).replace("*", ""), narration):
            sc.pop(k)
            if k == "label":
                sc.pop("sub", None)
    if sc.get("marks"):
        sc["marks"] = [m for m in sc["marks"] if not is_echo(str(m.get("t", "")), narration)]
    return sc


def flat_scene(shot, without=(), supported=None):
    """A flat-engine scene for one plan shot: the plan scene when its kind/variant is built (and not in `without`), else the
    shot's fallback. Adds cam (push/pull/pan-l/pan-r/fly), sfx names and, for the new animation kinds, the label as a pill."""
    sc = dict(shot["scene"])
    sc.setdefault("kind", shot["kind"])
    fell = sc["kind"] in without or (supported is not None and not supported(sc))
    if fell:
        sc = dict(shot.get("fallback") or {"kind": "ocean", "animal": "squid", "cap": str(sc.get("label", ""))})
    elif sc["kind"] in FLAT_NEW and sc.get("label"):
        sc["pill"] = sc.pop("label")
    sc.pop("types", None)
    if shot.get("chip"):
        sc["chip"] = str(shot["chip"])
    sc["cam"] = cam_word(shot.get("cam"))
    sc["sfx"] = [x.strip() for x in str(shot.get("sfx", "")).split("+") if x.strip()]
    return sc, fell


FLAT_NEW = ("stage", "encounter", "anatomy", "cam_drop", "glow", "split", "timeline", "icon")


def plan_engine(plan, root=ROOT):
    f = Path(root) / "factory" / "profiles" / f"{plan.get('channel', '')}.json"
    try:
        return json.loads(f.read_text(encoding="utf-8")).get("engine", "maps")
    except (OSError, ValueError):
        return "maps"


def convert(plan, timing=None, files=None, root=ROOT, fit=None, length=None, without=(), fallbacks=None):
    files = files or {}
    beats, missing, cadence = [], [], []
    flat = plan_engine(plan, root) == "flat"
    supported = None
    if flat:
        from .flat_kinds import supported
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
                if label:
                    from .core import is_echo
                    label = "" if is_echo(label, b["text"]) else label
                note = re.search(r"use (\d+(?:\.\d+)?)\s*-", str(s.get("clip", "")))
                start = float(s.get("start", note.group(1) if note else 0.0))
                if length and path and (Path(root) / path).exists():
                    start = max(0.0, min(start, length(str(Path(root) / path)) - w - 0.15))
                sc = {"clip": str(Path(root) / path) if path else "", "start": round(start, 2), "label": label,
                      "credit": "Storyblocks", "cut_sfx": cut or ["whoosh"]}
            elif flat:
                sc, fell = flat_scene(s, without, supported)
                sc = strip_echo(sc, b["text"])
                if fell and fallbacks is not None:
                    fallbacks.append(s["id"])
            else:
                sc = scene_for(s, without)
                if any(sc.get(k) for k in FF_CAM_KINDS):
                    sc["cam"] = cam_word(s.get("cam"))                  # full-frame kinds move their own camera (maps_stage/_explain/_bb)
                sc["camera_from"] = dict(s["cam_from"]) if s.get("cam_from") else camera_from(sc["view"], s.get("cam", ""), bool(sc.get("panel") or sc.get("grid") or sc.get("chart")), fit)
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
    without = tuple(k for k in opt.get("--without", "").split(",") if k)
    fb = []
    beats, missing, cadence = convert(plan, timing, stock_files(opt.get("--request")), length=lambda f: probe(f)[2], without=without, fallbacks=fb)
    n = int(opt.get("--beats", 0)) or len(beats)
    ids = {s["id"] for b in plan["beats"][:n] for s in b["shots"]}
    missing = [m for m in missing if m[0] in ids]
    cadence = [c for c in cadence if c[0] in ids]
    needs = sorted({k for b in beats[:n] for sc in b["scene"] for k in ENGINE_KINDS if sc.get(k)})
    print(f"{plan['channel']}/{plan['slug']}: {n} beats, {len(ids)} shots, footage missing {len(missing)}, outside 3-5.5 s {len(cadence)}, "
          f"engine kinds used: {', '.join(needs) or 'none'}" + (f" (fallbacks applied for {', '.join(without)})" if without else ""))
    ids_n = [s["id"] for b in plan["beats"][:n] for s in b["shots"]]
    fb = [i for i in fb if i in ids_n]
    if fb:
        print(f"  FALLBACK (engine kind/variant not built) {len(fb)}: {' '.join(fb)}")
    for sid, what in missing:
        print(f"  MISSING {sid}: {what}")
    for sid, secs in cadence:
        print(f"  CADENCE {sid}: {secs} s")
    if "--write" in argv:
        if missing:
            print("NOT written: footage missing")
            return 1
        base_path, out = pack_paths(plan["channel"], plan["slug"])
        base = json.loads(base_path.read_text(encoding="utf-8"))
        base.update(slug=out.stem, title=plan["title"], beats=beats[:n])
        if plan.get("engine"):
            base["engine"] = plan["engine"]
        out.write_text(json.dumps(base, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"written {out} (metadata from {base_path.name})")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
