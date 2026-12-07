"""Does a bias cover its target feature model, in the sense of QuAcq2's assumption T ⊆ B?

The soundness proof of QuAcq2 (arXiv 2003.06649, Proposition 1) assumes that the target network
is a subset of the basis. For a bias of multi-clause constructs that means: every target clause
except the root belongs to a bias construct made only of target clauses. The check reads the
target and the bias alone, never anything a learner produced.

    PYTHONPATH=. python -m apps.sosym_r2.bias_coverage      # the seven KBs, as a Markdown table
"""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Iterable, List, Sequence

from conacq.oracle.ground_truth import GroundTruthData

Clause = Sequence[int]

BIAS_DIR = Path('data/bias')
R2_BIAS_DIR = Path('data/results_sosym_r2/inputs/bias')
KBS = (('KB1', 'REAL-FM-7', BIAS_DIR), ('KB2', 'fqa', BIAS_DIR), ('KB3', 'arcade-game', BIAS_DIR),
       ('KB4', 'REAL-FM-4', BIAS_DIR), ('KB5', 'busybox-1.18.0', BIAS_DIR),
       ('KB6', 'ubuntu-12.04', R2_BIAS_DIR), ('KB7', 'decisional', R2_BIAS_DIR))


def uncovered_clauses(target: Iterable[Clause], constructs: Iterable[Iterable[Clause]],
                      root_id: int) -> List[List[int]]:
    """The distinct target clauses, except the root's, that no supported construct contains.

    A construct (its list of clauses) is supported when every clause of it is a target clause.
    The bias covers the target exactly when the result is empty."""
    clauses = {frozenset(c): list(c) for c in target}
    covered = {frozenset([root_id])}
    for construct in constructs:
        own = [frozenset(c) for c in construct]
        if all(c in clauses for c in own):
            covered.update(own)
    return [c for key, c in clauses.items() if key not in covered]


def main() -> None:
    logging.disable(logging.WARNING)
    print('| KB | Model | Target clauses | Covered | Clauses without a construct |')
    print('|---|---|---|---|---|')
    missing = []
    for kb, name, bias_dir in KBS:
        truth = GroundTruthData.from_uvl(Path(f'data/fms/{name}.uvl'))
        bias = json.loads((bias_dir / f'{name}-bias.json').read_text())
        ids = {f['name']: f['id'] for f in bias['features']}
        if ids != truth.feature_map:
            raise ValueError(f'{name}: the bias and the feature model number features differently')
        open_ = uncovered_clauses(truth.clauses, (c['clauses'] for c in bias['constraints']),
                                  truth.feature_map[truth.root_feature])
        n = len({frozenset(c) for c in truth.clauses})
        print(f"| {kb} | {name} | {n} | {'no' if open_ else 'yes'} | {len(open_)} |")
        names = {i: f for f, i in ids.items()}
        missing += [f"- {kb}: `{' | '.join(('' if x > 0 else '!') + names[abs(x)] for x in c)}`"
                    for c in open_]
    print('\nClauses without a construct:\n')
    print('\n'.join(missing))


if __name__ == '__main__':
    main()
