"""Claims 1a and 1b on the main and on the secondary scoring, side by side.

Only 1a and 1b read the secondary scores; in the secondary Holm family the other claims keep
their main p-values, so both families have the same members. Exits with 1 when a claim's
direction or its verdict after Holm differs between the two scorings.

    PYTHONPATH=. python -m apps.sosym_r2.secondary_significance [--out FILE]
"""
from __future__ import annotations

import argparse
import csv
import statistics
import sys
from collections import defaultdict
from dataclasses import replace
from pathlib import Path
from typing import Any, Dict, List, Tuple

from apps.sosym_r1 import significance_tests as sig
from apps.sosym_r2.paper_tables.vocabulary import MAIN_VARIANT
from apps.sosym_r2.secondary_scoring import CONGEN, OUT, dropped_counts

CLAIMS = ('1a', '1b')
SIDES = {'example_only': 'eo', 'example_first': 'ef'}


def read_rows(path: Path = OUT) -> List[Dict[str, str]]:
    with path.open(newline='') as fh:
        return list(csv.DictReader(fh))


def secondary_values(rows: List[Dict[str, str]],
                     variant: str = MAIN_VARIANT) -> Dict[Tuple[str, str], float]:
    """(cell, side) -> mean secondary F1 over the usable folds, as the main means are taken."""
    f1 = defaultdict(list)
    for r in rows:
        if r['variant'] in ('', variant) and r['sec_F1'] != '':
            side = 'cg' if r['algorithm'] == CONGEN else SIDES[r['mode']]
            f1[f"{r['model']}_{r['strategy']}", side].append(float(r['sec_F1']))
    return {k: statistics.mean(v) for k, v in f1.items()}


def _sign(x: float) -> int:
    return (x > 0) - (x < 0)


def compare(cells: Dict[str, Dict[str, sig.Cell]],
            second: Dict[Tuple[str, str], float]) -> List[Dict[str, Any]]:
    swapped = {name: {side: replace(cell, value=second[name, side])
                      if side != 'cg_desc' and cell.value is not None else cell
                      for side, cell in sides.items()} for name, sides in cells.items()}
    main = sig.compute(resolver=lambda: cells)
    is_checked = lambda r: r['name'].split()[0] in CLAIMS  # noqa: E731
    other = [r for r in sig.compute(resolver=lambda: swapped) if is_checked(r)] + [
        r for r in main if not is_checked(r)]
    families = {'main': {r['name']: r for r in sig.holm(main)},
                'secondary': {r['name']: r for r in sig.holm(other)}}
    out = []
    for name in (r['name'] for r in main if is_checked(r)):
        a, b = families['main'][name], families['secondary'][name]
        out.append({'name': name, 'main': a, 'secondary': b,
                    'differs': a['reject'] != b['reject']
                    or _sign(a['median']) != _sign(b['median'])
                    or _sign(a['mean']) != _sign(b['mean'])})
    return out


def report(results: List[Dict[str, Any]], rows: List[Dict[str, str]]) -> str:
    lines = ['# Claims 1a and 1b on both scorings', '',
             f'QuAcq variant {MAIN_VARIANT}. Differences are ConGen minus iterative, semantic F1. '
             f'Two-sided {sig.TEST_DESCRIPTION}.', '',
             '| claim | scoring | n | n tested | median difference | mean difference | '
             'ConGen better | p | p (Holm) | verdict |', '|' + '---|' * 10]
    for r in results:
        for side in ('main', 'secondary'):
            x = r[side]
            lines.append(f"| {r['name']} | {side} | {x['n']} | {x['n_test']} | {x['median']:+.4f} | "
                         f"{x['mean']:+.4f} | {x['wins']}/{x['n']} | {x['p']:.3e} | {x['holm']:.3e} | "
                         f"{'reject H0' if x['reject'] else 'retain H0'} |")
    lines += ['', *(f"- {r['name']}: direction and verdict "
                    f"{'DIFFER between the scorings' if r['differs'] else 'are the same'}."
                    for r in results),
              '', '## Added clauses, counted and dropped', '', *dropped_counts(rows)]
    return '\n'.join(lines) + '\n'


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    ap.add_argument('--scores', type=Path, default=OUT)
    ap.add_argument('--out', type=Path, default=None)
    args = ap.parse_args()
    rows = read_rows(args.scores)
    results = compare(sig.seven_kb_resolver()(), secondary_values(rows))
    text = report(results, rows)
    if args.out is None:
        sys.stdout.write(text)
    else:
        args.out.write_text(text)
    return int(any(r['differs'] for r in results))


if __name__ == '__main__':
    sys.exit(main())
