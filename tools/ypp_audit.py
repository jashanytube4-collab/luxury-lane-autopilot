"""Inauthentic-content self-audit of long-video scripts (rule 91 b/d): do our videos share one template?

  python -m tools.ypp_audit <script.py|script.json> <script> ...     exit 1 when any pair shares too much structure

Reads the spoken lines without running the script (AST for script.py `dict(..., text="...")`, any "text"/"say" key in JSON),
then compares every pair on stock structural phrases and on repeated sentence openings."""
from __future__ import annotations

import ast
import json
import re
import sys
from itertools import combinations
from pathlib import Path

MARKERS = {
    "in this video I will": r"\bin this video,? i(?:'ll| will)\b",
    "three-question test": r"\bthree[- ]question test\b",
    "question one/two/three": r"\bquestion one\b",
    "numbered cases": r"\b(?:case|type|phase) (?:one|two|three)\b",
    "side by side": r"\bside by side\b",
    "run it on now": r"\blet(?:'s| us) run it\b",
    "three things recap": r"\bthree things (?:to (?:remember|take away)|to take)\b",
    "tell me in the comments": r"\btell me in the comments\b",
}
FAIL_MARKERS = 4        # a pair sharing this many stock phrases is one template
FAIL_OPENINGS = 8       # ... or this many identical four-word sentence openings


def spoken(path: str | Path) -> str:
    """All narration lines of a script file, in order."""
    p = Path(path)
    src = p.read_text(encoding="utf-8-sig")
    out: list[str] = []
    if p.suffix == ".py":
        calls = [n for n in ast.walk(ast.parse(src)) if isinstance(n, ast.Call)]
        for call in sorted(calls, key=lambda n: (n.lineno, n.col_offset)):
            out += [k.value.value for k in call.keywords
                    if k.arg in ("text", "say") and isinstance(k.value, ast.Constant) and isinstance(k.value.value, str)]
    else:
        def walk(node):
            if isinstance(node, dict):
                for key, val in node.items():
                    if key in ("text", "say") and isinstance(val, str):
                        out.append(val)
                    else:
                        walk(val)
            elif isinstance(node, list):
                for val in node:
                    walk(val)
        walk(json.loads(src))
    return " ".join(out)


def markers(text: str) -> set[str]:
    low = text.lower().replace("’", "'")
    return {name for name, rx in MARKERS.items() if re.search(rx, low)}


def openings(text: str) -> set[str]:
    out = set()
    for sentence in re.split(r"(?<=[.?!])\s+", text.lower().replace("’", "'")):
        words = re.findall(r"[a-z']+", sentence)
        if len(words) >= 4:
            out.add(" ".join(words[:4]))
    return out


def audit(paths: list[str | Path]) -> list[dict]:
    """One row per pair of scripts."""
    texts = {str(p): spoken(p) for p in paths}
    empty = [p for p, t in texts.items() if not t]
    if empty:
        raise ValueError(f"no narration lines found in: {', '.join(empty)}")
    rows = []
    for a, b in combinations(texts, 2):
        m = markers(texts[a]) & markers(texts[b])
        o = openings(texts[a]) & openings(texts[b])
        rows.append({"a": a, "b": b, "markers": sorted(m), "openings": sorted(o),
                     "fail": len(m) >= FAIL_MARKERS or len(o) >= FAIL_OPENINGS})
    return rows


def main(argv: list[str] | None = None) -> int:
    paths = sys.argv[1:] if argv is None else argv
    if len(paths) < 2:
        print(__doc__)
        return 2
    rows = audit(paths)
    for r in rows:
        print(f"{'FAIL' if r['fail'] else 'ok  '} {r['a']} ~ {r['b']}: {len(r['markers'])} stock phrases {r['markers']}, "
              f"{len(r['openings'])} shared openings")
    return 1 if any(r["fail"] for r in rows) else 0


if __name__ == "__main__":
    raise SystemExit(main())
