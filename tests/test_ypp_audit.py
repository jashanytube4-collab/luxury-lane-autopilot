import json

from tools import ypp_audit as ya

TEMPLATE = """SEGMENTS = [
 dict(chart="a", text="In this video, I'll show you what moves {x}."),
 dict(chart="b", text="Then I'll give you a three-question test."),
 dict(chart="c", text="Case one. The first {x} shock."),
 dict(chart="d", text="Three things to remember."),
]
"""


def test_two_scripts_on_one_template_fail(tmp_path):
    a, b = tmp_path / "a.py", tmp_path / "b.py"
    a.write_text(TEMPLATE.format(x="oil"), encoding="utf-8")
    b.write_text(TEMPLATE.format(x="mortgage"), encoding="utf-8")
    row = ya.audit([a, b])[0]
    assert row["fail"] and len(row["markers"]) >= ya.FAIL_MARKERS
    assert ya.main([str(a), str(b)]) == 1


def test_a_different_structure_passes(tmp_path):
    a, b = tmp_path / "a.py", tmp_path / "b.json"
    a.write_text(TEMPLATE.format(x="oil"), encoding="utf-8")
    b.write_text(json.dumps({"scenes": [{"say": "A tanker waits off Fujairah. Nobody will insure it."}]}), encoding="utf-8")
    assert not ya.audit([a, b])[0]["fail"]
    assert ya.main([str(a), str(b)]) == 0


def test_script_is_read_not_run(tmp_path):
    a = tmp_path / "a.py"
    a.write_text('raise SystemExit(9)\nSEGMENTS = [dict(text="One two three four.")]\n', encoding="utf-8")
    assert ya.spoken(a) == "One two three four."
