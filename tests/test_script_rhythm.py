from tools import script_rhythm as sr


def _seg(chart, step, text="Plain sentence."):
    return {"chart": chart, "step": step, "text": text}


def test_same_picture_is_joined_and_flagged():
    segs = [_seg("a", 0), _seg("a", 0), _seg("a", 1)]
    timing = [{"start": 0.0, "dur": 20.0}, {"start": 20.4, "dur": 20.0}, {"start": 40.8, "dur": 5.0}]
    assert [round(p[0], 1) for p in sr.pictures(segs, timing)] == [40.4, 5.0]
    assert sr.report(segs, timing) == ["still picture 40s at 0:00 (a_0)"]


def test_long_stretch_without_a_loop_is_flagged_and_a_question_breaks_it():
    segs = [_seg("a", i) for i in range(10)]
    timing = [{"start": i * 12.0, "dur": 12.0} for i in range(10)]
    assert any(line.startswith("no open loop for 120s") for line in sr.report(segs, timing))
    segs[5] = _seg("a", 5, "So what happened next?")
    assert sr.report(segs, timing) == []
