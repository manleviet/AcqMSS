#!/usr/bin/env python
"""How much does Reduce's input order change the SCORE, per tier?

Reduce is greedy: it walks the KB once and drops what the rest entails, so the
surviving set depends on the order it walks. The survivor SIZE is stable; membership is
not. The question that matters for the paper is whether that instability reaches the
reported metrics, and whether it reaches all three tiers equally.

Cheap, because no acquisition is re-run. B' is recoverable from a scored fold as
kb_constraints u redundant_constraints (gated here against n_mss, and verified to hold
on 72/72 folds), and one Reduce pass is ~150 ms. The only real cost is preparing each
fold's task once to get assumption ids and a checker.

  - Permutes B' ONLY. The memorized ¬e⁻ stay first, as the shipped code assembles
    them: permuting those would measure something the shipped code does not do.
  - Scores all three tiers, precision and recall separately.
  - Reports mean +/- sd alongside min-max, and the description:semantic spread ratio
    per cell -- that ratio is the finding, not the absolute spreads.
  - Locates the shipped run inside each spread, so a reader can see whether the
    published number is typical or lucky.

    measure_reduce_order_sensitivity.py --cv-dirs <d1> <d2> --perms 20 --out <file>
        [--inputs data/results_sosym_r2/inputs]   # bias/, examples/, folds/ (default: data)

WHAT THE FILE HOLDS
-------------------
``provenance``, ``summary`` and ``folds``. Per fold: ``perms[p][tier] = [P, R]`` (the
shape the readers rely on), ``perm_semantic_counts[p]`` (the entailment counts behind
semantic P and R, so a change of scorer needs no new run), ``shipped`` and its counts,
``usable``, and two checks that the measurement replays the sweep:

  - ``ne_match``: the memorized ¬e⁻ this script prepares are, by name, the fold's stored
    ``ne_constraints`` and ``redundant_ne_constraints``. Their NUMBER would prove
    nothing: it always equals the number of training negatives.
  - ``replay_matches_kb``: one more reduction, of B' in the order "stored redundant
    constraints, then stored KB", returns exactly the stored KB, and keeps exactly the
    stored ``ne_constraints``. Every stored redundant
    constraint is entailed by the KB (Reduce preserves equivalence), and every KB
    constraint survived a test against a superset of the KB, so this order must give the
    stored KB back. Any other answer means the task rebuilt here is not the sweep's.

A fold that cannot be measured stops the run; the B' size of every fold is checked
before the first one is measured. A failed check is written and then makes
the run exit non-zero.

``summary`` is over usable folds (null when there are none): Round 1's block, recomputed,
and the F1 figures the article quotes -- per fold and tier the F1 movement is the largest
minus the smallest F1 over the orders; reported are its median and maximum over all
folds, the folds above ``DEGENERATE_THRESHOLD`` by name, and the median and maximum of
the others.
"""

from __future__ import annotations

import argparse
import json
import platform
import random
import statistics
import subprocess
import sys
from dataclasses import replace
from datetime import datetime, timezone
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))

from apps.sosym_r1.measure_mss_as_cabsc_condition import (                    # noqa: E402
    CellInputs, fold_usable, resolve_cells, shown)
from conacq.algorithms.acqmss.congen_model_builder import ConGenModelBuilder   # noqa: E402
from conacq.algorithms.acqmss.reduce import Reduce                             # noqa: E402
from conacq.algorithms.acqmss.task_preparation import (                        # noqa: E402
    ConGenTaskInput, ConGenTaskPreparation)
from conacq.atomic_io import write_json_atomic                                 # noqa: E402
from conacq.bias import BiasIO                                                 # noqa: E402
from conacq.eval import apply_folds, load_folds                                # noqa: E402
from conacq.eval.kb_comparator import ComparationStrategy, KBComparator        # noqa: E402
from conacq.eval.result_loader import ConGenResultData                         # noqa: E402
from conacq.examples import ExampleIO                                          # noqa: E402
from conacq.oracle import FMOracle                                             # noqa: E402
from conacq.oracle.ground_truth import GroundTruthData                         # noqa: E402
from explanation.api import SolverBackend, build_checker                       # noqa: E402

TIERS = ('description', 'clause', 'semantic')
DEGENERATE_THRESHOLD = 0.1


def ids_of(entry_list):
    return [c['id'] if isinstance(c, dict) else c for c in entry_list]


def score(names, fold, comparator):
    """P and R per tier for one survivor set, through the same comparator the tables use,
    and the entailment counts behind the semantic tier's P and R."""
    data = ConGenResultData.from_dict({
        'kb_constraints': list(names),
        'redundant_constraints': [],
        'statistics': {'n_bias': fold['statistics']['n_bias'],
                       'n_mss': fold['statistics']['n_mss'],
                       'n_kb': len(names)},
        'bg_clauses': fold['bg_clauses'],
    })
    out, counts = {}, None
    for tier in TIERS:
        result = comparator.compare(data, ComparationStrategy(tier))
        out[tier] = (result.metrics.precision, result.metrics.recall)
        if result.standard_precision is not None:
            sp = result.standard_precision
            counts = {'n_kb_checked': sp.n_kb_checked, 'n_kb_entailed': sp.n_kb_entailed,
                      'n_ct_checked': sp.n_ct_checked, 'n_ct_entailed': sp.n_ct_entailed}
    return out, counts


def check_bprime_sizes(by_kb) -> None:
    """B' must be recoverable on every fold, checked before hours of measuring."""
    bad = []
    for cells in by_kb.values():
        for cell in cells:
            for fold in json.loads(cell.cv.read_text())['folds']:
                n = len(dict.fromkeys(ids_of(fold['kb_constraints'])
                                      + ids_of(fold['redundant_constraints'])))
                if n != fold['statistics']['n_mss']:
                    bad.append(f"{cell.cell} f{fold['fold_index']}: recovered B' is {n}, "
                               f"n_mss is {fold['statistics']['n_mss']}")
    if bad:
        raise SystemExit('\n'.join(['FAIL: cannot measure these folds:'] + bad))


def run_cell(cell: CellInputs, model_kb, comparator, oracle, n_perms):
    ex = ExampleIO.load_json(str(cell.examples))
    pos = [e.assignments for e in ex.positive]
    neg = [e.assignments for e in ex.negative]
    fd = load_folds(str(cell.folds))
    rows = []

    for fold in json.loads(cell.cv.read_text())['folds']:
        idx = fold['fold_index']
        kb_names = ids_of(fold['kb_constraints'])
        redundant_names = ids_of(fold['redundant_constraints'])
        bprime_names = list(dict.fromkeys(kb_names + redundant_names))
        train_pos, train_neg, _, _ = apply_folds(fd, pos, neg, idx)
        seed = fd.shuffle_seeds[idx]
        r = random.Random(seed)
        r.shuffle(train_pos)
        r.shuffle(train_neg)
        prepared = ConGenTaskPreparation().prepare(
            model_kb, ConGenTaskInput.from_examples(oracle.oracle_data,
                                                    train_pos, train_neg))
        task, describe = prepared.task, prepared.describe
        sc = list(task.set_c)
        random.Random(seed).shuffle(sc)
        task = replace(task, set_c=sc)

        name_to_aid = {}
        for aid in task.set_c:
            name_to_aid.setdefault(describe.get_description(aid), aid)
        aid_to_name = {v: k for k, v in name_to_aid.items()}
        unmapped = [n for n in bprime_names if n not in name_to_aid]
        if unmapped:
            raise SystemExit(f"FAIL {cell.cell} f{idx}: {len(unmapped)} of B' did not map "
                             f"to an assumption id, e.g. {unmapped[:3]}")
        bprime = [name_to_aid[n] for n in bprime_names]

        prepared_ne = sorted(describe.get_description(a) for a in task.set_neg_tv)
        stored_ne = sorted(ids_of(fold.get('ne_constraints') or [])
                           + ids_of(fold.get('redundant_ne_constraints') or []))

        ne_ids = set(task.set_neg_tv)

        def reduce_full(walk):
            _, kb = reducer.reduce(walk, list(task.set_neg_tv),
                                   list(task.set_b), task.negation_map)
            return ([aid_to_name[a] for a in kb if a in aid_to_name],
                    [describe.get_description(a) for a in kb if a in ne_ids])

        def reduce_in(walk):
            return reduce_full(walk)[0]

        checker = build_checker(task, SolverBackend.from_flags(use_incremental=True),
                                'glucose4')
        try:
            reducer = Reduce(checker)
            per_perm, per_counts = [], []
            for p in range(n_perms):
                order = list(bprime)
                random.Random(1000 * idx + p).shuffle(order)
                scores, counts = score(reduce_in(order), fold, comparator)
                per_perm.append(scores)
                per_counts.append(counts)
            replayed, replayed_ne = reduce_full([name_to_aid[n] for n in redundant_names]
                                                + [name_to_aid[n] for n in kb_names])
        finally:
            checker.cleanup()
        shipped, shipped_counts = score(kb_names, fold, comparator)

        rows.append({'model': cell.cell, 'fold': idx, 'usable': fold_usable(fold),
                     'n_perms': n_perms, 'perms': per_perm,
                     'perm_semantic_counts': per_counts,
                     'shipped': shipped, 'shipped_semantic_counts': shipped_counts,
                     'n_bprime': len(bprime),
                     'ne_match': prepared_ne == stored_ne,
                     'replay_matches_kb': (
                         sorted(replayed) == sorted(kb_names)
                         and sorted(replayed_ne)
                         == sorted(ids_of(fold.get('ne_constraints') or [])))})
        flags = [k for k in ('ne_match', 'replay_matches_kb') if not rows[-1][k]]
        print(f"  {cell.cell} f{idx}: |B'|={len(bprime)}, {n_perms} permutations"
              f"{'' if rows[-1]['usable'] else ' (unusable)'}"
              f"{' CHECK FAILED: ' + ', '.join(flags) if flags else ''}", flush=True)
    return rows


def f1(precision, recall):
    return 0.0 if (precision + recall) == 0 else 2 * precision * recall / (precision + recall)


def pr_spread(row, tier):
    """Round 1's spread: the larger of the P and R ranges over the orders."""
    return max(max(p[tier][i] for p in row['perms']) - min(p[tier][i] for p in row['perms'])
               for i in (0, 1))


def f1_spread(row, tier):
    """How far one tier's F1 travels over the orders: the figure the article quotes."""
    scores = [f1(*p[tier]) for p in row['perms']]
    return max(scores) - min(scores)


def summarize(rows, threshold=DEGENERATE_THRESHOLD):
    """Over usable folds only; None when there are none."""
    rows = [r for r in rows if r['usable']]
    if not rows:
        return None
    ratios = [pr_spread(r, 'description') / pr_spread(r, 'semantic')
              for r in rows if pr_spread(r, 'semantic') > 0]
    out = {
        # Round 1's block, which was written by hand; recomputed here.
        'folds': len(rows),
        'permutations_per_fold': rows[0]['n_perms'],
        'folds_whose_score_moved': sum(
            1 for r in rows if any(pr_spread(r, t) > 0 for t in TIERS)),
        'max_description_spread': round(max(pr_spread(r, 'description') for r in rows), 4),
        'max_semantic_spread': round(max(pr_spread(r, 'semantic') for r in rows), 4),
        'desc_over_sem_ratio_median': round(statistics.median(ratios), 4) if ratios else None,
        'desc_over_sem_ratio_n_finite': len(ratios),
        'folds_with_zero_semantic_spread': sum(
            1 for r in rows if pr_spread(r, 'semantic') == 0),
        'f1_threshold': threshold,
        'f1_spread': {},
    }
    for tier in TIERS:
        spreads = [(r['model'], r['fold'], f1_spread(r, tier)) for r in rows]
        above = [(m, f, s) for m, f, s in spreads if s > threshold]
        others = [s for _m, _f, s in spreads if s <= threshold]
        out['f1_spread'][tier] = {
            'median': statistics.median(s for _m, _f, s in spreads),
            'max': max(s for _m, _f, s in spreads),
            'above_threshold': [{'model': m, 'fold': f, 'spread': s} for m, f, s in above],
            'others_median': statistics.median(others) if others else None,
            'others_max': max(others) if others else None,
        }
    return out


def git_commit():
    try:
        return subprocess.run(['git', 'rev-parse', '--short', 'HEAD'], cwd=REPO,
                              capture_output=True, text=True, check=True).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return None


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--cv-dirs', nargs='+', required=True)
    ap.add_argument('--inputs', default=str(REPO / 'data'),
                    help='directory holding bias/, examples/ and folds/ (default: data)')
    ap.add_argument('--perms', type=int, default=20)
    ap.add_argument('--cells', nargs='+',
                    help="restrict to these model names, e.g. fqa_rs_2n")
    ap.add_argument('--out', required=True)
    args = ap.parse_args(argv)

    files = [cv for d in args.cv_dirs for cv in Path(d).rglob('*_cv_*.json')]
    by_kb = resolve_cells(files, Path(args.inputs), args.cells)
    check_bprime_sizes(by_kb)
    out = Path(args.out)
    # Before measuring: a missing directory used to lose the whole run at the end.
    out.parent.mkdir(parents=True, exist_ok=True)

    rows = []
    for kb, cells in by_kb.items():
        print(f"{kb}: {len(cells)} cell(s)", flush=True)
        target = cells[0].target
        oracle = FMOracle(str(target), use_incremental=False)
        try:
            model_kb = (ConGenModelBuilder
                        .from_bias(str(cells[0].bias))
                        .with_oracle_data(oracle.oracle_data).build())
            comparator = KBComparator(GroundTruthData.from_uvl(target),
                                      BiasIO.load_from_json(str(cells[0].bias)))
            for cell in cells:
                rows += run_cell(cell, model_kb, comparator, oracle, args.perms)
        finally:
            oracle.cleanup()

    if not rows:
        print('FAIL: no folds measured', file=sys.stderr)
        return 1

    write_json_atomic(out, {
        'provenance': {
            'script': 'apps/sosym_r1/measure_reduce_order_sensitivity.py',
            'commit': git_commit(),
            'measured': datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'),
            'command': ' '.join(['measure_reduce_order_sensitivity.py',
                                 *(argv if argv is not None else sys.argv[1:])]),
            'sources': [shown(Path(d)) for d in args.cv_dirs],
            'inputs': shown(Path(args.inputs)),
            'cells': sorted({r['model'] for r in rows}),
            'determinism': "Each fold's example shuffle uses that fold's committed "
                           "shuffle_seeds; order p of fold i uses Random(1000*i + p).",
            'method': "B' = kb_constraints u redundant_constraints, gated against n_mss. "
                      "Only B' is permuted; the memorized negative-example constraints "
                      "stay first, as the shipped code assembles them.",
            'environment': {'python': platform.python_version(),
                            'platform': platform.platform()},
        },
        'summary': summarize(rows),
        'folds': rows,
    })
    report(rows)
    failed = [f"{r['model']} f{r['fold']}: {k}" for r in rows
              for k in ('ne_match', 'replay_matches_kb') if not r[k]]
    if failed:
        print('\nFAIL: the measurement does not replay the sweep on\n  '
              + '\n  '.join(failed), file=sys.stderr)
        return 1
    print(f'\n{len(rows)} folds -> {out}')
    return 0


def report(rows):
    print(f"\n=== spread of the SCORE over Reduce input order "
          f"({len(rows)} folds, {rows[0]['n_perms'] if rows else 0} permutations each) ===")
    print(f"{'cell':<26}{'tier':<13}{'metric':<4}{'mean':>9}{'sd':>8}"
          f"{'min':>9}{'max':>9}{'range':>8}{'shipped':>9}{'pctile':>8}")
    ratios = []
    for r in rows:
        cell = f"{r['model']} f{r['fold']}"
        spread = {}
        for tier in TIERS:
            for i, met in enumerate(('P', 'R')):
                vals = [p[tier][i] for p in r['perms']]
                lo, hi = min(vals), max(vals)
                ship = r['shipped'][tier][i]
                below = sum(1 for v in vals if v < ship) / len(vals)
                print(f"{cell:<26}{tier:<13}{met:<4}{statistics.mean(vals):>9.4f}"
                      f"{(statistics.pstdev(vals) if len(vals) > 1 else 0.0):>8.4f}"
                      f"{lo:>9.4f}{hi:>9.4f}{hi - lo:>8.4f}{ship:>9.4f}"
                      f"{below:>8.2f}")
                spread.setdefault(tier, []).append(hi - lo)
        d, s = max(spread['description']), max(spread['semantic'])
        ratios.append((cell, d, s, (d / s) if s > 0 else float('inf')))
    print(f"\n=== description : semantic spread ratio (the finding) ===")
    print(f"{'cell':<26}{'desc range':>12}{'sem range':>12}{'ratio':>10}")
    for cell, d, s, ratio in ratios:
        print(f"{cell:<26}{d:>12.4f}{s:>12.4f}"
              f"{('inf' if ratio == float('inf') else f'{ratio:.1f}x'):>10}")
    finite = [x[3] for x in ratios if x[3] != float('inf')]
    inf_n = sum(1 for x in ratios if x[3] == float('inf'))
    if finite:
        print(f"\nfinite ratios: n={len(finite)} median {statistics.median(finite):.1f}x "
              f"range {min(finite):.1f}x-{max(finite):.1f}x"
              f"{f'; {inf_n} cells had ZERO semantic spread' if inf_n else ''}")


if __name__ == '__main__':
    sys.exit(main())
