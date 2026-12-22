import json

from tools import studio_account


def test_channel_with_its_own_sign_in(tmp_path):
    reg = tmp_path / "registry.json"
    reg.write_text(json.dumps([{"key": "scamautopsy", "studio_profile": "studio_profile2"},
                               {"key": "barrelbrief", "account": 2}]), encoding="utf-8")
    assert studio_account.profile_for("scamautopsy", reg) == "studio_profile2"
    assert studio_account.profile_for("barrelbrief", reg) == studio_account.DEFAULT
    assert studio_account.profile_for("unknown", reg) == studio_account.DEFAULT


def test_real_registry_routes_scam_autopsy_to_second_profile():
    assert studio_account.profile_for("scamautopsy") == "studio_profile2"
