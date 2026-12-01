import json

from tools.factory.length import MIN_WORDS, pack_words, too_short


def _pack(tmp_path, name, words):
    p = tmp_path / f"{name}.json"
    p.write_text(json.dumps({"beats": [{"text": "word " * words}]}), encoding="utf-8")
    return p


def test_short_pack_flagged(tmp_path):
    assert too_short(_pack(tmp_path, "body-at-1000m", 246)) == 246


def test_long_pack_ok(tmp_path):
    assert too_short(_pack(tmp_path, "capone-ledger", MIN_WORDS)) == 0


def test_engine_test_pack_never_flagged(tmp_path):
    assert too_short(_pack(tmp_path, "_test_flat60", 171)) == 0


def test_pack_words_ignores_missing_text():
    assert pack_words({"beats": [{"text": "a b c"}, {"scene": {}}]}) == 3
