from tools.factory import charts


def test_long_text_card_is_restaged_with_same_words():
    sc = {"kind": "text", "text": "Why *choke* your own biggest export?"}
    parts = charts.pace_split(sc, 9.0, 3.5)
    assert len(parts) == 3 and parts[0] is sc
    assert parts[1]["text"] == "*choke*" and parts[2]["text"] == sc["text"]


def test_short_cards_charts_and_one_word_cards_stay_whole():
    assert len(charts.pace_split({"kind": "text", "text": "a *b* c"}, 4.0, 3.5)) == 1
    assert len(charts.pace_split({"kind": "bars", "items": []}, 12.0, 3.5)) == 1
    assert len(charts.pace_split({"kind": "text", "text": "*Hand*."}, 9.0, 3.5)) == 1


def test_big_number_gets_caption_card_and_push_in_is_capped():
    parts = charts.pace_split({"kind": "big", "big": 75, "suffix": "%", "caption": "of cobalt"}, 8.0, 3.5)
    assert parts[1]["text"] == "*75%* of cobalt"
    assert charts.push_in(0.5) == 0 and charts.push_in(30) == 0.04


def test_punch_in_only_for_long_settled_tails():
    class C:
        A, events = 2.6, [(0.3, "ctick"), (3.2, "cpop")]
    tp = charts.punch_at(C, 8.5, 3.5)           # settled at 3.4 s, 5.1 s still tail > 1.15 x pace -> punch mid-tail
    assert tp is not None and 5.0 < tp < 6.2
    assert charts.punch_at(C, 6.0, 3.5) is None  # 2.6 s tail: no punch


def test_pill_pop_registered_once_per_scene():
    sc = {"kind": "text", "text": "a *b* c", "pills": [{"x": 900, "y": 500, "text": "X", "at": 1.0}]}
    ctx, base, frame = charts.build_scene(sc, {"accent": "#18a999"}, 6.0)
    for t in (0.5, 1.0, 1.5, 2.0):
        frame(t, charts.Cv())
    assert [e for e in ctx.events if e[1] == "cpop" and e[0] == 1.0] == [(1.0, "cpop")]
