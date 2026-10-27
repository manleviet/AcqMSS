"""Scoring of the corrected QuAcq theories — the same path as every other r1 condition
(``reduce_a_ablation._score``): description and clause tiers, semantic tier under both
contracts (bg = ∅ and root, P_code and P_std), exact_equiv, accuracy, and solution-set P/R by
exact SDD model counting; UNSAT theories flagged and not scored (``theory_consistency``).

Also the target check of band-aid-dropped constraints: a bias constraint is a *target*
constraint iff Cτ ∪ root ⊨ every one of its clauses.
"""
from __future__ import annotations

from typing import Dict, Iterable, List, Sequence

from pysat.solvers import Solver

from . import SOLVER
from .reduce_a_ablation import _score, load_fold


def score_fold(kb: str, es: str, fold: int, theories: Dict[str, Sequence[str]]) -> List[dict]:
    """One scored row per (label → constraint names) on this fold's test split."""
    ctx = load_fold(kb, es, fold)['ctx']
    rows = []
    for label, names in theories.items():
        row = _score(ctx, label, list(names))
        rows.append({'kb': kb, 'example_set': es, 'fold': fold, **row})
    return rows


def target_constraints(names: Iterable[str], gt, bias, root) -> List[str]:
    """Names among ``names`` whose clauses are all entailed by Cτ ∪ root."""
    out = []
    with Solver(name=SOLVER, bootstrap_with=[list(c) for c in gt.clauses] +
                [list(c) for c in root]) as s:
        for n in names:
            if all(not s.solve(assumptions=[-lit for lit in cl]) for cl in bias.get_clauses(n)):
                out.append(n)
    return out
