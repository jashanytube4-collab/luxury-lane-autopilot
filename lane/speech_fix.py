"""Speech safety for every channel's voice (owner rule 2026-11-30).

Viewers complained that the voice spelled ALL-CAPS names letter by letter and mispronounced names
(Vera Rubin, constellations). Run every narration text through `speakable()` before text-to-speech.
"""
from __future__ import annotations

import re

KEEP_CAPS = {"NASA", "ESA", "JWST", "SETI", "UFO", "AI", "USA", "UK", "UAE", "ISS", "DNA", "CERN", "JAXA", "ALMA",
             "LIGO", "FBI", "CIA", "NATO", "TV", "GPS", "LED", "USB", "CEO", "NOAA", "JPL", "MIT", "UN", "EU", "LHC", "IAU", "HST", "VLT", "SKA", "ESO", "ISRO", "CNSA", "TESS", "BBC", "CNN", "NBA", "FIFA"}

# spelling the voice reads correctly (single words, so word timing stays aligned)
GLOBAL_SAY = {
    "Rubin": "Roobin", "Cassiopeia": "Kassiohpeeuh", "Sagittarius": "Sajitairiyus", "Eridanus": "Eriddaynus",
    "Centaurus": "Sentaurus", "Ophiuchus": "Ofiyookus", "Cetus": "Seetus", "Lacerta": "Lasertah",
    "Betelgeuse": "Beetlejoos",
}

_CAPS = re.compile(r"[^a-z\s]*[A-Z][A-Z'\-]+[^a-z\s]*")


def _is_caps(tok: str) -> bool:
    return bool(tok.strip()) and bool(_CAPS.fullmatch(tok)) and re.sub(r"\W", "", tok) not in KEEP_CAPS


def decap(text: str) -> str:
    """ALL-CAPS words (headline shouting, names) -> Normal case so the voice reads them as words."""
    toks = re.split(r"(\s+)", text)
    out = []
    for i, t in enumerate(toks):
        if _is_caps(t):
            near = any(0 <= j < len(toks) and _is_caps(toks[j]) for j in (i - 2, i + 2))
            if len(re.sub(r"\W", "", t)) >= 4 or near:
                t = t.capitalize()
        out.append(t)
    return "".join(out)


def speakable(text: str) -> str:
    pat = r"\b(" + "|".join(map(re.escape, GLOBAL_SAY)) + r")\b"
    return re.sub(pat, lambda m: GLOBAL_SAY[m.group(1)], decap(text))
