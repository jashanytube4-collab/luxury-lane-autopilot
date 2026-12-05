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


def test_sb_len_fits_most_local_clips(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    core._SB_LEN.clear()
    for i, s in enumerate((2, 3, 3, 5, 9, 10)):
        _clip(tmp_path / "factory/stock/lib/court" / f"c{i}.mp4", s)
    v = core._sb_len(["sb:lib/court"])
    assert 2.5 < v < 3.5                              # 35th percentile: 5/6 clips fit (median 5 s would leave half unusable)
    assert core._sb_len("a normal search") == 0.0
    core._SB_LEN.clear()


def test_local_library_clips_skip_face_filter():
    assert core.needs_face_check({"source": "local", "id": "sb_pd1934_judge_bench"}) is False   # vetted period film: judge's face is the point
    assert core.needs_face_check({"source": "archive", "id": "x"}) is True
    assert core.needs_face_check({"source": "pexels"}) is True
    assert core.needs_face_check(None) is True


def test_picker_tries_every_local_clip(tmp_path, monkeypatch):
    """capone QA #16: 6 least-used court clips were all too short -> the 14 others were never tried -> Chicago streets on the judge."""
    monkeypatch.chdir(tmp_path)
    srcs = [dict(id=f"sb_c{i}", url=f"c{i}", credit="", source="local", length=0) for i in range(10)]
    tried = []
    monkeypatch.setattr(core.assets, "search_clips", lambda q, n=4, ctx="": srcs)
    monkeypatch.setattr(core.assets, "localize", lambda s: tried.append(s["id"]) or None)
    pk = core.Picker.__new__(core.Picker)
    pk.win, pk.reuse, pk.credits = {}, False, []
    import re
    pk.avoid = re.compile(r"(?!x)x")
    assert not pk.clip(["sb:lib/court"], 4.0, tmp_path / "x.mp4", "cut")
    assert len(tried) == 10


def test_short_local_clip_second_use_only_far_away():
    """capone QA #18 allowed an overlapping 2nd window of a short local clip; Lustig QA #1 (2026-12-06) found those 2nd uses started at
    the SAME in-point (exact repeats). Now: a 2nd window only REPEAT_GAP shots later AND never overlapping the 1st; web clips never."""
    pk = core.Picker.__new__(core.Picker)
    pk.reuse, pk.k, pk.last = False, 3, {"c": 1, "l": 1}
    pk.win = {"c": [(0.0, 2.8)], "w": [(0.0, 2.8)], "l": [(1.0, 3.8)]}
    local, web, long_ = dict(id="c", source="local"), dict(id="w", source="pexels"), dict(id="l", source="local")
    assert pk._windows(long_, 8.0, 2.8) == []                     # 2 shots later: no repeat
    pk.k = 1 + core.Picker.REPEAT_GAP
    assert pk._windows(local, 3.0, 2.8) == []                     # far away, but a 3 s clip has no 2nd distinct window
    w = pk._windows(long_, 8.0, 2.8)
    assert w and all(st >= 3.6 or st + 2.8 <= 1.2 for st in w)    # far away + long clip: only non-overlapping windows
    assert pk._windows(web, 3.0, 2.8) == []                       # web sources keep unique windows
    pk.win["l"].append((5.0, 7.8))
    assert pk._windows(long_, 8.0, 2.8) == []                     # never a 3rd window


def _flex_picker(tmp_path, monkeypatch, length, source="local"):
    monkeypatch.chdir(tmp_path)
    src = dict(id="sb_c", url="c", credit="", source=source, length=length)
    cuts = []
    monkeypatch.setattr(core.assets, "search_clips", lambda q, n=4, ctx="": [src])
    monkeypatch.setattr(core.assets, "localize", lambda s: "c.mp4")
    monkeypatch.setattr(core, "probe", lambda p: (640, 480, length))
    monkeypatch.setattr(core, "cut_clip", lambda loc, st, d, out, *a: cuts.append(d))
    monkeypatch.setattr(core, "shot_ok", lambda p: True)
    monkeypatch.setattr(core, "frame_ok", lambda p: True)
    pk = core.Picker.__new__(core.Picker)
    pk.win, pk.reuse, pk.credits, pk.prof = {}, False, [], {}
    import re
    pk.avoid = re.compile(r"(?!x)x")
    return pk, cuts


def test_flex_plays_short_local_clip_at_its_own_length(tmp_path, monkeypatch):
    """capone QA #21: slots cut to the shortest period clips = 214 shots for 126 clips -> ~40 repeats. Flex: a 3.0 s local clip
    fills a 4.2 s slot with 2.85 s (the caller gives the rest to the next shot); without flex it is skipped; web clips never flex."""
    pk, cuts = _flex_picker(tmp_path, monkeypatch, 3.0)
    assert not pk.clip(["sb:lib/court"], 4.2, tmp_path / "x.mp4", "cut")
    got = pk.clip(["sb:lib/court"], 4.2, tmp_path / "x.mp4", "cut", dmin=core.FLEX_MIN)
    assert abs(got - 2.85) < 1e-6 and abs(cuts[-1] - 2.85) < 1e-6
    pk, cuts = _flex_picker(tmp_path, monkeypatch, 2.0)              # shorter than FLEX_MIN: still skipped
    assert not pk.clip(["sb:lib/court"], 4.2, tmp_path / "x.mp4", "cut", dmin=core.FLEX_MIN)
    pk, cuts = _flex_picker(tmp_path, monkeypatch, 3.0, source="pexels")
    assert not pk.clip(["q"], 4.2, tmp_path / "x.mp4", "cut", dmin=core.FLEX_MIN)
    pk, cuts = _flex_picker(tmp_path, monkeypatch, 9.0)              # long clip: full slot
    assert pk.clip(["sb:lib/court"], 4.2, tmp_path / "x.mp4", "cut", dmin=core.FLEX_MIN) == 4.2


def test_unused_clip_of_second_query_beats_second_use_of_first(tmp_path, monkeypatch):
    """capone QA #23: a 'cash|ledger' slot re-used a cash clip (2nd window) while ledger clips were still unused -> ~35 repeats.
    Now every query's UNUSED local clips come first; a 2nd use only when all of them are used."""
    monkeypatch.chdir(tmp_path)
    lib = {"sb:lib/cash": [dict(id="cash1", url="c", credit="", source="local", length=20.0)],
           "sb:lib/ledger": [dict(id="led1", url="l", credit="", source="local", length=20.0)]}
    monkeypatch.setattr(core.assets, "search_clips", lambda q, n=4, ctx="": lib.get(q, []))
    monkeypatch.setattr(core.assets, "localize", lambda s: s["id"] + ".mp4")
    monkeypatch.setattr(core, "probe", lambda p: (640, 480, 20.0))
    used = []
    monkeypatch.setattr(core, "cut_clip", lambda loc, st, d, out, *a: used.append(loc))
    monkeypatch.setattr(core, "shot_ok", lambda p: True)
    monkeypatch.setattr(core, "frame_ok", lambda p: True)
    pk = core.Picker.__new__(core.Picker)
    pk.win, pk.reuse, pk.credits, pk.prof = {}, False, [], {}
    import re
    pk.avoid = re.compile(r"(?!x)x")
    q = ["sb:lib/cash", "sb:lib/ledger"]
    for _ in range(3):
        assert pk.clip(q, 4.0, tmp_path / "x.mp4", "cut")
    assert used == ["cash1.mp4", "led1.mp4", "cash1.mp4"]


def test_local_credit_from_credits_file(tmp_path, monkeypatch):
    """CC BY-SA library films must carry their credit line into credits.txt (Lustig Albert-Kahn films, 2026-12-05)."""
    from tools.factory import assets
    monkeypatch.chdir(tmp_path)
    lib = tmp_path / "factory/stock/lib"
    _clip(lib / "city" / "ak_street.mp4", 1)
    _clip(lib / "city" / "sb123.mp4", 1)
    (lib / "CREDITS.txt").write_text("ak_|Albert-Kahn - CC BY-SA 4.0 - Wikimedia Commons\n", encoding="utf-8")
    got = {c["ref"]: c["credit"] for c in assets.search_clips("sb:lib/city")}
    assert got == {"ak_street": "Albert-Kahn - CC BY-SA 4.0 - Wikimedia Commons", "sb123": ""}
