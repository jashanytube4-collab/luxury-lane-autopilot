from tools.pack_score import score


def test_good_title_passes():
    r = score("Why Sheikh Hamdan Built a 600 Billion Dirham City", "THE REAL COST", luxury=True, face=True)
    assert r["pass"], r


def test_year_banned_on_luxury():
    r = score("Why Hamdan Built Dubai in 2025: The Secret Plan", "NEW CITY", luxury=True)
    assert not r["pass"]
    assert any("BANNED" in w for w in r["why"])


def test_thumb_too_long_and_duplicate():
    r = score("How Dubai Metro Works", "HOW DUBAI METRO WORKS NOW HERE", face=False)
    assert r["parts"]["thumb_words"] == 0


def test_flat_title_fails():
    assert not score("Dubai video", "")["pass"]


def test_thumb_duplicate_of_title():
    r = score("How Dubai Metro Works", "HOW DUBAI METRO", face=False)
    assert r["parts"]["thumb_adds"] == 0
