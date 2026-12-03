"""Rule 52 (e): factory voice spells letter acronyms, reads word acronyms as names, and leaves plain words alone."""
from tools.factory.core import _speakable


def test_letter_acronyms_spelled():
    assert _speakable("The FBI and the IRS chased him.") == "The F B I and the I R S chased him."
    assert "P H D" in _speakable("She had a PhD.")
    assert "A I" in _speakable("an AI tool")


def test_word_acronyms_read_as_names():
    assert _speakable("NASA met Opec and Nato.") == "NASA met OPEC and NATO."


def test_plain_words_untouched():
    assert _speakable("Tell us about the ukulele.") == "Tell us about the ukulele."
