"""A lower bound on |B| read from the .uvl text alone, for models flamapy did not finish.

|B| >= 3 C(k, 2), with k the number of distinct features occurring in the constraints
(the generator's cross-tree pairs in mode ``extracted``; the hierarchical part only adds).
k is counted without flamapy: a constraint token counts only if the features section
declares a feature of that exact name, so attribute references, numbers and keywords
never inflate it, and the count can only fall short of flamapy's, never exceed it.
"""
from __future__ import annotations

import math
import re
from pathlib import Path
from typing import Set

_TOKEN = re.compile(r'"[^"]*"|[A-Za-z_][\w.]*')
_TYPES = {'Boolean', 'Integer', 'Real', 'String'}
_TREE_KEYWORDS = {'mandatory', 'optional', 'alternative', 'or'}


def _name(token: str) -> str:
    return token[1:-1] if token.startswith('"') else token


def sections(text: str) -> dict:
    """Lines per top-level UVL section (a keyword at column 0 opens one)."""
    out: dict = {}
    current = None
    for line in text.splitlines():
        if line and not line[0].isspace():
            current = line.split()[0]
            out.setdefault(current, [])
        elif current is not None and line.strip():
            out[current].append(line.strip())
    return out


def declared_features(feature_lines) -> Set[str]:
    names = set()
    for line in feature_lines:
        tokens = _TOKEN.findall(line)
        if not tokens or tokens[0] in _TREE_KEYWORDS or line.startswith('['):
            continue
        if tokens[0] in _TYPES and len(tokens) > 1:
            tokens = tokens[1:]
        names.add(_name(tokens[0]))
    return names


def ctc_features_text(path: Path) -> int:
    """Distinct declared features that occur in the constraints section."""
    sec = sections(path.read_text(encoding='utf-8', errors='replace'))
    declared = declared_features(sec.get('features', []))
    used = {_name(t) for line in sec.get('constraints', []) for t in _TOKEN.findall(line)}
    return len(used & declared)


def bias_lower_bound(k: int) -> int:
    return 3 * math.comb(k, 2)
