"""Autotune: bandit maths, bounds, safety and rollback on a simulated dataset (no Studio, no git, no config writes)."""
import math
import random
from datetime import date, datetime, timedelta, timezone

from tools import autotune as at

DUBAI = timezone(timedelta(hours=4))


def sim(n_on, n_off, mu_on, mu_off, sd=0.6, seed=1):
    r = random.Random(seed)
    return [r.gauss(mu_on, sd) for _ in range(n_on)], [r.gauss(mu_off, sd) for _ in range(n_off)]


def test_thompson_finds_the_better_arm_and_is_deterministic():
    on, off = sim(40, 40, 7.0, 6.5)
    a = at.thompson_p(on, off, "s")
    assert a["p"] > 0.95 and a == at.thompson_p(on, off, "s")
    on, off = sim(40, 40, 6.5, 7.0)
    assert at.thompson_p(on, off, "s")["p"] < 0.05


def test_shrinkage_keeps_small_samples_unsure():
    on, off = sim(3, 60, 7.0, 6.5, seed=3)       # 3 Shorts must not look conclusive
    small = at.thompson_p(on, off, "s")["p"]
    big = at.thompson_p(*sim(60, 60, 7.0, 6.5, seed=3), "s")["p"]
    assert small < 0.9 and big > small


def test_equal_arms_hold():
    on, off = sim(30, 30, 6.5, 6.5, seed=7)
    p = at.thompson_p(on, off, "x")["p"]
    assert at.propose_share(0.3, 0.5, 0.1, 0.3) == 0.3
    assert 0.1 < p < 0.9


def test_step_is_bounded_per_day_and_by_floor_ceiling():
    assert at.propose_share(0.5, 1.0, 0.1, 0.9) == 0.6            # max +0.10
    assert at.propose_share(0.5, 0.0, 0.1, 0.9) == 0.4            # max -0.10
    assert at.propose_share(0.28, 1.0, 0.1, 0.30) == 0.30         # ceiling
    assert at.propose_share(0.12, 0.0, 0.1, 0.30) == 0.10         # floor
    assert at.propose_share(0.5, 0.8, 0.1, 0.9) == 0.56           # proportional to confidence
    for p in (0.0, 0.2, 0.9, 1.0):
        assert abs(at.propose_share(0.5, p, 0.0, 1.0) - 0.5) <= 0.1 + 1e-9


def test_shorts_per_day_stays_12_to_30():
    assert at.propose_int(29, 0.99, 12, 30) == 30
    assert at.propose_int(30, 0.99, 12, 30) == 30
    assert at.propose_int(13, 0.01, 12, 30) == 12
    assert at.propose_int(28, 0.5, 12, 30) == 28
    assert at.LEVERS["shorts_per_day"]["lo"] == 12 and at.LEVERS["shorts_per_day"]["hi"] == 30


def test_moment_ceiling_keeps_70_percent_voiced():
    assert at.LEVERS["moment_share"]["hi"] <= 0.30


def test_only_whitelisted_non_monetisation_keys():
    keys = {s["key"] for s in at.LEVERS.values()}
    assert keys <= {"short.moment_share", "short.toon_share", "short.descriptive_title_share", "short.question_share",
                    "short.long_share", "schedule.shorts_per_day"}
    assert not any("longform" in k or "story" in k or "ads" in k or "members" in k for k in keys)


def test_rollback_triggers_only_beyond_noise():
    base, post = sim(40, 40, 7.0, 6.2, seed=2)
    assert at.rollback_verdict(base, post)["verdict"] == "ROLLBACK"
    base, post = sim(40, 40, 7.0, 7.02, seed=2)
    assert at.rollback_verdict(base, post)["verdict"] == "NEUTRAL"
    base, post = sim(40, 40, 6.5, 7.4, seed=2)
    assert at.rollback_verdict(base, post)["verdict"] == "WIN"
    assert at.rollback_verdict(base, post[:3])["verdict"] == "WAIT"


def test_title_classes():
    c = at.classify_title("Prince Hamdan Approves Dubai's New AI Future \U0001F90D #fazza")
    assert c["descriptive"] and not c["question"] and c["has_emoji"] and c["hashtags"]
    assert at.classify_title("Why Did Musk Call Him?")["question"] and at.classify_title("Why Did Musk Call Him?")["outside"]
    assert not at.classify_title("He doesn't follow the path. #youtubeshorts")["descriptive"]


def _hist_row(vid, at_dt, views_by_day):
    return {"id": vid, "day": at_dt.date().isoformat(), "at": at_dt, "hour": at_dt.hour, "kind": "narrated", "voiced": True,
            "title": "t", "long_short": None, "snaps": {d: {"views": v, "rev": 0.0} for d, v in views_by_day.items()},
            "t_descriptive": False, "t_question": False, "t_outside": False, "t_has_number": False, "t_has_emoji": False,
            "t_short_title": True, "t_hashtags": False, "t_curiosity": False, "t_pronoun_hook": False}


def test_reward_equalises_age():
    t0 = datetime(2026, 12, 1, 8, 0, tzinfo=DUBAI)
    young = _hist_row("a", t0, {"2026-12-02": 1000})                 # ~28 h old at snapshot
    old = _hist_row("b", t0, {"2026-12-08": 1000 * (172 / 28) ** 0.5})  # same Short curve seen 7 d later
    ra, rb = at.add_rewards([young, old], 0.5)
    assert abs(ra["r24"] - rb["r24"]) < 0.05
    assert ra["r72"] is None and rb["r72"] is not None


def test_alpha_calibration_and_fallback():
    assert at.calibrate_alpha([], 0.5) == 0.5
    rows = []
    t0 = datetime(2026, 12, 1, 8, 0, tzinfo=DUBAI)
    for i in range(6):
        rows.append(_hist_row(str(i), t0, {"2026-12-02": 1000, "2026-12-08": 1000 * (172 / 28) ** 0.4}))
    assert abs(at.calibrate_alpha(rows) - 0.4) < 0.03


def test_explorer_registers_max_three_and_dedupes(tmp_path, monkeypatch):
    monkeypatch.setattr(at, "CAND", tmp_path / "c.json")
    r = random.Random(0)
    rows = []
    for i in range(60):
        row = _hist_row(str(i), datetime(2026, 12, 1, 8, 0, tzinfo=DUBAI), {})
        row.update(reward=r.gauss(7, 0.5), r24=7.0, t_has_number=i % 2 == 0, hour=6 + i % 14)
        rows.append(row)
    a = at.explore(rows, date(2026, 12, 20), 3, register=True)
    assert len(a["new"]) == 3
    b = at.explore(rows, date(2026, 12, 21), 3, register=True)
    assert {c["id"] for c in a["new"]}.isdisjoint({c["id"] for c in b["new"]})
    assert len(b["registered"]) == 6


def test_kill_switch_and_undo_without_changes(tmp_path, monkeypatch):
    monkeypatch.setattr(at, "AT_DIR", tmp_path)
    monkeypatch.setattr(at, "OFF", tmp_path / "OFF")
    monkeypatch.setattr(at, "STATE", tmp_path / "state.json")
    assert at.main(["--off"]) == 0 and at.run(daily=True)["status"] == "off"
    at.main(["--on"])
    assert not (tmp_path / "OFF").exists()
    assert at.undo("last") == "nothing to undo"


def test_apply_and_automatic_rollback_end_to_end(tmp_path, monkeypatch):
    (tmp_path / "rocky").mkdir()
    cfg = tmp_path / "config.yaml"
    cfg.write_text("short:\n  question_share: 0.2   # c\n  moment_share: 0.3\nschedule:\n  shorts_per_day: 28\n", encoding="utf-8")
    for n, v in (("ROOT", tmp_path), ("CONFIG", cfg), ("AT_DIR", tmp_path / "at"), ("STATE", tmp_path / "at" / "state.json"),
                 ("CAND", tmp_path / "at" / "c.json"), ("OFF", tmp_path / "at" / "OFF")):
        monkeypatch.setattr(at, n, v)
    monkeypatch.setattr(at, "ship", lambda msg, run_tests=True: (True, "pushed"))
    monkeypatch.setattr(at, "config_clean_apart_from_us", lambda: True)
    monkeypatch.setattr(at, "voiced_share", lambda *a, **k: 0.9)
    monkeypatch.setattr(at, "OFF", tmp_path / "at" / "OFF")
    r = random.Random(5)

    def fake(today, base_mu=7.0, post_mu=7.0):
        rows = []
        for i in range(80):
            d = today - timedelta(days=1 + i % 6)
            q = i % 2 == 0
            rows.append({"day": d.isoformat(), "reward": r.gauss(base_mu + (0.8 if q else 0), 0.5), "r24": 7.0, "views_now": 1000,
                         "rev_now": 1.0, "t_question": q, "kind": "narrated", "voiced": True, "long_short": None,
                         "t_descriptive": False, "t_outside": False, "hour": 9, "t_has_number": False, "t_has_emoji": False,
                         "t_short_title": True, "t_hashtags": False, "t_curiosity": False, "t_pronoun_hook": False})
        return rows

    def make_an(today, rows):
        levers = {n: at.eval_lever(n, s, rows, today) for n, s in at.LEVERS.items() if n != "shorts_per_day"}
        levers["shorts_per_day"] = {"p": 0.5, "n_on": 0, "n_off": 0, "effect": 0, "se": 1}
        return {"today": today, "rows": rows, "alpha": 0.5, "levers": levers, "observe": {}, "days": {}, "n_published": 80, "n_matured": 80}

    d0 = date(2026, 12, 20)
    monkeypatch.setattr(at, "analyse", lambda today=None, now=None: make_an(today or d0, fake(today or d0)))
    out = at.run(apply=True, today=d0)
    assert out["applied"] == ["AT-1220-question_share"]
    assert "question_share: 0.3 " in cfg.read_text(encoding="utf-8") or "question_share: 0.3" in cfg.read_text(encoding="utf-8")
    st_ = at.load_state()
    assert st_["changes"][0]["old"] == 0.2 and st_["changes"][0]["new"] == 0.3
    assert "AT-1220-question_share" in (tmp_path / "rocky" / "progress.md").read_text(encoding="utf-8")
    # 4 days later the new Shorts are clearly worse than the baseline -> automatic rollback
    d1 = d0 + timedelta(days=4)
    rows = []
    for i in range(30):
        rows.append({**fake(d0)[0], "day": (d0 + timedelta(days=1 + i % 3)).isoformat(), "reward": r.gauss(5.5, 0.4)})
    for i in range(30):
        rows.append({**fake(d0)[0], "day": (d0 - timedelta(days=i % 6)).isoformat(), "reward": r.gauss(7.0, 0.4)})
    monkeypatch.setattr(at, "analyse", lambda today=None, now=None: make_an(d1, rows))
    at.run(apply=True, today=d1)
    assert "question_share: 0.2" in cfg.read_text(encoding="utf-8")
    assert at.load_state()["changes"][0]["status"] == "rolled_back"
    assert "ROLLBACK" in (tmp_path / "rocky" / "progress.md").read_text(encoding="utf-8")
