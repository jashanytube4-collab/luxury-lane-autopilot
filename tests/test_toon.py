from lane import toon
from lane.pipeline import TOON


def test_bank_scripts_have_no_dates_and_load():
    bank = toon.bank()
    assert len(bank) >= 6
    for e in bank:
        assert not toon.DATE_RE.search(e["script"] + e["title"]), e["id"]


def test_storyboard_no_scene_repeats_within_two():
    for e in toon.bank():
        bgs = [s["bg"] for s in toon.storyboard(e["script"], 3)]
        assert all(bgs[i] != bgs[i - 1] and (i < 2 or bgs[i] != bgs[i - 2]) for i in range(1, len(bgs))), e["id"]


def test_clean_script_drops_dates():
    out = toon.clean_script("He was born in 1982 in Dubai. He loves horses and racing every single day.")
    assert "1982" not in out and "horses" in out


def test_settings_from_config_and_next_entry_rests():
    cfg = {"short": {"toon_share": 0.5}}
    assert toon.settings(cfg)["share"] == 0.5
    first = toon.next_entry({"short": {}}, {}, {}, {}, "2026-12-13", 1)
    again = toon.next_entry({"short": {}}, {"toon_used": {first["id"]: "2026-12-13"}}, {}, {}, "2026-12-14", 1)
    assert first and again and again["id"] != first["id"]
    assert TOON == "<toon>"
