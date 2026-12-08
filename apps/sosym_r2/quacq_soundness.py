"""Soundness of every QuAcq theory of the iterative-baseline re-run.

Every learned bias constraint and every fallback clause must be entailed by the target
feature model with its root. Both theories of a fold are checked: the delivered one, and the
first-collapse snapshot where there is one (learned constraints only: it is the state before
the first fallback clause). Constraints are checked after Reduce, which removes only what the
kept ones imply; the fold's own ``quacq_learned_not_entailed`` counts them before Reduce.

    PYTHONPATH=. python -m apps.sosym_r2.quacq_soundness      # -> <ROOT>/soundness.csv

Exit status 1 when a KB whose bias covers its target has an unsound theory. On the other KBs
a count above 0 is reported and is not a failure.
"""
from __future__ import annotations

import argparse
import csv
import json
import logging
import sys
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Dict, Iterable, List, Sequence

from pysat.solvers import Solver

from apps.sosym_r2.interactive_units import ROOT, constraint_ids, finished_folds
from conacq.oracle.ground_truth import GroundTruthData

DELIVERED, SNAPSHOT = 'delivered', 'first_collapse'
COLUMNS = ('kb', 'strategy', 'fold', 'mode', 'variant', 'theory', 'n_constraints',
           'n_fallback_clauses', 'unsound_constraints', 'unsound_clauses', 'unsound')


class Target:
    """A target feature model with its root, and the bias that names the constraints."""

    def __init__(self, fm: Path, bias: Path) -> None:
        truth = GroundTruthData.from_uvl(Path(fm))
        data = json.loads(Path(bias).read_text())
        if {f['name']: f['id'] for f in data['features']} != truth.feature_map:
            raise ValueError(f'{fm}, {bias}: features are numbered differently')
        self.constraints: Dict[str, dict] = {c['id']: c for c in data['constraints']}
        self.names = {i: f for f, i in truth.feature_map.items()}
        self._solver = Solver(name='glucose4', bootstrap_with=[
            *truth.clauses, [truth.feature_map[truth.root_feature]]])
        if not self._solver.solve():
            raise ValueError(f'{fm}: unsatisfiable, so it entails everything')

    def entails(self, clause: Sequence[int]) -> bool:
        return not self._solver.solve(assumptions=[-lit for lit in clause])

    def unsound_constraints(self, ids: Iterable[str]) -> List[str]:
        return [f"{i} ({self.constraints[i]['description']})" for i in ids
                if not all(self.entails(c) for c in self.constraints[i]['clauses'])]

    def unsound_clauses(self, clauses: Iterable[Sequence[int]]) -> List[str]:
        return [' | '.join(('' if lit > 0 else '!') + self.names[abs(lit)] for lit in c)
                for c in clauses if not self.entails(c)]


@dataclass(frozen=True)
class Verdict:
    theory: str
    n_constraints: int
    n_fallback_clauses: int
    unsound_constraints: List[str]
    unsound_clauses: List[str]

    @property
    def unsound(self) -> List[str]:
        return self.unsound_constraints + self.unsound_clauses


def check_fold(target: Target, fold: dict) -> List[Verdict]:
    """The verdicts on a fold's delivered theory and, if it collapsed, on its snapshot."""
    theories = [(DELIVERED, constraint_ids(fold), fold['fallback_clauses'])]
    if fold['first_collapse_kb'] is not None:
        theories.append((SNAPSHOT, fold['first_collapse_kb'], []))
    return [Verdict(theory, len(ids), len(clauses), target.unsound_constraints(ids),
                    target.unsound_clauses(clauses)) for theory, ids, clauses in theories]


@lru_cache(maxsize=1)           # the folds come KB by KB
def target_of(kb) -> Target:
    return Target(kb.fm, kb.bias)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    ap.add_argument('--root', type=Path, default=ROOT)
    root = ap.parse_args().root
    logging.disable(logging.WARNING)
    rows, failed = [], False
    for cell, fold in finished_folds(root):
        for v in check_fold(target_of(cell.kb), fold):
            rows.append((cell.kb.label, cell.strategy, fold['fold_index'], cell.mode,
                         cell.variant, v.theory, v.n_constraints, v.n_fallback_clauses,
                         len(v.unsound_constraints), len(v.unsound_clauses),
                         '; '.join(v.unsound)))
            failed |= cell.kb.covered and bool(v.unsound)
    with (root / 'soundness.csv').open('w', newline='') as fh:
        csv.writer(fh, lineterminator='\n').writerows([COLUMNS, *rows])
    unsound = [r for r in rows if r[-1]]
    print(f'{len(rows)} theories, {len(unsound)} unsound -> {root / "soundness.csv"}')
    for r in unsound:
        print('  unsound:', *r)
    return 1 if failed else 0


if __name__ == '__main__':
    sys.exit(main())
