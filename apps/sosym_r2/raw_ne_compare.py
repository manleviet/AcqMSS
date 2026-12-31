"""ConGen with raw negatives (no oracle call) against its other runs, over all combinations.

    .venv/bin/python -m apps.sosym_r2.raw_ne_compare --kbs decisional   # print, some KBs
    .venv/bin/python -m apps.sosym_r2.raw_ne_compare --write            # summary.csv/.md, folds.csv

Reads committed results only: ``raw_ne/congen`` for the raw run and the files of the paper
tables (``SevenKBTree``) for the run with minimized negatives and for QuAcq v2y. Quality is
the mean over the usable folds of each run; a combination whose raw and minimized runs
disagree on which folds are usable is named. ``--write`` refuses while a planned
combination has no scored result, so an incomplete summary cannot be written.

Equivalence compares the DELIVERED theories (learned bias constraints, retained negated
examples, root axiom), as exact equivalence does; the semantic tier scores the learned bias
constraints alone. The Wilcoxon tests are a robustness check outside the Holm family.
"""
from __future__ import annotations

import argparse
import csv
import io
import statistics as st
import sys
import tomllib
from functools import lru_cache
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))

from apps.run_compare import _bias_clauses  # noqa: E402
from apps.sosym_r1.paper_tables.read_results import _folds, _load, usable  # noqa: E402
from apps.sosym_r1.significance_tests import signed_rank_test  # noqa: E402
from apps.sosym_r2.paper_tables.tree import DONE, NOT_RUN, SevenKBTree  # noqa: E402
from apps.sosym_r2.paper_tables.vocabulary import KB_STEMS, SAMPLING_STEMS, is_not_run  # noqa: E402
from apps.sosym_r2.raw_ne_sweep import oracle_free  # noqa: E402
from conacq.bias import BiasIO  # noqa: E402
from conacq.eval.semantic_equivalence import SemanticEquivalenceChecker  # noqa: E402

RAW = REPO / 'data' / 'results_sosym_r2' / 'raw_ne'
MODES = {'eo': 'example_only', 'ef': 'example_first'}
LABEL = {stem: f'KB{i}' for i, stem in enumerate(KB_STEMS, 1)}
QUALITY = ('precision', 'recall', 'f1_score')


@lru_cache(maxsize=1)
def load_bias(stem: str):
    config = tomllib.loads((RAW / 'configs' / 'score' / stem / 'score_congen.toml').read_text())
    paths = {m['bias'] for m in config['models']}
    if len(paths) != 1:
        raise ValueError(f'{stem}: expected one bias file, found {sorted(paths)}')
    return BiasIO.load_from_json(str(REPO / paths.pop()))


def delivered(fold: dict, bias) -> list[list[int]]:
    return (_bias_clauses(fold, bias) + [list(c) for c in fold['ne_clauses']]
            + [list(c) for c in fold['bg_clauses']])


def equivalent(raw: dict, reduced: dict, bias) -> bool:
    return SemanticEquivalenceChecker(
        delivered(raw, bias), delivered(reduced, bias)).check_equivalence().is_equivalent


def fold_row(stem: str, samp: str, raw: dict, reduced: dict) -> dict:
    for key in ('fold_index', 'train_size', 'test_size'):
        if raw[key] != reduced[key]:
            raise ValueError(f'{stem} {samp}: raw and minimized folds differ in {key}')
    # A merged file does not record neg_mode; the counters tell a raw run from the other.
    if wrong := oracle_free({'fold': raw, 'neg_mode': 'raw'}):
        raise ValueError(f"{stem} {samp}: not a run with raw negatives, {'; '.join(wrong)}")
    both = usable(raw) and usable(reduced)
    return {
        'kb': LABEL[stem], 'model': stem, 'sampling': samp, 'fold': raw['fold_index'],
        'usable_raw': usable(raw), 'usable_reduced': usable(reduced),
        # Two theories that contradict the root are equivalent without saying anything.
        'equivalent': equivalent(raw, reduced, load_bias(stem)) if both else None,
        'same_accuracy': raw['accuracy'] == reduced['accuracy'] if both else None,
        'kb_raw': len(raw['kb_constraints']), 'kb_reduced': len(reduced['kb_constraints']),
        'ne_raw': len(raw['ne_constraints']), 'ne_reduced': len(reduced['ne_constraints']),
    }


def combination_row(tree: SevenKBTree, stem: str, samp: str, raw: list, reduced: list) -> dict:
    row = {'kb': LABEL[stem], 'model': stem, 'sampling': samp}
    for name, folds in (('raw', raw), ('reduced', reduced)):
        row[f'usable_{name}'] = sum(map(usable, folds))
        for key in QUALITY:
            row[f'{key[:2]}_{name}'.replace('pr_', 'p_').replace('re_', 'r_')] = (
                tree.semantic(folds, key))
        row[f'acc_{name}'] = tree.accuracy(folds)[0]
        row[f'kb_{name}'] = tree.kb_size(folds)
    for key, mode in MODES.items():
        if tree.iterative_status(stem, samp, mode) != DONE:
            raise ValueError(f'{stem} {samp} {mode}: not finished')
        row[f'f1_{key}'] = tree.tier_f1(tree.iterative_folds(stem, samp, mode), 'semantic')
    return row


def collect(kbs, tree: SevenKBTree | None = None,
            root: Path = RAW) -> tuple[list[dict], list[dict], list[str]]:
    """(combinations, folds, combinations with no scored raw result)."""
    tree = tree or SevenKBTree()
    rows, folds, missing = [], [], []
    for stem in kbs:
        for samp in SAMPLING_STEMS:
            if tree.congen_status(stem, samp) == NOT_RUN:
                continue  # named by report() through not_run()
            reduced = tree.congen_folds(stem, samp)
            raw = _folds(_load(root / 'congen' / f'{stem}_{samp}_cv_incremental.json'))
            if not tree._complete(raw):
                missing.append(f'{LABEL[stem]} {samp}')
                continue
            rows.append(combination_row(tree, stem, samp, raw, reduced))
            folds += [fold_row(stem, samp, a, b) for a, b in zip(raw, reduced, strict=True)]
    return rows, folds, missing


def not_run(kbs) -> list[str]:
    return [f'{LABEL[stem]} {samp}' for stem in kbs for samp in SAMPLING_STEMS
            if is_not_run(stem, samp)]


def paired(rows: list[dict], other: str) -> dict:
    """Raw F1 minus ``other`` over the combinations where both have a usable fold."""
    pairs = [(f"{r['kb']} {r['sampling']}", r['f1_raw'] - r[other]) for r in rows
             if r['f1_raw'] is not None and r[other] is not None]
    diff = [d for _, d in pairs]
    w, p, n_test = signed_rank_test(diff)
    return {'n': len(diff), 'higher': sum(d > 0 for d in diff),
            'median': st.median(diff) if diff else None, 'w': w, 'p': p, 'n_test': n_test,
            'not_higher': [(name, d) for name, d in pairs if d <= 0]}


def growth(folds: list[dict]) -> dict:
    """Raw theory size over the minimized one, on usable folds that retain a minimized
    negative example. Size counts learned constraints and retained negated examples."""
    kept = [f for f in folds if f['equivalent'] is not None and f['ne_reduced']]
    sizes = [(f['kb_raw'] + f['ne_raw'], f['kb_reduced'] + f['ne_reduced']) for f in kept]
    return {'folds': kept, 'extra': [a - b for a, b in sizes], 'ratio': [a / b for a, b in sizes]}


def num(x, digits: int = 3) -> str:
    return '--' if x is None else f'{x:.{digits}f}'


def table(rows: list[dict]) -> list[str]:
    head = ['KB', 'sampling', 'usable raw/red', 'P raw', 'P red', 'R raw', 'R red', 'F1 raw',
            'F1 red', 'F1 ex-only', 'F1 ex-first', 'acc raw', 'acc red', 'KB raw', 'KB red']
    keys = ['p_raw', 'p_reduced', 'r_raw', 'r_reduced', 'f1_raw', 'f1_reduced', 'f1_eo',
            'f1_ef', 'acc_raw', 'acc_reduced']
    out = ['| ' + ' | '.join(head) + ' |', '|' + '---|' * len(head)]
    for r in rows:
        cells = [r['kb'], r['sampling'], f"{r['usable_raw']}/{r['usable_reduced']}",
                 *(num(r[k]) for k in keys), num(r['kb_raw'], 1), num(r['kb_reduced'], 1)]
        out.append('| ' + ' | '.join(cells) + ' |')
    return out


def comparison_line(name: str, t: dict, wilcoxon: bool = True) -> str:
    if not t['n']:
        return f'- Raw against {name}: no combination with a usable fold on both sides.'
    worse = '; '.join(f'{c} {d:+.4f}' for c, d in t['not_higher']) or 'none'
    p = 'undefined' if t['p'] is None else f"{t['p']:.3g}"
    test = (f", two-sided exact Wilcoxon p = {p} (n = {t['n_test']} non-zero differences, "
            f"W = {num(t['w'], 1)})" if wilcoxon else '')
    return (f"- Raw against {name}: higher on {t['higher']} of {t['n']} combinations, median "
            f"difference {t['median']:+.4f}{test}. Not higher: {worse}.")


def growth_line(where: str, folds: list[dict]) -> str:
    g = growth(folds)
    return (f"{where}: {len(g['folds'])} folds, {st.median(g['extra']):+g} constraints in the "
            f"median (from {min(g['extra']):+d} to {max(g['extra']):+d}), ratio "
            f"{st.median(g['ratio']):.2f} in the median and {max(g['ratio']):.2f} at most")


def fold_lines(folds: list[dict]) -> list[str]:
    checked = [f for f in folds if f['equivalent'] is not None]
    name = lambda f: f"{f['kb']} {f['sampling']} fold {f['fold']}"  # noqa: E731
    out = []
    for key, text in (('equivalent', 'the raw theory is logically equivalent to the one with '
                                     'minimized negatives'),
                      ('same_accuracy', 'both have the same test-fold accuracy')):
        no = [name(f) for f in checked if not f[key]]
        out.append(f'- On {len(checked) - len(no)} of {len(checked)} usable folds {text}. '
                   f"Not so: {', '.join(no) or 'none'}.")
    if growth(folds)['folds']:
        out += ['- Size of the raw theory minus that of the theory with minimized negatives, on '
                'the usable folds that retain a minimized negative example:',
                f"  - {growth_line('all', folds)}"]
        for kb in dict.fromkeys(f['kb'] for f in folds):
            of_kb = [f for f in folds if f['kb'] == kb]
            out.append(f'  - {growth_line(kb, of_kb)}' if growth(of_kb)['folds']
                       else f'  - {kb}: no such fold')
    out.append(f"- Raw folds that retain a negated example: {sum(f['ne_raw'] > 0 for f in checked)} "
               f'of {len(checked)}.')
    return out


def report(rows: list[dict], folds: list[dict], missing: list[str], never: list[str]) -> str:
    split = sorted({f"{f['kb']} {f['sampling']}" for f in folds
                    if f['usable_raw'] != f['usable_reduced']})
    none = [f"{r['kb']} {r['sampling']}" for r in rows if not r['usable_raw']]
    lines = [
        '# ConGen without any oracle call: raw negative examples', '',
        'Generated by `apps/sosym_r2/raw_ne_compare.py`; do not edit by hand.', '',
        'Raw: each negative example is negated as it is, so ConGen makes no oracle call. Red: '
        'each one is first minimized with QuickXPlain against the oracle, the setting of the '
        'main tables. P, R and F1 are semantic, on the learned bias constraints only; accuracy '
        'is that of the delivered theory. All are means over usable folds. Iterative: QuAcq v2y.',
        '', *table(rows), '',
        f"{len(rows)} combinations, {len(folds)} folds; "
        f"{sum(f['usable_raw'] for f in folds)} usable raw folds and "
        f"{sum(f['usable_reduced'] for f in folds)} usable folds with minimized negatives. "
        f"Combinations whose usable folds differ between the two runs: {', '.join(split) or 'none'}. "
        f"Combinations without a usable raw fold: {', '.join(none) or 'none'}. "
        f"Not run in any setting: {', '.join(never) or 'none'}.", '',
        '## Comparisons', '',
        'Robustness check: these tests do not enter the Holm family of the main claims.', '',
        comparison_line('example-only', paired(rows, 'f1_eo')),
        comparison_line('example-first', paired(rows, 'f1_ef')),
        comparison_line('ConGen with minimized negatives', paired(rows, 'f1_reduced'),
                        wilcoxon=False),
        '- Semantic F1 leaves out retained negated examples, so it can differ between two runs '
        'whose delivered theories are equivalent. The line above is therefore not evidence of a '
        'better delivered theory; the fold-by-fold comparison below is on the delivered ones.',
        '',
        '## Fold by fold', '', *fold_lines(folds)]
    if missing:
        lines += ['', f"No scored raw result yet: {', '.join(missing)}."]
    return '\n'.join(lines) + '\n'


def to_csv(rows: list[dict]) -> str:
    buf = io.StringIO()
    writer = csv.DictWriter(buf, list(rows[0]), lineterminator='\n')
    writer.writeheader()
    writer.writerows(rows)
    return buf.getvalue()


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--kbs', nargs='+', choices=KB_STEMS, default=list(KB_STEMS))
    ap.add_argument('--write', action='store_true')
    args = ap.parse_args(argv)
    if args.write and set(args.kbs) != set(KB_STEMS):
        ap.error('--write covers all knowledge bases; leave out --kbs')
    rows, folds, missing = collect(args.kbs)
    if args.write:
        if missing:
            print(f"not written, no scored raw result for: {', '.join(missing)}", file=sys.stderr)
            return 1
        (RAW / 'summary.csv').write_text(to_csv(rows))
        (RAW / 'folds.csv').write_text(to_csv(folds))
        (RAW / 'summary.md').write_text(report(rows, folds, missing, not_run(args.kbs)))
    else:
        print(report(rows, folds, missing, not_run(args.kbs)), end='')
    return 0


if __name__ == '__main__':
    sys.exit(main())
