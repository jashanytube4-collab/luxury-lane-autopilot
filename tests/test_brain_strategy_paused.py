from tools import brain_strategy as b


def test_paused_screen_shows_no_luxury_earnings_and_real_distance():
    lines, plan = b.paused_state({"channels": {"deepspace": {"subs": 57, "hours": 389.0, "as_of": "2026-12-23"}}})
    assert "Rs0" in lines[0]
    assert "57 of 500 subscribers, 389 of 3,000" in lines[1]
    assert "not read" in lines[2]          # an unread channel is never guessed
    assert plan


def test_headline():
    assert "Rs0/day" in b.headline({"paused": True}, 1500)
    assert b.headline({"rev_day": 750, "pct_target": 50, "views_day": 1000}, 1500).startswith("Rs750/day = 50%")
