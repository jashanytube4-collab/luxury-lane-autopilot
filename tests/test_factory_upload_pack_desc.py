"""upload_pack description: charts videos (data-source credits only) get the 'original graphics' disclosure, not the
'public-domain footage / retelling' one, and a profile disclaimer (finance channels) is added."""
import json

import tools.factory.upload_pack as up


def _setup(tmp_path, monkeypatch, credits, prof):
    monkeypatch.setattr(up, "ROOT", tmp_path)
    (tmp_path / "factory" / "profiles").mkdir(parents=True)
    (tmp_path / "factory" / "profiles" / "chan.json").write_text(json.dumps(prof), encoding="utf-8")
    sd = tmp_path / "factory" / "scripts" / "chan"
    sd.mkdir(parents=True)
    pack = {"channel": "chan", "title": "A Test Title", "thumb": {},
            "beats": [{"text": "Hook line."}] + [{"text": "word " * 100}] * 12}
    (sd / "s.json").write_text(json.dumps(pack), encoding="utf-8")
    out = tmp_path / "factory" / "out" / "chan" / "s"
    out.mkdir(parents=True)
    (out / "CHECKED.txt").write_text("ok", encoding="utf-8")
    (out / "final.mp4").write_bytes(b"x")
    (out / "credits.txt").write_text("\n".join(credits), encoding="utf-8")
    dest = tmp_path / "factory" / "upload" / "chan" / "s"
    dest.mkdir(parents=True)
    (dest / "thumb.jpg").write_bytes(b"x")   # skip thumbnail making


def test_charts_data_only_gets_drawn_disclosure_and_disclaimer(tmp_path, monkeypatch):
    _setup(tmp_path, monkeypatch, ["Data: US EIA, rounded"],
           {"engine": "charts", "name": "Chan", "disclaimer": "Education only. Not financial advice."})
    d = up.stage("chan", "s")["description"]
    assert up.DISCLOSURE_DRAWN in d and up.DISCLOSURE not in d
    assert "Not financial advice." in d
    assert d.index("Not financial advice.") < d.index("Credits:")


def test_charts_with_photo_credit_keeps_footage_disclosure(tmp_path, monkeypatch):
    _setup(tmp_path, monkeypatch, ["Data: US EIA", "Photo X - CC BY 2.0 - Wikimedia Commons"],
           {"engine": "charts", "name": "Chan"})
    d = up.stage("chan", "s")["description"]
    assert up.DISCLOSURE in d and "Not financial advice" not in d


def test_no_ai_words_profile_drops_synthetic_voice_sentence(tmp_path, monkeypatch):
    _setup(tmp_path, monkeypatch, ["Data: US EIA, rounded"],
           {"engine": "charts", "name": "Chan", "no_ai_words": True, "disclaimer": "Education only. Not financial advice."})
    d = up.stage("chan", "s")["description"]
    assert "synthetic" not in d.lower() and " AI" not in d
    assert "All animations, maps and graphics are original" in d and "Not financial advice." in d
