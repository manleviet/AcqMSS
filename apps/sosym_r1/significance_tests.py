#!/usr/bin/env python3
"""C9: significance tests across instances, with the two cautions that matter.

R3-Q5 asks for statistical significance to be *discussed*. The design gives three
folds per cell, which has no power and whose folds share one example pool, so the
unit of analysis is the **(knowledge base x sampling) instance**: one paired
observation per cell, Wilcoxon signed-rank, Holm correction over the family.

TWO THINGS THIS SCRIPT PRINTS THAT A PLAIN p-VALUE TABLE WOULD HIDE
-------------------------------------------------------------------
1. **The exact-test floor.** With n paired observations all differing in the same
   direction, the smallest attainable two-sided p is 2/2**n. At n=28 that is
   7.4506e-09, and three of our tests return exactly it. Printing that to three
   figures implies precision the test does not have; it means "every difference
   went the same way", nothing more. Lead with the median difference.

2. **Tests that cannot reject.** At n=5 the floor is 0.0625, so a five-instance
   comparison can never reach 0.05 whatever the data does. Reporting "not
   significant" for such a test implies the data spoke against the claim when the
   design never let it speak. The script flags these as UNTESTABLE rather than
   letting them read as negative results.

SEVEN KBs
---------
``--seven-kb`` reads the Round 2 layered tree (``apps/sosym_r2/paper_tables/tree.py``)
over the seven KBs, for one QuAcq variant (v2y by default). A cell enters a claim only
when its unit is done; a pending or not-run cell is left out and named in that claim's
``excluded`` list, so every n can be checked against the cells behind it. While any
planned unit is pending the output is headed DRY RUN.

Run: PYTHONPATH=. python3 apps/sosym_r1/significance_tests.py [--tree DIR]
     PYTHONPATH=. python3 apps/sosym_r1/significance_tests.py --seven-kb [--variant v2y] [--out FILE]
"""
from __future__ import annotations

import argparse
import glob
import json
import os
import statistics
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

REPO = Path(__file__).resolve().parents[2]
T = REPO / 'data' / 'results_sosym_r1'
ALPHA = 0.05

# Pinned, not left to 'auto'. scipy's auto picks exact or asymptotic based on
# whether the DIFFERENCES contain ties, so the method would be chosen by the data:
# one re-score producing two equal differences would silently change the method and
# the p-value by 508x, and the paper's "smallest attainable at this sample size"
# would quietly become false. Pin the method and count the ties separately.
METHOD = 'exact'
# Zero differences: dropped, as Wilcoxon proposed (scipy's zero_method='wilcox'). The
# test then runs on the non-zero pairs, and n_test says how many there were.
ZERO_METHOD = 'wilcox'
TEST_DESCRIPTION = ('exact signed-rank test on the non-zero differences (zero_method='
                    "'wilcox': a zero difference is dropped and named, n is the number "
                    'left); tied |differences| take mid-ranks and p comes from the exact '
                    'conditional distribution of the rank sum, so no claim falls back to '
                    'an approximation or to an exact table that ignores ties')

# Unit statuses, the strings SevenKBTree returns. A one-tree read has no status: every
# cell it finds is 'done', and a missing value is simply absent, as in Round 1.
DONE, PENDING, NOT_RUN = 'done', 'pending', 'not_run'

# Which result file a cell key reads, for naming exclusions and left-out folds.
SOURCE = {'cg': 'congen', 'cg_desc': 'congen', 'eo': 'example_only', 'ef': 'example_first'}
RANDOM_SAMPLINGS = ('rs_1n', 'rs_2n', 'rs_3n', 'rs_m')


@dataclass(frozen=True)
class Cell:
    """One cell's value for one claim side: mean over usable folds, and its status."""
    value: float | None
    status: str = DONE
    unusable: int = 0          # folds left out because evaluation.usable is False
    source: str = 'congen'


# A resolver returns, per cell name in claim order, the four sides every claim reads:
# {'cg': Cell, 'cg_desc': Cell, 'eo': Cell, 'ef': Cell}.
Resolver = Callable[[], dict[str, dict[str, Cell]]]


def _cell(mean_and_left_out: tuple[float | None, int], status: str, source: str) -> Cell:
    mean, left_out = mean_and_left_out
    return Cell(value=mean, status=status, unusable=left_out, source=source)


def fold_mean(folds: list, tier: str = 'semantic',
              key: str = 'f1_score') -> tuple[float | None, int]:
    """(mean over usable folds, number of unusable folds left out). Per-fold, never
    intersected — see hub 7a.

    An unusable fold (``evaluation.usable`` is False: the theory contradicts the root
    axiom) is left out by its flag, not by the accident of a missing tier, and counted.
    Round 1 has no such flag, so its means are unchanged.
    """
    kept = [fo for fo in folds if (fo.get('evaluation') or {}).get('usable') is not False]
    v = [((fo.get('evaluation') or {}).get(tier) or {}).get('metrics', {}).get(key)
         for fo in kept]
    v = [x for x in v if x is not None]
    return (statistics.mean(v) if v else None), len(folds) - len(kept)


def cell_mean(path: Path, tier: str = 'semantic',
              key: str = 'f1_score') -> tuple[float | None, int]:
    """``fold_mean`` of one result file; (None, 0) when the file cannot be read."""
    try:
        d = json.loads(path.read_text())
    except (OSError, ValueError):
        return None, 0
    return fold_mean(d.get('folds', []), tier, key)


def tree_resolver(tree: Path) -> Resolver:
    """Round 1's read: the cells are the ConGen files found in one tree."""
    def resolve() -> dict[str, dict[str, Cell]]:
        cells = [os.path.basename(f).replace('_cv_incremental.json', '')
                 for f in sorted(glob.glob(str(tree / 'congen' / '*.json')))]
        out = {}
        for c in cells:
            files = {'cg': (tree / 'congen' / f'{c}_cv_incremental.json', 'semantic'),
                     'cg_desc': (tree / 'congen' / f'{c}_cv_incremental.json', 'description'),
                     'eo': (tree / 'interactive' / f'{c}_cv_incremental_example_only.json',
                            'semantic'),
                     'ef': (tree / 'interactive' / f'{c}_cv_incremental_example_first.json',
                            'semantic')}
            out[c] = {k: _cell(cell_mean(path, tier), DONE, SOURCE[k])
                      for k, (path, tier) in files.items()}
        return out
    return resolve


def _seven_kb_tree(r2: Path | None, variant: str | None):
    """The Round 2 layered tree (imported here: Round 1 callers never need it)."""
    from apps.sosym_r2.paper_tables.tree import R2, SevenKBTree
    from apps.sosym_r2.paper_tables.vocabulary import MAIN_VARIANT
    return SevenKBTree(r2 or R2, variant or MAIN_VARIANT)


def seven_kb_resolver(r2: Path | None = None, variant: str | None = None) -> Resolver:
    """The seven KBs x six samplings of the Round 2 layered tree, for one variant.

    ConGen from ``SevenKBTree.congen_path``, both iterative modes from
    ``iterative_path``: the same files the Round 2 tables read. A cell carries a value
    only when its unit is done; partial folds of a pending unit are never averaged.
    """
    from apps.sosym_r2.paper_tables.vocabulary import KB_STEMS, SAMPLING_STEMS

    tree = _seven_kb_tree(r2, variant)

    def side(status: str, folds: list, tier: str, source: str) -> Cell:
        if status not in (DONE, PENDING, NOT_RUN):
            raise ValueError(f'unknown unit status {status!r} for a {source} cell')
        if status != DONE:
            return Cell(None, status, 0, source)
        return _cell(fold_mean(folds, tier), status, source)

    def resolve() -> dict[str, dict[str, Cell]]:
        out = {}
        for stem in KB_STEMS:
            for sampling in SAMPLING_STEMS:
                st = tree.congen_status(stem, sampling)
                folds = tree.congen_folds(stem, sampling)
                cell = {'cg': side(st, folds, 'semantic', 'congen'),
                        'cg_desc': side(st, folds, 'description', 'congen')}
                for key, mode in (('eo', 'example_only'), ('ef', 'example_first')):
                    cell[key] = side(tree.iterative_status(stem, sampling, mode),
                                     tree.iterative_folds(stem, sampling, mode),
                                     'semantic', mode)
                out[f'{stem}_{sampling}'] = cell
        return out
    return resolve


def _why_not(*sides: tuple[str, Cell]) -> str:
    """Why a pair cannot be formed from these (label, cell) sides; '' when it can."""
    reasons = []
    for label, cell in sides:
        if cell.status != DONE:
            reason = f'{label} {cell.status}'
        elif cell.value is None:
            reason = f'{label} no value' + (f', {cell.unusable} unusable fold(s) left out'
                                             if cell.unusable else '')
        else:
            continue
        if reason not in reasons:
            reasons.append(reason)
    return '; '.join(reasons)


def count_ties(diff) -> int:
    """Tied |differences| plus zeros -- the two things that invalidate the exact test.

    This has to be counted here because scipy will NOT tell us. Measured on 1.17.1:
    with one tied pair at n=28, method='auto' returns 3.786883e-06 while
    method='exact' returns 7.450581e-09 and issues no warning at all -- it computes
    the exact distribution as though the tie were not there. So pinning the method
    without this counter would replace a visible 508x change with a silent wrong
    number, which is the opposite of what pinning is for.
    """
    nz = [abs(d) for d in diff if d != 0]
    return (len(diff) - len(nz)) + (len(nz) - len(set(nz)))


def _midranks(xs: list[float]) -> list[float]:
    """Ranks of ``xs`` (1-based), ties sharing the mean of the ranks they span."""
    order = sorted(range(len(xs)), key=lambda i: xs[i])
    ranks = [0.0] * len(xs)
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and xs[order[j + 1]] == xs[order[i]]:
            j += 1
        for k in range(i, j + 1):
            ranks[order[k]] = (i + j) / 2 + 1
        i = j + 1
    return ranks


def signed_rank_test(diff: list[float]) -> tuple[float | None, float | None, int]:
    """(W, two-sided p, n tested) for paired differences, exact under ties and zeros.

    Zeros follow Wilcoxon (scipy's ``zero_method='wilcox'``): a zero difference carries
    no sign, so it is dropped and n is the number of differences left. Tied |differences|
    take mid-ranks, and p is computed from the EXACT conditional distribution of the
    positive-rank sum given those mid-ranks: all 2^n sign assignments, counted by dynamic
    programming over doubled ranks (always integers). Without ties this is the ordinary
    exact signed-rank test and equals scipy's ``method='exact'`` bit for bit; with ties it
    stays exact, where scipy's exact path silently ignores them (see ``count_ties``).
    W is min(R+, R-), as scipy reports it for a two-sided test.
    """
    nz = [d for d in diff if d != 0]
    n = len(nz)
    if n == 0:
        return None, None, 0
    doubled = [round(2 * r) for r in _midranks([abs(d) for d in nz])]
    counts = {0: 1}
    for r in doubled:
        nxt = dict(counts)
        for total, c in counts.items():
            nxt[total + r] = nxt.get(total + r, 0) + c
        counts = nxt
    t = sum(r for r, d in zip(doubled, nz) if d > 0)
    below = sum(c for total, c in counts.items() if total <= t)
    above = sum(c for total, c in counts.items() if total >= t)
    p = min(1.0, 2 * min(below, above) / 2 ** n)
    r_plus = t / 2
    return min(r_plus, sum(doubled) / 2 - r_plus), p, n


def floor_p(n: int) -> float:
    """Smallest two-sided p the exact signed-rank test can produce at this n."""
    return 2.0 / (2 ** n) if n else 1.0


def compute(tree: Path = T, resolver: Resolver | None = None) -> list:
    """The five paired tests, as data. main() prints; check_paper_numbers asserts.

    ``tree`` is the result tree read, ``data/results_sosym_r1`` unless a caller
    scores a copy elsewhere. ``resolver`` replaces that one-tree read (see
    ``seven_kb_resolver``); with none, the tree is read exactly as in Round 1.

    Each result names the cells it left out (``excluded``) and, per cell it used, the
    unusable folds left out of that cell's mean (``unusable``).

    Returned rather than printed so the suite asserts THESE numbers rather than a
    second implementation of them -- a table computed twice is the pairing defect
    this effort has hit twice already.
    """
    D = (resolver or tree_resolver(tree))()
    cells = list(D)
    results = []

    def record(name: str, rows: list, excluded: list, unusable: dict) -> None:
        """rows: (label, a, b) for the observations that form a pair."""
        diff = [a - b for _, a, b in rows]
        # One rule for every claim: zero differences dropped and named, the exact test
        # on the rest, ties at mid-ranks with the exact conditional distribution.
        stat, p, n_test = signed_rank_test(diff)
        nz = [abs(d) for d in diff if d != 0]
        results.append({'name': name, 'n': len(rows), 'n_test': n_test,
                        'median': statistics.median(diff) if diff else None,
                        'mean': statistics.mean(diff) if diff else None,
                        'wins': sum(1 for d in diff if d > 0), 'p': p, 'W': stat,
                        'method': METHOD, 'zero_method': ZERO_METHOD,
                        'ties': count_ties(diff),
                        'zeros': [lab for (lab, _, _), d in zip(rows, diff) if d == 0],
                        'tied': len(nz) - len(set(nz)),
                        'tied_cells': [lab for (lab, _, _), d in zip(rows, diff)
                                       if d != 0 and nz.count(abs(d)) > 1],
                        # The combinations that do NOT go the claimed way. A "27 of
                        # 28" whose missing one is unnamed cannot be checked, and the
                        # paper names it -- so the test reports it rather than
                        # leaving the gate to re-derive it from a second copy of D.
                        'losses': [lab for (lab, _, _), d in zip(rows, diff) if d <= 0],
                        'excluded': excluded, 'unusable': unusable})

    def paired(name: str, a: str, b: str):
        rows, excluded, unusable = [], [], {}
        for c in cells:
            ca, cb = D[c][a], D[c][b]
            why = _why_not((ca.source, ca), (cb.source, cb))
            if why:
                excluded.append(f'{c} ({why})')
                continue
            rows.append((c, ca.value, cb.value))
            for side in (ca, cb):
                if side.unusable:
                    unusable[f'{c} {side.source}'] = side.unusable
        record(name, rows, excluded, unusable)

    paired('1a ConGen vs iterative, no oracle', 'cg', 'eo')
    paired('1b ConGen vs iterative, with oracle', 'cg', 'ef')
    paired('3  semantic tier vs description tier', 'cg', 'cg_desc')
    paired('5  oracle access helps the baseline', 'ef', 'eo')

    # Claim 2 pairs each model's 2-COV cell against the mean of its random samplings,
    # which is one observation per MODEL: n=5 in Round 1, below what the test can
    # resolve; up to 7 over the seven KBs. A model enters only when its 2-COV cell and
    # every planned random sampling are done; a not-run sampling is left out of the
    # mean, as BusyBox RS(2n) and RS(3n) always were.
    rows, excluded, unusable = [], [], {}
    for c in cells:
        if not c.endswith('_2cov'):
            continue
        model = c[:-len('_2cov')]
        rnd = {s: D[f'{model}_{s}']['cg'] for s in RANDOM_SAMPLINGS if f'{model}_{s}' in D}
        cov = D[c]['cg']
        why = _why_not(('2cov congen', cov),
                       *((f'{s} congen', x) for s, x in rnd.items()
                         if x.status not in (DONE, NOT_RUN)))
        used = {s: x for s, x in rnd.items() if x.status == DONE and x.value is not None}
        if not why and not used:
            why = 'no random-sampling value'
        if why:
            excluded.append(f'{model} ({why})')
            continue
        rows.append((model, cov.value, statistics.mean(x.value for x in used.values())))
        for s, side in (('2cov', cov), *used.items()):
            if side.unusable:
                unusable[f'{model}_{s} congen'] = side.unusable
    if rows or excluded:
        record('2  2-COV vs random sampling', rows, excluded, unusable)

    return results


def holm(results: list) -> list:
    """Holm-adjusted p for the testable members, step-down, monotonic."""
    # A claim whose differences are all zero has no p (no test ran); it cannot join.
    family = sorted([r for r in results
                     if floor_p(r.get('n_test', r['n'])) <= ALPHA and r['p'] is not None],
                    key=lambda r: r['p'])
    out, running = [], 0.0
    for i, r in enumerate(family):
        running = max(running, min(1.0, r['p'] * (len(family) - i)))
        out.append({**r, 'holm': running, 'reject': running < ALPHA})
    return out


def _note(r: dict) -> str:
    n = r.get('n_test', r['n'])
    fl = floor_p(n)
    parts = []
    if r.get('zeros'):
        parts.append(f"{len(r['zeros'])} zero difference(s) dropped, tested on n={n}")
    if r.get('tied'):
        parts.append(f"{r['tied']} tied |difference|(s) at mid-rank, exact conditional p")
    if fl > ALPHA:
        parts.append(f'UNTESTABLE: floor p={fl:.4f} > {ALPHA}')
    elif r['p'] is not None and abs(r['p'] - fl) < 1e-15:
        parts.append(f'at the exact-test floor (2/2^{n}) — report as p < 1e-7')
    return '; '.join(parts)


def round_one_report(results: list) -> str:
    """The one-tree output, as Round 1 printed it."""
    lines = [f"{'claim':40}{'n':>4}{'median D':>11}{'wins':>8}{'p':>12}  note"]
    for r in results:
        lines.append(f"{r['name']:40}{r['n']:>4}{r['median']:>+11.4f}"
                     f"{r['wins']:>4}/{r['n']:<3}{r['p']:>12.3e}  {_note(r)}")

    # Holm over the family, excluding tests the design cannot resolve: including
    # an untestable comparison in the family costs power on the ones that can.
    family = holm(results)
    excluded = [r for r in results if floor_p(r['n']) > ALPHA]
    lines.append(f"\nHolm correction over {len(family)} testable claims "
                 f"({len(excluded)} excluded as untestable by design):")
    for i, r in enumerate(family):
        lines.append(f"  {r['name']:40} p x{len(family) - i} = {r['holm']:.3e}  "
                     f"{'REJECT H0' if r['reject'] else 'not significant'}")
    for r in excluded:
        lines.append(f"  {r['name']:40} NOT TESTED — n={r['n']} cannot reach {ALPHA}; "
                     f"report the observed {r['median']:+.4f} descriptively")
    return '\n'.join(lines) + '\n'


def _kb_span(indices: list[int]) -> str:
    """[4, 5, 6] -> 'KB5 to KB7'; non-contiguous indices are listed."""
    names = [f'KB{i + 1}' for i in indices]
    if len(indices) > 2 and indices == list(range(indices[0], indices[-1] + 1)):
        return f'{names[0]} to {names[-1]}'
    return ', '.join(names)


def dry_run_header(cells: dict[str, dict[str, Cell]], variant: str) -> str | None:
    """'DRY RUN: ...' naming the KBs with pending units; None when nothing is pending.

    A pending unit means the sweep has not finished, and the one-pass re-score runs
    after it, so a pending tree is also one read before that re-score.
    """
    from apps.sosym_r2.paper_tables.vocabulary import KB_STEMS, SAMPLING_STEMS
    kinds = {'congen': ('cg',), 'iterative': ('eo', 'ef')}
    parts = []
    for kind, keys in kinds.items():
        kbs = [i for i, stem in enumerate(KB_STEMS)
               if any(cells[f'{stem}_{s}'][k].status == PENDING
                      for s in SAMPLING_STEMS for k in keys)]
        if kbs:
            parts.append(f'{_kb_span(kbs)} {kind} cells pending')
    if not parts:
        return None
    return f"DRY RUN: {'; '.join(parts)}; {variant} before the one-pass re-score"


def seven_kb_report(results: list, header: str | None, variant: str,
                    sources: dict[str, str]) -> str:
    """Per claim: n, median, wins, p, floor p, Holm, then the cells left out by name."""
    family = {r['name']: r for r in holm(results)}
    lines = [header] if header else []
    lines += [f'Seven KBs, QuAcq variant {variant}. Two-sided {TEST_DESCRIPTION}. '
              f'Holm over the claims whose floor p <= {ALPHA}. n is the pairs formed; '
              f'the note gives the n tested when a zero difference was dropped.',
              *(f'  {k}: {v}' for k, v in sources.items()), '',
              f"{'claim':40}{'n':>4}{'median D':>11}{'wins':>8}{'p':>12}{'floor p':>12}"
              f"  {'Holm':<24}note"]
    for r in results:
        med = '--' if r['median'] is None else f"{r['median']:+.4f}"
        p = '--' if r['p'] is None else f"{r['p']:.3e}"
        h = family.get(r['name'])
        holm_text = (f"{h['holm']:.3e} {'REJECT H0' if h['reject'] else 'retain'}"
                     if h else 'not tested')
        # Every claim is 'first side better'; a two-sided rejection with the median on
        # the other side rejects in the opposite direction, which must not read as support.
        against = ('OPPOSITE DIRECTION: median <= 0. '
                   if r['median'] is not None and r['median'] <= 0 else '')
        lines.append(f"{r['name']:40}{r['n']:>4}{med:>11}{r['wins']:>4}/{r['n']:<3}"
                     f"{p:>12}{floor_p(r['n_test']):>12.3e}  {holm_text:<24}{against}{_note(r)}")
    for r in results:
        lines += ['', r['name'],
                  f"  excluded ({len(r['excluded'])}):"
                  + ('' if r['excluded'] else ' none'),
                  *(f'    {e}' for e in r['excluded']),
                  '  unusable folds left out of a used cell: '
                  + (', '.join(f'{c} {k}' for c, k in r['unusable'].items()) or 'none'),
                  '  zero difference (dropped from the test): '
                  + (', '.join(r['zeros']) or 'none'),
                  '  tied |difference| (mid-rank): '
                  + (', '.join(r['tied_cells']) or 'none'),
                  '  against the claim: ' + (', '.join(r['losses']) or 'none')]
    return '\n'.join(lines) + '\n'


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--tree', type=Path, default=None,
                    help='result tree to read (default: data/results_sosym_r1)')
    ap.add_argument('--seven-kb', action='store_true',
                    help='read the Round 2 layered tree over seven KBs instead of one tree')
    ap.add_argument('--variant', default=None,
                    help='QuAcq variant the iterative cells are read from (--seven-kb; '
                         'default v2y)')
    ap.add_argument('--out', type=Path, default=None,
                    help='write the report to this file instead of stdout')
    args = ap.parse_args()
    if args.seven_kb and args.tree is not None:
        ap.error('--tree reads one tree; --seven-kb reads the Round 2 layered tree')
    if args.variant is not None and not args.seven_kb:
        ap.error('--variant applies to --seven-kb only')

    if args.seven_kb:
        tree = _seven_kb_tree(None, args.variant)
        cells = seven_kb_resolver(tree.r2, tree.variant)()
        results = compute(resolver=lambda: cells)
        text = seven_kb_report(results, dry_run_header(cells, tree.variant),
                               tree.variant, tree.sources())
    else:
        text = round_one_report(compute(args.tree or T))

    if args.out is None:
        sys.stdout.write(text)
    else:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(text)
    return 0


if __name__ == '__main__':
    sys.exit(main())
