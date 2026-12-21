from lane.title_variety import diversify, is_pattern_repeat, skeleton

RECENT = ["Prince Hamdan Builds A United Team 🤍"] * 10 + ["Prince Hamdan Leads Al Marmoum Races 🏆"] * 2


def test_pure_tail_removed():
    assert diversify("Prince Hamdan Visits Malta With Pure Joy ✨", []) == "Prince Hamdan Visits Malta ✨"


def test_short_title_keeps_tail_but_loses_pure():
    assert diversify("Fazza Leads With Pure Joy 🔥", []) == "Fazza Leads With Joy 🔥"


def test_overused_emoji_dropped():
    assert diversify("Prince Hamdan Honored 70 Engineers 🤍", RECENT) == "Prince Hamdan Honored 70 Engineers"
    assert diversify("Prince Hamdan Honored 70 Engineers 🔥", RECENT).endswith("🔥")


def test_label_prefix_dropped_when_common():
    rec = ["FAZZA'S VISION | Crown Prince Builds A Faster Court 🤍"] * 5
    assert not diversify("FAZZA'S FOCUS | Prince Hamdan Led The Council", rec).startswith("FAZZA'S")


def test_pattern_repeat():
    rec = ["Prince Hamdan Honored Engineers", "Fazza Honored The Engineers"]
    assert skeleton(rec[0]) == "honored|engineers"
    assert is_pattern_repeat("Prince Hamdan Honored 5 Engineers", rec)
    assert not is_pattern_repeat("Prince Hamdan Visits Malta", rec)
