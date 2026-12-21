from tools.exp_gate import verdict


def test_small_sample_is_inconclusive():
    r = verdict(500, 40, 600, 60)
    assert r["verdict"] == "INCONCLUSIVE"


def test_zero_impressions():
    assert verdict(0, 0, 3000, 100)["verdict"] == "INCONCLUSIVE"


def test_win_loss_flat():
    assert verdict(5000, 150, 5000, 260)["verdict"] == "WIN"
    assert verdict(5000, 260, 5000, 150)["verdict"] == "LOSS"
    assert verdict(5000, 250, 5000, 255)["verdict"] == "FLAT"
