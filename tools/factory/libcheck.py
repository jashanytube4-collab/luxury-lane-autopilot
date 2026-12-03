"""Local clip-library check (keepbusy 2026-12-03, capone QA #8): the Picker silently skips library clips shorter than 360 px
(upscaled mush) and clips shorter than their slot, so a theme can look full but be unusable (11 capone clips were 320x240
_512kb derivatives -> the brewery beats fell back to street footage). Lists every such clip, no Claude needed.
  python -m tools.factory.libcheck [lib ...]      (default: every folder in factory/stock)"""
import subprocess
import sys
from pathlib import Path

MIN_H = 360      # = core.Picker.clip: h < 360 -> skipped
MIN_LEN = 2.6    # typical slot is 2.5-4 s; shorter clips only fit very short beats


def probe(f: Path):
    o = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=height:format=duration",
                        "-of", "csv=p=0", str(f)], capture_output=True, text=True).stdout.split()
    try:
        return int(o[0]), float(o[1])
    except (IndexError, ValueError):
        return 0, 0.0


def problems(clips) -> list:
    """clips: iterable of (path, height, seconds) -> list of 'LOW|SHORT path ...' lines."""
    out = []
    for p, h, d in clips:
        if h < MIN_H:
            out.append(f"LOW {p} {h}p (engine skips < {MIN_H}p)")
        elif d < MIN_LEN:
            out.append(f"SHORT {p} {d:.1f}s (< {MIN_LEN}s)")
    return out


def main(libs) -> int:
    root = Path("factory/stock")
    libs = libs or sorted(p.name for p in root.iterdir() if p.is_dir() and not p.name.startswith("_"))
    bad = []
    for lib in libs:
        clips = [f for f in sorted((root / lib).rglob("*.mp4")) if not any(x.startswith("_") for x in f.relative_to(root / lib).parts)]
        bad += problems((f, *probe(f)) for f in clips)
    print("\n".join(bad) or "library ok")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
