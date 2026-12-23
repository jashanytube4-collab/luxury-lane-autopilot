"""A topic queue that does not parse is read as EMPTY by readiness/calendar, silently (2026-12-23 deepspace.yaml)."""
from pathlib import Path

import pytest
import yaml

FILES = sorted((Path(__file__).resolve().parent.parent / "factory" / "topics").glob("*.yaml"))


@pytest.mark.parametrize("path", FILES, ids=lambda p: p.stem)
def test_topic_file_parses(path):
    assert yaml.safe_load(path.read_text(encoding="utf-8"))
