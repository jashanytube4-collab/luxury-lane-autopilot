"""Pure-function tests for tools/rocky_mind.py (no network, no Claude, no browser)."""
from datetime import date, datetime, timezone

from tools import rocky_mind as m

CFG = """short:
  toon_share: 0.25                   # share of Short slots
  recycle_after_days: 7              # reuse
story:
  voice: x
  toon_share: 9
"""


def test_set_and_get_knob_keeps_comments_and_section():
    assert m.get_knob(CFG, "short.toon_share") == 0.25
    out = m.set_knob(CFG, "short.toon_share", 0.35)
    assert "toon_share: 0.35                   # share of Short slots" in out
    assert "  toon_share: 9" in out                      # other section untouched
    assert m.get_knob(out, "short.recycle_after_days") == 7


def test_set_knob_missing_raises():
    try:
        m.set_knob(CFG, "short.nope", 1)
    except KeyError:
        return
    raise AssertionError("expected KeyError")


def test_clamp_step_respects_whitelist_bounds():
    assert m.clamp_step("short.toon_share", 0.25, +1) == 0.35
    assert m.clamp_step("short.toon_share", 0.6, +1) == 0.6
    assert m.clamp_step("short.recycle_after_days", 3, -1) == 3
    assert m.clamp_step("short.recycle_after_days", 7, -1) == 6


def test_slot_stats():
    day = {"slots": [{"type": "short", "status": "scheduled"}, {"type": "short", "status": "missed"},
                     {"type": "short", "status": "open"}, {"type": "long", "status": "scheduled"},
                     {"type": "members", "status": "open"}]}
    c = m.slot_stats(day)
    assert (c["planned"], c["scheduled"], c["missed"], c["open"], c["long_scheduled"]) == (3, 1, 1, 1, 1)


def test_parse_experiments_due_and_done():
    txt = (
        "E1 | 2026-11-19 | Luxury | q titles | h | CTR | +48h each | pending |\n"
        "2026-12-05 EXP-A (Shorts format): controversy. Check 12-08 vs 7 d. Keep if > baseline.\n"
        "2026-12-12 RESULT E1: statement titles won.\n"
        "E8 | 2026-12-12 | Luxury Shorts | question | x | y | check 12-20 | pending |\n"
        "2026-12-12 DSF-1-01 | Deep Space | hook | Check +4d\n"
    )
    ex = {e["id"]: e for e in m.parse_experiments(txt, date(2026, 12, 13))}
    assert "E1" not in ex                               # has a RESULT line
    assert ex["EXP-A"]["due"] and ex["EXP-A"]["check_date"] == "2026-12-08"
    assert not ex["E8"]["due"] and ex["E8"]["check_date"] == "2026-12-20"
    assert ex["DSF-1-01"]["check_date"] == "2026-12-16"


def test_revenue_line():
    rows = [["2026-12-%02d" % d, "1000", "700", "7", "5000", "20"] for d in range(1, 9)]
    rows.append(["2026-12-09", "2000", "1400", "7", "10000", "20"])
    r = m.revenue_line(rows)
    assert r["rev_per_day"] == 200 and r["pct_of_target"] == 13 and r["long_views_change_pct"] == 100


def test_cookie_expiry_days():
    now = 1_800_000_000
    exp = int((now + 10 * 86400 + 11644473600) * 1e6)
    assert m.cookie_expiry_days([0, exp], now) == 10.0
    assert m.cookie_expiry_days([0], now) is None


def test_channel_counts_and_stalled():
    now = datetime(2026, 12, 13, 12, 0, tzinfo=timezone.utc)
    q = [{"channel": "a", "slug": "s1", "state": "done", "log": ["2026-12-12 10:00:00 ok"]},
         {"channel": "a", "slug": "s1", "state": "done", "log": ["2026-12-12 11:00:00 ok"]},
         {"channel": "a", "slug": "old", "state": "done", "log": ["2026-11-01 11:00:00 ok"]},
         {"channel": "b", "slug": "x", "state": "rendering", "log": ["2026-12-13 01:00:00 start"]},
         {"channel": "b", "slug": "y", "state": "failed", "log": ["2026-12-01 01:00:00 x"]}]
    assert m.channel_week_counts(q, now) == {"a": 1}
    assert len(m.stalled_queue(q, now)) == 1


def test_profile_held():
    procs = [("chrome.exe", r'chrome --user-data-dir="D:\x\work\store_profile" --foo')]
    assert m.profile_held(procs, "store_profile")
    assert not m.profile_held(procs, "studio_profile")


def test_revenue_line_ignores_partial_rows_and_reports_peak():
    rows = [["2026-12-01", "20000", "1400", "7", "100000", "20"],
            ["2026-12-02", "5000", "700", "7", "10000", "20"],
            ["2026-12-03", "561", "0", "7", "2787", "2"]]          # partial Studio read: must be ignored for Shorts + nothing else
    r = m.revenue_line(rows)
    assert r["date"] == "2026-12-02" and r["rev_per_day"] == 100
    assert r["short_views_20"] == 10000 and r["short_views_vs_peak_pct"] == -90
    assert r["long_views_vs_peak_pct"] <= -70
