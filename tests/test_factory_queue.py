from PIL import Image, ImageDraw

from tools.factory.queue import is_empty_dark


def test_empty_dark_frame_is_black():
    assert is_empty_dark(Image.new("L", (320, 180), 0))
    assert is_empty_dark(Image.new("L", (320, 180), 7))


def test_dark_frame_with_caption_is_not_black():
    im = Image.new("L", (320, 180), 6)
    ImageDraw.Draw(im).rectangle((90, 155, 230, 165), fill=240)   # caption strip ~2.4% of pixels
    assert not is_empty_dark(im)
