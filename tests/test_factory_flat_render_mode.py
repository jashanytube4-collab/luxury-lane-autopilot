"""render_scene must hand scenes an RGBA frame (flat_sea/enc/info/set/lab alpha_composite onto it; the abyss full render
crashed with 'image has wrong mode' on 2026-12-16), and the scale kind's 'tentacle' item must have a sprite."""
from tools.factory import flat as F


class _Pipe:
    def __init__(self, *a, **k):
        self.stdin = self
        self.stderr = self
        self.returncode = 0

    def write(self, b):
        pass

    def close(self):
        pass

    def read(self):
        return b""

    def wait(self):
        return 0

    def communicate(self, *a, **k):
        return b"", b""


def test_render_scene_passes_rgba(monkeypatch, tmp_path):
    modes = []

    def kind(sc, ctx):
        def frame(t, im):
            modes.append(im.mode)
        return .5, 1, frame
    monkeypatch.setitem(F.SCENES, "_mode_probe", kind)
    monkeypatch.setattr(F.subprocess, "Popen", _Pipe)
    try:
        F.render_scene({"kind": "_mode_probe"}, {"grade": "null"}, 1, 0, .1, tmp_path / "x.mp4", 2)
    except Exception:
        pass                                               # post-processing of the fake pipe is not under test
    assert modes and set(modes) == {"RGBA"}


def test_tentacle_sprite():
    im, meta = F.sprite("tentacle", 400)
    assert im.mode == "RGBA" and im.width > 380 and im.getbbox()
