"""maps_portrait (Boardroom Wars portrait cards + Manhattan street grid): the pilot's portrait/street shots build, are lit and
move from frame one, emit sounds and get the shot's camera word; a portrait without a recorded public-domain photo is refused
(never a silent stand-in); the street's pin lands on the library block it names; the hoof sound exists in the maps bank."""
import json
from pathlib import Path

import numpy as np
import pytest
import yaml

from tools.factory import maps, maps_portrait as MP
from tools.factory.plan_apply import convert

PROF = {"accent": "#c9a227", "grade": ""}
PLAN = Path(__file__).resolve().parents[1] / "factory" / "plans" / "boardroomwars" / "panic-1907-morgan-library.yaml"
VIEW = {"lat": 40.75, "lon": -73.98, "span": 0.5}


def _pilot_scenes():
    plan = yaml.safe_load(PLAN.read_text(encoding="utf-8"))
    plan["beats"] = plan["beats"][:9]
    beats, _, _ = convert(plan)
    return [sc for b in beats for sc in b["scene"] if sc.get("portrait") or sc.get("street")]


@pytest.mark.skipif(not (MP.PORTRAITS / "sources.json").exists(), reason="portrait stock not on this machine")
def test_pilot_portraits_and_street_render_lit_and_moving():
    scs = _pilot_scenes()
    assert sum(bool(s.get("portrait")) for s in scs) == 2 and sum(bool(s.get("street")) for s in scs) == 1
    for sc in scs:
        assert MP.supported(sc), sc
        assert sc["cam"] in ("push", "pull", "pan-l", "pan-r", "fly")
        S = maps.Scene(sc, PROF, 3.0, None, 1)
        a = np.asarray(S.frame(0.0).convert("L"), np.float32)
        b = np.asarray(S.frame(2.0).convert("L"), np.float32)
        assert a.mean() > 28, (sc, a.mean())
        assert np.abs(a - b).mean() > 1.0, sc
        assert min(a[:, :8].mean(), a[:, -8:].mean()) > 8, "bare edge (camera move uncovered the frame)"
        ev = {k for _, k in S.events}
        assert "m_thud" in ev and ("m_ping" in ev or "m_draw" in ev)


def test_portrait_refuses_unrecorded_or_non_pd(tmp_path, monkeypatch):
    sc = {"view": VIEW, "portrait": {"q": "anyone"}}
    assert not MP.supported(sc)
    with pytest.raises(ValueError):
        maps.Scene(sc, PROF, 3.0, None, 1)
    (tmp_path / "x.jpg").write_bytes(b"0")
    (tmp_path / "sources.json").write_text(json.dumps({"x.jpg": {"lic": "CC BY-SA 4.0"}}), encoding="utf-8")
    monkeypatch.setattr(MP, "PORTRAITS", tmp_path)
    assert "not public domain" in MP.portrait_ok({"file": "x.jpg"})
    assert "not recorded" in MP.portrait_ok({"file": "y.jpg"})


def test_street_pin_on_library_block_and_unknowns_raise():
    x, y = MP.ll_to_xy(40.7492, -73.9815)
    assert abs(x - MP.ANCHOR_XY[0]) < 1 and abs(y - MP.ANCHOR_XY[1]) < 1
    x5, y5 = MP.ll_to_xy(40.7484, -73.9857)                 # Empire State Building, 5th Av at 34th St
    assert MP.AVES["6TH AV"] < x5 < MP.AVES["5TH AV"] and MP.street_y(33) < y5 < MP.street_y(34)   # block W of 5th, 33rd-34th
    with pytest.raises(ValueError):
        maps.Scene({"view": VIEW, "street": {"area": "harlem"}}, PROF, 3.0, None, 1)
    assert "m_hoof" in maps.sfx_bank(48000)
