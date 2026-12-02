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
