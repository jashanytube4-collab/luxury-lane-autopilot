from tools.factory.libcheck import problems


def test_low_res_and_short_clips_are_listed():
    out = problems([("a.mp4", 240, 5.0), ("b.mp4", 480, 1.8), ("c.mp4", 480, 4.0)])
    assert len(out) == 2
    assert out[0].startswith("LOW a.mp4")
    assert out[1].startswith("SHORT b.mp4")


def test_good_clips_pass():
    assert problems([("c.mp4", 720, 3.0)]) == []
