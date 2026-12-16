"""Abyss full render 2026-12-16 crashed twice late in the run: (1) a dark 10-bit deep-sea clip graded to near-black failed
shot QA -> per-clip 'lift' (gamma before the grade); (2) a relaunch redid every finished shot -> FACTORY_RESUME reuses
complete animated shots and takes their SFX events from the scene setup alone."""
from tools.factory import core, flat as F


def test_clip_lift_adds_gamma_before_grade(monkeypatch, tmp_path):
    seen = {}
    monkeypatch.setattr(core, "probe", lambda s: (1920, 1080, 15.0))
    monkeypatch.setattr(core, "cut_clip", lambda src, st, d, out, gp, tr, asp: seen.update(grade=gp["grade"], start=st))
    monkeypatch.setattr(core, "shot_ok", lambda p: True)
    F.render_clip({"clip": "x.mp4", "start": 4.5, "lift": 1.6}, {"grade": "null"}, 3.5, tmp_path / "o.mp4")
    assert seen["grade"].startswith("eq=gamma=1.60,") and seen["start"] == 4.5
    F.render_clip({"clip": "x.mp4"}, {"grade": "null"}, 3.5, tmp_path / "o.mp4")
    assert "gamma" not in seen["grade"]


def test_scene_events_match_setup_and_sfx(monkeypatch):
    def kind(sc, ctx):
        ctx.events.append((.3, "whoosh"))
        return .5, 1, lambda t, im: None
    monkeypatch.setitem(F.SCENES, "_ev_probe", kind)
    ev = F.scene_events({"kind": "_ev_probe", "sfx": ["thud", "ping"]}, {"grade": "null"}, 1, 0, 4.0)
    assert ev == [(.3, "whoosh"), (.02, "impact"), (1.8, "ping")]


def test_resumable_rejects_missing_and_wrong_length(monkeypatch, tmp_path):
    p = tmp_path / "f000_0.mp4"
    assert not F._resumable(p, 90)
    p.write_bytes(b"0" * 20000)
    monkeypatch.setattr(core, "shot_ok", lambda q: True)
    monkeypatch.setattr(core, "probe", lambda s: (1920, 1080, 2.0))
    assert not F._resumable(p, 90)                         # crash left a 2 s file where 3 s were planned
    monkeypatch.setattr(core, "probe", lambda s: (1920, 1080, 90 / F.FPS))
    assert F._resumable(p, 90)
