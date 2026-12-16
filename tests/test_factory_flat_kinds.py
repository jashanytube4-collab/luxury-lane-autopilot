"""flat.py animation kinds for the Abyss Archive v2 plan (stage / encounter / anatomy / cam_drop, pin extras, cam, pill)
and plan_apply's flat path (fallback when a kind/variant is not built)."""
from tools.factory import flat as F
from tools.factory import plan_apply as PA
from tools.factory.flat_kinds import supported

PROF = {"accent": "#e8b04a"}


def _frame(sc, t, d=3.0):
    ctx = F.Ctx(PROF, 1, 0, d)
    depth, seed, fr = F.SCENES[sc["kind"]](sc, ctx)
    im = F.backdrop(t, depth, seed)
    base = im.copy()
    fr(t, im)
    return im, base, ctx


def _changed(a, b):
    from PIL import ImageChops
    box = ImageChops.difference(a.convert("RGB"), b.convert("RGB")).getbbox()
    return 0 if not box else (box[2] - box[0]) * (box[3] - box[1])


def test_new_kinds_draw_content_on_frame_zero():
    scenes = [
        {"kind": "stage", "bg": "deck", "light": "night", "figures": [{"pose": "point", "x": .3}], "props": [{"name": "lantern", "x": .5, "y": .25, "anim": "swing"}], "motion": ["rock"]},
        {"kind": "stage", "bg": "page", "light": "lamp", "figures": [], "props": [{"name": "kraken_engraving", "x": .5, "y": .45}]},
        {"kind": "encounter", "actors": ["squid", "ship"], "action": "approach"},
        {"kind": "encounter", "actors": ["squid", "ship"], "action": "drag"},
        {"kind": "anatomy", "animal": "squid", "part": "eye_plate"},
        {"kind": "anatomy", "animal": "squid", "part": "reveal"},
        {"kind": "cam_drop", "rig": "line_camera", "depth_to": 1000},
    ]
    for sc in scenes:
        im, base, _ = _frame(sc, 0.0)
        assert _changed(im, base) > F.W * F.H * .2, sc        # a real picture from the first frame, never bare water


def test_scene_moves_over_time():
    sc = {"kind": "encounter", "actors": ["squid", "ship"], "action": "island"}
    a, _, _ = _frame(sc, 0.2)
    b, _, _ = _frame(sc, 2.6)
    assert _changed(a, b) > 0


def test_stamp_prop_adds_impact_sound():
    sc = {"kind": "stage", "bg": "cabin", "light": "lamp", "figures": [{"pose": "dismiss", "x": .4}],
          "props": [{"name": "stamp", "x": .7, "y": .4, "at": 1.8, "anim": "stamp"}], "motion": ["lamp"]}
    _, _, ctx = _frame(sc, 0.5)
    assert (1.8, "impact") in ctx.events


def test_supported_variants():
    assert supported({"kind": "encounter", "action": "drag"})
    assert supported({"kind": "encounter", "action": "sonar"})           # built in flat_enc (batch 6)
    assert not supported({"kind": "encounter", "action": "nope"})
    assert supported({"kind": "stage", "bg": "lab", "figures": [], "props": []})
    assert supported({"kind": "stage", "bg": "kitchen", "figures": [], "props": []})      # built in flat_set (batch 7)
    assert not supported({"kind": "stage", "bg": "moon", "figures": [], "props": []})
    assert supported({"kind": "glow"})                       # built in flat_sea (batch 3)
    assert not supported({"kind": "split"})
    assert supported({"kind": "ocean"})


def test_pill_drawn_after_camera():
    from PIL import Image
    im = Image.new("RGB", (F.W, F.H))
    F.pill(im, F.Ctx(PROF, 0, 0, 3), "THE SAILORS SWORE", "1861", 1.0)
    assert im.getbbox() and im.getbbox()[1] >= 50 and im.getbbox()[3] < 260


def test_sfx_bank_has_plan_sounds():
    bank = F.sfx_bank(24000)
    for nm in set(F.SFX_MAP.values()):
        assert nm in bank or nm in ("whoosh", "impact"), nm


def test_plan_apply_flat_scene_and_fallback():
    shot = {"id": "x", "kind": "encounter", "cam": "pan-l as the ship goes down", "sfx": "creak+splash",
            "scene": {"kind": "encounter", "action": "drag", "label": "DRAGGED UNDER", "types": ["drag"]},
            "fallback": {"kind": "ocean", "animal": "squid", "cap": "DRAGGED UNDER"}}
    sc, fell = PA.flat_scene(shot, (), supported)
    assert not fell and sc["pill"] == "DRAGGED UNDER" and sc["cam"] == "pan-l" and sc["sfx"] == ["creak", "splash"] and "types" not in sc
    sc, fell = PA.flat_scene(dict(shot, scene=dict(shot["scene"], action="nope")), (), supported)
    assert fell and sc["kind"] == "ocean" and sc["cam"] == "pan-l"
    sc, fell = PA.flat_scene(shot, ("encounter",), supported)
    assert fell and sc["kind"] == "ocean"


def test_cam_word():
    assert PA.cam_word("fly in: start above the moonlit surface") == "fly"
    assert PA.cam_word("pan-r: move: whole world") == "pan-r"
    assert PA.cam_word("pull back from the sketch") == "pull"
    assert PA.cam_word("push down with the rig") == "push"


def test_cam_drop_v5_rigs_lights_and_squid_moves():
    """cam_drop v5 (2026-12-16): sub / medusa / rov rigs, light cones, e-jelly lure and squid moves are built, draw a full picture
    from frame one, and the old plain line camera keeps its pilot path."""
    for rig in ("line_camera", "sub", "medusa", "rov"):
        for light in ("white", "dim", "red", "flash", "white_to_off"):
            assert supported({"kind": "cam_drop", "rig": rig, "light": light, "squid": "approach"})
    assert not supported({"kind": "cam_drop", "rig": "bathysphere"})
    assert not supported({"kind": "cam_drop", "rig": "sub", "squid": "dance"})
    scenes = [
        {"kind": "cam_drop", "rig": "sub", "light": "white", "squid": "flee", "depth_to": 800, "types": ["sweep"]},
        {"kind": "cam_drop", "rig": "medusa", "light": "red", "lure": True, "squid": "grab", "depth_to": 700, "types": ["rec"]},
        {"kind": "cam_drop", "rig": "rov", "light": "dim", "squid": "approach", "depth_to": 600},
        {"kind": "cam_drop", "rig": "medusa", "light": "red", "lure": True, "squid": "shadow", "depth_to": 900},
        {"kind": "cam_drop", "rig": "line_camera", "light": "flash", "squid": "attack", "depth_to": 900},
    ]
    for sc in scenes:
        im, base, _ = _frame(sc, 0.0, 3.4)
        assert _changed(im, base) > F.W * F.H * .2, sc
        a, _, _ = _frame(sc, 0.4, 3.4)
        b, _, _ = _frame(sc, 2.6, 3.4)
        assert _changed(a, b) > 0, sc                          # it moves


def test_cam_drop_v5_sounds_and_light_switch():
    _, _, ctx = _frame({"kind": "cam_drop", "rig": "line_camera", "light": "flash", "squid": "attack", "depth_to": 900}, 0.0, 3.4)
    names = [n for _, n in ctx.events]
    assert "impact" in names and "ping" in names               # the strike + the strobe
    _, _, ctx = _frame({"kind": "cam_drop", "rig": "sub", "light": "white", "squid": "flee"}, 0.0, 3.6)
    assert any(n == "whoosh" for _, n in ctx.events)
    from tools.factory.flat_kinds import _light_level
    assert _light_level("white_to_off", 0.5, 3.6) == 1.0 and _light_level("white_to_off", 3.4, 3.6) == 0.0
    assert min(_light_level("flash", t / 30, 3.0) for t in range(90)) > .1   # the strobe never goes fully black


def test_cam_drop_plain_line_camera_unchanged():
    from tools.factory import flat_kinds as K
    sc = {"kind": "cam_drop", "rig": "line_camera", "depth_to": 1000}
    ctx = F.Ctx(PROF, 1, 0, 3.0)
    assert K.s_cam_drop(sc, ctx)[0] == K._cam_drop_line(sc, F.Ctx(PROF, 1, 0, 3.0))[0]
    a, _, _ = _frame(sc, 1.2)
    ctx2 = F.Ctx(PROF, 1, 0, 3.0)
    depth, seed, fr = K._cam_drop_line(sc, ctx2)
    b = F.backdrop(1.2, depth, seed)
    fr(1.2, b)
    assert _changed(a, b) == 0
