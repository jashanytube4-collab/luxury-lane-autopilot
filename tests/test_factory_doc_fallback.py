"""Docu engine fallback page must carry real words: the beat's dropped card/list, else a real narration phrase
(render review art-of-war: 'TONIGHT DISAGREEMENT', 'DOSE HIGHEST', 'MESSAGE ANGER' = two random long words)."""
from tools.factory import assets
from tools.factory.core import _phrase, doc_fallback


def test_phrase_is_contiguous_and_trimmed():
    assert _phrase("Tonight, write down one disagreement you lost.") == "WRITE DOWN ONE DISAGREEMENT"
    assert _phrase("This is why a calm question works better than a clever comeback.") == "CALM QUESTION WORKS BETTER"
    assert _phrase("If these fixes help, subscribe to Page Remedy.") == "FIXES HELP"


def test_doc_uses_dropped_card():
    g = doc_fallback("Try this tonight.", {"t": "list", "title": "PRESCRIPTION 3", "lines": ["ask first", "listen", "then answer"]}, {"name": "Page Remedy"})
    assert g["headline"] == "PRESCRIPTION 3" and g["lines"] == ["ask first", "listen", "then answer"] and g["highlight"] == "PRESCRIPTION"
    g = doc_fallback("Fix four.", None, {"name": "Page Remedy"})
    assert g["headline"] == "FIX FOUR" and g["lines"] == []


def test_ai_images_and_bodycam_rejected():
    assert assets._photo_bad({"credit": "Couple arguing in the living room.png - ChatGPT - Public domain - Wikimedia Commons"})
    assert not assets.clip_ok("angry man", {"credit": "Angry Florida Man Rams His Vehicle into Deputy's Patrol Car.webm - MCSO. - Public domain"})
    assert not assets._photo_bad({"credit": "Handshake.jpg - USMC photo - Public domain - Wikimedia Commons"})
