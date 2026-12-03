"""A name in the photo query must be matched in full (QA 2026-12-03: 'Senator Josh Hawley' shown for 'Hawley Crippen')."""
from tools.factory import assets as A

PD = "Wikimedia Commons, public domain"


def _item(title, desc=""):
    return {"credit": f"{title} - {PD}", "desc": desc}


def test_surname_only_match_is_rejected():
    assert not A.photo_relevant("Hawley Harvey Crippen portrait", _item("Senator Josh Hawley official portrait"))


def test_full_name_match_passes():
    assert A.photo_relevant("Hawley Harvey Crippen portrait", _item("Hawley Harvey Crippen 1910 portrait"))


def test_single_capitalised_word_keeps_old_rule():
    assert A.photo_relevant("Crippen arrest newspaper", _item("Dr Crippen arrested, front page"))
