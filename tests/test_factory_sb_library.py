"""Docu engine: local sb:<lib>/<theme> libraries - sibling themes are the fallback before any hold, and slot length follows the
clip lengths (capone QA 2026-12-03: 2-4 s period clips were skipped -> 60 s holds)."""
import subprocess

from tools.factory import core


def _clip(path, secs):
    path.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run([core.FF, "-v", "error", "-y", "-f", "lavfi", "-i", f"color=c=gray:s=640x480:d={secs}", "-pix_fmt", "yuv420p", str(path)],
                   check=True)


def test_siblings_skip_rejected_and_self(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    for t in ("ledger", "court", "prison", "_rejected"):
        (tmp_path / "factory/stock/lib" / t).mkdir(parents=True)
    assert core._sb_siblings(["sb:lib/ledger"]) == ["sb:lib/court", "sb:lib/prison"]
    assert core._sb_siblings([]) == []


def test_siblings_follow_fallback_list(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    for t in ("alcatraz", "city", "court", "ledger"):
        (tmp_path / "factory/stock/lib" / t).mkdir(parents=True)
    (tmp_path / "factory/stock/lib/_fallback.txt").write_text("# generic themes only" + chr(10) + "ledger" + chr(10) + "city" + chr(10) + "missing" + chr(10), encoding="utf-8")
    assert core._sb_siblings(["sb:lib/court"]) == ["sb:lib/ledger", "sb:lib/city"]   # never the narrow 'alcatraz'
    assert core._sb_siblings(["sb:lib/ledger"]) == ["sb:lib/city"]


def test_sb_len_is_median_of_local_clips(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    core._SB_LEN.clear()
    for i, s in enumerate((2, 3, 9)):
        _clip(tmp_path / "factory/stock/lib/court" / f"c{i}.mp4", s)
    assert 2.5 < core._sb_len(["sb:lib/court"]) < 3.5
    assert core._sb_len("a normal search") == 0.0
    core._SB_LEN.clear()


def test_local_library_clips_skip_face_filter():
    assert core.needs_face_check({"source": "local", "id": "sb_pd1934_judge_bench"}) is False   # vetted period film: judge's face is the point
    assert core.needs_face_check({"source": "archive", "id": "x"}) is True
    assert core.needs_face_check({"source": "pexels"}) is True
    assert core.needs_face_check(None) is True
