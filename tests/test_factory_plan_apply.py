from tools.factory import plan_apply


def _fit(view, split=False):
    return 0.65, 0.42, 0.02


PLAN = {"channel": "frontlineatlas", "slug": "x", "beats": [{"i": 0, "text": "one two three four five six seven eight", "shots": [
    {"id": "0a", "dur": 4.0, "kind": "footage", "src": "sb:frontlineatlas/hormuz | tanker", "label": "33 KM WIDE", "sfx": "thud"},
    {"id": "0b", "dur": "rest", "kind": "map", "scene": {"view": {"lat": 26, "lon": 56, "span": 4}}, "cam": "fast push-in", "sfx": "whoosh+thud"},
]}]}


def test_missing_footage_is_reported_and_map_camera_moves(tmp_path):
    timing = [{"i": 0, "duration": 9.0, "words": [0] * 8}]
    beats, missing, cadence = plan_apply.convert(PLAN, timing, {}, tmp_path, _fit)
    assert [m[0] for m in missing] == ["0a"]
    footage, world = beats[0]["scene"]
    assert footage["label"] == "33 KM WIDE" and footage["cut_sfx"] == ["m_thud"]
    assert world["camera_from"]["span"] > 0.02 * 360
    assert round(footage["w"] + world["w"], 2) == 9.35 and not cadence


def test_licensed_file_resolves_and_long_rest_is_rebalanced(tmp_path):
    clip = tmp_path / "factory" / "stock" / "frontlineatlas" / "hormuz" / "sb_1_tanker.mp4"
    clip.parent.mkdir(parents=True)
    clip.write_bytes(b"x")
    files = {"0a": "factory/stock/frontlineatlas/hormuz/sb_1_tanker.mp4"}
    beats, missing, cadence = plan_apply.convert(PLAN, [{"i": 0, "duration": 10.4, "words": [0] * 8}], files, tmp_path, _fit)
    assert not missing and beats[0]["scene"][0]["clip"] == str(clip)
    assert [round(s["w"], 2) for s in beats[0]["scene"]] == [5.0, 5.75]
    assert cadence == [("0b", 5.8)]


def test_weights_keep_beat_length():
    shots = [{"dur": 3.0}, {"dur": 3.0}, {"dur": "rest"}]
    assert sum(plan_apply.weights(shots, 12.0)) == 12.0
    assert plan_apply.weights([{"dur": 3.0}, {"dur": 3.0}], 9.0) == [4.5, 4.5]


def test_clip_note_sets_start_and_is_clamped_to_clip_length(tmp_path):
    clip = tmp_path / "a.mp4"
    clip.write_bytes(b"x")
    plan = {"beats": [{"i": 0, "text": "a b c d", "shots": [
        {"id": "0a", "dur": 4.0, "kind": "footage", "src": "a.mp4", "clip": "sb1 12.6 s - officer; use 2-6 s", "label": "none"}]}]}
    timing = [{"i": 0, "duration": 3.65, "words": [0] * 4}]
    assert plan_apply.convert(plan, timing, {}, tmp_path, _fit)[0][0]["scene"][0]["start"] == 2.0
    scene = plan_apply.convert(plan, timing, {}, tmp_path, _fit, lambda f: 5.0)[0][0]["scene"][0]
    assert scene["start"] == 0.85 and scene["label"] == ""


def test_cam_from_key_and_fallback_swap(tmp_path):
    plan = {"beats": [{"i": 0, "text": "a b c d", "shots": [
        {"id": "0a", "dur": 4.0, "kind": "map", "cam": "dive", "cam_from": {"lat": 22, "lon": 48, "span": 140},
         "scene": {"view": {"lat": 26, "lon": 56, "span": 6}, "movers": [{"pts": [[1, 2], [3, 4]]}], "big": {"text": "1 IN 5"}},
         "needs": ["movers"], "fallback": {"arrows": [{"pts": [[1, 2], [3, 4]]}]}}]}]}
    timing = [{"i": 0, "duration": 3.65, "words": [0] * 4}]
    sc = plan_apply.convert(plan, timing, {}, tmp_path, _fit)[0][0]["scene"][0]
    assert sc["camera_from"] == {"lat": 22, "lon": 48, "span": 140} and "movers" in sc and "arrows" not in sc
    sc = plan_apply.convert(plan, timing, {}, tmp_path, _fit, without=("movers",))[0][0]["scene"][0]
    assert "movers" not in sc and sc["arrows"] and sc["big"]["text"] == "1 IN 5"


def test_pack_paths_for_versioned_slugs(tmp_path):
    d = tmp_path / "factory" / "scripts" / "frontlineatlas"
    d.mkdir(parents=True)
    assert plan_apply.pack_paths("frontlineatlas", "hormuz", tmp_path) == (d / "hormuz.json", d / "hormuz-v2.json")
    base, out = plan_apply.pack_paths("frontlineatlas", "hormuz-v3", tmp_path)
    assert (base, out) == (d / "hormuz.json", d / "hormuz-v3.json")
    (d / "hormuz-v2.json").write_text("{}")
    assert plan_apply.pack_paths("frontlineatlas", "hormuz-v3", tmp_path)[0] == d / "hormuz-v2.json"
    (d / "hormuz-v3.json").write_text("{}")
    assert plan_apply.pack_paths("frontlineatlas", "hormuz-v3", tmp_path)[0] == d / "hormuz-v3.json"
