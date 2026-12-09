"""Checks a side-experiment output against Round 1 and against the committed scores.

    PYTHONPATH=. python -m apps.sosym_r2.side_experiment_gate cabsc <new.json> \
        --cv-dir data/results_sosym_r2/r1_rescore/congen \
        --round1 data/results_sosym_r1/cabsc_condition/cabsc_condition.json
    ... order <new.json> --cv-dir <dir> [--round1 order_sensitivity.json]
    ... baselines <new.json> --round1 data/results_sosym_r1/baselines/baselines.json
    ... cabsc|order <new.json> --cv-dir <dir> --folds 18 --usable 15

``--round1`` is the reproduction gate. Every field must equal Round 1's except semantic
precision, which Round 1 computed with the old formula: the folds, |B'|, |A| and A's
membership, both equivalence verdicts, semantic recall, and P and R of the description
and clause tiers, for every order. The rule-learner rows must equal Round 1's exactly.

``--cv-dir`` checks the delivered KB's scores (``kb`` in the CABSC file, ``shipped`` in
the order file) against the committed ``evaluation``, three tiers, P and R exactly, on the
usable folds; and, for the order file, that every fold passed both replay checks.

Exit 1 with every difference printed; exit 0 when there is none.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from apps.sosym_r1.measure_mss_as_cabsc_condition import cell_of, fold_usable

TIERS = ('description', 'clause', 'semantic')
Key = Tuple[str, int]


def by_fold(rows: List[dict]) -> Dict[Key, dict]:
    return {(r['model'], r['fold']): r for r in rows}


def same_folds(new: Dict[Key, dict], old: Dict[Key, dict]) -> List[str]:
    """Every new fold is in Round 1, and every Round 1 fold of a measured cell is new."""
    cells = {m for m, _ in new}
    missing = sorted(k for k in old if k[0] in cells and k not in new)
    extra = sorted(k for k in new if k not in old)
    return ([f'{m} f{f}: in Round 1, not measured' for m, f in missing]
            + [f'{m} f{f}: measured, not in Round 1' for m, f in extra])


def pr_differs(new: dict, old: dict, where: str) -> List[str]:
    """P and R of description and clause, and semantic R; semantic P may differ."""
    out = []
    for tier in TIERS:
        pairs = (('P', 0), ('R', 1)) if tier != 'semantic' else (('R', 1),)
        for name, i in pairs:
            if new[tier][i] != old[tier][i]:
                out.append(f'{where} {tier} {name}: {new[tier][i]!r} != {old[tier][i]!r}')
    return out


def cabsc_vs_round1(new: Dict[Key, dict], old: Dict[Key, dict]) -> List[str]:
    out = same_folds(new, old)
    for key in sorted(set(new) & set(old)):
        n, o = new[key], old[key]
        where = f'{key[0]} f{key[1]}'
        for field in ('n_ne', 'n_train_pos', 'n_bias', 'n_kb', 'n_bprime', 'n_a',
                      'a_minus_bprime', 'bprime_minus_a', 'equivalent_to_kb'):
            if n[field] != o[field]:
                out.append(f'{where} {field}: {n[field]!r} != {o[field]!r}')
        for theory in ('kb', 'bprime'):
            out += pr_differs(n[theory], o[theory], f'{where} {theory}')
    return out


def order_vs_round1(new: Dict[Key, dict], old: Dict[Key, dict]) -> List[str]:
    out = same_folds(new, old)
    for key in sorted(set(new) & set(old)):
        n, o = new[key], old[key]
        where = f'{key[0]} f{key[1]}'
        for field in ('n_perms', 'n_bprime'):
            if n[field] != o[field]:
                out.append(f'{where} {field}: {n[field]!r} != {o[field]!r}')
        for p, (np_, op_) in enumerate(zip(n['perms'], o['perms'])):
            out += pr_differs(np_, op_, f'{where} order {p}')
        out += pr_differs(n['shipped'], o['shipped'], f'{where} shipped')
    return out


def committed_evaluations(cv_dir: Path) -> Dict[Key, dict]:
    out: Dict[Key, dict] = {}
    for cv in sorted(cv_dir.glob('*_cv_incremental.json')):
        for fold in json.loads(cv.read_text())['folds']:
            key = (cell_of(cv), fold['fold_index'])
            if key in out:
                raise SystemExit(f'{key[0]} f{key[1]}: twice in {cv_dir}')
            out[key] = fold
    return out


def against_committed(new: Dict[Key, dict], theory: str, cv_dir: Path,
                      n_folds: Optional[int], n_usable: Optional[int]) -> List[str]:
    committed = committed_evaluations(cv_dir)
    out = []
    for key, row in sorted(new.items()):
        where = f'{key[0]} f{key[1]}'
        fold = committed.get(key)
        if fold is None:
            out.append(f'{where}: no committed fold in {cv_dir}')
            continue
        if row['usable'] != fold_usable(fold):
            out.append(f'{where} usable: {row["usable"]!r} != {fold_usable(fold)!r}')
            continue
        if not row['usable']:
            continue
        for tier in TIERS:
            m = fold['evaluation'][tier]['metrics']
            got = tuple(row[theory][tier])
            if got != (m['precision'], m['recall']):
                out.append(f'{where} {theory} {tier} (P, R): {got!r} != '
                           f'{(m["precision"], m["recall"])!r} committed')
    if n_folds is not None and len(new) != n_folds:
        out.append(f'folds: {len(new)}, expected {n_folds}')
    usable = sum(1 for r in new.values() if r['usable'])
    if n_usable is not None and usable != n_usable:
        out.append(f'usable folds: {usable}, expected {n_usable}')
    return out


def replay_checks(new: Dict[Key, dict]) -> List[str]:
    return [f'{m} f{f}: {check} failed' for (m, f), r in sorted(new.items())
            for check in ('ne_match', 'replay_matches_kb') if not r[check]]


def baselines_vs_round1(new: dict, old: dict) -> List[str]:
    if new['rows'] == old['rows']:
        return []
    out = [f'rows: {len(new["rows"])} measured, {len(old["rows"])} in Round 1']
    for i, (n, o) in enumerate(zip(new['rows'], old['rows'])):
        if n != o:
            out.append(f'row {i}: {json.dumps(n, sort_keys=True)}\n'
                       f'   Round 1: {json.dumps(o, sort_keys=True)}')
    return out


def run(kind: str, new_path: Path, round1: Optional[Path], cv_dir: Optional[Path],
        n_folds: Optional[int] = None, n_usable: Optional[int] = None) -> List[str]:
    new_doc = json.loads(new_path.read_text())
    if kind == 'baselines':
        if round1 is None:
            raise SystemExit('baselines needs --round1')
        return baselines_vs_round1(new_doc, json.loads(round1.read_text()))
    if round1 is None and cv_dir is None:
        raise SystemExit(f'{kind} needs --round1, --cv-dir or both')
    new = by_fold(new_doc['folds'])
    out: List[str] = [] if new else ['no folds in the file']
    if round1 is not None:
        old = by_fold(json.loads(round1.read_text())['folds'])
        out += (cabsc_vs_round1 if kind == 'cabsc' else order_vs_round1)(new, old)
    if cv_dir is not None:
        out += against_committed(new, 'kb' if kind == 'cabsc' else 'shipped', cv_dir,
                                 n_folds, n_usable)
    if kind == 'order':
        out += replay_checks(new)
    return out


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=(__doc__ or '').split('\n\n')[0])
    ap.add_argument('kind', choices=('cabsc', 'order', 'baselines'))
    ap.add_argument('new', type=Path)
    ap.add_argument('--round1', type=Path)
    ap.add_argument('--cv-dir', type=Path)
    ap.add_argument('--folds', type=int, help='expected number of folds')
    ap.add_argument('--usable', type=int, help='expected number of usable folds')
    args = ap.parse_args(argv)
    if (args.folds is not None or args.usable is not None) and args.cv_dir is None:
        ap.error('--folds and --usable are checked only with --cv-dir')
    differences = run(args.kind, args.new, args.round1, args.cv_dir, args.folds, args.usable)
    for line in differences:
        print(line)
    print(f'{args.kind} {args.new}: '
          f'{"PASS" if not differences else f"FAIL, {len(differences)} difference(s)"}')
    return 1 if differences else 0


if __name__ == '__main__':
    sys.exit(main())
