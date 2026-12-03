"""Shot files must last exactly their slot (capone r3 2026-12-03: picture ended 28 s before the voice)."""
import subprocess

from tools.factory import core


def _clip(p, sec):
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", f"testsrc=size=320x180:rate=30:duration={sec}",
                    "-pix_fmt", "yuv420p", str(p)], check=True)


def test_fit_shots_loops_short_and_trims_long(tmp_path):
    a, b, c = tmp_path / "a.mp4", tmp_path / "b.mp4", tmp_path / "c.mp4"
    _clip(a, 2); _clip(b, 2); _clip(c, 5)
    out = core.fit_shots([(a, 2.0), (b, 4.5), (c, 3.0)])
    assert out[0][0] == a                                  # already right: untouched
    for p, sd in out:
        assert abs(core.dur(p) - sd) < 0.07, (p, core.dur(p), sd)
