"""Check one of OUR videos against a measured reference spec (tools/channel_clone.py), naming every flaw with a timestamp.

  python -m tools.clone_check <video.mp4 | out dir | factory/plans/<ch>/<slug>.yaml> [<spec.json | channel name>] [--json] [--max-seconds N]

Flags (FAIL = blocks publish, WARN = look at it):
  REPEAT        same-looking scene shown twice (perceptual hash)               FAIL
  HOOK_STATIC   picture practically unchanged for too long in 0-30 s            FAIL
  STATIC        unchanged picture longer than the reference ever holds          WARN (FAIL at 1.6x)
  HOOK_SLOW     hook shot longer than reference hook / too few cuts in 0-30 s   WARN
  NO_CHANGE     longest shot above the reference's longest shot                 WARN
  MIX           shot-type mix differs from reference by more than tolerance     WARN
  PACE          cuts per minute far from the reference                          WARN
  SILENCE       dead sound gap longer than the reference's                      FAIL if >2 s
  SUBS          caption style / coverage problems (ass file or burned-in)       WARN
Local, no Claude, streams frames (RAM well under 1 GB). Exit code 1 if any FAIL.
"""
import argparse
import json
import re
import sys
from pathlib import Path

from tools import channel_clone as cc

ROOT = cc.ROOT
HOOK_STATIC_CAP = 3.5          # s; rule 82: bull-shark pilot stick figure idle 0-5 s = fail
CHANNEL_SPEC = {"abyssarchive": "depth_theory"}      # our channel -> reference channel dir under rocky/channels


def resolve_video(arg):
    p = Path(arg)
    if not p.is_absolute():
        p = ROOT / p
    if p.suffix in (".yaml", ".yml"):
        ch, slug = p.parent.name, p.stem
        p = ROOT / "factory" / "out" / ch / slug
    if p.is_dir():
        for n in ("final.mp4", "preview.mp4"):
            if (p / n).exists():
                return p / n
        c = sorted(p.glob("*.mp4"))
        if c:
            return c[0]
    return p


def resolve_spec(spec_arg, video):
    if spec_arg:
        p = Path(spec_arg)
        if p.suffix == ".json":
            return p if p.is_absolute() else ROOT / p
        return cc.CH / spec_arg / "spec.json"
    for part in Path(video).parts:
        if part in CHANNEL_SPEC:
            return cc.CH / CHANNEL_SPEC[part] / "spec.json"
    raise SystemExit("no spec given and cannot infer one from the path")


def parse_ass(path):
    txt = Path(path).read_text(encoding="utf-8", errors="ignore")
    res_y = int((re.search(r"PlayResY:\s*(\d+)", txt) or [0, 1080])[1])
    fs = re.search(r"^Style:\s*Default,[^,]*,(\d+)", txt, re.M)
    ev = []
    for m in re.finditer(r"^Dialogue:\s*\d+,(\d+):(\d+):([\d.]+),(\d+):(\d+):([\d.]+),[^,]*,[^,]*,\d+,\d+,\d+,[^,]*,(.*)$", txt, re.M):
        t0, t1 = cc._sec(*m.group(1, 2, 3)), cc._sec(*m.group(4, 5, 6))
        text = re.sub(r"\{[^}]*\}", "", m.group(7)).replace("\\N", " ").strip()
        ev.append((t0, t1, text))
    return dict(events=ev, font_ratio=(int(fs.group(1)) / res_y) if fs else None)


def check(video, spec, max_seconds=None):
    F = []
    add = lambda sev, code, t0, t1, msg: F.append(dict(sev=sev, code=code, t0=round(t0, 1), t1=round(t1, 1), msg=msg))
    vt = spec.get("visual", {}).get("targets", {})
    v = cc.analyze_video(video, max_seconds=max_seconds)
    vs = cc.visual_stats(v)
    dur = v["duration"] if not max_seconds else min(v["duration"], max_seconds)
    # repetition
    for a0, a1, b0, b1, d in cc.repeats(v):
        add("FAIL", "REPEAT", b0, b1, f"scene at {b0:.1f}-{b1:.1f}s looks like {a0:.1f}-{a1:.1f}s again (hash distance {d}/256)")
    # static
    hook_lim = min(max(2.0, vt.get("hook_max_static_run_s", 0) * 1.25), HOOK_STATIC_CAP)   # owner cap: no idle picture in the click-or-leave window
    st_lim = vt.get("static_run_max_s", 4.0)
    for t0, t1 in cc.static_runs(v):
        if t0 < 30 and min(t1, 30) - t0 > hook_lim:
            add("FAIL" if t0 < 6 else "WARN", "HOOK_STATIC", t0, t1, f"hook picture barely changes for {t1 - t0:.1f}s (reference max in hook {vt.get('hook_max_static_run_s', 0):.1f}s)")
        elif t1 - t0 > st_lim:
            add("FAIL" if t1 - t0 > 1.6 * st_lim else "WARN", "STATIC", t0, t1, f"picture practically unchanged {t1 - t0:.1f}s (reference holds at most {st_lim:.1f}s)")
    # hook speed
    if vt:
        hk = vs["hook"]
        for s in v["shots"]:
            if s["t0"] < 30 and min(s["t1"], 30) - s["t0"] > max(vt["hook_max_shot_s"] * 1.25, 4.0):
                add("WARN", "HOOK_SLOW", s["t0"], s["t1"], f"hook shot lasts {s['dur']:.1f}s (reference hook max {vt['hook_max_shot_s']:.1f}s)")
        need = vt["hook_cuts_0_30_median"] * 0.6 * min(1.0, dur / 30)
        if hk["cuts_0_30"] < need:
            add("WARN", "HOOK_SLOW", 0, 30, f"only {hk['cuts_0_30']} cuts in 0-30 s (reference median {vt['hook_cuts_0_30_median']})")
        for s in v["shots"]:
            if s["dur"] > vt["longest_no_cut_s"] * 1.1 and s["dur"] > 6:
                add("WARN", "NO_CHANGE", s["t0"], s["t1"], f"one shot {s['dur']:.1f}s (reference longest {vt['longest_no_cut_s']:.1f}s)")
        tol = vt.get("type_mix_tolerance", 0.2)
        for k in set(vt["type_mix"]) | set(vs["type_mix"]):
            a, b = vs["type_mix"].get(k, 0), vt["type_mix"].get(k, 0)
            if abs(a - b) > tol:
                add("WARN", "MIX", 0, dur, f"shot type '{k}' is {a:.0%} of our runtime, reference {b:.0%}")
        if vs["cuts_per_min"] < 0.5 * vt["cuts_per_min"] or vs["cuts_per_min"] > 2.0 * vt["cuts_per_min"]:
            add("WARN", "PACE", 0, dur, f"{vs['cuts_per_min']} cuts/min vs reference {vt['cuts_per_min']}")
    # audio
    at = spec.get("audio", {}).get("targets", {})
    au = cc.audio_stats(video)
    if au.get("available"):
        lim = max(1.0, at.get("silence_gap_longest_s", 1.0) * 1.3)
        for t, L in au["silence_gaps"]["list"]:
            if L > lim:
                add("FAIL" if L > 2.0 else "WARN", "SILENCE", t, t + L, f"dead sound {L:.1f}s (reference longest gap {at.get('silence_gap_longest_s', 0):.1f}s)")
    # subtitles
    sb = spec.get("subtitles", {}).get("targets", {})
    ass = Path(video).with_name("subs.ass")
    cs = cc.cap_stats(v)
    if ass.exists():
        a = parse_ass(ass)
        ev = a["events"]
        if a["font_ratio"] is not None and a["font_ratio"] < 0.05:
            add("WARN", "SUBS", 0, dur, f"caption font only {a['font_ratio']:.1%} of frame height")
        for t0, t1, tx in ev:
            if len(tx.split()) > 9:
                add("WARN", "SUBS", t0, t1, f"caption line has {len(tx.split())} words: '{tx[:40]}'")
            if t1 - t0 < 0.25:
                add("WARN", "SUBS", t0, t1, "caption flashes < 0.25 s")
        for (a0, a1, _), (b0, b1, _) in zip(ev, ev[1:]):
            if b0 - a1 > 2.5:
                add("WARN", "SUBS", a1, b0, f"no caption for {b0 - a1:.1f}s")
    if sb and sb.get("burned_share") is not None:
        if sb["burned_share"] < 0.1 and cs["burned_share"] > 0.4:
            add("WARN", "SUBS", 0, dur, f"we burn captions {cs['burned_share']:.0%} of the time, reference almost never ({sb['burned_share']:.0%})")
        if sb["burned_share"] > 0.5 and cs["burned_share"] < 0.2:
            add("WARN", "SUBS", 0, dur, f"reference burns captions {sb['burned_share']:.0%}, we {cs['burned_share']:.0%}")
    F.sort(key=lambda f: (f["sev"] != "FAIL", f["t0"]))
    return dict(video=str(video), duration=dur, findings=F, ours=dict(visual=vs, audio={k: v for k, v in au.items() if k != "silence_gaps"}, captions=cs)), v


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("video")
    ap.add_argument("spec", nargs="?")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--max-seconds", type=float)
    a = ap.parse_args(argv)
    video = resolve_video(a.video)
    spec = json.loads(resolve_spec(a.spec, video).read_text(encoding="utf-8"))
    rep, _ = check(video, spec, a.max_seconds)
    if a.json:
        print(json.dumps(rep, indent=1, default=str))
    else:
        print(f"CLONE CHECK {video} ({rep['duration']:.0f}s) vs {spec['name']}")
        for f in rep["findings"]:
            print(f"  {f['sev']:4} {f['code']:11} {f['t0']:7.1f}-{f['t1']:.1f}s  {f['msg']}")
        n = sum(1 for f in rep["findings"] if f["sev"] == "FAIL")
        print("RESULT:", "FAIL" if n else "PASS", f"({n} fail, {len(rep['findings']) - n} warn)")
    return 1 if any(f["sev"] == "FAIL" for f in rep["findings"]) else 0


if __name__ == "__main__":
    sys.exit(main())
