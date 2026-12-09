"""The seven-KB vocabulary every Round 2 table shares.

KB1 to KB5 keep Round 1's labels, names and order (``apps/sosym_r1/paper_tables/
frozen.py``): the prose cites that numbering. KB6 and KB7 are appended. Nothing here is
derived from the filesystem, so a unit that has not run yet appears as ``pending``
instead of vanishing from a table.
"""
from __future__ import annotations

from apps.sosym_r1.paper_tables.frozen import (
    KNOWLEDGE_BASES as ROUND1_KNOWLEDGE_BASES,
    NOT_RUN,
    SAMPLINGS,
    SAMPLING_STEMS,
)

# (stem, label, short name, domain, source). The domains of KB1 to KB5 are Round 1's.
# KB6 and KB7 use the benchmark's own domain folder (systems_software/ubuntu,
# finance/decisional). Sources as data/fms/SOURCES.md states them.
UVLHUB = "UVLHub"
SPLOT = "S.P.L.O.T. (SoftVarE)"
_SOURCES = {stem: UVLHUB for stem, *_ in ROUND1_KNOWLEDGE_BASES}

KNOWLEDGE_BASES: tuple[tuple[str, str, str, str, str], ...] = tuple(
    (stem, label, short, domain, _SOURCES[stem])
    for stem, label, short, domain in ROUND1_KNOWLEDGE_BASES
) + (
    ("ubuntu-12.04", r"$KB_6$", "Ubuntu", "systems software", SPLOT),
    ("decisional", r"$KB_7$", "Decisional", "finance", SPLOT),
)

KB_STEMS: tuple[str, ...] = tuple(k[0] for k in KNOWLEDGE_BASES)
KB_LABELS: tuple[str, ...] = tuple(k[1] for k in KNOWLEDGE_BASES)
NEW_KBS: frozenset[str] = frozenset({"ubuntu-12.04", "decisional"})

MODES: tuple[str, ...] = ("example_only", "example_first")
FOLDS_PER_UNIT = 3

# The variant every main table and every significance claim reads (Viet-Man,
# 2026-12-09). v2 and the first-collapse snapshot appear only in the sensitivity table.
MAIN_VARIANT = "v2y"
SENSITIVITY_KBS: tuple[str, ...] = ("REAL-FM-4", "busybox-1.18.0", "ubuntu-12.04")

PENDING = "pending"   # planned, not finished yet: never a number


def is_not_run(stem: str, sampling: str) -> bool:
    return (stem, sampling) in NOT_RUN


__all__ = [
    "KNOWLEDGE_BASES", "KB_STEMS", "KB_LABELS", "NEW_KBS", "SAMPLINGS",
    "SAMPLING_STEMS", "MODES", "FOLDS_PER_UNIT", "MAIN_VARIANT", "SENSITIVITY_KBS",
    "PENDING", "UVLHUB", "SPLOT", "is_not_run",
]
