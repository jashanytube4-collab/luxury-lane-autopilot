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


def test_short_first_name_counts():
    # capone QA 2026-12-03: 'Louis Capone' was shown for Al Capone
    assert not A.photo_relevant("Al Capone", _item("Louis Capone and Emanuel Weiss"))
    assert A.photo_relevant("Al Capone mugshot 1931", _item("Al Capone in Florida", "Miami Police Department mugshot"))


def test_middle_initial_does_not_break_the_name():
    # capone QA 2026-12-03: the 1865 Lincoln military commission ('Judge Joseph Holt, Gen. James A. Ekin') shown for Judge Wilkerson
    bad = _item("Military Commission, Hon. John A. Bingham, Ohio, Gen. James A. Ekin, Gen. Thomas H. Harris, Judge Joseph Holt")
    assert not A.photo_relevant("Judge James H. Wilkerson", bad)
    assert A.photo_relevant("Frank J. Wilson", _item("Chief of U.S. Secret Service Frank J. Wilson posed at his desk"))


def test_joined_file_name_counts():
    assert A.photo_relevant("Eliot Ness", _item("Eliotness.jpg"))
    assert not A.photo_relevant("Eliot Ness", _item("Loch Ness monster photo"))
