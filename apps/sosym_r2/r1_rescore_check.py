#!/usr/bin/env python3
"""Check the Round 1 re-score against the committed feat/conmin-r1 diagnostics.

    PYTHONPATH=. python -m apps.sosym_r2.r1_rescore_check [--ungated-tree DIR]

The re-score (``data/results_sosym_r2/r1_rescore``) is a copy of the 84 Round 1 CV
files, re-scored in place by ``run_compare`` under standard semantic precision and the
root-consistency gate. Nothing was re-learned. This script asserts five things, each of
which can fail:

* A1  On every usable fold, semantic recall and the description and clause P/R/F1
      equal the stored Round 1 values exactly, and nothing outside ``evaluation``
      moved (accuracy included).
* A2  Every printed semantic cell (168) equals the ``bg_root`` row of
      ``expected/sosym_r1_precision_check.csv`` within 5e-5 (the CSV is rounded to
      4 dp), including ``n_std_defined`` and ``n_unsat``; the printed fragment cell
      equals ``corrected_3dp`` with its UNSAT note. Per fold, P_std equals
      ``expected/consistency_check.csv`` within 1e-12.
* A3  The unusable folds are exactly the SoSyM-R1 rows of ``consistency_check.csv``
      with ``consistent_with_root = 0``.
* A4  The ConGen F1_std range and the significance figures of Addendum 2.
      The same figures WITHOUT the gate (the unusable folds scored anyway) are
      reported beside them and checked against Addendum 1.
* A5  ``data/results_sosym_r1`` has no change, and the submitted tables still
      re-derive from it.

Expected values are the files under ``expected/``, copied verbatim from
feat/conmin-r1 7a827e6 (``expected/SOURCE.txt``). Neither side is adjusted: a
mismatch is reported with the cell, the expected and the obtained value.
Writes ``rescore_check.csv`` (one row per compared item) and ``rescore_check.md``.
"""
from __future__ import annotations

import argparse
import csv
import json
import shutil
import statistics
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
R1 = REPO / 'data' / 'results_sosym_r1'
RESCORE = REPO / 'data' / 'results_sosym_r2' / 'r1_rescore'
EXPECTED = RESCORE / 'expected'
sys.path.insert(0, str(REPO / 'apps' / 'sosym_r1'))

KB_ORDER = ['REAL-FM-7', 'fqa', 'arcade-game', 'REAL-FM-4', 'busybox-1.18.0']
LABEL = {'RS($n$)': 'rs_1n', 'RS($2n$)': 'rs_2n', 'RS($3n$)': 'rs_3n',
         'RS($m$)': 'rs_m', '2-COV': '2cov', 'FF': 'ff'}
METHOD_LABEL = {r'\textsc{ConGen}': 'congen', 'example-only': 'example_only',
                'example-first': 'example_first'}
COMPARISON_COLUMN = {'F1': 4, 'P': 5, 'R': 6}   # tab_comparison_strategies body columns
TOL_CELL, TOL_FOLD = 5e-5, 1e-12

# Addendum 2 (gate applied) and Addendum 1 (all folds scored) of
# expected/sosym_r1_precision_check.md: claim -> (n, wins, median to 3 dp).
# Claim ids are significance_tests.py's: 1a = (i), 1b = (ii), 5 = (iii), 3 = (iv).
GATED = {'1a': (26, 26, 0.777), '1b': (26, 23, 0.352), '5': (28, 28, 0.188),
         '3': (26, 26, 0.311), '2': (3, None, None)}
GATED_P_1B, GATED_RANGE = (9.8e-7, 2), (0.552, 0.951)   # p, significant figures
UNGATED = {'1a': (28, 28, 0.767), '1b': (28, 24, 0.263), '5': (28, 28, 0.188),
           '3': (28, 28, 0.311), '2': (5, 1, -0.104)}
UNGATED_P_1B, UNGATED_RANGE = (3.33e-6, 3), (0.492, 0.951)
GATED_1B_LOSSES = ['arcade-game_rs_1n', 'arcade-game_rs_2n', 'arcade-game_rs_3n']


def cv_path(tree: Path, stem: str, samp: str, method: str) -> Path:
    if method == 'congen':
        return tree / 'congen' / f'{stem}_{samp}_cv_incremental.json'
    return tree / 'interactive' / f'{stem}_{samp}_cv_incremental_{method}.json'


def usable(fold: dict) -> bool:
    return (fold.get('evaluation') or {}).get('usable') is not False


def metrics(fold: dict, tier: str) -> dict | None:
    block = (fold.get('evaluation') or {}).get(tier)
    return block.get('metrics') if block else None


def units():
    for stem in KB_ORDER:
        for samp in LABEL.values():
            for method in ('congen', 'example_only', 'example_first'):
                path = cv_path(RESCORE, stem, samp, method)
                if path.exists():
                    yield stem, samp, method, path


class Report:
    def __init__(self) -> None:
        self.rows: list[dict] = []

    def add(self, check: str, item: str, expected, obtained, ok: bool) -> None:
        self.rows.append({'check': check, 'item': item, 'expected': expected,
                          'obtained': obtained, 'ok': ok})

    def failed(self, check: str) -> list[dict]:
        return [r for r in self.rows if r['check'] == check and not r['ok']]

    def count(self, check: str) -> int:
        return sum(1 for r in self.rows if r['check'] == check)


# ----------------------------------------------------------------------------- A1
def check_a1(rep: Report) -> dict:
    n_usable = n_unusable = 0
    commits, formulas = set(), set()
    for stem, samp, method, path in units():
        old = json.loads(cv_path(R1, stem, samp, method).read_text())
        new = json.loads(path.read_text())
        for key in set(old) | set(new):
            if key not in ('folds', 'summary', 'intersected_kb'):
                if old.get(key) != new.get(key):
                    rep.add('A1', f'{path.name} {key}', old.get(key), new.get(key), False)
        for fo, fn in zip(old['folds'], new['folds'], strict=True):
            where = f'{path.name} fold {fn["fold_index"]}'
            rest_old = {k: v for k, v in fo.items() if k != 'evaluation'}
            rest_new = {k: v for k, v in fn.items() if k != 'evaluation'}
            if rest_old != rest_new:
                rep.add('A1', f'{where} non-evaluation keys', 'unchanged', 'changed', False)
            if not usable(fn):
                n_unusable += 1
                continue
            n_usable += 1
            sem = fn['evaluation']['semantic']
            commits.add(sem.get('scorer_commit'))
            formulas.add(sem.get('precision_formula'))
            pairs = [('semantic', 'recall')] + [(t, k) for t in ('description', 'clause')
                                                for k in ('precision', 'recall', 'f1_score')]
            for tier, key in pairs:
                a, b = metrics(fo, tier)[key], metrics(fn, tier)[key]
                rep.add('A1', f'{where} {tier}.{key}', a, b, a == b)
    return {'usable': n_usable, 'unusable': n_unusable,
            'scorer_commits': sorted(map(str, commits)), 'formulas': sorted(map(str, formulas))}


# ----------------------------------------------------------------------------- A2
def cell_values(path: Path) -> dict:
    folds = json.loads(path.read_text())['folds']
    ok = [f for f in folds if usable(f)]
    sem = [metrics(f, 'semantic') for f in ok]
    ps = [m['precision'] for m in sem if m['precision'] is not None]
    return {'P': statistics.mean(ps) if ps else None,
            'R': statistics.mean(m['recall'] for m in sem) if sem else None,
            'F1': statistics.mean(m['f1_score'] for m in sem) if sem else None,
            'n_def': f'{len(ps)}/{len(folds)}', 'n_unsat': len(folds) - len(ok)}


def _num(text: str) -> float | None:
    return float(text) if text not in ('', '—') else None


def _close(want: float | None, got: float | None, tol: float) -> bool:
    if want is None or got is None:
        return want is None and got is None
    return abs(want - got) <= tol


def printed(expected: float | None, note: str) -> str:
    cell = '--' if expected is None else f'{expected:.3f}'
    return f'{cell} {note}' if note else cell


def fragment_cells() -> dict:
    """(table, stem, method, samp, quantity) -> printed text, bold stripped."""
    from audit_tables import parse_tex as P
    out = {}
    tables = RESCORE / 'tables' / 'paper'
    stem = None
    for row in P.body_rows(tables / 'tab_comparison_strategies.tex', 2):
        if row[0].startswith(r'\multirow'):
            stem = KB_ORDER[int(row[0].split('KB_')[1][0]) - 1]
        samp = LABEL[row[1]]
        for q, col in COMPARISON_COLUMN.items():
            if col < len(row):
                out[('tab_comparison_strategies', stem, 'congen', samp, q)] = \
                    P.unwrap(row[col])[0]
    samp = None
    for row in P.body_rows(tables / 'tab_iterative_semantic.tex', 2):
        if row[0].startswith(r'\multirow'):
            samp = LABEL[row[0].rsplit('{', 1)[1].rstrip('}')]
        method = METHOD_LABEL[row[1]]
        for i, st in enumerate(KB_ORDER):
            out[('tab_iterative_semantic', st, method, samp, 'F1')] = \
                P.unwrap(row[2 + 2 * i])[0]
    return out


def check_a2(rep: Report) -> dict:
    frags = fragment_cells()
    cache: dict = {}
    with open(EXPECTED / 'sosym_r1_precision_check.csv') as f:
        rows = [r for r in csv.DictReader(f) if r['contract'] == 'bg_root']
    for r in rows:
        key = (r['kb'], r['setting'], r['method'])
        if key not in cache:
            cache[key] = cell_values(cv_path(RESCORE, r['kb'], r['setting'], r['method']))
        got = cache[key]
        where = f"{r['table']} {r['kb']} {r['method']} {r['setting']} {r['quantity']}"
        for col, val in (('P_std', 'P'), ('R', 'R'), ('F1_std', 'F1')):
            want = _num(r[col])
            rep.add('A2', f'{where} {col}', want, got[val], _close(want, got[val], TOL_CELL))
        rep.add('A2', f'{where} n_std_defined', r['n_std_defined'], got['n_def'],
                r['n_std_defined'] == got['n_def'])
        rep.add('A2', f'{where} n_unsat', int(r['n_unsat']), got['n_unsat'],
                int(r['n_unsat']) == got['n_unsat'])
        want_text = printed(_num(r['corrected_3dp']), r['note'])
        got_text = frags.get((r['table'], r['kb'], r['method'], r['setting'], r['quantity']))
        rep.add('A2', f'{where} printed', want_text, got_text, want_text == got_text)

    n_fold = 0
    with open(EXPECTED / 'consistency_check.csv') as f:
        diag = [r for r in csv.DictReader(f) if r['paper'] == 'SoSyM-R1']
    for r in diag:
        if r['consistent_with_root'] != '1':
            continue
        fold = json.loads(cv_path(RESCORE, r['kb'], r['example_set'], r['condition'])
                          .read_text())['folds'][int(r['fold'])]
        want, got = _num(r['P_std']), metrics(fold, 'semantic')['precision']
        n_fold += 1
        rep.add('A2', f"fold P_std {r['kb']} {r['condition']} {r['example_set']} "
                      f"fold {r['fold']}", want, got, _close(want, got, TOL_FOLD))
    empty = sorted(f"{k[0]} {k[1]} {k[2]}" for k, v in cache.items()
                   if v['P'] is None and v['n_unsat'] == 0)
    return {'cells': len(rows), 'folds': n_fold, 'all_empty_cells': empty}


# ----------------------------------------------------------------------------- A3
def unusable_set(tree: Path) -> set:
    found = set()
    for stem, samp, method, path in units():
        for fold in json.loads((tree / path.relative_to(RESCORE)).read_text())['folds']:
            if not usable(fold):
                found.add((stem, method, samp, fold['fold_index']))
    return found


def check_a3(rep: Report) -> dict:
    with open(EXPECTED / 'consistency_check.csv') as f:
        want = {(r['kb'], r['condition'], r['example_set'], int(r['fold']))
                for r in csv.DictReader(f)
                if r['paper'] == 'SoSyM-R1' and r['consistent_with_root'] == '0'}
    got = unusable_set(RESCORE)
    rep.add('A3', 'unusable folds', sorted(want), sorted(got), want == got)
    return {'unusable': sorted(got)}


# ----------------------------------------------------------------------------- A4
def score_ungated(dest: Path) -> int:
    """Copy the re-scored tree and score its unusable folds anyway, gate bypassed."""
    from apps.run_compare import compare_entry, get_strategies
    from conacq.bias import BiasIO
    from conacq.eval.kb_comparator import KBComparator
    from conacq.oracle.ground_truth import GroundTruthData
    strategies, n = get_strategies('all'), 0
    for sub in ('congen', 'interactive'):
        shutil.copytree(RESCORE / sub, dest / sub, dirs_exist_ok=True)
    comparators: dict = {}
    for stem, samp, method, path in units():
        target = dest / path.relative_to(RESCORE)
        data = json.loads(target.read_text())
        for fold in data['folds']:
            if usable(fold):
                continue
            if stem not in comparators:
                bias = BiasIO.load_from_json(REPO / 'data' / 'bias' / f'{stem}-bias.json')
                oracle = GroundTruthData.from_uvl(REPO / 'data' / 'fms' / f'{stem}.uvl')
                comparators[stem] = (KBComparator(oracle, bias), bias)
            comparator, bias = comparators[stem]
            fold['evaluation'] = compare_entry(fold, comparator, bias, strategies)
            n += 1
        target.write_text(json.dumps(data))
    return n


def congen_range(tree: Path) -> tuple[float, float]:
    vals = []
    for stem, samp, method, path in units():
        if method == 'congen':
            v = cell_values(tree / path.relative_to(RESCORE))['F1']
            if v is not None:
                vals.append(v)
    return min(vals), max(vals)


def check_significance(rep: Report, label: str, tree: Path, want: dict,
                       want_p: tuple, want_range: tuple) -> dict:
    from significance_tests import compute
    sig = {r['name'].split()[0]: r for r in compute(tree)}
    for claim, (n, wins, med) in want.items():
        r = sig[claim]
        rep.add(label, f'claim {claim} n', n, r['n'], r['n'] == n)
        if wins is not None:
            rep.add(label, f'claim {claim} wins', wins, r['wins'], r['wins'] == wins)
            rep.add(label, f'claim {claim} median (3 dp)', med, round(r['median'], 3),
                    round(r['median'], 3) == med)
    (p_want, digits), p = want_p, float(f"{sig['1b']['p']:.{want_p[1]}g}")
    rep.add(label, f'claim 1b p ({digits} significant figures)', p_want, p, p == p_want)
    lo, hi = congen_range(tree)
    rep.add(label, 'ConGen F1_std range over defined cells', want_range,
            (round(lo, 3), round(hi, 3)), (round(lo, 3), round(hi, 3)) == want_range)
    return sig


def check_a4(rep: Report, ungated_dir: Path) -> dict:
    gated = check_significance(rep, 'A4', RESCORE, GATED, GATED_P_1B, GATED_RANGE)
    rep.add('A4', 'claim 1b losses', GATED_1B_LOSSES, gated['1b']['losses'],
            gated['1b']['losses'] == GATED_1B_LOSSES)
    n = score_ungated(ungated_dir)
    rep.add('A4-ungated', 'unusable folds scored anyway', 8, n, n == 8)
    with open(EXPECTED / 'consistency_check.csv') as f:
        diag = [r for r in csv.DictReader(f)
                if r['paper'] == 'SoSyM-R1' and r['consistent_with_root'] == '0']
    for r in diag:
        fold = json.loads(cv_path(ungated_dir, r['kb'], r['example_set'], r['condition'])
                          .read_text())['folds'][int(r['fold'])]
        want, got = _num(r['P_std']), metrics(fold, 'semantic')['precision']
        rep.add('A4-ungated', f"fold P_std {r['kb']} {r['example_set']} fold {r['fold']}",
                want, got, _close(want, got, TOL_FOLD))
    ungated = check_significance(rep, 'A4-ungated', ungated_dir, UNGATED,
                                 UNGATED_P_1B, UNGATED_RANGE)
    return {'gated': gated, 'ungated': ungated}


# ----------------------------------------------------------------------------- A5
def check_a5(rep: Report) -> None:
    status = subprocess.run(['git', 'status', '--porcelain', '--', 'data/results_sosym_r1'],
                            cwd=REPO, capture_output=True, text=True, check=True).stdout
    rep.add('A5', 'git status --porcelain -- data/results_sosym_r1', '', status.strip(),
            status.strip() == '')
    proc = subprocess.run([sys.executable, 'apps/sosym_r1/check_paper_tables.py'],
                          cwd=REPO, capture_output=True, text=True)
    summary = next((ln.strip() for ln in proc.stdout.splitlines() if 'cells checked' in ln),
                   proc.stderr.strip()[-200:])
    rep.add('A5', 'check_paper_tables.py, default tree', '0 mismatched, exit 0',
            f'{summary}, exit {proc.returncode}', proc.returncode == 0)


# ----------------------------------------------------------------------------- output
def write(rep: Report, facts: dict) -> int:
    with open(RESCORE / 'rescore_check.csv', 'w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=['check', 'item', 'expected', 'obtained', 'ok'])
        w.writeheader()
        w.writerows(rep.rows)
    sig_line = lambda s, c: (f"n {s[c]['n']}, {s[c]['wins']}/{s[c]['n']}, "
                             f"median {s[c]['median']:.3f}, p {s[c]['p']:.2e}")
    g, u = facts['A4']['gated'], facts['A4']['ungated']
    lines = ['# Round 1 re-score: check against the feat/conmin-r1 diagnostics', '',
             'Generated by `apps/sosym_r2/r1_rescore_check.py`. Expected values: '
             '`expected/` (feat/conmin-r1 7a827e6). One row per compared item in '
             '`rescore_check.csv`.', '',
             '| check | items | failed |', '|---|---:|---:|']
    for c in ('A1', 'A2', 'A3', 'A4', 'A4-ungated', 'A5'):
        lines.append(f'| {c} | {rep.count(c)} | {len(rep.failed(c))} |')
    a1, a2 = facts['A1'], facts['A2']
    lines += ['', '## Facts', '',
              f"- A1: {a1['usable']} usable folds compared, {a1['unusable']} unusable; "
              f"semantic blocks carry precision_formula {a1['formulas']} and "
              f"scorer_commit {a1['scorer_commits']}.",
              f"- A2: {a2['cells']} printed cells and {a2['folds']} usable folds compared. "
              f"Cells with an empty KB in every fold (P undefined, F1 0): "
              f"{', '.join(a2['all_empty_cells'])}.",
              f"- A3: unusable folds {facts['A3']['unusable']}.",
              '- A4 with the gate: '
              + '; '.join(f"({k}) {sig_line(g, c)}" for k, c in
                          (('i', '1a'), ('ii', '1b'), ('iii', '5'), ('iv', '3'))),
              f"  ConGen F1_std range {congen_range(RESCORE)[0]:.3f}-"
              f"{congen_range(RESCORE)[1]:.3f}. (ii) losses: {g['1b']['losses']}.",
              '- A4 without the gate (unusable folds scored anyway): '
              + '; '.join(f"({k}) {sig_line(u, c)}" for k, c in
                          (('i', '1a'), ('ii', '1b'), ('iii', '5'), ('iv', '3'))),
              f"  (ii) losses: {u['1b']['losses']}."]
    failed = [r for r in rep.rows if not r['ok']]
    lines += ['', '## Mismatches', '']
    lines += [f"- {r['check']} {r['item']}: expected {r['expected']!r}, obtained "
              f"{r['obtained']!r}" for r in failed] or ['None.']
    (RESCORE / 'rescore_check.md').write_text('\n'.join(lines) + '\n')
    print('\n'.join(lines))
    return 1 if failed else 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--ungated-tree', type=Path,
                    help='keep the gate-bypassed copy here (default: a temporary '
                         'directory, removed afterwards)')
    args = ap.parse_args()
    rep, facts = Report(), {}
    facts['A1'] = check_a1(rep)
    facts['A2'] = check_a2(rep)
    facts['A3'] = check_a3(rep)
    with tempfile.TemporaryDirectory() as tmp:
        ungated = args.ungated_tree or Path(tmp)
        facts['A4'] = check_a4(rep, ungated)
    check_a5(rep)
    return write(rep, facts)


if __name__ == '__main__':
    sys.exit(main())
