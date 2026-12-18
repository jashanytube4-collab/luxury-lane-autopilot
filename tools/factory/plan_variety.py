"""Variety QA for an animation-first shot plan (owner rule 2026-12-14: "ensure it is NOT boring - a LOT of animations").

python -m tools.factory.plan_variety <plan.yaml> [--timing narration-timing.json] [--beats N] [--without kind,kind]

FAILS when
  * any 10 s window of the video shows fewer than 3 distinct scene types (content types only: fills, pins, routes, lanes,
    rulers, movers, counters, charts, timelines, pulses, icons, grids, diagrams - chips are labels and do not count),
  * two adjacent shots look alike (same content types on a view that barely changed),
  * the same camera move (push / pull / drift / fly) is used twice in a row,
  * any 60 s window uses fewer than 6 distinct animation types (camera types count here),
  * the first shot has no hook (no fly-in from far away and no big number),
  * a shot has no SFX, no camera move, or is a word-only card/text.
--without lists scene kinds the engine does not implement yet: those keys are dropped and the shot's `fallback` is merged in,
so the plan is judged exactly as it will render. Run it twice (as planned and with --without) before a FABLE REQUEST.
Non-map engines (flat / mind / tech plans): a scene may carry an explicit `types: [..]` list (its content types for the
variety rules) and `kind: <name>`; when that kind is listed in --without the whole scene is replaced by the shot's `fallback`
(a complete scene with its own `types`). Camera text pan-l / pan-r / tilt counts as a fourth move class, pan.
Footage shots (kind: footage) count as content type `clip`.

OWNER 2026-12-14 20:35 hard targets (opt-in: plan key `targets`, judged as planned only, i.e. without --without):
  avg_max      average shot length in seconds (e.g. 3.3)          min_types   distinct `atype` values (shot key, e.g. 12)
  max_share    no single atype above this share of runtime (0.15)  max_map_run no more than N base-map shots in a row (2)
  clip_share   [lo, hi] share of runtime that is real footage     no_echo     chips / big / grid / panel / chart text must not
                                                                               repeat the beat's narration (core.is_echo)
A shot's base is `clip` (footage), the full-frame kind it carries (globe / share / radar / room / cutaway / lineup / section / tilt / ...) or `map`."""
import json
import re
import sys
from pathlib import Path

import yaml

from .plan_apply import beat_seconds, weights

CONTENT = {"fill": "highlight", "stages": "highlight", "pins": "pins", "arrows": "route", "supply": "pipeline", "front": "lanes",
           "ruler": "ruler", "xs": "mark", "big": "counter", "timeline": "timeline", "movers": "movers", "pulse": "pulse",
           "icons": "icons", "grid": "grid", "chart": "chart", "diagram": "diagram", "counter": "counter", "flow": "flow",
           "globe": "globe", "radar": "radar", "tilt": "terrain", "room": "schematic", "cutaway": "cutaway", "lineup": "lineup",
           "section": "section", "ticker": "ticker", "headline": "headline", "split": "split", "warships": "warships",
           "flash": "flash", "road": "schematic", "share": "icon_share", "draw_borders": "borders", "fleet": "fleet", "unfold": "chart_unfold",
           "donut": "donut", "pipe": "pipe_section", "gauge": "gauge", "scroll": "timeline_scroll", "funnel": "funnel",
           "zone": "zone", "daynight": "daynight",
           # Barrel Brief full-frame kinds (maps_bb, 2026-12-17)
           "crash": "price_crash", "zero_floor": "zero_floor", "handoff": "handoff", "trio": "trio", "apron": "apron",
           "queue": "checkpoint", "station": "station",
           # Barrel Brief batch 2 (maps_bb, oil-below-zero-v2 full, 2026-12-17)
           "contract": "contract", "tankfarm": "tank_farm", "calendar": "calendar", "well": "well_section", "power": "power_grid",
           "broker": "broker_screen",
           # Rate Desk full-frame kinds (maps_rd, fed-hike-mortgage-down pilot, 2026-12-17)
           "rate_rail": "rate_rail", "rate_split": "rate_split", "rate_board": "rate_board", "fed_dial": "fed_dial",
           "home_letter": "home_scene", "home_tv": "tv_scene", "mystery": "mystery_card", "mystery_path": "path_stations",
           "fed_ext": "building", "fed_table": "meeting_table", "fed_vote": "roll_call", "rate_quarter": "magnify_slice",
           "rate_steps": "staircase",
           # Rate Desk batch 2 (maps_rd, fed-hike-mortgage-down full, 2026-12-18)
           "bank_night": "bank_scene",
           "calendar_rd": "calendar_clock",
           "short_loan": "loan_closeup",
           "coin_jar": "coin_jar",
           "term_ribbon": "term_ribbon",
           "loan_office": "office_scene",
           "bond_bundle": "bond_flow",
           "scale": "balance_scale",
           "bond_card": "bond_closeup",
           "yield_desk": "yield_desk",
           "surprise": "surprise_cards",
           "yield_line": "line_chart_ff",
           "rate_stack": "rate_slabs",
           "payment_meter": "payment_meter",
           "dot_plot": "dot_plot",
           "outro": "outro",
           # Barrel Brief batch 3 (maps_bb3, fujairah-back-door, 2026-12-18)
           "anchor_strike": "strike", "strike_board": "strike_board", "anchorage": "anchorage", "sts": "ship_transfer"}
FULLFRAME = ("globe", "share", "radar", "room", "cutaway", "lineup", "section", "tilt", "ticker", "headline", "split", "road", "fleet", "unfold",
             "donut", "pipe", "gauge", "scroll", "funnel",
             "stage", "explainer", "doc", "portrait",
             "crash", "zero_floor", "handoff", "trio", "apron", "queue", "station",
             "contract", "tankfarm", "calendar", "well", "power", "broker",
             "rate_rail", "rate_split", "rate_board", "fed_dial", "home_letter", "home_tv", "mystery", "mystery_path", "fed_ext",
             "fed_table", "fed_vote", "rate_quarter", "rate_steps",
             "bank_night", "calendar_rd", "short_loan", "coin_jar", "term_ribbon", "loan_office", "bond_bundle", "scale",
             "bond_card", "yield_desk", "surprise", "yield_line", "rate_stack", "payment_meter", "dot_plot", "outro",
             "anchor_strike", "strike_board", "anchorage", "sts")  # Boardroom Wars full-frame sets / motion graphics / papers / portrait cards
WORD_ONLY = ("card", "text")
WINDOW, MIN_TYPES, MINUTE, MIN_PER_MINUTE = 10.0, 3, 60.0, 6


def cam_class(shot):
    """push / pull / drift / fly, the way plan_apply turns the free-text `cam` line into a camera move."""
    if shot.get("cam_from"):
        return "fly"
    c = str(shot.get("cam", "")).lower()
    if re.search(r"pull|zoom out|zoom-out", c):
        return "pull"
    if re.search(r"push|zoom in|fly|follow", c):
        return "push"
    if re.search(r"\bpan-[lr]\b|\btilt\b", c):
        return "pan"
    return "drift"


def effective_scene(shot, without=()):
    """The scene as it will render: kinds listed in `without` are dropped and the shot's fallback takes their place."""
    sc = dict(shot.get("scene") or {})
    if without and sc.get("kind") in without:               # flat/mind plans: the kind itself is missing -> whole-scene fallback
        return dict(shot.get("fallback") or {})
    if without and any(k in sc for k in without):
        sc = {k: v for k, v in sc.items() if k not in without}
        sc.update(shot.get("fallback") or {})
    return sc


def content_types(scene):
    out = set()
    for key, name in CONTENT.items():
        v = scene.get(key)
        if v in (None, False, [], {}, ""):
            continue
        out.add(name)
    p = scene.get("panel")
    if p:
        out.add("compare" if p.get("bars") else "panel")
    q = scene.get("queue")
    if isinstance(q, dict) and q.get("mode") == "busy":   # a full checkpoint is a crowd scene, not the empty one-lane look
        out.discard("checkpoint")
        out.update(("crowd", "counter" if q.get("count_to") is not None else "crowd"))
    for t in scene.get("types") or ():                      # explicit content types (non-map engines)
        out.add(str(t))
    return out


def all_types(shot, scene):
    out = set(content_types(scene))
    cc = cam_class(shot)
    if cc == "fly":
        span0 = float((shot.get("cam_from") or {}).get("span", 0))
        span1 = float((scene.get("view") or {}).get("span", 0) or 0)
        out.add("globe" if max(span0, span1) >= 60 else "fly")
    elif cc in ("push", "pull"):
        out.add("zoom")
    return out


def _field(v, key):
    """Text of a dict field, or a plain string/number (flat engine) itself."""
    if isinstance(v, dict):
        return v.get(key, "")
    return v if isinstance(v, (str, int, float)) else ""


def scene_texts(sc):
    """On-screen words that are not place names: chips, big numbers, grid / panel / chart labels, ruler labels."""
    out = [_field(c, "text") for c in sc.get("chips") or ()]
    big = sc.get("big") or {}
    if isinstance(big, dict):  # maps engine: {text, sub}
        out += [big.get("text", ""), big.get("sub", "")]
    else:  # flat engine: big = number, prefix/suffix/caption beside it
        out += [f"{sc.get('prefix', '')}{big}{sc.get('suffix', '')}", sc.get("caption", "")]
    for k, f in (("grid", "label"), ("panel", "title"), ("panel", "caption"), ("chart", "title")):
        out.append(_field(sc.get(k) or {}, f) if isinstance(sc.get(k), dict) else "")
    for k in ("arrows", "ruler"):
        v = sc.get(k) or ()
        out += [_field(a, "label") for a in (v if isinstance(v, list) else [v])]
    for k, fs in (("stage", ("label",)), ("explainer", ("label",)), ("street", ("label",)), ("portrait", ("role",)),
                  ("doc", ("title", "label", "amount"))):  # full-frame kinds (Boardroom Wars): pills, titles, roles
        v = sc.get(k)
        if isinstance(v, dict):
            out += [_field(v, f) for f in fs]
            out += [str(c) for c in (v.get("chips") or []) + (v.get("lines") or []) if k in ("explainer", "doc")]
    return [str(x) for x in out if x]


def target_faults(rows, tg):
    """Owner 2026-12-14 20:35 hard targets (see module doc)."""
    out = []
    if not rows or not tg:
        return out
    end = rows[-1]["start"] + rows[-1]["dur"]
    if "avg_max" in tg and end / len(rows) > float(tg["avg_max"]) + 1e-6:
        out.append(("AVG_LONG", "-", f"average shot {end / len(rows):.2f} s > {tg['avg_max']} s ({len(rows)} shots / {end:.0f} s)"))
    share = {}
    for r in rows:
        share[r["atype"] or "?"] = share.get(r["atype"] or "?", 0.0) + r["dur"]
    if "?" in share:
        out.append(("NO_ATYPE", ",".join(r["id"] for r in rows if not r["atype"]), "shot has no atype"))
    if "min_types" in tg and len(share) < int(tg["min_types"]):
        out.append(("FEW_TYPES", "-", f"{len(share)} animation types < {tg['min_types']}: {sorted(share)}"))
    for a, d in share.items():
        if "max_share" in tg and d / end > float(tg["max_share"]) + 1e-6:
            out.append(("TYPE_SHARE", a, f"{d / end:.0%} of runtime > {float(tg['max_share']):.0%}"))
    run = 0
    for r in rows:
        run = run + 1 if r["base"] == "map" else 0
        if "max_map_run" in tg and run > int(tg["max_map_run"]):
            out.append(("MAP_RUN", r["id"], f"{run} base-map shots in a row > {tg['max_map_run']}"))
    if "clip_share" in tg:
        lo, hi = (float(x) for x in tg["clip_share"])
        c = sum(r["dur"] for r in rows if r["base"] == "clip") / end
        if not lo <= c <= hi:
            out.append(("CLIP_SHARE", "-", f"real clips {c:.0%} of runtime, target {lo:.0%}-{hi:.0%}"))
    if tg.get("no_echo"):
        from .core import is_echo
        for r in rows:
            for txt in r["texts"]:
                if is_echo(txt, r["narration"]):
                    out.append(("ECHO", r["id"], f"on-screen '{txt}' repeats the narration"))
    for a, b in zip(rows, rows[1:]):
        if a["atype"] and a["atype"] == b["atype"]:
            out.append(("SAME_ATYPE", f"{a['id']}>{b['id']}", f"atype {a['atype']} twice in a row"))
    return out


def views_close(a, b):
    a, b = a or {}, b or {}
    if "fit" in a or "fit" in b:
        return a.get("fit") == b.get("fit")
    try:
        sa, sb = float(a["span"]), float(b["span"])
        d = max(abs(float(a["lat"]) - float(b["lat"])), abs(float(a["lon"]) - float(b["lon"])))
    except (KeyError, TypeError, ValueError):
        return False
    return d < 0.35 * max(sa, sb) and max(sa, sb) / max(min(sa, sb), 1e-6) < 1.5


def table(plan, timing=None, beats=None, without=()):
    """One row per shot: id, start, dur, cam class, content types, all types, view."""
    rows, t = [], 0.0
    secs = beat_seconds(plan, timing)
    for b, bd in list(zip(plan["beats"], secs))[: beats or len(plan["beats"])]:
        for s, w in zip(b["shots"], weights(b["shots"], bd)):
            clip = s.get("kind") == "footage"
            sc = {} if clip else effective_scene(s, without)
            if clip:
                base = "clip"
            elif "kind" in sc:  # flat engine: the scene kind is the backdrop; only `pin` (world map) is a base map
                base = "map" if sc["kind"] == "pin" else str(sc["kind"])
            else:
                base = next((k for k in FULLFRAME if sc.get(k)), "map")
            rows.append({"id": s["id"], "start": round(t, 2), "dur": round(w, 2), "cam": cam_class(s),
                         "content": {"clip"} if clip else content_types(sc),
                         "types": {"clip"} if clip else all_types(s, sc), "view": sc.get("view"), "sfx": str(s.get("sfx") or ""),
                         "word_only": any(sc.get(k) for k in WORD_ONLY), "continuation": bool(s.get("continuation")),
                         "base": base, "atype": str(s.get("atype") or ""), "texts": scene_texts(sc), "narration": b.get("text", "")})
            t += w
        t += 0.0
    return rows


def faults(rows):
    out = []
    if not rows:
        return [("EMPTY", "-", "no shots")]
    end = rows[-1]["start"] + rows[-1]["dur"]
    first = rows[0]
    if not ({"globe", "fly", "counter", "price_crash", "strike"} & first["types"]):
        out.append(("HOOK", first["id"], "first shot needs a fly-in from far away (cam_from) or a big number"))
    for r in rows:
        if r["word_only"]:
            out.append(("WORD_ONLY", r["id"], "card/text screen"))
        if not r["sfx"]:
            out.append(("NO_SFX", r["id"], "shot has no sfx"))
        if not r["content"]:
            out.append(("BARE", r["id"], "no content type (labels only)"))
    for a, b in zip(rows, rows[1:]):
        if a["cam"] == b["cam"]:
            out.append(("SAME_MOVE", f"{a['id']}>{b['id']}", f"camera {a['cam']} twice in a row"))
        if b["continuation"]:
            continue
        if a["content"] == b["content"] and (views_close(a["view"], b["view"]) or len(a["content"]) <= 1):
            out.append(("ALIKE", f"{a['id']}>{b['id']}", f"same look: {sorted(a['content'])} on a view that barely changed"))
    t = 0.0
    while t + WINDOW <= end + 0.01:
        seen = set()
        for r in rows:
            overlap = min(r["start"] + r["dur"], t + WINDOW) - max(r["start"], t)
            if overlap >= 1.0:
                seen |= r["content"]
        if len(seen) < MIN_TYPES:
            out.append(("THIN_10S", f"{t:.0f}-{t + WINDOW:.0f}s", f"only {sorted(seen)}"))
        t += 1.0
    t = 0.0
    while True:
        hi = min(t + MINUTE, end)
        seen = set()
        for r in rows:
            if min(r["start"] + r["dur"], hi) - max(r["start"], t) >= 1.0:
                seen |= r["types"]
        if len(seen) < MIN_PER_MINUTE and hi - t >= 30:
            out.append(("THIN_60S", f"{t:.0f}-{hi:.0f}s", f"only {len(seen)} animation types: {sorted(seen)}"))
        if hi >= end:
            break
        t += 10.0
    return out


def check(plan, timing=None, beats=None, without=()):
    rows = table(plan, timing, beats, without)
    fs = faults(rows)
    if not without:
        fs += target_faults(rows, plan.get("targets"))
    return rows, fs


def main(argv):
    plan_path = Path(argv[0])
    opt = {argv[i]: argv[i + 1] for i in range(1, len(argv) - 1) if argv[i].startswith("--") and not argv[i + 1].startswith("--")}
    plan = yaml.safe_load(plan_path.read_text(encoding="utf-8"))
    timing = json.loads(Path(opt["--timing"]).read_text(encoding="utf-8")) if "--timing" in opt else None
    without = tuple(k for k in opt.get("--without", "").split(",") if k)
    rows, fs = check(plan, timing, int(opt.get("--beats", 0)) or None, without)
    for r in rows:
        print(f"  {r['id']:>4} {r['start']:6.1f} {r['dur']:4.1f} {r['cam']:<5} {r['base']:<8} {r['atype']:<14} {'/'.join(sorted(r['content'])) or '-'}")
    types = set().union(*(r["types"] for r in rows)) if rows else set()
    mode = f"without {','.join(without)}" if without else "as planned"
    print(f"{plan['channel']}/{plan['slug']} ({mode}): {len(rows)} shots, {len(types)} animation types, {len(fs)} faults")
    for code, where, what in fs:
        print(f"  {code} {where}: {what}")
    return 1 if fs else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
