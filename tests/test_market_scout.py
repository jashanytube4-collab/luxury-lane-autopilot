from tools import market_scout as m


def test_gap_and_priority():
    hi = {"demand": 5, "supply": 1, "copy_difficulty": 2, "est_revenue_month_usd": 2000}
    lo = {"demand": 2, "supply": 5, "copy_difficulty": 5, "est_revenue_month_usd": 100}
    assert m.gap_score(hi) > m.gap_score(lo)
    assert m.priority(hi) > m.priority(lo)
    assert 0 <= m.gap_score(lo) <= 10


def test_outliers():
    rows = [{"id": str(i), "title": "t", "views": 1000, "dur": 600} for i in range(10)]
    rows.append({"id": "x", "title": "big", "views": 20000, "dur": 600})
    o = m.outliers(rows)
    assert o and o[0]["id"] == "x" and o[0]["ratio"] == 20.0
    assert m.outliers(rows[:3]) == []


def test_reused_penalty_and_bonus():
    base = {"demand": 4, "supply": 2, "copy_difficulty": 2, "est_revenue_month_usd": 1000}
    assert m.priority(dict(base, reused_content=True)) < m.priority(base) - 5
    assert m.priority(dict(base, no_competitor_timing=True, sustainable=True)) > m.priority(base)
