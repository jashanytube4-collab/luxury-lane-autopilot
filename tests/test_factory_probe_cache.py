"""capone QA #9: a library clip re-cut in place must be probed again (stale 320x240 cache made the Picker skip the 640x480 file)."""
import os
import subprocess
from pathlib import Path

from tools.factory import assets, core


def _make(p: Path, w: int, h: int):
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"color=c=gray:s={w}x{h}:d=1", "-pix_fmt", "yuv420p", str(p)], check=True)


def test_probe_sees_replaced_local_file(tmp_path, monkeypatch):
    monkeypatch.setattr(assets, "CACHE", tmp_path)
    f = tmp_path / "clip.mp4"
    _make(f, 320, 240)
    assert core.probe(str(f))[:2] == (320, 240)
    _make(f, 640, 480)
    st = f.stat()
    os.utime(f, (st.st_atime, st.st_mtime + 5))      # make sure the mtime moves even on coarse file systems
    assert core.probe(str(f))[:2] == (640, 480)
