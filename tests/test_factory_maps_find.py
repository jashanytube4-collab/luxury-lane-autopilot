from tools.factory import maps


def test_find_prefers_own_name_over_sovereign_territory():
    # SOVEREIGNT tags N. Mariana Is./Greenland/S. Georgia with the parent's name; the parent itself must win
    assert maps.find("United States of America")["label"] == "UNITED STATES OF AMERICA"
    assert maps.find("United Kingdom")["label"] == "UNITED KINGDOM"
    assert maps.find("Denmark")["label"] == "DENMARK"
    assert maps.find("Greenland")["label"] == "GREENLAND"
    assert maps.find("Saudi Arabia")["label"] == "SAUDI ARABIA"
