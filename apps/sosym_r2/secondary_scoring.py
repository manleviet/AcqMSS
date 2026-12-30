"""Secondary semantic scores, one row per fold -> ``data/results_sosym_r2/secondary_scoring.csv``.

The main scores read the learned bias constraints only. Here the clauses an algorithm added
itself count as learned too: ConGen's retained negative examples and QuAcq's fallback clauses.
This checks that the comparison does not rest on leaving them out; it replaces no main score,
and nothing but its own CSV is written.

Clauses are compared as sets of literals. An added clause counts once, and not at all when it
is already a learned constraint's clause or is in the background, which is given, not learned.
Each fold's main score is recomputed on the way and must equal the stored one.

    PYTHONPATH=. python -m apps.sosym_r2.secondary_scoring
"""
from __future__ import annotations

import argparse
import csv
import logging
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from typing import Any, Dict, List, Tuple

from apps.run_cv import current_commit
from apps.sosym_r2.interactive_units import KB, KBS, MODES, VARIANTS
from apps.sosym_r2.paper_tables.tree import DONE, R2, SevenKBTree
from conacq.bias import BiasIO
from conacq.eval.kb_comparator import KBComparator, SemanticStandardPrecision
from conacq.eval.semantic_equivalence import SemanticEquivalenceChecker
from conacq.oracle.ground_truth import GroundTruthData

OUT = R2 / 'secondary_scoring.csv'
CONGEN, QUACQ = 'congen', 'quacq'
DROPPED = ('dropped_repeated', 'dropped_learned', 'dropped_background')
COLUMNS = ('KB', 'model', 'strategy', 'algorithm', 'mode', 'variant', 'fold', 'usable',
           'n_learned', 'n_extra', *DROPPED, 'n_counted',
           'main_P', 'main_R', 'main_F1', 'sec_P', 'sec_R', 'sec_F1', 'scorer_commit')
WORKERS = 4


def learned_clauses(fold: dict, bias) -> List[List[int]]:
    ids = [c['id'] if isinstance(c, dict) else c for c in fold['kb_constraints']]
    return [list(c) for i in ids if bias.has_constraint(i) for c in bias.get_clauses(i)]


def split_extra(extra: List[List[int]], learned: List[List[int]],
                background: List[List[int]]) -> Tuple[List[List[int]], Dict[str, int]]:
    """The added clauses that count, and how many were dropped for which reason."""
    given, known = {frozenset(c) for c in background}, {frozenset(c) for c in learned}
    kept: Dict[frozenset, List[int]] = {}
    dropped = dict.fromkeys(DROPPED, 0)
    for clause in extra:
        key = frozenset(clause)
        if key in given:
            dropped['dropped_background'] += 1
        elif key in known:
            dropped['dropped_learned'] += 1
        elif key in kept:
            dropped['dropped_repeated'] += 1
        else:
            kept[key] = list(clause)
    return list(kept.values()), dropped


def _score(clauses: List[List[int]], comparator: KBComparator,
           background: List[List[int]]) -> SemanticStandardPrecision:
    r = SemanticEquivalenceChecker(
        kb_clauses=clauses, ct_clauses=[list(c) for c in comparator.ground_truth.clauses],
        bg_clauses=background).check_equivalence()
    return SemanticStandardPrecision(
        n_kb_checked=r.n_kb_checked, n_kb_entailed=r.n_kb_checked - len(r.unentailed_kb),
        n_ct_checked=r.n_ct_checked, n_ct_entailed=r.n_ct_checked - len(r.unentailed_ct))


def score_fold(fold: dict, comparator: KBComparator) -> Dict[str, Any]:
    learned = learned_clauses(fold, comparator.bias)
    background = [list(c) for c in fold['bg_clauses']]
    extra = [*fold['ne_clauses'], *fold.get('fallback_clauses', [])]
    kept, dropped = split_extra(extra, learned, background)
    usable = fold['evaluation'].get('usable') is not False
    row = {'fold': fold.get('fold_index'), 'usable': usable, 'n_learned': len(learned),
           'n_extra': len(extra), **dropped, 'n_counted': len(kept),
           **dict.fromkeys(('main_P', 'main_R', 'main_F1', 'sec_P', 'sec_R', 'sec_F1'))}
    if not usable:
        return row

    main = _score(learned, comparator, background)
    m = fold['evaluation']['semantic']['metrics']
    stored = (m['precision'], m['recall'], m['f1_score'])
    if (main.precision, main.recall, main.f1) != stored:
        raise ValueError(f"fold {row['fold']}: the stored main score {stored} recomputes as "
                         f'{(main.precision, main.recall, main.f1)}')
    second = _score(learned + kept, comparator, background) if kept else main
    return {**row, 'main_P': main.precision, 'main_R': main.recall, 'main_F1': main.f1,
            'sec_P': second.precision, 'sec_R': second.recall, 'sec_F1': second.f1}


def kb_rows(kb: KB) -> List[Dict[str, Any]]:
    """Every scored fold of one KB: ConGen, then QuAcq per variant and mode."""
    logging.disable(logging.WARNING)
    comparator = KBComparator(GroundTruthData.from_uvl(kb.fm), BiasIO.load_from_json(str(kb.bias)))
    tree, commit, rows = SevenKBTree(), current_commit(), []
    for strategy in kb.strategies:
        units = [((CONGEN, '', ''), tree.congen_status(kb.name, strategy),
                  tree.congen_folds(kb.name, strategy))]
        units += [((QUACQ, mode, variant), tree.iterative_status(kb.name, strategy, mode, variant),
                   tree.iterative_folds(kb.name, strategy, mode, variant))
                  for variant in VARIANTS for mode in MODES]
        for (algorithm, mode, variant), status, folds in units:
            if status != DONE:           # v2 ran only the cells in which v2y collapsed
                continue
            rows += [{'KB': kb.label, 'model': kb.name, 'strategy': strategy,
                      'algorithm': algorithm, 'mode': mode, 'variant': variant,
                      **score_fold(f, comparator), 'scorer_commit': commit} for f in folds]
    return rows


def dropped_counts(rows: List[Dict[str, Any]]) -> List[str]:
    """Per KB and algorithm: folds, added clauses, dropped by reason, counted."""
    totals: Dict[tuple, Dict[str, int]] = defaultdict(lambda: defaultdict(int))
    for r in rows:
        t = totals[r['KB'], r['algorithm'], r['variant']]
        t['folds'] += 1
        for c in ('n_extra', *DROPPED, 'n_counted'):
            t[c] += int(r[c])
    head = ('KB', 'algorithm', 'variant', 'folds', 'n_extra', *DROPPED, 'n_counted')
    lines = ['| ' + ' | '.join(head) + ' |', '|' + '---|' * len(head)]
    for key, t in sorted(totals.items()):
        lines.append('| ' + ' | '.join([*key, *(str(t[c]) for c in head[3:])]) + ' |')
    return lines


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    ap.add_argument('--out', type=Path, default=OUT)
    args = ap.parse_args()
    # Largest first, so the slow KBs do not start last.
    with ProcessPoolExecutor(WORKERS) as pool:
        by_kb = dict(zip([kb.label for kb in reversed(KBS)], pool.map(kb_rows, reversed(KBS))))
    rows = [r for label in sorted(by_kb) for r in by_kb[label]]
    with args.out.open('w', newline='') as fh:      # full precision: rounding would create ties
        w = csv.DictWriter(fh, COLUMNS, lineterminator='\n')
        w.writeheader()
        w.writerows(rows)
    print('\n'.join(dropped_counts(rows)))
    print(f'{len(rows)} rows -> {args.out}')


if __name__ == '__main__':
    main()
