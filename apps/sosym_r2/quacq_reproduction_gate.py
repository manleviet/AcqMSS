#!/usr/bin/env python3
"""Reproduction gate for the faithful-FindC port: the submitted QuAcq still gives Round 1.

    PYTHONPATH=. python -m apps.sosym_r2.quacq_reproduction_gate --pass baseline
    PYTHONPATH=. python -m apps.sosym_r2.quacq_reproduction_gate --pass post_port

Eight units, KB1-KB4 x {example_only, example_first}, each one fold of one Round 1 cell
whose stored fold made FindC calls, so every unit exercises FindC. Each unit is re-run
through the same library entry point ``apps/run_cv.py`` uses
(``n_fold_cross_validation_interactive``, one fold index), with the cell's own Round 1
config (``data/results_sosym/configs``): seed, folds, examples, ``max_queries``,
``timeout_s``, glucose4 incremental, ``shuffle_bias``. The fold is compared EXACTLY with
the stored fold in ``data/results_sosym_r1/interactive`` on the fields in ``FIELDS``.
Runtime and memory are recorded, never compared.

Two passes, both of which must give 8 of 8:

* ``baseline`` on the parent commit, before the port. A mismatch here is drift that
  predates the port.
* ``post_port`` with ``quacq_variant = "submitted"`` (all four switches off). The
  effective variant read back from the fold must be ``submitted`` too.

The pre-port library has no ``quacq_variant`` parameter; the script passes it only when
the entry point accepts it, and records what it passed. Each pass is merged into
``data/results_sosym_r2/findc_port/gate.json`` under its name, with HEAD, the port
source, the dirty paths of the library, and the provenance of every expected file.
Exit status 0 only when the pass is 8 of 8.
"""
from __future__ import annotations

import argparse
import hashlib
import inspect
import json
import logging
import platform
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from conacq.atomic_io import write_json_atomic
from conacq.config import load_pipeline_config, parse_models
from conacq.eval import n_fold_cross_validation_interactive
from conacq.eval.folds import load_folds
from conacq.examples import ExampleIO

SCHEMA = 'acqmss.sosym_r2.quacq_reproduction_gate/1'
PORT_SOURCE = {'branch': 'feat/conmin-r1', 'range': 'fd84762..317f0dd',
               'sha': '317f0dd',
               'files': ['conacq/algorithms/quacq/findc.py',
                         'conacq/algorithms/quacq/quacq.py',
                         'conacq/algorithms/quacq/sat_utils.py',
                         'conacq/runners/quacq_runner.py']}
CONFIG_DIR = Path('data/results_sosym/configs')
EXPECTED_DIR = Path('data/results_sosym_r1/interactive')
DEFAULT_OUT = Path('data/results_sosym_r2/findc_port/gate.json')
LIBRARY_PATHS = ('conacq', 'apps/run_cv.py')
VARIANT = 'submitted'

# (KB name, strategy, mode, fold index). One fold per KB and mode with findc_calls > 0 in
# Round 1: the cheapest (example_first) or the most FindC calls under 10 min (example_only).
UNITS = (
    ('REAL-FM-7', '2cov', 'example_only', 0),
    ('REAL-FM-7', 'rs_1n', 'example_first', 1),
    ('fqa', 'rs_1n', 'example_only', 2),
    ('fqa', 'rs_1n', 'example_first', 1),
    ('arcade-game', 'rs_2n', 'example_only', 2),
    ('arcade-game', 'rs_3n', 'example_first', 2),
    ('REAL-FM-4', 'rs_3n', 'example_only', 0),
    ('REAL-FM-4', 'rs_3n', 'example_first', 1),
)
FIELDS = ('kb_constraints', 'ne_constraints', 'n_queries', 'convergence_reason',
          'accuracy', 'true_positives', 'true_negatives', 'false_positives',
          'false_negatives', 'consistency_checks', 'findc_calls')

logger = logging.getLogger('quacq_reproduction_gate')


def _git(*args: str) -> str:
    return subprocess.run(['git', *args], check=True, capture_output=True,
                          text=True).stdout.strip()


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def comparable(fold: Dict[str, Any]) -> Dict[str, Any]:
    """The compared fields of a serialized fold (stored file or fresh ``to_dict``)."""
    kb = fold['kb_constraints']
    ids = sorted(c['id'] if isinstance(c, dict) else c for c in kb)
    m, perf = fold['metrics'], fold['performance']
    return {
        'kb_constraints': ids,
        'ne_constraints': list(fold.get('ne_constraints', [])),
        'n_queries': fold.get('n_queries'),
        'convergence_reason': fold.get('convergence_reason'),
        'accuracy': fold['accuracy'],
        'true_positives': m['true_positives'],
        'true_negatives': m['true_negatives'],
        'false_positives': m['false_positives'],
        'false_negatives': m['false_negatives'],
        'consistency_checks': perf.get('consistency_checks'),
        'findc_calls': perf.get('findc_calls'),
    }


def mismatches(expected: Dict[str, Any], obtained: Dict[str, Any]) -> List[Dict[str, Any]]:
    return [{'field': f, 'expected': expected[f], 'obtained': obtained[f]}
            for f in FIELDS if expected[f] != obtained[f]]


def run_unit(kb: str, strategy: str, mode: str, fold_idx: int) -> Dict[str, Any]:
    cell = f'{kb}_{strategy}'
    config_path = CONFIG_DIR / f'interactive_{mode}_{cell}.toml'
    expected_path = EXPECTED_DIR / f'{cell}_cv_incremental_{mode}.json'
    config = load_pipeline_config(str(config_path))
    ev, general = config['evaluation'], config.get('general', {})
    inter = ev.get('interactive', {})
    if inter.get('query_mode') != mode:
        raise ValueError(f'{config_path}: query_mode {inter.get("query_mode")!r} != {mode!r}')
    (model,) = [m for m in parse_models(config) if m.name == cell]

    stored = [f for f in json.loads(expected_path.read_text())['folds']
              if f['fold_index'] == fold_idx]
    if len(stored) != 1:
        raise ValueError(f'{expected_path}: no unique fold {fold_idx}')
    expected = comparable(stored[0])
    if not expected['findc_calls']:
        raise ValueError(f'{cell} {mode} fold {fold_idx}: no FindC call in Round 1')

    examples = ExampleIO.load_json(model.examples)
    pos = [e.assignments for e in examples.positive]
    neg = [e.assignments for e in examples.negative]
    fold_data = load_folds(model.folds_path)

    kwargs: Dict[str, Any] = dict(
        positive_examples=pos, negative_examples=neg, n_folds=fold_data.n_folds,
        fm_path=model.oracle, bias_path=model.bias, seed=general.get('seed', 42),
        solver_name=ev.get('solver_name', 'glucose4'),
        max_queries=inter.get('max_queries', 1000), query_mode=mode,
        timeout_s=inter.get('timeout_s') or None,
        use_incremental=ev.get('solver_mode', 'incremental') == 'incremental',
        fold_data=fold_data, shuffle_bias=ev.get('shuffle_bias', False),
        fold_indices=[fold_idx])
    accepts_variant = 'quacq_variant' in inspect.signature(
        n_fold_cross_validation_interactive).parameters
    if accepts_variant:
        kwargs['quacq_variant'] = VARIANT

    got: List[Any] = []
    t0 = time.perf_counter()
    n_fold_cross_validation_interactive(**kwargs, on_fold=got.append)
    wall_s = time.perf_counter() - t0
    (fold,) = got
    fresh = fold.to_dict()
    obtained = comparable(fresh)
    diff = mismatches(expected, obtained)

    effective = fresh.get('quacq_variant')
    if accepts_variant and effective != VARIANT:
        diff.append({'field': 'quacq_variant', 'expected': VARIANT, 'obtained': effective})
    return {
        'unit': f'{cell} {mode} fold {fold_idx}',
        'kb': kb, 'strategy': strategy, 'mode': mode, 'fold_index': fold_idx,
        'config': str(config_path),
        'expected_file': str(expected_path),
        'variant_passed': VARIANT if accepts_variant else None,
        'effective_variant': effective,
        'max_queries': kwargs['max_queries'], 'timeout_s': kwargs['timeout_s'],
        'match': not diff,
        'mismatches': diff,
        'obtained': obtained,
        'wall_s': round(wall_s, 3),
        'runtime_ms': fresh['performance'].get('runtime_ms'),
        'r1_runtime_ms': stored[0]['performance'].get('runtime_ms'),
    }


def expected_provenance() -> Dict[str, Dict[str, str]]:
    out = {}
    for kb, strategy, mode, _ in UNITS:
        p = EXPECTED_DIR / f'{kb}_{strategy}_cv_incremental_{mode}.json'
        out[str(p)] = {'last_commit': _git('log', '-1', '--format=%H', '--', str(p)),
                       'sha256': _sha256(p)}
    return out


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    ap.add_argument('--pass', dest='pass_name', required=True,
                    choices=('baseline', 'post_port'))
    ap.add_argument('--out', type=Path, default=DEFAULT_OUT)
    args = ap.parse_args(argv)
    logging.basicConfig(level=logging.WARNING, format='%(levelname)s %(name)s: %(message)s')
    logger.setLevel(logging.INFO)

    head = _git('rev-parse', 'HEAD')
    dirty = [ln for ln in _git('status', '--porcelain', '--', *LIBRARY_PATHS).splitlines()
             if ln]
    started = datetime.now(timezone.utc).isoformat(timespec='seconds')

    results = []
    for unit in UNITS:
        logger.info('unit %s %s %s fold %d ...', *unit)
        r = run_unit(*unit)
        logger.info('  %s in %.1f s (R1 runtime %.1f s)%s',
                    'MATCH' if r['match'] else 'MISMATCH', r['wall_s'],
                    (r['r1_runtime_ms'] or 0) / 1000,
                    '' if r['match'] else f": {r['mismatches']}")
        results.append(r)

    n_ok = sum(r['match'] for r in results)
    record = {
        'head': head,
        'library_dirty_paths': dirty,
        'started_utc': started,
        'finished_utc': datetime.now(timezone.utc).isoformat(timespec='seconds'),
        'python': platform.python_version(),
        'cwd': str(Path.cwd()),
        'n_units': len(results), 'n_match': n_ok, 'passed': n_ok == len(UNITS),
        'total_wall_s': round(sum(r['wall_s'] for r in results), 3),
        'units': results,
    }
    gate = json.loads(args.out.read_text()) if args.out.exists() else {}
    gate.update({'schema': SCHEMA, 'port_source': PORT_SOURCE,
                 'fields_compared': list(FIELDS),
                 'not_compared': ['runtime', 'memory'],
                 'expected_files': expected_provenance()})
    gate.setdefault('passes', {})[args.pass_name] = record
    args.out.parent.mkdir(parents=True, exist_ok=True)
    write_json_atomic(args.out, gate)
    logger.info('%s pass: %d/%d units match -> %s', args.pass_name, n_ok, len(UNITS), args.out)
    return 0 if record['passed'] else 1


if __name__ == '__main__':
    sys.exit(main())
