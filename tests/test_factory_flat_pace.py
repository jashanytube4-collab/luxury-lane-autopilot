from tools.factory import flat


def test_long_text_card_is_restaged_with_its_own_highlighted_words():
    sc = {"kind": "text", "text": "Arms like *ropes*. Eyes like *plates*.", "animal": "squid"}
    parts = flat.pace_split(sc, 10.0, 4.5)
    assert len(parts) == 3 and parts[0] is sc
    assert parts[1]["text"] == "*ropes*" and parts[2]["text"] == "*plates*"
    assert parts[1]["animal"] == "squid" and parts[1]["_var"]


def test_one_key_word_card_returns_to_full_card():
    sc = {"kind": "text", "text": "Just a sailor's *tale*?"}
    parts = flat.pace_split(sc, 9.0, 3.6)
    assert [p["text"] for p in parts] == ["Just a sailor's *tale*?", "*tale*", "Just a sailor's *tale*?"]


def test_short_moving_and_one_word_cards_stay_whole():
    assert len(flat.pace_split({"kind": "text", "text": "a *b* c"}, 5.0, 4.5)) == 1
    assert len(flat.pace_split({"kind": "ocean", "animal": "squid"}, 12.0, 4.5)) == 1
    assert len(flat.pace_split({"kind": "text", "text": "*Nothing*."}, 9.0, 4.5)) == 1


def test_big_number_gets_caption_card():
    parts = flat.pace_split({"kind": "big", "big": 27, "prefix": "~", "suffix": " CM", "caption": "across: one *eye*"}, 8.0, 4.5)
    assert len(parts) == 2 and parts[1]["text"] == "*~27 CM* across: one *eye*"
