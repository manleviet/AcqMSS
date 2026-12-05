"""Consistency of a delivered theory with the root axiom.

A theory that is UNSAT together with the root axiom entails every clause, so the
semantic tier would score its recall 1.0 while it accepts no configuration at all.
Such a theory is unusable: it is flagged, counted, and never scored. The check is the
``consistent_with_root`` column of feat/conmin-r1's diagnostic, so both branches call a
theory unusable on the same condition.

The delivered theory is the learned bias clauses, the memorized ¬e⁻ clauses, any
other clauses the run delivers beside them (QuAcq's fallback clauses), and the
background clauses. Leaving the ¬e⁻ part out would miss the folds where it is the NE
clauses that contradict the root.
"""
from __future__ import annotations

from typing import Iterable, Sequence

from pysat.solvers import Solver

ROOT_VAR = 1                 # flamapy traversal order puts the root feature first
SOLVER_NAME = 'glucose4'

Clauses = Iterable[Sequence[int]]


def consistent_with_root(kb_clauses: Clauses, ne_clauses: Clauses = (),
                         bg_clauses: Clauses = (), root_var: int = ROOT_VAR) -> bool:
    """True iff kb ∪ ne ∪ bg ∪ {[root]} is satisfiable. One SAT call."""
    clauses = [list(c) for part in (kb_clauses, ne_clauses, bg_clauses) for c in part]
    clauses.append([root_var])
    with Solver(name=SOLVER_NAME, bootstrap_with=clauses) as solver:
        return bool(solver.solve())


def unusable_evaluation(scorer_commit) -> dict:
    """The ``evaluation`` block of a fold whose theory contradicts the root.

    No tier metrics and no exact-equivalence verdict: every reader that averages a
    tier skips a fold without that tier, so the fold cannot enter a quality mean by
    accident, and ``usable`` says why it is absent.
    """
    return {'usable': False, 'unusable_reason': 'inconsistent_with_root',
            'scorer_commit': scorer_commit}


def is_usable(fold: dict) -> bool:
    """False only for a fold the gate flagged; a fold never gated counts as usable."""
    return (fold.get('evaluation') or {}).get('usable') is not False
