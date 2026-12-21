"""Keep Shorts titles from collapsing into one template ('Prince Hamdan <verb> ... With Pure Joy 🤍').

YouTube flagged the channel for 'generic or repetitive content' (2026-12-21), and the narrated Shorts titles were the
most visible sameness. The model keeps falling back to a favourite tail and the same closing emoji, so after the model
answers we repair the title locally: drop the stock tail, and never let one emoji (or one opening verb) dominate the
recent titles. Pure functions, no network.
"""
from __future__ import annotations

import re
from collections import Counter

# 'With Pure Joy', 'With Pure Warmth', 'With Pure Calm' ... the template tail the model loves
_PURE_TAIL = re.compile(r"\s+with\s+(?:pure|true|real)\s+[a-z']+(?=\s*(?:[^\w\s]|$))", re.I)
_PURE_WORD = re.compile(r"\bpure\s+", re.I)
_TAIL_EMOJI = re.compile(r"\s*([^\w\s#'\"“”.,!?:;()\-]+)\s*$")
_LABEL_PREFIX = re.compile(r"^\s*(?:FAZZA'S\s+[A-Z ]+|THE [A-Z ]+)\s*\|\s*")
_STOP = {"prince", "hamdan", "fazza", "sheikh", "crown", "the", "a", "an", "of", "and", "to", "his", "in", "at", "with"}
_MAX_EMOJI_SHARE = 0.25     # one closing emoji may end at most a quarter of the recent titles
_MAX_SKELETON = 2           # the same (opening verb + last word) twice is already a pattern


def _tail_emoji(t: str) -> str:
    m = _TAIL_EMOJI.search(t)
    return m.group(1).strip() if m else ""


def _strip_emoji(t: str) -> str:
    return _TAIL_EMOJI.sub("", t).rstrip()


def skeleton(title: str) -> str:
    """Opening verb + closing word of a title: 'Prince Hamdan Honored 70 Engineers' -> 'honored|engineers'."""
    words = [w for w in re.findall(r"[a-z']+", _strip_emoji(_LABEL_PREFIX.sub("", title)).lower()) if w not in _STOP]
    if not words:
        return ""
    return f"{words[0]}|{words[-1]}"


def diversify(title: str, recent: list[str]) -> str:
    """Return the title with template tails removed and overused emoji/openers dropped. Never lengthens it."""
    t = _LABEL_PREFIX.sub("", title.strip()) if sum(1 for r in recent[-40:] if _LABEL_PREFIX.match(r)) >= 4 else title.strip()
    emoji = _tail_emoji(t)
    body = _strip_emoji(t)
    # 1. the stock 'With Pure X' tail
    shorter = _PURE_TAIL.sub("", body).strip()
    if len(shorter.split()) >= 4:
        body = shorter
    body = _PURE_WORD.sub("", body).strip()
    # 2. the same closing emoji on too many recent titles -> none (a plain title is itself variety)
    last = recent[-40:]
    if emoji and last:
        share = sum(1 for r in last if _tail_emoji(r) == emoji) / len(last)
        if share > _MAX_EMOJI_SHARE:
            emoji = ""
    # 3. the same opening-verb/closing-word skeleton already used twice recently -> mark it for the caller
    out = f"{body} {emoji}".strip()
    return out


def is_pattern_repeat(title: str, recent: list[str]) -> bool:
    """True when the title's skeleton already appears _MAX_SKELETON times in the last 60 titles."""
    sk = skeleton(title)
    if not sk:
        return False
    counts = Counter(skeleton(r) for r in recent[-60:])
    return counts[sk] >= _MAX_SKELETON
