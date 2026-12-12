from lane.voice import speakable, _restore_words


def test_names_and_caps_fixed_for_all_channels():
    out = speakable("VERA RUBIN saw HIDING stars in Cassiopeia, said NASA and the FBI.")
    assert "Roobin" in out and "Hiding" in out and "NASA" in out and "FBI" in out and "RUBIN" not in out


def test_subtitles_keep_real_spelling():
    words = _restore_words([{"text": "Roobin", "start": 0, "end": 1}])
    assert words[0]["text"] == "Rubin"
