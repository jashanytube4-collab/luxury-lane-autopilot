from tools.factory import plan_variety


def _shot(sid, dur, scene, cam, **kw):
    s = {"id": sid, "dur": dur, "kind": "map", "scene": scene, "cam": cam, "sfx": "ping"}
    s.update(kw)
    return s


def _plan(shots, words=8):
    return {"channel": "frontlineatlas", "slug": "t", "beats": [{"i": 0, "text": " ".join(["w"] * words), "shots": shots}]}


HZ = {"lat": 26.57, "lon": 56.25}
V = {"lat": 26.5, "lon": 56.4, "span": 3.0}


def test_rich_plan_passes():
    shots = [
        _shot("0a", 4.0, {"view": V, "fill": [{"c": "Iran"}], "ruler": [{"a": [1, 2], "b": [3, 4]}]}, "dive onto the strait",
              cam_from={"lat": 22, "lon": 48, "span": 140}),
        _shot("0b", 4.0, {"view": V, "movers": [{"pts": [[1, 2], [3, 4]]}], "big": {"text": "1 IN 5"}}, "push in"),
        _shot("0c", 4.0, {"view": dict(V, span=6), "arrows": [{"pts": [[1, 2], [3, 4]]}], "pulse": [dict(HZ)]}, "pull back"),
    ]
    timing = [{"i": 0, "duration": 11.65, "words": [0] * 8}]
    rows, faults = plan_variety.check(_plan(shots), timing)
    assert [r["cam"] for r in rows] == ["fly", "push", "pull"]
    assert "globe" in rows[0]["types"] and rows[1]["content"] == {"movers", "counter"}
    assert faults == []


def test_thin_plan_fails_on_every_rule():
    shots = [
        _shot("0a", 4.0, {"view": V, "arrows": [{"pts": [[1, 2], [3, 4]]}]}, "slow drift"),
        _shot("0b", 4.0, {"view": V, "arrows": [{"pts": [[1, 2], [3, 4]]}]}, "drift"),
        _shot("0c", 4.0, {"view": V, "chips": [{"text": "ONLY LABELS"}]}, "drift", sfx=""),
        _shot("0d", 4.0, {"view": V, "card": {"items": ["a"]}}, "pull"),
    ]
    timing = [{"i": 0, "duration": 15.65, "words": [0] * 8}]
    rows, faults = plan_variety.check(_plan(shots), timing)
    codes = {c for c, _, _ in faults}
    assert {"HOOK", "SAME_MOVE", "ALIKE", "BARE", "NO_SFX", "WORD_ONLY", "THIN_10S"} <= codes
    assert ("ALIKE", "0a>0b", "same look: ['route'] on a view that barely changed") in faults


def test_fallback_mode_judges_what_will_render():
    shots = [
        _shot("0a", 4.0, {"view": V, "big": {"text": "20M"}, "movers": [{"pts": [[1, 2], [3, 4]]}]}, "push",
              needs=["movers"], fallback={"arrows": [{"pts": [[1, 2], [3, 4]]}]}),
    ]
    rows, _ = plan_variety.check(_plan(shots), None, without=("movers",))
    assert rows[0]["content"] == {"counter", "route"}
    rows, _ = plan_variety.check(_plan(shots), None)
    assert rows[0]["content"] == {"counter", "movers"}


def test_continuation_and_distant_views_are_not_alike():
    a = _shot("0a", 4.0, {"view": V, "front": [{"pts": [[1, 2], [3, 4]]}]}, "drift")
    b = _shot("0b", 4.0, {"view": dict(V, span=1.2), "front": [{"pts": [[1, 2], [3, 4]]}]}, "push", continuation=True)
    c = _shot("0c", 4.0, {"view": {"fit": ["Iran"]}, "front": [{"pts": [[1, 2], [3, 4]]}], "pins": [dict(HZ, name="x")]}, "pull")
    _, faults = plan_variety.check(_plan([a, b, c]), None)
    assert not [f for f in faults if f[0] == "ALIKE"]
    assert plan_variety.views_close(V, dict(V, span=1.2)) is False
    assert plan_variety.views_close(V, dict(V, lat=26.9)) is True


def test_explicit_types_and_kind_fallback():
    """Flat-engine plans: scenes carry `types`, a missing kind swaps in the whole fallback scene, pan is its own move class."""
    sc = {"kind": "stage", "bg": "deck", "types": ["stage", "figures", "rock"]}
    fb = {"kind": "ocean", "animal": "ship", "types": ["animal"]}
    shots = [
        _shot("0a", 4.0, {"kind": "encounter", "types": ["encounter", "wrap", "fly"]}, "fly in from the surface",
              fallback={"kind": "ocean", "animal": "squid", "types": ["animal", "glow"]}),
        _shot("0b", 4.0, sc, "pan-r along the rail", fallback=fb),
        _shot("0c", 4.0, {"kind": "anatomy", "types": ["callout", "eye", "inset"]}, "push into the eye",
              fallback={"kind": "big", "types": ["counter"]}),
    ]
    rows, faults = plan_variety.check(_plan(shots))
    assert [r["cam"] for r in rows] == ["push", "pan", "push"]
    assert rows[1]["content"] == {"stage", "figures", "rock"}
    assert faults == []
    rows2, faults2 = plan_variety.check(_plan(shots), without=("stage", "anatomy"))
    assert rows2[1]["content"] == {"animal"} and rows2[2]["content"] == {"counter"}
    assert all(code != "WORD_ONLY" for code, _, _ in faults2)


def test_owner_v4_targets():
    """Owner 2026-12-14 20:35: avg <= 3.3 s, >= N atypes, none > 15 %, <= 2 base maps in a row, clip share, no echo text."""
    m = lambda sid, at, sc, cam: _shot(sid, 3.0, dict({"view": V}, **sc), cam, atype=at)
    shots = [
        m("0a", "globe_spin", {"globe": {"at": 0}}, "push"),
        m("0b", "dive", {"fill": [{"c": "Iran"}], "pins": [dict(HZ, name="X")]}, "pull"),
        m("0c", "lanes", {"movers": [{"pts": [[1, 2], [3, 4]]}], "chips": [{"text": "TWO LANES"}]}, "push"),
        m("0d", "ruler", {"ruler": [{"a": [1, 2], "b": [3, 4], "label": ""}], "pulse": [dict(HZ)]}, "pull"),
    ]
    plan = _plan(shots, words=6)
    plan["beats"][0]["text"] = "two lanes through the strait"
    plan["targets"] = {"avg_max": 2.5, "min_types": 5, "max_share": 0.2, "max_map_run": 2, "clip_share": [0.05, 0.2], "no_echo": True}
    rows, faults = plan_variety.check(plan, [{"i": 0, "duration": 11.65, "words": [0] * 6}])
    codes = {c for c, _, _ in faults}
    assert [r["base"] for r in rows] == ["globe", "map", "map", "map"]
    assert {"AVG_LONG", "FEW_TYPES", "TYPE_SHARE", "MAP_RUN", "CLIP_SHARE", "ECHO"} <= codes
    assert ("MAP_RUN", "0d", "3 base-map shots in a row > 2") in faults
    assert not any(c == "ECHO" and w == "0d" for c, w, _ in faults)          # a ruler without text never echoes
    _, fb = plan_variety.check(plan, [{"i": 0, "duration": 11.65, "words": [0] * 6}], without=("globe",))
    assert not {"MAP_RUN", "ECHO"} & {c for c, _, _ in fb}                   # targets are judged as planned only


def test_boardroom_fullframe_kinds_and_their_labels():
    """Boardroom Wars stage / explainer / doc / portrait scenes are full-frame (not base maps) and their pills, titles,
    roles and lines count for the narration-echo target."""
    said = "Morgan locked the door of the library"
    plan = {"channel": "boardroomwars", "slug": "t", "targets": {"max_map_run": 2, "no_echo": True}, "beats": [{"i": 0, "text": said, "shots": [
        _shot("0a", 3.0, {"view": V, "pins": [dict(HZ, name="X")]}, "push in", atype="map"),
        _shot("0b", 3.0, {"view": V, "stage": {"bg": "door", "label": "THE LOCKED DOOR"}}, "pull back", atype="stage"),
        _shot("0c", 3.0, {"view": V, "explainer": {"name": "key_pocket", "chips": ["LIBRARY"]}}, "drift", atype="fx"),
        _shot("0d", 3.0, {"view": V, "doc": {"kind": "pledge", "lines": ["$25,000,000"]}}, "pan-l", atype="doc"),
    ]}]}
    rows, faults = plan_variety.check(plan, [{"i": 0, "duration": 12.0, "words": [0] * 7}])
    assert [r["base"] for r in rows] == ["map", "stage", "explainer", "doc"]
    assert not [f for f in faults if f[0] == "MAP_RUN"]
    echo = sorted(f[1] for f in faults if f[0] == "ECHO")
    assert echo == ["0b", "0c"]
