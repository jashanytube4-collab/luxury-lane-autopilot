"""AUTOTUNE - closed-loop self-optimiser for the Luxury Lane Shorts autopilot (owner order 2026-12-20, no Claude needed).

    python -m tools.autotune                  analyse + write rocky/autotune/proposal-<date>.md (no config change)
    python -m tools.autotune --daily          what Compute Always On.bat runs: proposal mode for the first 3 days,
                                              then --apply only for levers with >= 20 matured Shorts in BOTH arms
    python -m tools.autotune --apply          apply bounded moves to config.yaml, run pytest, commit config.yaml only,
                                              git pull --rebase, push, log DECISION/WHY/EXPECTED/CHECK
    python -m tools.autotune --undo [id|last] put the old config value back (commit + push), one command
    python -m tools.autotune --off | --on     kill switch (rocky/autotune/OFF file): --daily then does nothing

What it controls (config.yaml, bounds in LEVERS): short.moment_share, short.toon_share, short.descriptive_title_share,
short.question_share, short.long_share (30 s story band vs 12-17 s), schedule.shorts_per_day (12-30).
Observed only (no config knob yet, reported + explorer candidates): outside-name titles, publish hour band, end-pointer,
posts types. NEVER touched: monetisation, Long-video story order, anything outside the whitelist.

Method: every matured Short (>= 24 h old) gets an age-equalised reward (views at 24 h / 72 h from the daily snapshots in
rocky/video_history.json, decay exponent calibrated from the data), joined to its day-file slot (kind, title style, hour,
voiced, long_short flag). Each lever is a 2-arm bandit (arm ON vs OFF in its population): shrunken Normal posterior of the
mean log-reward (pseudo-observations pull small samples to the group mean) and Thompson probability P(ON better). The share
moves by MAX_STEP*(2P-1) (never more than 0.10 per day), inside floor/ceiling bounds that keep ~15% exploration on the
losing arm. ROLLBACK: 3 days after a change the blended reward of the new Shorts is compared with the pre-change baseline;
below baseline by more than the noise band -> the old value is restored automatically.
Hard safety: Shorts/day 12..30; >= 70% voiced Shorts (reused-content rule 47); a single open change per lever."""
from __future__ import annotations

import json
import math
import random
import re
import statistics as st
import subprocess
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
AT_DIR = ROOT / "rocky" / "autotune"
STATE = AT_DIR / "state.json"
CAND = AT_DIR / "candidates.json"
OFF = AT_DIR / "OFF"
HIST = ROOT / "rocky" / "video_history.json"
DAYS = ROOT / "state" / "days"
CATALOG = ROOT / "state" / "catalog.json"
CONFIG = ROOT / "config.yaml"
DUBAI = timezone(timedelta(hours=4))
NOWIN = getattr(subprocess, "CREATE_NO_WINDOW", 0)

MAX_STEP = 0.10            # max change of any share per day
MIN_N_ARM = 20             # matured Shorts per arm before an automatic --apply
MIN_P = 0.75               # Thompson P(best) needed to move at all (inside the band = hold, keep exploring)
PROPOSAL_DAYS = 3          # first days: proposals only
PRIOR_K = 6.0              # shrinkage: pseudo-observations at the group mean
MIN_AGE_H = 24.0
MIN_VOICED = 0.70          # rule 47
SHORTS_MIN, SHORTS_MAX = 12, 30
ROLLBACK_DAYS = 3
SNAP_HOUR = 12             # a daily snapshot is dated D; assumed taken ~12:00 Dubai (age = that minus publish time)

# lever: config key, (floor, ceiling), step, population filter, ON-arm predicate. Floors/ceilings keep ~15% exploration.
LEVERS = {
    "moment_share": dict(key="short.moment_share", lo=0.10, hi=0.30, step=MAX_STEP, pop="nontoon", on="is_moment",
                         note="moment (music-only) vs voiced Shorts; ceiling 0.30 = rule 47 (>=70% voiced)"),
    "toon_share": dict(key="short.toon_share", lo=0.05, hi=0.35, step=MAX_STEP, pop="all", on="is_toon",
                       note="animated cartoon Shorts vs footage Shorts (rocky_mind also nudges this on missed slots)"),
    "descriptive_title_share": dict(key="short.descriptive_title_share", lo=0.15, hi=0.85, step=MAX_STEP, pop="moment",
                                    on="is_descriptive", note="'Prince Hamdan <action>' titles vs fan-line quote titles"),
    "question_share": dict(key="short.question_share", lo=0.05, hi=0.35, step=MAX_STEP, pop="narrated",
                           on="is_question", note="curiosity-question titles on narrated Shorts"),
    "long_share": dict(key="short.long_share", lo=0.10, hi=0.50, step=MAX_STEP, pop="narrated_known_len", on="is_long_short",
                       note="25-33 s story Shorts vs 12-17 s Shorts (length band)"),
    "shorts_per_day": dict(key="schedule.shorts_per_day", lo=SHORTS_MIN, hi=SHORTS_MAX, step=2, pop="days", on="n/a",
                           note="volume: total age-equalised reward per day, high-count days vs low-count days"),
}
OBSERVE_ONLY = {
    "outside_name_title": "title names an outside celebrity/brand (Musk, Amazon, Tesla...) - no config knob, explorer candidate",
    "hour_band": "publish hour band (night/morning/afternoon/evening) - read-only: the gap/window schedule fills the day",
    "end_pointer": "Short end-pointer to the long on/off - no per-Short flag stored yet (needs a slot field)",
    "posts_types": "Posts-tab types - no per-post view data in the list reads",
}
OUTSIDE = re.compile(r"\b(musk|elon|tesla|amazon|bezos|apple|google|trump|putin|biden|modi|messi|ronaldo|nasa|spacex|"
                     r"zuckerberg|obama|king charles|queen|beckham|ferrari|rolls|bugatti|lamborghini|netflix|disney)\b", re.I)
DESCR = re.compile(r"^\s*(prince hamdan|sheikh hamdan|crown prince|hamdan|fazza|his highness)\b", re.I)
QWORD = re.compile(r"^(why|how|what|who|when|where|is|are|can|could|did|do|does|will|would|should)\b", re.I)
EMOJI = re.compile("[\U0001F300-\U0001FAFF\u2600-\u27BF\u2764]")


# ----------------------------------------------------------------------------- tiny IO helpers
def now_dubai() -> datetime:
    return datetime.now(DUBAI)


def _json(p: Path, default):
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return default


def _write(p: Path, obj) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(obj, ensure_ascii=False, indent=1), encoding="utf-8")


def load_state() -> dict:
    s = _json(STATE, {})
    s.setdefault("first_run", None)
    s.setdefault("last_run", None)
    s.setdefault("changes", [])
    s.setdefault("alpha", 0.5)
    return s


def git(*a, timeout=300):
    return subprocess.run(["git", *a], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace",
                          timeout=timeout, creationflags=NOWIN)


# ----------------------------------------------------------------------------- data: day files + history -> observations
def load_days() -> dict[str, dict]:
    """state/days/*.json; origin/main copies win when they hold more video ids (the autopilot commits there)."""
    out: dict[str, dict] = {}
    for f in DAYS.glob("*.json"):
        d = _json(f, None)
        if isinstance(d, dict):
            out[f.stem] = d
    try:
        ls = git("ls-tree", "-r", "--name-only", "origin/main", "state/days/", timeout=60)
        for name in ls.stdout.split():
            day = Path(name).stem
            r = git("show", f"origin/main:{name}", timeout=60)
            if r.returncode != 0:
                continue
            try:
                d = json.loads(r.stdout)
            except ValueError:
                continue
            n_new = sum(1 for s in d.get("slots", []) if s.get("video_id"))
            n_old = sum(1 for s in out.get(day, {}).get("slots", []) if s.get("video_id"))
            if day not in out or n_new > n_old:
                out[day] = d
    except Exception:  # noqa: BLE001  offline / no git: local files only
        pass
    return out


def classify_title(title: str) -> dict:
    t = re.sub(r"(\s*#\w+)+\s*$", "", title or "").strip()
    return {"descriptive": bool(DESCR.match(t)), "question": t.endswith("?") or bool(QWORD.match(t)),
            "outside": bool(OUTSIDE.search(t)), "has_number": bool(re.search(r"\d", t)), "has_emoji": bool(EMOJI.search(title or "")),
            "short_title": len(t) <= 45, "hashtags": "#" in (title or ""),
            "curiosity": bool(re.search(r"\b(nobody|secret|never|truth|really|revealed|hidden|why|first|only)\b", t, re.I)),
            "pronoun_hook": bool(re.match(r"^(he|his|she|they)\b", t, re.I))}


def band(hour: int) -> str:
    return "night" if hour < 6 else "morning" if hour < 12 else "afternoon" if hour < 18 else "evening"


def build_obs(days: dict, hist: dict, catalog: dict, now: datetime | None = None) -> list[dict]:
    """One row per published Short: attributes from the day slot + age-equalised reward fields from the snapshots."""
    now = now or now_dubai()
    rows = []
    for day, d in sorted(days.items()):
        for s in d.get("slots", []):
            vid = s.get("video_id")
            if s.get("type") != "short" or not vid or vid not in hist:
                continue
            try:
                at = datetime.fromisoformat(s["at"])
            except (KeyError, ValueError):
                continue
            kind = s.get("kind") or "other"
            c = classify_title(s.get("title", ""))
            long_flag = (catalog.get(s.get("event", ""), {}) or {}).get("long_short")
            rows.append({"id": vid, "day": day, "at": at, "hour": at.astimezone(DUBAI).hour, "kind": kind,
                         "voiced": bool(s.get("voiced")), "title": s.get("title", ""), "long_short": long_flag,
                         "snaps": hist[vid].get("snaps", {}), **{"t_" + k: v for k, v in c.items()}})
    return rows


def snap_age_h(snapday: str, at: datetime) -> float:
    ts = datetime.fromisoformat(snapday).replace(hour=SNAP_HOUR, tzinfo=DUBAI)
    return (ts - at).total_seconds() / 3600.0


def calibrate_alpha(rows: list[dict], default: float = 0.5) -> float:
    """Views ~ age^alpha between snapshots (age 1..14 d). Median over videos, clipped to [0.1, 0.9]."""
    slopes = []
    for r in rows:
        pts = sorted((snap_age_h(k, r["at"]), v["views"]) for k, v in r["snaps"].items())
        pts = [(a, v) for a, v in pts if 24 <= a <= 14 * 24 and v > 20]
        if len(pts) >= 2 and pts[-1][0] > pts[0][0] * 1.3 and pts[-1][1] > pts[0][1]:
            slopes.append(math.log(pts[-1][1] / pts[0][1]) / math.log(pts[-1][0] / pts[0][0]))
    return min(0.9, max(0.1, st.median(slopes))) if len(slopes) >= 5 else default


def add_rewards(rows: list[dict], alpha: float) -> list[dict]:
    """r24 = log1p(views at 24 h), r72 = log1p(views at 72 h, only when a snapshot >= 72 h exists), reward = blend.
    Snapshots older than the target age are scaled back along views ~ age^alpha."""
    out = []
    for r in rows:
        pts = sorted((snap_age_h(k, r["at"]), v) for k, v in r["snaps"].items())
        pts = [(a, v) for a, v in pts if a >= MIN_AGE_H]
        if not pts:
            continue
        a24, v24 = min(pts, key=lambda p: abs(math.log(p[0] / 24.0)))
        e24 = v24["views"] * (24.0 / a24) ** alpha
        r = dict(r)
        r["r24"] = math.log1p(max(0.0, e24))
        p72 = [p for p in pts if p[0] >= 72]
        if p72:
            a72, v72 = min(p72, key=lambda p: abs(math.log(p[0] / 72.0)))
            r["r72"] = math.log1p(v72["views"] * (72.0 / a72) ** alpha)
            r["reward"] = 0.7 * r["r24"] + 0.3 * r["r72"]
        else:
            r["r72"], r["reward"] = None, r["r24"]
        last = pts[-1][1]
        r["views_now"], r["rev_now"] = last["views"], last.get("rev", 0.0)
        out.append(r)
    return out


# ----------------------------------------------------------------------------- bandit (pure, unit tested)
def arm_stats(xs: list[float]) -> tuple[int, float, float]:
    n = len(xs)
    if n == 0:
        return 0, 0.0, 0.0
    m = sum(xs) / n
    v = sum((x - m) ** 2 for x in xs) / (n - 1) if n > 1 else 0.0
    return n, m, v


def shrunk(xs: list[float], prior_mean: float, prior_var: float, k: float = PRIOR_K) -> tuple[float, float]:
    """Posterior mean and variance of the arm mean, shrunk towards the group mean with k pseudo-observations."""
    n, m, _ = arm_stats(xs)
    mu = (n * m + k * prior_mean) / (n + k)
    return mu, prior_var / (n + k)


def thompson_p(on: list[float], off: list[float], seed, draws: int = 4000) -> dict:
    """P(ON arm better) by Thompson sampling from the shrunken posteriors; also the effect and sample sizes."""
    allx = on + off
    if len(allx) < 2:
        return {"p": 0.5, "n_on": len(on), "n_off": len(off), "effect": 0.0, "se": 1.0}
    gm = sum(allx) / len(allx)
    gv = max(arm_stats(allx)[2], 1e-6)
    m1, v1 = shrunk(on, gm, gv)
    m0, v0 = shrunk(off, gm, gv)
    rnd = random.Random(str(seed))
    wins = sum(rnd.gauss(m1, math.sqrt(v1)) > rnd.gauss(m0, math.sqrt(v0)) for _ in range(draws))
    return {"p": wins / draws, "n_on": len(on), "n_off": len(off), "effect": m1 - m0, "se": math.sqrt(v1 + v0),
            "mean_on": m1, "mean_off": m0}


def propose_share(cur: float, p: float, lo: float, hi: float, step: float = MAX_STEP, min_p: float = MIN_P) -> float:
    """Bounded move: step*(2p-1) when P(best) is outside the hold band, else stay. Always within [lo, hi]."""
    if min_p > p > 1 - min_p:
        return round(min(hi, max(lo, cur)), 2)
    delta = max(-step, min(step, step * (2 * p - 1)))
    return round(min(hi, max(lo, cur + delta)), 2)


def propose_int(cur: int, p: float, lo: int, hi: int, step: int = 2, min_p: float = MIN_P) -> int:
    if min_p > p > 1 - min_p:
        return int(min(hi, max(lo, cur)))
    return int(min(hi, max(lo, cur + (step if p > 0.5 else -step))))


def noise_band(base: list[float], post: list[float], z: float = 1.5, floor: float = 0.05) -> float:
    """Allowed drop (log-reward units) before a change counts as worse than baseline."""
    def se(xs):
        n, _, v = arm_stats(xs)
        return math.sqrt(v / n) if n > 1 else 1.0
    return max(floor, z * math.sqrt(se(base) ** 2 + se(post) ** 2))


def rollback_verdict(base: list[float], post: list[float], min_post: int = 8) -> dict:
    if len(post) < min_post or len(base) < min_post:
        return {"verdict": "WAIT", "base": None, "post": None, "band": None, "n_base": len(base), "n_post": len(post)}
    mb, mp = sum(base) / len(base), sum(post) / len(post)
    band_ = noise_band(base, post)
    v = "ROLLBACK" if mp < mb - band_ else "WIN" if mp > mb + band_ else "NEUTRAL"
    return {"verdict": v, "base": mb, "post": mp, "band": band_, "n_base": len(base), "n_post": len(post)}


# ----------------------------------------------------------------------------- lever evaluation
def populations(rows: list[dict]) -> dict[str, list[dict]]:
    return {"all": rows, "nontoon": [r for r in rows if r["kind"] != "toon"], "moment": [r for r in rows if r["kind"] == "moment"],
            "narrated": [r for r in rows if r["kind"] in ("narrated", "montage", "remix") and r["voiced"]],
            "narrated_known_len": [r for r in rows if r["kind"] == "narrated" and r["long_short"] is not None]}


ON = {"is_moment": lambda r: r["kind"] == "moment", "is_toon": lambda r: r["kind"] == "toon",
      "is_descriptive": lambda r: r["t_descriptive"], "is_question": lambda r: r["t_question"],
      "is_long_short": lambda r: bool(r["long_short"])}


def eval_lever(name: str, spec: dict, rows: list[dict], today: date) -> dict:
    pop = populations(rows)
    if spec["pop"] == "days":
        return eval_volume(rows, today)
    sub = pop[spec["pop"]]
    f = ON[spec["on"]]
    on = [r["reward"] for r in sub if f(r)]
    off = [r["reward"] for r in sub if not f(r)]
    res = thompson_p(on, off, f"{today}:{name}")
    res.update(lever=name, key=spec["key"], pop=spec["pop"])
    ron, roff = [r for r in sub if f(r)], [r for r in sub if not f(r)]
    for lab, grp in (("on", ron), ("off", roff)):
        vs = [r["views_now"] for r in grp]
        res[f"avg_views_{lab}"] = round(sum(vs) / len(vs)) if vs else None
        rev = sum(r["rev_now"] for r in grp)
        tv = sum(r["views_now"] for r in grp)
        res[f"rev_per_1k_{lab}"] = round(rev / tv * 1000, 2) if tv else None
    return res


def eval_volume(rows: list[dict], today: date) -> dict:
    """Shorts per day: total reward (sum of per-Short views-at-24h) of busy days vs quiet days."""
    byday: dict[str, list[float]] = {}
    for r in rows:
        byday.setdefault(r["day"], []).append(math.expm1(r["r24"]))
    tot = {d: (len(v), sum(v)) for d, v in byday.items() if len(v) >= 3}
    if len(tot) < 4:
        return {"lever": "shorts_per_day", "key": "schedule.shorts_per_day", "p": 0.5, "n_on": len(tot), "n_off": 0, "effect": 0.0,
                "se": 1.0, "pop": "days", "note": "too few days with data"}
    med = st.median(n for n, _ in tot.values())
    hi = [math.log1p(t) for n, t in tot.values() if n > med]
    lo = [math.log1p(t) for n, t in tot.values() if n <= med]
    res = thompson_p(hi, lo, f"{today}:vol")
    res.update(lever="shorts_per_day", key="schedule.shorts_per_day", pop="days",
               n_on=sum(n for n, _ in tot.values() if n > med), n_off=sum(n for n, _ in tot.values() if n <= med),
               note=f"{len(hi)} busy days vs {len(lo)} quiet days (median {med} Shorts/day with data)")
    return res


def observe_only(rows: list[dict], today: date) -> dict:
    out = {}
    pairs = {"outside_name_title": lambda r: r["t_outside"]}
    for name, f in pairs.items():
        out[name] = thompson_p([r["reward"] for r in rows if f(r)], [r["reward"] for r in rows if not f(r)], f"{today}:{name}")
    bands = {}
    for r in rows:
        bands.setdefault(band(r["hour"]), []).append(r["reward"])
    out["hour_band"] = {b: {"n": len(v), "mean_log_reward": round(sum(v) / len(v), 3), "approx_views": round(math.expm1(sum(v) / len(v)))}
                        for b, v in bands.items()}
    out["end_pointer"] = {"note": OBSERVE_ONLY["end_pointer"]}
    out["posts_types"] = {"note": OBSERVE_ONLY["posts_types"]}
    return out


def voiced_share(days: dict, last_days: int = 5, today: date | None = None) -> float | None:
    """Share of recent published/scheduled Shorts that carry a voice (rule 47 check, uses the day files)."""
    ds = sorted(days)[-last_days:]
    n = v = 0
    for d in ds:
        for s in days[d].get("slots", []):
            if s.get("type") == "short" and s.get("video_id"):
                n += 1
                v += bool(s.get("voiced"))
    return v / n if n else None


# ----------------------------------------------------------------------------- explorer (new levers / hypotheses)
HYPOTHESES = {
    "H-number": dict(desc="titles with a concrete number/scale get more views", pred=lambda r: r["t_has_number"],
                     kw=["number", "scale", "concrete", "figure"]),
    "H-curiosity-word": dict(desc="titles with a curiosity word (nobody/secret/never/truth/hidden/first) get more views",
                             pred=lambda r: r["t_curiosity"], kw=["curiosity", "nobody", "secret", "open loop", "gap", "truth"]),
    "H-short-title": dict(desc="titles <= 45 characters beat longer ones", pred=lambda r: r["t_short_title"],
                          kw=["short title", "shorter", "length", "concise"]),
    "H-emoji": dict(desc="an emoji in the title lifts views", pred=lambda r: r["t_has_emoji"], kw=["emoji"]),
    "H-no-hashtags": dict(desc="titles WITHOUT hashtags (clean title, tags in the description) beat hashtag titles",
                          pred=lambda r: not r["t_hashtags"], kw=["hashtag", "clean title"]),
    "H-pronoun-hook": dict(desc="titles opening with 'He/His' (identity hook) beat name-first titles",
                           pred=lambda r: r["t_pronoun_hook"], kw=["pronoun", "he ", "identity"]),
    "H-outside-name": dict(desc="titles that name an outside celebrity/brand (Musk, Amazon, NASA...) get more views",
                           pred=lambda r: r["t_outside"], kw=["outside", "musk", "amazon", "social proof", "celebrity"]),
    "H-evening": dict(desc="Shorts published 18:00-23:59 Dubai beat other hours", pred=lambda r: r["hour"] >= 18,
                      kw=["evening", "prime", "hour", "publish time"]),
    "H-voiced": dict(desc="voiced Shorts beat music-only Shorts at equal age", pred=lambda r: r["voiced"], kw=["voice", "narrat"]),
    "H-question-mark": dict(desc="a title ending in '?' lifts views", pred=lambda r: r["t_question"], kw=["question"]),
}


def mine_sources() -> dict[str, int]:
    """Count keyword mentions of each hypothesis in LEARN.md, playbook and competitor digests (cheap text mining)."""
    files = [ROOT / "rocky" / "qlab" / "LEARN.md", ROOT / "rocky" / "playbook.md"]
    files += list((ROOT / "rocky" / "channels").glob("*/digest.md")) + list((ROOT / "rocky" / "channels").glob("*/style.md"))
    text = ""
    for f in files:
        try:
            text += "\n" + f.read_text(encoding="utf-8", errors="ignore").lower()
        except OSError:
            pass
    return {h: sum(text.count(k) for k in spec["kw"]) for h, spec in HYPOTHESES.items()}


def explore(rows: list[dict], today: date, max_new: int = 3, register: bool = False) -> dict:
    """Evaluate every hypothesis on current data, pick up to max_new untested ones by value of information
    (|effect| + 1.0*se + source mentions), and register them as experiments (register=True)."""
    cands = _json(CAND, {"items": {}})
    mentions = mine_sources()
    scored = []
    for hid, spec in HYPOTHESES.items():
        on = [r["reward"] for r in rows if spec["pred"](r)]
        off = [r["reward"] for r in rows if not spec["pred"](r)]
        ev = thompson_p(on, off, f"{today}:{hid}")
        ev["mentions"] = mentions.get(hid, 0)
        ev["voi"] = abs(ev["effect"]) + ev["se"] + 0.02 * min(ev["mentions"], 10)
        scored.append((hid, spec, ev))
    items = cands["items"]
    for hid, spec, ev in scored:        # refresh evidence of already registered ones
        if hid in items:
            items[hid]["evidence"] = {k: ev[k] for k in ("p", "n_on", "n_off", "effect", "se")}
            items[hid]["ready"] = ev["n_on"] >= MIN_N_ARM and ev["n_off"] >= MIN_N_ARM and (ev["p"] >= 0.9 or ev["p"] <= 0.1)
    new = []
    for hid, spec, ev in sorted(scored, key=lambda x: -x[2]["voi"]):
        if hid in items or len(new) >= max_new:
            continue
        rec = {"id": hid, "desc": spec["desc"], "registered": today.isoformat(), "mentions": ev["mentions"],
               "evidence": {k: ev[k] for k in ("p", "n_on", "n_off", "effect", "se")}, "status": "registered",
               "check": (today + timedelta(days=7)).isoformat(), "ready": False}
        new.append(rec)
        if register:
            items[hid] = rec
    if register:
        _write(CAND, cands)
    return {"new": new, "all": [{"id": h, **ev} for h, _, ev in scored], "registered": list(items.values())}


# ----------------------------------------------------------------------------- config edit + git
def cfg_get(key: str):
    from tools.rocky_mind import get_knob
    return get_knob(CONFIG.read_text(encoding="utf-8"), key)


def cfg_set(key: str, value) -> None:
    from tools.rocky_mind import set_knob
    CONFIG.write_text(set_knob(CONFIG.read_text(encoding="utf-8"), key, value), encoding="utf-8")


def log_lines(rec: dict, kind: str = "DECIDED") -> None:
    day = rec["date"]
    line = (f"- {day} {kind} (autotune {rec['id']}): {rec['key']} {rec['old']} -> {rec['new']}. WHY: {rec['why']} "
            f"EXPECTED: {rec['expected']} CHECK: {rec['check']} (rollback if blended reward < baseline - noise band; "
            f"undo: python -m tools.autotune --undo {rec['id']})")
    for f in ("progress.md", "experiments.md"):
        with (ROOT / "rocky" / f).open("a", encoding="utf-8") as fh:
            fh.write("\n" + line + "\n")


def ship(msg: str, run_tests: bool = True) -> tuple[bool, str]:
    """pytest -> commit config.yaml ONLY -> pull --rebase -> push. Returns (pushed, note)."""
    dirty_other = git("diff", "--quiet", "HEAD", "--", "config.yaml").returncode != 0
    if run_tests:
        py = ROOT / ".venv" / "Scripts" / "python.exe"
        t = subprocess.run([str(py if py.exists() else sys.executable), "-m", "pytest", "-q", "-x"], cwd=ROOT,
                           capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=1500, creationflags=NOWIN)
        if t.returncode != 0:
            return False, "TESTS FAILED: " + (t.stdout or "")[-300:]
    if not dirty_other:
        return False, "no config change to commit"
    git("add", "config.yaml")
    c = git("commit", "-m", msg + "\n\nCo-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>", "--", "config.yaml")
    if c.returncode != 0:
        return False, "commit failed: " + c.stdout[-200:] + c.stderr[-200:]
    git("pull", "--rebase", "--autostash")
    p = git("push")
    return p.returncode == 0, "pushed" if p.returncode == 0 else "push failed: " + p.stderr[-200:]


def config_clean_apart_from_us() -> bool:
    return git("diff", "--quiet", "HEAD", "--", "config.yaml").returncode == 0


# ----------------------------------------------------------------------------- the daily cycle
def analyse(today: date | None = None, now: datetime | None = None) -> dict:
    today = today or now_dubai().date()
    days, hist, cat = load_days(), _json(HIST, {}), _json(CATALOG, {})
    base_rows = build_obs(days, hist, cat, now)
    state = load_state()
    alpha = calibrate_alpha(base_rows, state.get("alpha", 0.5))
    rows = add_rewards(base_rows, alpha)
    levers = {name: eval_lever(name, spec, rows, today) for name, spec in LEVERS.items()}
    return {"today": today, "rows": rows, "alpha": alpha, "levers": levers, "observe": observe_only(rows, today) if rows else {},
            "days": days, "n_published": len(base_rows), "n_matured": len(rows)}


def plan_moves(an: dict, state: dict) -> list[dict]:
    """Bounded proposals; 'eligible' = enough Shorts per arm AND no open change on that lever AND safe."""
    out = []
    open_keys = {c["name"] for c in state["changes"] if c["status"] == "open"}
    vs = voiced_share(an["days"])
    for name, spec in LEVERS.items():
        ev = an["levers"][name]
        cur = cfg_get(spec["key"])
        if cur is None:
            continue
        if name == "shorts_per_day":
            new = propose_int(int(cur), ev["p"], spec["lo"], spec["hi"], spec["step"])
        else:
            new = propose_share(float(cur), ev["p"], spec["lo"], spec["hi"], spec["step"])
        blocked = []
        if new == cur:
            blocked.append("hold (inside confidence band or at bound)")
        if min(ev["n_on"], ev["n_off"]) < MIN_N_ARM:
            blocked.append(f"sample: need >= {MIN_N_ARM} Shorts per arm (have {ev['n_on']}/{ev['n_off']})")
        if any(c["name"] == name and c["status"] == "rolled_back" and (an["today"] - date.fromisoformat(c["date"])).days < 10
               for c in state["changes"]):
            blocked.append("cooldown: this lever was rolled back in the last 10 days")
        if name in open_keys:
            blocked.append("an earlier change on this lever is still being checked")
        if name == "moment_share" and new > cur and vs is not None and vs < MIN_VOICED + 0.03:
            blocked.append(f"voiced share {vs:.0%} too close to the 70% floor (rule 47)")
        out.append({"name": name, "key": spec["key"], "old": cur, "new": new, "p": ev["p"], "n_on": ev["n_on"], "n_off": ev["n_off"],
                    "effect": ev["effect"], "se": ev["se"], "blocked": blocked, "eligible": not blocked})
    return out


def evaluate_open_changes(an: dict, state: dict, apply: bool) -> list[dict]:
    """ROLLBACK check: blended reward of Shorts published after a change vs the 7 days before it."""
    results = []
    today = an["today"]
    due = [c for c in state["changes"] if c["status"] == "open" and today >= date.fromisoformat(c["date"]) + timedelta(days=ROLLBACK_DAYS + 1)]
    groups: dict[str, list[dict]] = {}
    for c in due:
        groups.setdefault(c["date"], []).append(c)
    for d0, cs in groups.items():
        d0d = date.fromisoformat(d0)
        base = [r["reward"] for r in an["rows"] if d0d - timedelta(days=7) <= date.fromisoformat(r["day"]) <= d0d]
        post = [r["reward"] for r in an["rows"] if d0d < date.fromisoformat(r["day"]) <= d0d + timedelta(days=ROLLBACK_DAYS)]
        v = rollback_verdict(base, post)
        for c in cs:
            res = {"change": c["id"], "name": c["name"], **v}
            if v["verdict"] == "WAIT":
                if today >= d0d + timedelta(days=ROLLBACK_DAYS + 6):
                    c["status"], c["result"] = "closed_no_data", "not enough Shorts to judge"
                results.append(res)
                continue
            if v["verdict"] == "ROLLBACK":
                if apply:
                    cfg_set(c["key"], c["old"])
                    c["status"] = "rolled_back"
                    res["action"] = f"restored {c['key']} = {c['old']}"
                else:
                    res["action"] = "would roll back (proposal mode)"
            else:
                c["status"] = "kept" if apply else c["status"]
            c["result"] = f"{v['verdict']} base={v['base']:.3f} post={v['post']:.3f} band={v['band']:.3f} n={v['n_base']}/{v['n_post']}"
            results.append(res)
    return results


def render_proposal(an: dict, moves: list[dict], rb: list[dict], ex: dict, mode: str, applied: list[dict], notes: list[str]) -> str:
    t = an["today"].isoformat()
    L = [f"# Autotune proposal {t}  (mode: {mode})", "",
         f"Shorts joined to Studio data: {an['n_published']} published, {an['n_matured']} matured (>=24 h); decay exponent alpha={an['alpha']:.2f}.",
         "Reward = 0.7*ln(1+views@24h) + 0.3*ln(1+views@72h) (72 h only when available); Thompson P = probability the ON arm is better.", "",
         "## Lever moves (max +-0.10 per share, Shorts/day +-2)", "",
         "| lever | config key | now | proposed | P(on better) | n on/off | effect (log) | status |", "|---|---|---|---|---|---|---|---|"]
    for m in moves:
        status = "APPLY" if m["eligible"] else "; ".join(m["blocked"])
        L.append(f"| {m['name']} | {m['key']} | {m['old']} | {m['new']} | {m['p']:.2f} | {m['n_on']}/{m['n_off']} | {m['effect']:+.2f} | {status} |")
    for name, ev in an["levers"].items():
        if ev.get("avg_views_on") is not None or ev.get("avg_views_off") is not None:
            L.append(f"- {name}: avg views ON {ev.get('avg_views_on')} vs OFF {ev.get('avg_views_off')}; Rs per 1K views ON "
                     f"{ev.get('rev_per_1k_on')} vs OFF {ev.get('rev_per_1k_off')} (subs per 1K: not in Studio list reads yet)")
        if ev.get("note"):
            L.append(f"- {name}: {ev['note']}")
    L += ["", "## Rollback checks", ""] + ([f"- {r['change']} {r['name']}: {r['verdict']} {r.get('action', '')} (n {r['n_base']}/{r['n_post']})" for r in rb] or ["- none due"])
    if applied:
        L += ["", "## Applied", ""] + [f"- {a['name']}: {a['old']} -> {a['new']} ({a['id']})" for a in applied]
    L += ["", "## Observe-only (no config knob)", ""]
    for k, v in an["observe"].items():
        if isinstance(v, dict) and "p" in v:
            L.append(f"- {k}: P(on better)={v['p']:.2f}, n={v['n_on']}/{v['n_off']}, effect {v['effect']:+.2f}")
        elif k == "hour_band":
            L.append("- hour band (Dubai): " + ", ".join(f"{b} n={x['n']} ~{x['approx_views']} views@24h" for b, x in sorted(v.items())))
        else:
            L.append(f"- {k}: {v.get('note', v)}")
    L += ["", "## Explorer: new hypotheses today", ""]
    L += [f"- NEW {c['id']}: {c['desc']} (P={c['evidence']['p']:.2f}, n={c['evidence']['n_on']}/{c['evidence']['n_off']}, source mentions={c['mentions']}); check {c['check']}"
          for c in ex["new"]] or ["- no new hypothesis (all registered)"]
    ready = [c for c in ex["registered"] if c.get("ready")]
    if ready:
        L += ["", "READY TO PROMOTE to a real lever (>=20 per arm, P>=0.9): " + ", ".join(c["id"] for c in ready)]
    if notes:
        L += ["", "## Notes", ""] + [f"- {n}" for n in notes]
    L += ["", "Turn off: `python -m tools.autotune --off`. Undo last change: `python -m tools.autotune --undo last`."]
    return "\n".join(L) + "\n"


def run(apply: bool = False, daily: bool = False, today: date | None = None, now: datetime | None = None) -> dict:
    AT_DIR.mkdir(parents=True, exist_ok=True)
    if OFF.exists():
        return {"status": "off"}
    state = load_state()
    an = analyse(today, now)
    today = an["today"]
    if daily and state["last_run"] == today.isoformat():
        return {"status": "already ran today"}
    if not state["first_run"]:
        state["first_run"] = today.isoformat()
    age = (today - date.fromisoformat(state["first_run"])).days
    notes, applied = [], []
    mode = "proposal"
    if daily:
        apply = age >= PROPOSAL_DAYS
        notes.append(f"day {age} since first run: {'apply allowed for levers with enough data' if apply else f'proposal mode until day {PROPOSAL_DAYS}'}")
    if apply:
        mode = "apply"
    state["alpha"] = an["alpha"]
    rb = evaluate_open_changes(an, state, apply)
    moves = plan_moves(an, state)
    pushed_note = ""
    if apply:
        rolled = [c for c in state["changes"] if c["status"] == "rolled_back" and not c.get("rb_logged")]
        for c in rolled:
            c["rb_logged"] = True
            log_lines({"date": today.isoformat(), "id": c["id"], "key": c["key"], "old": c["new"], "new": c["old"],
                       "why": f"automatic ROLLBACK: {c['result']}", "expected": "return to baseline reward",
                       "check": (today + timedelta(days=3)).isoformat()}, "ROLLBACK")
        todo = [m for m in moves if m["eligible"]]
        if todo and state.get("last_apply") == today.isoformat():
            notes.append("already applied today; one apply batch per day"); todo = []
        if todo and not config_clean_apart_from_us():
            notes.append("config.yaml has other uncommitted edits: NOT applying (would mix changes)"); todo = []
        for m in todo:
            cid = f"AT-{today.strftime('%m%d')}-{m['name']}"
            cfg_set(m["key"], m["new"])
            rec = {"id": cid, "name": m["name"], "key": m["key"], "old": m["old"], "new": m["new"], "date": today.isoformat(),
                   "status": "open", "p": m["p"], "n": [m["n_on"], m["n_off"]], "pushed": False,
                   "why": f"P(on better)={m['p']:.2f}, n={m['n_on']}/{m['n_off']} Shorts, effect {m['effect']:+.2f} log-views (shrunk, Thompson).",
                   "expected": "higher blended age-equalised views per Short", "check": (today + timedelta(days=ROLLBACK_DAYS + 1)).isoformat()}
            state["changes"].append(rec)
            applied.append(rec)
        if applied or rolled:
            ok, pushed_note = ship("Autotune: " + ", ".join(f"{a['key']} {a['old']}->{a['new']}" for a in applied) if applied
                                   else "Autotune: rollback " + ", ".join(c["key"] for c in rolled))
            if pushed_note.startswith("TESTS FAILED"):
                for a in applied:
                    cfg_set(a["key"], a["old"])
                    a["status"] = "blocked_tests"
                applied_failed, applied = applied, []
                notes.append(pushed_note)
            else:
                for a in applied:
                    a["pushed"] = ok
                    log_lines(a)
                state["last_apply"] = today.isoformat()
                notes.append("ship: " + pushed_note)
    ex = explore(an["rows"], today, 3, register=(mode == "apply" or daily))
    if ex["new"] and (mode == "apply" or daily):
        with (ROOT / "rocky" / "experiments.md").open("a", encoding="utf-8") as fh:
            for c in ex["new"]:
                fh.write(f"\n- AT-{c['id']} {today.isoformat()} (autotune explorer, Luxury Shorts): {c['desc']}. Baseline = rest of Shorts at equal age. "
                         f"Read daily from data (n>={MIN_N_ARM}/arm, P>=0.9 -> promote to a lever). CHECK {c['check']}. PENDING\n")
    state["last_run"] = today.isoformat()
    _write(STATE, state)
    text = render_proposal(an, moves, rb, ex, mode, applied, notes)
    (AT_DIR / f"proposal-{today.isoformat()}.md").write_text(text, encoding="utf-8")
    return {"status": "ok", "mode": mode, "applied": [a["id"] for a in applied], "moves": moves, "rollbacks": rb, "proposal": str(AT_DIR / f"proposal-{today.isoformat()}.md"), "text": text}


def undo(which: str = "last") -> str:
    state = load_state()
    ch = [c for c in state["changes"] if c["status"] in ("open", "kept")]
    if not ch:
        return "nothing to undo"
    c = ch[-1] if which == "last" else next((x for x in state["changes"] if x["id"] == which), None)
    if not c:
        return f"unknown change {which}"
    if not config_clean_apart_from_us():
        return "config.yaml has other uncommitted edits; undo by hand: " + f"set {c['key']} back to {c['old']}"
    cfg_set(c["key"], c["old"])
    c["status"] = "undone"
    ok, note = ship(f"Autotune undo: {c['key']} {c['new']}->{c['old']}", run_tests=False)
    _write(STATE, state)
    log_lines({"date": now_dubai().date().isoformat(), "id": c["id"], "key": c["key"], "old": c["new"], "new": c["old"],
               "why": "manual --undo", "expected": "back to the previous setting", "check": "n/a"}, "UNDO")
    return f"restored {c['key']} = {c['old']} ({note})"


def main(argv: list[str]) -> int:
    if "--off" in argv:
        AT_DIR.mkdir(parents=True, exist_ok=True)
        OFF.write_text("autotune disabled; delete this file or run --on\n")
        print("autotune OFF")
        return 0
    if "--on" in argv:
        OFF.unlink(missing_ok=True)
        print("autotune ON")
        return 0
    if "--undo" in argv:
        i = argv.index("--undo")
        print(undo(argv[i + 1] if i + 1 < len(argv) and not argv[i + 1].startswith("--") else "last"))
        return 0
    r = run(apply="--apply" in argv, daily="--daily" in argv)
    if r["status"] != "ok":
        print("autotune:", r["status"])
        return 0
    print(r["text"].encode("ascii", "replace").decode())
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
