"""Picture quality gate: find long grey (black and white) or soft stretches in a finished video.

  python -m tools.picture_qa <video.mp4> [--json out.json]      exit 1 = FAIL

Owner 2026-12-22 (Scam Autopsy Lustig film): "why black and white and not so good quality?" One frame per second is measured:
  colour = mean HSV saturation 0-255 (black-and-white film reads under ~25)
  edges  = 99th percentile of the Laplacian (soft, upscaled scans read low)
A stretch of more than 15 seconds below either limit fails the video."""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from pathlib import Path

GREY_BELOW = 25.0
SOFT_BELOW = 40.0
MAX_STRETCH = 15  # seconds
W, H = 640, 360


def frame_stats(rgb):
    """rgb: HxWx3 uint8 -> (saturation 0-255, edge strength)."""
    import numpy as np
    a = rgb.astype(np.float32)
    hi, lo = a.max(axis=2), a.min(axis=2)
    lit = hi > 24  # near-black pixels have meaningless saturation
    sat = float(((hi[lit] - lo[lit]) / hi[lit]).mean() * 255) if lit.any() else 0.0
    g = a @ np.array([0.299, 0.587, 0.114], dtype=np.float32)
    lap = np.abs(4 * g[1:-1, 1:-1] - g[:-2, 1:-1] - g[2:, 1:-1] - g[1:-1, :-2] - g[1:-1, 2:])
    return sat, float(np.percentile(lap, 99))


def stretches(values, limit, max_len=MAX_STRETCH):
    """[(start_s, end_s)] of runs below `limit` lasting more than `max_len` seconds (one value per second)."""
    out, start = [], None
    for i, v in enumerate(list(values) + [float("inf")]):
        if v < limit:
            start = i if start is None else start
        elif start is not None:
            if i - start > max_len:
                out.append((start, i))
            start = None
    return out


def judge(stats, grey=GREY_BELOW, soft=SOFT_BELOW):
    """stats = [(sat, edge)] one per second -> report dict."""
    sats, edges = [s for s, _ in stats], [e for _, e in stats]
    n = max(1, len(stats))
    rep = {"seconds": len(stats), "grey_share": round(sum(s < grey for s in sats) / n, 3),
           "soft_share": round(sum(e < soft for e in edges) / n, 3),
           "grey": stretches(sats, grey), "soft": stretches(edges, soft)}
    rep["pass"] = bool(stats) and not rep["grey"] and not rep["soft"]
    return rep


def measure(video):
    """One (sat, edge) per second. ffmpeg writes to a temp file: pipes can deadlock on this Windows laptop."""
    import numpy as np
    size = W * H * 3
    with tempfile.TemporaryDirectory() as tmp:
        raw = Path(tmp) / "frames.rgb"
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-threads", "2", "-i", str(video), "-an", "-vf",
                        f"fps=1,scale={W}:{H}:flags=bilinear", "-f", "rawvideo", "-pix_fmt", "rgb24", str(raw)],
                       check=True, stdin=subprocess.DEVNULL)
        out = []
        with open(raw, "rb") as f:
            while True:
                buf = f.read(size)
                if len(buf) < size:
                    break
                out.append(frame_stats(np.frombuffer(buf, np.uint8).reshape(H, W, 3)))
    return out


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if not argv:
        raise SystemExit(__doc__)
    stats = measure(argv[0])
    rep = judge(stats)
    if "--json" in argv:
        Path(argv[argv.index("--json") + 1]).write_text(json.dumps({**rep, "per_second": stats}), encoding="utf-8")
    mmss = lambda s: f"{s // 60}:{s % 60:02d}"
    for kind in ("grey", "soft"):
        for a, b in rep[kind]:
            print(f"  {kind.upper():4s} {mmss(a)}-{mmss(b)}")
    print(f"{'PASS' if rep['pass'] else 'FAIL'}  {rep['seconds']} s, grey {rep['grey_share']:.0%}, soft {rep['soft_share']:.0%}")
    return 0 if rep["pass"] else 1


if __name__ == "__main__":
    sys.exit(main())
