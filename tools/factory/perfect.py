"""Strict 'perfect final' gate (owner 2026-12-06: no errors at all - no black screen, no voice cut, no frozen picture).
Complements queue.frame_check (every-3-s samples) with whole-file ffmpeg detectors, so a 1-2 s defect cannot slip between samples.
check(path) -> list of problem strings ([] = perfect). Pure ffmpeg, local, no Claude."""
import re
import subprocess

BLACK_MIN = 0.4        # s of true black picture that fails
FREEZE_MIN = 6.0       # s of an unmoving picture (stills always zoom/pan, so a real freeze = broken render)
SILENCE_MIN = 2.0      # s with NO sound at all (voice or music) inside the film = dead track
EDGE = 3.0             # head/tail seconds ignored for silence (fade in/out)


def _ffmpeg(path, vf=None, af=None, timeout=1800):
    cmd = ["ffmpeg", "-hide_banner", "-nostats", "-i", str(path)]
    if vf:
        cmd += ["-vf", vf, "-an"]
    if af:
        cmd += ["-af", af, "-vn"]
    cmd += ["-f", "null", "-"]
    return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout).stderr


def check(path):
    problems = []
    err = _ffmpeg(path, vf=f"blackdetect=d={BLACK_MIN}:pix_th=0.02:pic_th=0.99")
    for m in re.finditer(r"black_start:([\d.]+) black_end:([\d.]+) black_duration:([\d.]+)", err):
        problems.append(f"black picture {float(m.group(3)):.1f}s at {float(m.group(1)):.1f}s")
    err = _ffmpeg(path, vf=f"freezedetect=n=-60dB:d={FREEZE_MIN}")
    for m in re.finditer(r"freeze_start: ([\d.]+)", err):
        problems.append(f"frozen picture from {float(m.group(1)):.1f}s (>= {FREEZE_MIN:.0f}s)")
    err = _ffmpeg(path, af=f"silencedetect=noise=-60dB:d={SILENCE_MIN}")
    dur = None
    d = re.search(r"Duration: (\d+):(\d+):([\d.]+)", err)
    if d:
        dur = int(d.group(1)) * 3600 + int(d.group(2)) * 60 + float(d.group(3))
    for m in re.finditer(r"silence_start: ([\d.]+)", err):
        t = float(m.group(1))
        if t > EDGE and (dur is None or t < dur - EDGE - SILENCE_MIN):
            problems.append(f"dead sound (no voice, no music) >= {SILENCE_MIN:.0f}s at {t:.1f}s")
    return problems


if __name__ == "__main__":
    import sys
    p = check(sys.argv[1])
    print("PERFECT" if not p else "PROBLEMS:\n  " + "\n  ".join(p))
    raise SystemExit(1 if p else 0)
