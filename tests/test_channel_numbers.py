from tools import channel_numbers as cn


def test_parse_overview_and_reach():
    assert cn.parse_overview("Current subscribers\n1.2K\nViews\t6,900")["subs"] == 1200
    assert cn.parse_overview("Views\n542")["views"] == 542
    r = cn.parse_reach("Thumbnail impressions\n12,345\nThumbnail click-through rate\n4.8%")
    assert r == {"impressions": 12345, "ctr": 4.8}
    assert cn.parse_hours("328 qualified watch hours Showing data as of: Dec 14, 2026")["hours"] == 328


def test_ram_wait_never_hangs():
    clock = {"slept": 0}
    ok, free = cn.wait_for_ram(0, ram=lambda: 0.5, sleep=lambda s: clock.__setitem__("slept", s))
    assert not ok and free == 0.5
    assert cn.wait_for_ram(5, ram=lambda: 3.0)[0]


def test_merge_stats_history_once_per_day():
    st = {"channels": {}}
    r = [{"name": "Deep Space Files", "subs": 50, "hours": 328.0, "views7": 10, "views28": 40, "ctr28": 4.1, "impressions28": 900}]
    cn.merge_stats(st, r, "2026-12-20")
    cn.merge_stats(st, r, "2026-12-20")
    c = st["channels"]["deepspace"]
    assert c["ctr28"] == 4.1 and len(c["history"]) == 1
    cn.merge_stats(st, [{"name": "Rate Desk", "error": "x"}], "2026-12-20")
    assert "ratedesk" not in st["channels"]


def test_order_luxury_first_then_stalest():
    st = {"channels": {"deepspace": {"as_of": "2026-12-19"}, "barrelbrief": {"as_of": "2026-12-10"}}}
    assert cn.order_names(["Deep Space Files", "Barrel Brief", "The Luxury Lane", "Rate Desk"], st) == \
        ["The Luxury Lane", "Rate Desk", "Barrel Brief", "Deep Space Files"]


def test_name_shown():
    assert cn.name_shown("Channel dashboard\nSkip\nCreate\nYour channel\nThe Luxury Lane\nDashboard", "The Luxury Lane")
    assert cn.name_shown("x\nChannel\nRate Desk\nDashboard", "Rate Desk")
    assert not cn.name_shown("Your channel\nThe Luxury Lane\nRate Desk notification", "Rate Desk")


def test_lakh_units():
    assert cn.num("14.9L") == 1490000
    assert cn.num("1.2Cr") == 12000000
    assert cn.parse_overview("Views\n14.9L")["views"] == 1490000
