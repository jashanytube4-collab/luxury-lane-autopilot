"""Owner 2026-12-14: no on-screen text that repeats the narration (all channels); burned word captions off by default."""
from tools.factory.core import is_echo
from tools.factory.plan_apply import strip_echo


def test_echo_labels_dropped():
    said = "For hundreds of years, sailors swore that something enormous lived in the deep. Arms as thick as a man."
    assert is_echo("THE SAILORS SWORE", said)
    assert is_echo("ARMS THICK AS A MAN", said)
    assert is_echo("1 IN 5", "One in five barrels of oil passed here.")


def test_unspoken_info_kept():
    said = "Something real was down there, and nobody had ever seen it alive in its home."
    assert not is_echo("GIANT SQUID", said)
    sc = strip_echo({"kind": "ocean", "label": "GIANT SQUID", "sub": "UP TO ~13 M", "cap": "NEVER SEEN ALIVE"},
                    "nobody had ever seen it alive")
    assert sc.get("label") == "GIANT SQUID" and sc.get("sub") == "UP TO ~13 M" and "cap" not in sc


def test_subtitles_not_burned_by_default():
    import inspect
    from tools.factory import core
    src = inspect.getsource(core.build)
    assert 'if prof.get("burn_subs") else "null"' in src
