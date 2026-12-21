"""Packaging score gate (E26): score a title + thumbnail text before upload.

Local, no Claude, no network. Heuristic checks drawn from the experiment log:
curiosity gap, specificity (number / named entity), stakes, emotion word,
length <= 55 chars, no banned years/dates (Luxury Lane), thumbnail brevity
(<= 4 words), thumbnail adds something the title does not (no pure duplicate).

    python -m tools.pack_score "Title here" --thumb "TWO WORDS" [--luxury] [--face]
    python -m tools.pack_score --json titles.json     # [{"title":..,"thumb":..}, ...]

Exit code 1 if the score is below the gate (default 60) so scripts can block.
"""
from __future__ import annotations

import argparse
import json
import re
import sys

GATE = 60

CURIOSITY = re.compile(
    r"\b(why|how|what|secret|hidden|never|nobody|no one|truth|real reason|"
    r"revealed|behind|inside|unseen|really|actually|mystery|nobody tells)\b", re.I)
STAKES = re.compile(
    r"\b(lose|loses|lost|risk|ban|banned|crash|collapse|warning|threat|danger|"
    r"cost|costs|billion|million|worth|fortune|record|first|last|only|biggest|"
    r"largest|richest|free|forever|end|ends|stops?)\b", re.I)
EMOTION = re.compile(
    r"\b(shock|shocking|stunned|insane|unbelievable|incredible|crazy|"
    r"stunning|massive|huge|brutal|secretly|furious|emotional|surprise|"
    r"surprising|dramatic)\b", re.I)
YEAR = re.compile(r"\b(19|20)\d{2}\b")
DATEWORDS = re.compile(
    r"\b(january|february|march|april|may|june|july|august|september|october|"
    r"november|december|years? ago|last year|this year|yesterday|today)\b", re.I)
NUMBER = re.compile(r"\d")
CLICKBAIT_BAD = re.compile(r"(!!+|\?\?+|\bshocking truth\b|\byou won'?t believe\b)", re.I)


def _words(s: str) -> list[str]:
    return re.findall(r"[A-Za-z0-9']+", s or "")


def _named(title: str) -> bool:
    """A named entity: capitalised word that is not the first word."""
    w = _words(title)
    return any(x[:1].isupper() and len(x) > 2 for x in w[1:])


def score(title: str, thumb: str = "", luxury: bool = False, face: bool | None = None) -> dict:
    title = (title or "").strip()
    thumb = (thumb or "").strip()
    pts: dict[str, int] = {}
    why: list[str] = []

    pts["curiosity"] = 20 if CURIOSITY.search(title) or title.endswith("?") else 0
    if not pts["curiosity"]:
        why.append("no curiosity gap (why/how/secret/what ... or a question)")
    spec = (12 if NUMBER.search(title) else 0) + (8 if _named(title) else 0)
    pts["specificity"] = spec
    if spec < 8:
        why.append("not specific: add a number or a named person/place")
    pts["stakes"] = 15 if STAKES.search(title) else 0
    if not pts["stakes"]:
        why.append("no stakes (money, record, loss, first/last)")
    pts["emotion"] = 5 if EMOTION.search(title) else 0

    n = len(title)
    if 25 <= n <= 55:
        pts["length"] = 15
    elif 15 <= n < 25 or 55 < n <= 65:
        pts["length"] = 7
        why.append(f"title length {n} (best 25-55)")
    else:
        pts["length"] = 0
        why.append(f"title length {n} (best 25-55)")

    tw = _words(thumb)
    if thumb:
        if 1 <= len(tw) <= 4:
            pts["thumb_words"] = 10
        else:
            pts["thumb_words"] = 0
            why.append(f"thumbnail text {len(tw)} words (max 4)")
        overlap = {x.lower() for x in tw} & {x.lower() for x in _words(title)}
        if tw and len(overlap) == len(tw):
            pts["thumb_adds"] = 0
            why.append("thumbnail text only repeats the title; add a new fact/emotion")
        else:
            pts["thumb_adds"] = 5
    else:
        pts["thumb_words"] = 0
        why.append("no thumbnail text given")
        pts["thumb_adds"] = 0
    if face is True:
        pts["face"] = 5
    elif face is False:
        pts["face"] = 0
        why.append("no face/eyes in thumbnail")
    else:
        pts["face"] = 3  # unknown

    penalty = 0
    if luxury and (YEAR.search(title) or DATEWORDS.search(title) or YEAR.search(thumb)):
        penalty += 40
        why.append("BANNED on Luxury Lane: year/date wording")
    if CLICKBAIT_BAD.search(title):
        penalty += 10
        why.append("spammy punctuation/cliche")
    total = max(0, min(100, sum(pts.values()) - penalty))
    return {"title": title, "thumb": thumb, "score": total, "parts": pts,
            "penalty": penalty, "pass": total >= GATE and penalty < 40, "why": why}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("title", nargs="?")
    ap.add_argument("--thumb", default="")
    ap.add_argument("--luxury", action="store_true")
    ap.add_argument("--face", choices=["yes", "no"])
    ap.add_argument("--json")
    a = ap.parse_args(argv)
    face = None if a.face is None else a.face == "yes"
    rows = []
    if a.json:
        with open(a.json, encoding="utf-8") as f:
            for r in json.load(f):
                rows.append(score(r.get("title", ""), r.get("thumb", ""),
                                  r.get("luxury", a.luxury), r.get("face")))
    elif a.title:
        rows.append(score(a.title, a.thumb, a.luxury, face))
    else:
        ap.error("title or --json required")
    bad = 0
    for r in rows:
        print(f"{r['score']:3d} {'PASS' if r['pass'] else 'FAIL'}  {r['title']}  | {r['thumb']}")
        for w in r["why"]:
            print("      -", w)
        bad += 0 if r["pass"] else 1
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
