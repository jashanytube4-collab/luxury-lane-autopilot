"""RGBA scene frames must BLEND translucent ImageDraw ink (abyss giant-squid-v3 r3: the Medusa red-light wash replaced every
pixel, so the rig + squid vanished into flat dark red); sprite layers keep PIL's replace behaviour."""
from PIL import Image, ImageDraw

from tools.factory import flat as F
from tools.factory import flat_kinds  # noqa: F401  (registers cam_drop)


def test_frame_canvas_blends_translucent_wash():
    im = F.frame_canvas(1.0, .6, 3)
    before = im.getpixel((960, 540))
    ImageDraw.Draw(im, "RGBA").rectangle((0, 0, F.W, F.H), fill=(80, 6, 10, 44))
    after = im.getpixel((960, 540))
    assert after[3] == 255                                   # the frame stays opaque
    assert after[:3] != (80, 6, 10)                          # ink blended, not stamped
    assert abs(after[2] - before[2]) < 40


def test_unmarked_layer_keeps_replace():
    lay = Image.new("RGBA", (40, 40), (0, 0, 0, 0))
    ImageDraw.Draw(lay, "RGBA").rectangle((0, 0, 40, 40), fill=(200, 100, 50, 120))
    assert lay.getpixel((20, 20)) == (200, 100, 50, 120)


def test_medusa_red_cam_shows_rig():
    prof = {"grade": "", "accent": "#e8b04a"}
    sc = {"kind": "cam_drop", "rig": "medusa", "light": "red", "lure": True, "squid": "pass", "depth_to": 900}
    ctx = F.Ctx(prof, 7, 0, 4.0)
    depth, seed, frame = F.SCENES["cam_drop"](sc, ctx)
    im = F.frame_canvas(1.0, depth, seed)
    frame(1.0, im)
    rx, ry = F.W * .2, F.H * .4                               # camera housing centre (white cylinder, drawn 1.4x)
    r, g, b, _ = im.getpixel((int(rx - 40), int(ry)))
    assert g > 100 and b > 100                                # housing visible through the red wash (was ~(80, 6, 10))
