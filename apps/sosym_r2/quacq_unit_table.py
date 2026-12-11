"""One row per fold of the iterative-baseline re-run -> ``<ROOT>/units.csv``.

A fold that collapsed has a second row for its first-collapse snapshot, the theory as it
stood before the first fallback clause, scored here like run_compare scores the delivered
theory. Quality columns are empty until run_compare has scored the fold's CV file.

``cut_off`` marks a fold that the query cap or the timeout ended. ``test_neg`` is the number of
negative examples in the fold's test set: where it is 0, accuracy is not interpretable.

``window`` (home or office) is the machine window the fold's last run started in: the sweep
launch logged in ``logs/windows.jsonl`` that was open at the fold's start time in ``runs.jsonl``.
Folds that started before that log began have none.

    PYTHONPATH=. python -m apps.sosym_r2.quacq_unit_table [--markdown]   # also print it
"""
from __future__ import annotations

import argparse
import csv
import json
import logging
from datetime import datetime
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from apps.run_compare import compare_entry, theory_is_usable
from apps.sosym_r2.interactive_units import ROOT, Cell, finished_folds
from apps.sosym_r2.quacq_soundness import DELIVERED, SNAPSHOT
from conacq.bias import BiasIO
from conacq.eval.accuracy import AccuracyCalculator
from conacq.eval.folds import apply_folds, load_folds
from conacq.eval.kb_comparator import ComparationStrategy, KBComparator
from conacq.examples import ExampleIO
from conacq.oracle.ground_truth import GroundTruthData

COLUMNS = ('KB', 'strategy', 'fold', 'mode', 'variant', 'window', 'theory', 'queries', 'stop', 'cut_off',
           'collapses', 'depth_limit_hits', 'max_depth', 'learned_not_entailed', 'n_kb', 'n_fallback_clauses',
           'usable', 'test_neg', 'accuracy', 'sem_P', 'sem_R', 'sem_F1', 'exact_equiv', 'runtime_s')

CUT_OFF = {'max_queries': 'cap', 'timeout': 'timeout'}
WINDOWS_LOG = Path('logs') / 'windows.jsonl'


def _records(path: Path) -> List[dict]:
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()] \
        if path.exists() else []


def _time(text: str) -> datetime:
    return datetime.fromisoformat(text).astimezone()       # no offset means local time


def fold_windows(root: Path = ROOT) -> Dict[Tuple[str, int], str]:
    """(cell id, fold) -> window of the launch that was open when the fold's last run started."""
    launches = [(_time(w['launched']), _time(w['until']), w['window'])
                for w in _records(root / WINDOWS_LOG)]
    windows: Dict[Tuple[str, int], str] = {}
    for run in _records(root / 'runs.jsonl'):
        key, start = (run['cell'], run['fold']), _time(run['start'])
        windows.pop(key, None)
        for launched, until, window in launches:
            if launched <= start < until:
                windows[key] = window
    return windows


@lru_cache(maxsize=1)
def _comparator(kb):
    bias = BiasIO.load_from_json(str(kb.bias))
    return KBComparator(GroundTruthData.from_uvl(kb.fm), bias), bias


def _semantic(evaluation: Optional[dict]) -> Dict[str, Any]:
    m = ((evaluation or {}).get('semantic') or {}).get('metrics') or {}
    return {'sem_P': m.get('precision'), 'sem_R': m.get('recall'), 'sem_F1': m.get('f1_score')}


def delivered_row(cell: Cell, fold: dict, window: Optional[str] = None) -> Dict[str, Any]:
    d = fold['quacq_diagnostics']
    return {
        'KB': cell.kb.label, 'strategy': cell.strategy, 'fold': fold['fold_index'],
        'mode': cell.mode, 'variant': fold['quacq_variant'], 'window': window, 'theory': DELIVERED,
        'queries': fold['n_queries'], 'stop': fold['convergence_reason'],
        'cut_off': CUT_OFF.get(fold['convergence_reason']),
        'collapses': d['quacq_collapse_fallbacks'],
        'depth_limit_hits': d['quacq_findc_depth_limit'], 'max_depth': d['quacq_findc_max_depth'],
        'learned_not_entailed': d['quacq_learned_not_entailed'],
        'n_kb': fold['statistics']['n_kb'], 'n_fallback_clauses': len(fold['fallback_clauses']),
        'usable': fold['consistent_with_root'], 'test_neg': fold['test_size']['negative'],
        'accuracy': fold['accuracy'],
        **_semantic(fold.get('evaluation')),
        'exact_equiv': (fold.get('evaluation') or {}).get('exact_equiv'),
        'runtime_s': fold['performance']['runtime_ms'] / 1000,
    }


def snapshot_row(cell: Cell, fold: dict, window: Optional[str] = None) -> Optional[Dict[str, Any]]:
    """The first-collapse snapshot's row; None for a fold that did not collapse."""
    ids = fold['first_collapse_kb']
    if ids is None:
        return None
    comparator, bias = _comparator(cell.kb)
    entry = {'kb_constraints': ids, 'bg_clauses': fold['bg_clauses'],
             'statistics': {'n_bias': fold['statistics']['n_bias'], 'n_kb': len(ids)}}
    usable = theory_is_usable(entry, bias)
    examples = ExampleIO.load_json(str(cell.examples))
    *_, test_pos, test_neg = apply_folds(
        load_folds(str(cell.folds_path)), [e.assignments for e in examples.positive],
        [e.assignments for e in examples.negative], fold['fold_index'])
    clauses = [list(c) for i in ids for c in bias.get_clauses(i)] + [
        list(c) for c in fold['bg_clauses']]
    with AccuracyCalculator(clauses, comparator.ground_truth.feature_map) as calculator:
        accuracy = calculator.calculate(test_pos, test_neg).metrics.accuracy
    return {
        'KB': cell.kb.label, 'strategy': cell.strategy, 'fold': fold['fold_index'],
        'mode': cell.mode, 'variant': fold['quacq_variant'], 'window': window, 'theory': SNAPSHOT,
        'queries': fold['first_collapse_n_queries'], 'n_kb': len(ids), 'n_fallback_clauses': 0,
        'usable': usable, 'test_neg': len(test_neg), 'accuracy': accuracy,
        **_semantic(compare_entry(entry, comparator, bias, [ComparationStrategy.SEMANTIC])
                    if usable else None),
    }


def unit_rows(root: Path = ROOT) -> List[Dict[str, Any]]:
    rows, windows = [], fold_windows(root)
    for cell, fold in finished_folds(root):
        window = windows.get((cell.id, fold['fold_index']))
        rows.append(delivered_row(cell, fold, window))
        snapshot = snapshot_row(cell, fold, window)
        if snapshot is not None:
            rows.append(snapshot)
    return rows


def _text(column: str, value: Any) -> str:
    if value is None:
        return ''
    if column == 'runtime_s':
        return f'{value:.1f}'
    return f'{value:.4f}' if isinstance(value, float) else str(value)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    ap.add_argument('--root', type=Path, default=ROOT)
    ap.add_argument('--markdown', action='store_true', help='print the table as Markdown')
    args = ap.parse_args()
    root = args.root
    logging.disable(logging.WARNING)
    rows = [[_text(c, r.get(c)) for c in COLUMNS] for r in unit_rows(root)]
    with (root / 'units.csv').open('w', newline='') as fh:
        csv.writer(fh, lineterminator='\n').writerows([COLUMNS, *rows])
    if args.markdown:
        for r in [list(COLUMNS), ['---'] * len(COLUMNS), *rows]:
            print('| ' + ' | '.join(r) + ' |')
    print(f'{len(rows)} rows -> {root / "units.csv"}')


if __name__ == '__main__':
    main()
