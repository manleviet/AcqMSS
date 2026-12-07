"""Where can a "no" to a FindC query make FindC keep only constraints the target does not entail?

FindC explains a negative e[Y] that violates the target clause t. To tell its candidates apart it
asks a query over more features than Y, and the answer may be "no" because of another target
clause m. If FindC then keeps only the candidates that reject the query, it drops the right
ones unless some of them reject it too. This check reads the target and the bias alone.

A construct *rejects* ¬x, the assignment that violates clause x, when one of its clauses has
no literal outside x except the negated root (the root is always selected). The pattern can
occur on the pair (t, m) when

* t and m are distinct target clauses that a configuration with the root can violate, and m's
  features include t's (the root aside);
* some construct that the target does not entail rejects both ¬t and ¬m;
* no construct made only of target clauses rejects both.

FindC may narrow its candidates more than once, so the check also reports every t for which no
single construct made only of target clauses rejects ¬t and the ¬m of every such m.

It lists where the pattern can occur, not where it does.

    PYTHONPATH=. python -m apps.sosym_r2.findc_pattern_check      # the seven KBs, as Markdown
"""

from __future__ import annotations

import json
import logging
from collections import defaultdict
from pathlib import Path
from typing import Dict, FrozenSet, Iterable, List, Sequence, Set, Tuple

from pysat.solvers import Solver

from apps.sosym_r2.bias_coverage import KBS, Clause
from conacq.oracle.ground_truth import GroundTruthData

Pair = Tuple[FrozenSet[int], FrozenSet[int], List[int]]


def pattern_pairs(target: Iterable[Clause], constructs: Sequence[Sequence[Clause]],
                  root_id: int) -> Tuple[List[Pair], List[FrozenSet[int]]]:
    """The pairs (t, m, indices of the non-entailed constructs that reject both), and the
    clauses t without a single target construct for all their m."""
    clauses = [list(c) for c in target]
    every = {frozenset(c) for c in clauses}
    with Solver(name='glucose4', bootstrap_with=clauses) as solver:
        entailed = [not any(solver.solve(assumptions=[-lit for lit in c]) for c in construct)
                    for construct in constructs]
    in_target = {i for i, construct in enumerate(constructs)
                 if all(frozenset(c) in every for c in construct)}

    owners: Dict[FrozenSet[int], Set[int]] = defaultdict(set)
    for i, construct in enumerate(constructs):
        for c in construct:
            owners[frozenset(c) - {-root_id}].add(i)
    by_literal: Dict[int, Set[FrozenSet[int]]] = defaultdict(set)
    for clause in owners:
        for lit in clause:
            by_literal[lit].add(clause)

    def rejecting(x: FrozenSet[int]) -> Set[int]:
        inside = {c for lit in x for c in by_literal[lit] if c <= x}
        return {i for c in inside for i in owners[c]}

    violable = sorted((c for c in every if root_id not in c), key=sorted)
    rejects = {x: rejecting(x) for x in violable}
    features = {x: frozenset(map(abs, x)) - {root_id} for x in violable}
    by_feature: Dict[int, Set[FrozenSet[int]]] = defaultdict(set)
    for x in violable:
        for f in features[x]:
            by_feature[f].add(x)

    pairs: List[Pair] = []
    no_common: List[FrozenSet[int]] = []
    for t in violable:
        wider = set.intersection(*(by_feature[f] for f in features[t])) - {t}
        common = rejects[t] & in_target
        partners = False
        for m in sorted(wider, key=sorted):
            wrong = [i for i in sorted(rejects[t] & rejects[m]) if not entailed[i]]
            if not wrong:
                continue
            partners = True
            common &= rejects[m]
            if not rejects[t] & rejects[m] & in_target:
                pairs.append((t, m, wrong))
        if partners and not common:
            no_common.append(t)
    return pairs, no_common


def main() -> None:
    logging.disable(logging.WARNING)
    print('| KB | Model | Pairs | Clauses t without a common target construct |')
    print('|---|---|---|---|')
    details = []
    for kb, name, bias_dir in KBS:
        truth = GroundTruthData.from_uvl(Path(f'data/fms/{name}.uvl'))
        bias = json.loads((bias_dir / f'{name}-bias.json').read_text())
        ids = {f['name']: f['id'] for f in bias['features']}
        if ids != truth.feature_map:
            raise ValueError(f'{name}: the bias and the feature model number features differently')
        constructs = bias['constraints']
        pairs, no_common = pattern_pairs(truth.clauses, [c['clauses'] for c in constructs],
                                         truth.feature_map[truth.root_feature])
        print(f'| {kb} | {name} | {len(pairs)} | {len(no_common)} |')
        names = {i: f for f, i in ids.items()}

        def show(clause: FrozenSet[int]) -> str:
            return ' | '.join(('' if x > 0 else '!') + names[abs(x)]
                              for x in sorted(clause, key=lambda x: (x > 0, abs(x))))

        details += [f"- {kb}: t = `{show(t)}`, m = `{show(m)}`; could be learned: "
                    + ', '.join(f"`{constructs[i]['description']}`" for i in wrong)
                    for t, m, wrong in pairs]
    print('\nPairs:\n')
    print('\n'.join(details))


if __name__ == '__main__':
    main()
