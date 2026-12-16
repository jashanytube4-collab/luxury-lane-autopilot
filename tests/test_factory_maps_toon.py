"""toon kind (Boardroom Wars cinematic cartoon): frames render lit, unknown names raise, close-ups are crisp + move."""
import numpy as np
import pytest

from tools.factory import maps_toon


class _S:
    def __init__(self, spec, d=2.0):
        self.sc, self.d, self.events = {"toon": spec}, d, []


def _spec(**kw):
    sp = {"set": "study_night", "height": .62, "floor": 1.0, "table": {"x": .5, "y": .86, "w": .5},
          "cam": {"shot": "close", "focus": 0, "move": "push"},
          "chars": [{"who": "morgan", "x": .5, "pose": "cards", "expr": "smug", "seated": True}]}
    sp.update(kw)
    return sp


def test_frames_lit_and_moving():
    S = _S(_spec())
    K = maps_toon.make(S, "toon")
    a = np.asarray(K.frame(0.0).convert("RGB"), np.float32)
    b = np.asarray(K.frame(1.5).convert("RGB"), np.float32)
    assert a.shape == (1080, 1920, 3)
    assert a.mean() > 30                      # never a dark/blank frame
    assert np.abs(a - b).mean() > 1.0         # camera + hands + blink move
    assert any(k == "m_draw" for _, k in S.events)


def test_unknown_names_raise():
    with pytest.raises(ValueError):
        maps_toon.make(_S(_spec(set="moon_base")), "toon")
    with pytest.raises(ValueError):
        maps_toon.make(_S(_spec(chars=[{"who": "napoleon"}])), "toon")
    with pytest.raises(ValueError):
        maps_toon.make(_S(_spec(chars=[{"who": "morgan", "pose": "backflip"}])), "toon")
    with pytest.raises(ValueError):
        maps_toon.make(_S(_spec(chars=[{"who": "morgan", "expr": "bored"}])), "toon")


def test_supported_and_registered():
    from tools.factory import maps_ff
    assert "toon" in maps_ff.KINDS
    assert maps_toon.supported({"toon": _spec()})
    assert not maps_toon.supported({"toon": _spec(set="nope")})
