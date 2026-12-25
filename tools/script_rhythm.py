"""Retention rhythm check for a narrated chart episode (experiment E27). Local, no Claude.

    python -m tools.script_rhythm work/barrel/ep16 [...]

Reads <ep>/script.py (SEGMENTS with chart/step/text) and <ep>/tts/timing.json (start/dur per segment) and reports
  * pattern interrupt: the longest stretches with the SAME picture on screen (limit 30 s),
  * open loops: the longest stretches without a question or a forward promise in the narration (limit 90 s).
"""
from __future__ import annotations

import importlib.util
import json
import re
import sys
from pathlib import Path

PICTURE_LIMIT, LOOP_LIMIT = 30.0, 90.0
LOOP = re.compile(r"\?|\bhere'?s\b|\bnow\b|\bbut\b|\bwait\b|\bcatch\b|\btrap\b|\bsurpris\w*|\bone more\b|\bworth\b", re.I)


def pictures(segments, timing):
    """[(seconds, start, picture)] : consecutive segments that show the same chart and step count as one picture."""
    out = []
    for seg, t in zip(segments, timing):
        key, end = f"{seg['chart']}_{seg['step']}", t["start"] + t["dur"]
        if out and out[-1][2] == key:
            out[-1] = (end - out[-1][1], out[-1][1], key)
        else:
            out.append((t["dur"], t["start"], key))
    return out


def loop_gaps(segments, timing):
    """[(seconds, start)] : stretches between one open loop and the next (and to the end of the voice)."""
    if not timing:
        return []
    hits = [t["start"] for seg, t in zip(segments, timing) if LOOP.search(seg["text"])]
    marks = [0.0, *hits, timing[-1]["start"] + timing[-1]["dur"]]
    return [(b - a, a) for a, b in zip(marks, marks[1:])]


def report(segments, timing) -> list[str]:
    stamp = lambda s: f"{int(s // 60)}:{int(s % 60):02d}"
    lines = [f"still picture {d:.0f}s at {stamp(start)} ({key})"
             for d, start, key in pictures(segments, timing) if d > PICTURE_LIMIT]
    lines += [f"no open loop for {d:.0f}s from {stamp(start)}" for d, start in loop_gaps(segments, timing) if d > LOOP_LIMIT]
    return lines


def main(argv: list[str]) -> int:
    bad = 0
    for ep in map(Path, argv):
        spec = importlib.util.spec_from_file_location("ep_script", ep / "script.py")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        timing = json.loads((ep / "tts" / "timing.json").read_text(encoding="utf-8"))
        found = report(mod.SEGMENTS, timing)
        bad += bool(found)
        print(f"{ep}: {len(found)} issue(s)")
        for line in found:
            print("  " + line)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
