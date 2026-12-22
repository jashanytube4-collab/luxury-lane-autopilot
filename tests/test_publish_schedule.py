from datetime import datetime

import pytest

from tools.factory.publish_studio import scheduled_ok, studio_when

NOW = datetime(2026, 12, 23, 1, 0)


def test_studio_text():
    assert studio_when("2026-12-23 18:30", NOW) == ("Dec 23, 2026", "6:30 PM")
    assert studio_when("2027-01-05 00:15", NOW) == ("Jan 5, 2027", "12:15 AM")


def test_refuses_past_and_odd_minutes():
    with pytest.raises(SystemExit):
        studio_when("2026-12-23 01:00", NOW)
    with pytest.raises(SystemExit):
        studio_when("2026-12-23 18:40", NOW)


def test_scheduled_read_back():
    ask = ("Dec 23, 2026", "6:30 PM")
    assert scheduled_ok("Visibility\nScheduled", *ask, "Dec 23, 2026", "6:30\u202fPM")
    assert not scheduled_ok("Visibility\nPrivate", *ask, "Dec 23, 2026", "6:30 PM")
    assert not scheduled_ok("Visibility Scheduled", *ask, "Dec 24, 2026", "6:30 PM")
    assert not scheduled_ok("Visibility Scheduled", *ask, "Dec 23, 2026", "6:30 AM")
