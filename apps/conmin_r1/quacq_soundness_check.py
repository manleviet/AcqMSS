"""Soundness of every persisted QuAcq theory: each learned bias constraint must be entailed by
Cτ ∪ root (an over-strong constraint is a learner defect, whatever the scores say). Checked on
the final constraint names (Reduce only removes constraints implied by the kept ones, so an
unsound removed one implies an unsound kept one).

Sources: submitted (``kbs/<kb>/<es>_fold<f>.json``, QuAcq and QuAcq-active records), v1
(``quacq_fixed_v1/``), v2 (``quacq_fixed/``). Writes ``quacq_fixed/soundness_check.json``.

usage: python -m apps.conmin_r1.quacq_soundness_check
"""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Dict, Iterator, List, Tuple

from pysat.solvers import Solver

import conacq.eval.conmin_cv_evaluator as ev

from . import KB_DIR, R1_DIR, SOLVER, bias_path, fm_path

SOURCES = {'v1': R1_DIR / 'quacq_fixed_v1', 'v2': R1_DIR / 'quacq_fixed',
           'v2y': R1_DIR / 'quacq_fixed_v2y'}
OUT = R1_DIR / 'quacq_fixed' / 'soundness_check.json'


@lru_cache(maxsize=None)
def _kb(kb: str):
    gt = ev.GroundTruthData.from_uvl(Path(fm_path(kb)))
    oracle = ev.FMOracle(fm_path(kb), solver_name=SOLVER, use_incremental=True)
    try:
        root = [list(c) for c in oracle.oracle_data.get_root_clauses()]
    finally:
        oracle.cleanup()
    bias = {c['id']: c['clauses'] for c in json.loads(Path(bias_path(kb)).read_text())['constraints']}
    return [list(c) for c in gt.clauses] + root, bias


@lru_cache(maxsize=None)
def _entailed(kb: str, name: str) -> bool:
    premise, bias = _kb(kb)
    with Solver(name=SOLVER, bootstrap_with=premise) as s:
        return all(not s.solve(assumptions=[-lit for lit in cl]) for cl in bias[name])


def theories() -> Iterator[Tuple[str, str, str, str, List[str]]]:
    """(source, condition, kb, where, names) for every persisted QuAcq theory."""
    for path in sorted(KB_DIR.glob('*/*_fold*.json')):
        for r in json.loads(path.read_text()):
            if r['condition'] in ('QuAcq', 'QuAcq-active'):
                yield 'submitted', r['condition'], r['kb'], path.name, r['names']
    for source, root in SOURCES.items():
        for path in sorted(root.glob('*/*_QuAcq.json')):
            yield source, 'QuAcq', path.parent.name, path.name, json.loads(path.read_text())['learn']['names']
        for path in sorted(root.glob('*/active_learn.json')):
            yield source, 'QuAcq-active', path.parent.name, path.name, json.loads(path.read_text())['names']


def check() -> Dict[str, dict]:
    out: Dict[str, dict] = {}
    for source, cond, kb, where, names in theories():
        cell = out.setdefault(f'{source}/{cond}/{kb}', {'theories': 0, 'unsound': []})
        cell['theories'] += 1
        cell['unsound'] += [f'{where}:{n}' for n in names if not _entailed(kb, n)]
    return out


def main():
    res = check()
    OUT.write_text(json.dumps(res, indent=1))
    for key, cell in res.items():
        print(f"{key}: {cell['theories']} theories, unsound {len(cell['unsound'])}"
              + (f" {cell['unsound'][:4]}" if cell['unsound'] else ''))


if __name__ == '__main__':
    main()
