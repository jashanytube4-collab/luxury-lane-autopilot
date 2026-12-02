from tools.factory import flat


def test_fit_shrinks_long_card_label_to_card_width():
    s = "WE CHANGED THE SEA"
    size = flat.fit(s, 42, 420 - 36, 4)
    assert size < 42
    assert flat.tw(s, size, 4) <= 420 - 36 or size == 24


def test_fit_keeps_short_label_size():
    assert flat.fit("RAM", 42, 384, 4) == 42


def test_ocean_label_on_body_gets_plate():
    """Big orca: the label is clamped onto the white belly -> a dark plate is drawn behind it."""
    from PIL import Image
    prof = {"accent": "#e0452b", "pace_max": 3.6}
    sc = {"kind": "ocean", "animal": "orca", "len": .62, "y": .55, "label": "ORCA", "sub": "APEX HUNTER"}
    ctx = flat.Ctx(prof, 0, 0, 5.0)
    depth, seed, frame = flat.SCENES["ocean"](sc, ctx)
    im = flat.backdrop(4.0, depth, seed)
    frame(4.0, im)
    im = im.convert("RGB")
    # beside the label text on the white-belly row: belly-white (~726) without the plate, dark (~215) with it
    x, y = flat.W // 2 + 100, int(flat.H * .72) - 25
    assert sum(im.getpixel((x, y))) < 400


def test_close_up_label_drawn_unzoomed_above_subtitles():
    """giant-squid close-ups: the zoomed 'GIANT SQUID / UP TO ~13 M' label slid into the subtitle band."""
    sc = {"kind": "ocean", "animal": "squid", "y": .5, "label": "GIANT SQUID", "sub": "UP TO ~13 M", "cap": "NEVER SEEN ALIVE"}
    wide, close = flat.pace_split(sc, 12.0, 4.5)
    assert "label" not in close and "sub" not in close
    assert close["_ovl"]["label"] == "GIANT SQUID" and close["_ovl"]["sub"] == "UP TO ~13 M"
    assert wide["label"] == "GIANT SQUID"
