"""Pools the side-experiment outputs over KB1 to KB5 and over all seven KBs.

    PYTHONPATH=. python -m apps.sosym_r2.side_experiment_pool [--out <file>]

Reads the committed outputs of the CABSC-condition and Reduce-order measurements:
KB1 to KB5 from ``data/results_sosym_r2/r1_rescore/{cabsc_condition,order_sensitivity}/``
(Round 1's folds, re-measured with the corrected precision and the usability gate) and
KB6 and KB7 from ``data/results_sosym_r2/{cabsc_condition,order_sensitivity}/``.

Every figure is over usable folds, except the two that need no score (KB against B'
equivalence, and A against B'), which are also given over every fold. The Reduce-order
figures are the summary of ``measure_reduce_order_sensitivity.py`` over the pooled rows,
so the definitions are the ones fixed before the run.
"""
from __future__ import annotations

import argparse
import json
import statistics
import sys
from pathlib import Path
from typing import Dict, List, Optional

from apps.sosym_r1 import measure_mss_as_cabsc_condition as cabsc
from apps.sosym_r1 import measure_reduce_order_sensitivity as order

REPO = Path(__file__).resolve().parents[2]
R2 = REPO / 'data' / 'results_sosym_r2'
SOURCES = {
    'kb1-kb5': ['r1_rescore/{}/kb1-kb4.json', 'r1_rescore/{}/kb5.json'],
    'kb6-kb7': ['{}/ubuntu-12.04.json', '{}/decisional.json'],
}


def rows_of(kind: str, groups: List[str], root: Path = R2) -> List[dict]:
    out: List[dict] = []
    for group in groups:
        for pattern in SOURCES[group]:
            out += json.loads((root / pattern.format(kind)).read_text())['folds']
    return out


def cabsc_figures(rows: List[dict]) -> Optional[Dict]:
    usable = [r for r in rows if r['usable']]
    if not usable:
        return None
    ratio = [r['n_bprime'] / r['n_kb'] for r in usable if r['n_kb']]
    # As the response letter defines it (revision_cabsc_condition.py): the absolute
    # difference of the two semantic F1s.
    delta = [abs(cabsc.f1(*r['bprime']['semantic']) - cabsc.f1(*r['kb']['semantic']))
             for r in usable]
    with_pos = [r for r in rows if r['n_train_pos'] > 0]
    return {
        'folds': len(rows),
        'usable_folds': len(usable),
        'kb_equivalent_to_bprime_given_bg_and_ne': {
            'usable': sum(r['equivalent_to_kb']['given_bg_and_ne'] for r in usable),
            'all': sum(r['equivalent_to_kb']['given_bg_and_ne'] for r in rows)},
        'kb_equivalent_to_bprime_bg_on_the_left_only': {
            'usable': sum(r['equivalent_to_kb']['bg_on_the_left_only'] for r in usable),
            'all': sum(r['equivalent_to_kb']['bg_on_the_left_only'] for r in rows)},
        'folds_with_a_training_positive': len(with_pos),
        'a_equals_bprime_on_those': sum(1 for r in with_pos
                                        if not r['a_minus_bprime'] and not r['bprime_minus_a']),
        'bprime_over_kb': {'min': min(ratio), 'max': max(ratio)},
        'semantic_f1_abs_difference': {'median': statistics.median(delta),
                                       'max': max(delta)},
    }


def order_figures(rows: List[dict]) -> Optional[Dict]:
    summary = order.summarize(rows)
    if summary is None:
        return None
    return {**summary, 'folds_in_file': len(rows)}


def pool(root: Path = R2) -> Dict:
    out: Dict = {}
    for name, groups in (('kb1-kb5', ['kb1-kb5']), ('kb6-kb7', ['kb6-kb7']),
                         ('seven_kbs', ['kb1-kb5', 'kb6-kb7'])):
        out[name] = {
            'cabsc_condition': cabsc_figures(rows_of('cabsc_condition', groups, root)),
            'order_sensitivity': order_figures(rows_of('order_sensitivity', groups, root)),
        }
    return out


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=(__doc__ or '').split('\n\n')[0])
    ap.add_argument('--out', type=Path, help='also write the figures here')
    args = ap.parse_args(argv)
    figures = pool()
    text = json.dumps(figures, indent=2)
    if args.out:
        args.out.write_text(text + '\n')
    print(text)
    return 0


if __name__ == '__main__':
    sys.exit(main())
