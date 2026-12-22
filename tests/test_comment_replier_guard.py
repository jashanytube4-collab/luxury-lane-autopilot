import time

from tools import comment_replier as cr


def test_guarded_fires_only_when_a_cycle_overruns():
    fired = []
    assert cr.guarded(lambda: 7, 5, lambda: fired.append(1)) == 7
    cr.guarded(lambda: time.sleep(0.3), 0.05, lambda: fired.append(2))
    assert fired == [2]
    assert cr.CYCLE_SOFT_S < cr.CYCLE_HARD_S < 20 * 60  # ends before the Studio lock counts as stale
