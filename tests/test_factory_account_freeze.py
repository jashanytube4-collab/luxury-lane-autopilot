import json
import sys

import pytest

from tools.factory import publish_studio, upload_studio


def test_account1_channels_cannot_upload_or_publish(tmp_path, monkeypatch):
    reg = tmp_path / "registry.json"
    reg.write_text(json.dumps([{"key": "old", "account": 1}, {"key": "new", "account": 2}, {"key": "lux"}]), encoding="utf-8")
    monkeypatch.setattr(upload_studio, "REGISTRY", reg)
    assert "rule 92" in upload_studio.frozen("old")
    assert upload_studio.frozen("new") == "" and upload_studio.frozen("lux") == ""
    for mod in (upload_studio, publish_studio):
        monkeypatch.setattr(sys, "argv", ["x", "old", "slug"])
        with pytest.raises(SystemExit, match="rule 92"):
            mod.main()
