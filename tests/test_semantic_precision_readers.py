"""Readers of the semantic tier's precision, on the two cases Round 2 introduced.

1. An UNUSABLE fold: the delivered theory contradicts the root axiom, so the scorer
   stores ``{"usable": false, "unusable_reason": ..., "scorer_commit": ...}`` and no
   tier at all. It is left out of every quality mean (accuracy, tiers, |KB|) and
   counted; cost keeps it.
2. An UNDEFINED precision: the learned KB is empty, so the semantic precision is
   ``None``. It is left out of the precision mean and counted, never read as 0.
   (F1 is 0 by convention on an empty KB, and is stored as such.)

A cell with no value left prints as undefined, never as 0.

Every result document here is synthetic and written to ``tmp_path``. The gate
modules are driven through their own ``run`` with a ``check`` that records what it
is given and stops at the claim under test, so the path exercised is the one the
paper gate runs.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / 'apps' / 'sosym_r1'))

from apps import extract_results as er  # noqa: E402
import revision_cabsc_condition as cabsc  # noqa: E402
import revision_headline_claims as headline  # noqa: E402
import revision_minimal_review as review  # noqa: E402
import revision_order_and_working_example as order  # noqa: E402

R1 = Path('data') / 'results_sosym_r1'
UND = '--'                      # a cell with no value left; never 0
UNUSABLE_EVALUATION = {'usable': False, 'unusable_reason': 'inconsistent_with_root',
                       'scorer_commit': '0123456789abcdef0123456789abcdef01234567'}


# --------------------------------------------------------------------------- builders
def _f1(precision: float | None, recall: float) -> float:
    if precision is None or precision + recall == 0:
        return 0.0
    return 2 * precision * recall / (precision + recall)


def _tier(precision: float | None, recall: float, tp: int, fp: int, fn: int) -> dict:
    return {'metrics': {'accuracy': 0.5, 'precision': precision, 'recall': recall,
                        'f1_score': _f1(precision, recall), 'true_positives': tp,
                        'false_positives': fp, 'false_negatives': fn}}


def _common(index: int, accuracy: float, n_kb: int) -> dict:
    """The keys a fold carries whatever its evaluation says."""
    return {
        'fold_index': index,
        'accuracy': accuracy,
        'metrics': {'accuracy': accuracy, 'precision': 1.0, 'recall': accuracy,
                    'f1_score': _f1(1.0, accuracy), 'specificity': 1.0,
                    'true_positives': 1, 'true_negatives': 1,
                    'false_positives': 0, 'false_negatives': 1},
        'statistics': {'n_bias': 100, 'n_mss': 2 * n_kb, 'n_kb': n_kb, 'n_ne': 0},
        'kb_constraints': [f'c{j}' for j in range(n_kb)],
        'train_size': {'positive': 2, 'negative': 2},
        'test_size': {'positive': 1, 'negative': 1},
        'performance': {'runtime_ms': 10.0, 'redundancy_consistency_checks': 5,
                        'profiler': {'paper_consistency_checks': 7}},
    }


def usable_fold(index: int, precision: float | None, recall: float = 1.0,
                accuracy: float = 0.5, n_kb: int = 4) -> dict:
    fold = _common(index, accuracy, n_kb)
    tp, fp, fn = (2, 2, 0) if precision is not None else (0, 0, 3)
    fold['evaluation'] = {
        'description': _tier(0.1, 0.1, 1, 9, 9),
        'clause': _tier(0.2, 0.2, 1, 4, 4),
        'semantic': _tier(precision, recall, tp, fp, fn),
        'exact_equiv': 0,
    }
    return fold


def unusable_fold(index: int, accuracy: float = 1.0, n_kb: int = 40) -> dict:
    """The Round 2 shape: the run's own figures are there, the scorer's tiers are not.

    Its accuracy and |KB| are chosen so that a mean that includes it moves visibly.
    """
    fold = _common(index, accuracy, n_kb)
    fold['evaluation'] = dict(UNUSABLE_EVALUATION)
    return fold


def cv_doc(folds: list[dict]) -> dict:
    """A CV result as the run writes it, aggregates over EVERY fold (it cannot know)."""
    accs = [f['accuracy'] for f in folds]
    mean = sum(accs) / len(accs)
    return {
        'n_folds': len(folds), 'folds': folds, 'fold_accuracies': accs,
        'mean_accuracy': mean, 'std_accuracy': 0.25, 'total_runtime_ms': 30.0,
        'intersected_kb': {'n_kb': 0},
        'performance': {
            'runtime': {'mean_ms': 10.0, 'std_ms': 0.0},
            'consistency_checks': {'mean': 7.0, 'std': 0.0},
            'memory': {'max_mb': 1.0},
            'kb_size': {'n_mss_mean': sum(f['statistics']['n_mss'] for f in folds) / len(folds),
                        'n_kb_mean': sum(f['statistics']['n_kb'] for f in folds) / len(folds)},
        },
        'summary': {'exact_equiv': {'attained': 0, 'scored': len(folds)}},
    }


def write(path: Path, doc) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(doc))


class Stop(Exception):
    """Raised by the recording ``check`` once the claim under test has been checked."""


def recorder(stop_at: str):
    seen: dict[str, object] = {}

    def check(name, got, want, tol=None):
        seen[name] = got
        if name == stop_at:
            raise Stop

    return seen, check


# ----------------------------------------------------------------- extract_results
def _one_cell(tmp_path: Path, folds: list[dict]) -> er.CVResult:
    write(tmp_path / 'congen' / 'REAL-FM-7_rs_1n_cv_incremental.json', cv_doc(folds))
    return er.load_all_results(tmp_path)['REAL-FM-7']['rs_1n']['incremental']


def _row(table: str, label: str) -> list[str]:
    line = next(l for l in table.splitlines() if l.startswith(f'| {label} |'))
    return [c.strip() for c in line.strip('|').split('|')]


def test_extract_results_leaves_an_unusable_fold_out_of_quality_means(tmp_path):
    r = _one_cell(tmp_path, [usable_fold(0, 0.5), unusable_fold(1)])
    assert r.mean_accuracy == pytest.approx(0.5)      # not 0.75, the run's own mean
    assert r.n_kb_mean == pytest.approx(4)            # not 22
    assert r.sem_precision == pytest.approx(0.5)
    assert r.runtime_mean_ms == pytest.approx(10.0)   # cost keeps the fold
    assert r.n_unusable == 1
    note = er.generate_excluded_folds_md({'REAL-FM-7': {'rs_1n': {'incremental': r}}},
                                         'incremental')
    assert '| ConGen | REAL-FM-7 | rs_1n | 1 | 0 |' in note


def test_extract_results_prints_an_all_unusable_cell_as_undefined(tmp_path):
    r = _one_cell(tmp_path, [unusable_fold(0), unusable_fold(1)])
    results = {'REAL-FM-7': {'rs_1n': {'incremental': r}}}
    accuracy = er.generate_accuracy_table(results, 'incremental', 'md')
    assert _row(accuracy, 'KB1')[1] == UND   # not 1.0000, an unusable mean
    prf = er.generate_semantic_prf_table(results, 'incremental', 'md')
    assert _row(prf, 'KB1')[1] == '/'.join([UND] * 3)


def test_extract_results_leaves_an_undefined_precision_out_and_counts_it(tmp_path):
    r = _one_cell(tmp_path, [usable_fold(0, 0.5), usable_fold(1, None, recall=0.0)])
    results = {'REAL-FM-7': {'rs_1n': {'incremental': r}}}
    per_fold = er.generate_semantic_folds_md(results, 'incremental')
    rows = [l for l in per_fold.splitlines() if l.startswith('| ConGen |')]
    assert [c.strip() for c in rows[1].strip('|').split('|')][9] == UND
    assert r.sem_precision == pytest.approx(0.5)      # not 0.25
    assert r.sem_precision_undefined == 1
    note = er.generate_excluded_folds_md(results, 'incremental')
    assert '| ConGen | REAL-FM-7 | rs_1n | 0 | 1 |' in note


def test_extract_results_prints_a_cell_with_no_defined_precision_as_undefined(tmp_path):
    r = _one_cell(tmp_path, [usable_fold(0, None, recall=0.0)])
    prf = er.generate_semantic_prf_table({'REAL-FM-7': {'rs_1n': {'incremental': r}}},
                                         'incremental', 'md')
    assert _row(prf, 'KB1')[1] == f'0.00/{UND}/0.00'


def test_extract_results_reads_an_undefined_intersected_precision_as_undefined(tmp_path):
    fold = _common(0, 0.5, 0)                         # no embedded evaluation
    write(tmp_path / 'REAL-FM-7_rs_1n_cv_incremental.json', cv_doc([fold]))
    write(tmp_path / 'REAL-FM-7_rs_1n_incremental_intersected_kb_eval.json',
          {'evaluation': {'semantic': _tier(None, 0.0, 0, 0, 3)}})
    results = er.load_all_results(tmp_path)
    prf = er.generate_semantic_prf_table(results, 'incremental', 'md')
    assert _row(prf, 'KB1')[1] == f'0.00/{UND}/0.00'


# -------------------------------------------------------------- revision_headline_claims
def _headline(tmp_path: Path, folds: list[dict]):
    write(tmp_path / R1 / 'congen' / 'REAL-FM-7_rs_1n_cv_incremental.json', cv_doc(folds))
    seen, check = recorder('   ... the closest any of them gets, as printed')
    with pytest.raises(Stop):
        headline.run(check, tmp_path)
    return seen


def test_headline_claims_leave_an_unusable_fold_out(tmp_path, capsys):
    seen = _headline(tmp_path, [usable_fold(0, 0.5), unusable_fold(1)])
    assert seen['   ... the closest any of them gets, as printed'] == 0.5
    assert seen['S6.2.4: folds behind the saturated combinations'] == 1
    assert '1 unusable fold(s) left out' in capsys.readouterr().out


def test_headline_claims_leave_an_undefined_precision_out(tmp_path, capsys):
    seen = _headline(tmp_path, [usable_fold(0, 0.5), usable_fold(1, None, recall=0.0)])
    assert seen['   ... the closest any of them gets, as printed'] == 0.5
    assert '1 fold(s) with undefined semantic precision' in capsys.readouterr().out


# -------------------------------------------------------------- revision_minimal_review
def _review(tmp_path: Path, folds: list[dict]):
    for stem, _label in review.KBS:
        write(tmp_path / review.EXAMPLES / f'{stem}_2cov.json', {'positive': []})
        for sampling in review.SAMPLINGS:
            if (stem, sampling) not in review.NOT_RUN:
                write(tmp_path / review.CONGEN / f'{stem}_{sampling}_cv_incremental.json',
                      cv_doc(folds))
    seen, check = recorder('folds reaching exact equivalence, as S6.4 says')
    with pytest.raises(Stop):
        review.run(check, tmp_path)
    return seen


def test_minimal_review_leaves_an_unusable_fold_out(tmp_path, capsys):
    seen = _review(tmp_path, [usable_fold(0, 0.5), unusable_fold(1)])
    assert seen['   ... the closest any combination gets, as printed'] == '0.500'
    assert seen['folds scored for accuracy'] == 28
    assert '28 unusable fold(s) left out' in capsys.readouterr().out


def test_minimal_review_leaves_an_undefined_precision_out(tmp_path, capsys):
    seen = _review(tmp_path, [usable_fold(0, 0.5), usable_fold(1, None, recall=0.0)])
    assert seen['   ... the closest any combination gets, as printed'] == '0.500'
    out = capsys.readouterr().out
    assert '28 fold(s) with undefined semantic precision' in out
    assert 'note: 0 of 84 folds reach semantic precision' in out


# -------------------------------------------------- revision_order_and_working_example
def _perms(semantic: list[tuple[float | None, float]], description: list[tuple]) -> list:
    return [{'description': list(d), 'clause': [0.2, 0.2], 'semantic': list(s)}
            for s, d in zip(semantic, description)]


def _order(tmp_path: Path, rows: list[dict], folds: list[dict]):
    write(tmp_path / R1 / 'order_sensitivity' / 'order_sensitivity.json', {'folds': rows})
    write(tmp_path / R1 / 'congen' / 'arcade-game_rs_1n_cv_incremental.json', cv_doc(folds))
    seen, check = recorder('KB3 RS(n): semantic F1, mean over folds')
    with pytest.raises(Stop):
        order.run(check, tmp_path)
    return seen


def test_order_sensitivity_leaves_an_unusable_fold_out(tmp_path, capsys):
    rows = [{'model': 'arcade-game_rs_1n', 'fold': 0,
             'perms': _perms([(0.5, 1.0), (0.5, 1.0)], [(0.1, 0.1), (0.2, 0.2)])},
            {'model': 'arcade-game_rs_1n', 'fold': 1, 'usable': False,
             'perms': _perms([(0.5, 1.0), (0.5, 1.0)], [(0.0, 0.0), (1.0, 1.0)])}]
    seen = _order(tmp_path, rows, [usable_fold(0, 0.5), unusable_fold(1)])
    assert seen['folds measured'] == 1
    assert seen['description F1 spread, at most, over ALL folds'] == 0.1
    assert seen['KB3 RS(n): semantic F1, mean over folds'] == round(_f1(0.5, 1.0), 3)
    assert 'unusable fold(s) left out' in capsys.readouterr().out


def test_order_sensitivity_reads_an_undefined_precision_as_f1_zero(tmp_path):
    rows = [{'model': 'arcade-game_rs_1n', 'fold': 0,
             'perms': _perms([(None, 0.0), (0.04, 0.04)], [(0.1, 0.1), (0.1, 0.1)])}]
    seen = _order(tmp_path, rows, [usable_fold(0, 0.5)])
    assert seen['semantic F1 spread outside those twelve, at most'] == 0.04


# --------------------------------------------------------------- revision_cabsc_condition
def _cabsc_row(fold: int, kb: tuple, bprime: tuple, usable: bool | None = None) -> dict:
    row = {'model': 'arcade-game_rs_3n', 'fold': fold, 'n_bprime': 10, 'n_kb': 5,
           'n_train_pos': 1, 'n_a': 10, 'n_bias': 100, 'a_minus_bprime': [],
           'equivalent_to_kb': {'given_bg_and_ne': True, 'bg_on_the_left_only': True},
           'kb': {'semantic': list(kb)}, 'bprime': {'semantic': list(bprime)}}
    if usable is not None:
        row['usable'] = usable
    return row


def _cabsc(tmp_path: Path, rows: list[dict], folds: list[dict]):
    write(tmp_path / cabsc.MEASUREMENT, {'folds': rows})
    for stem, sampling in cabsc.PAPER_SIZE_FACTOR_CELLS:
        write(tmp_path / R1 / 'congen' / f'{stem}_{sampling}_cv_incremental.json',
              cv_doc(folds))
    table = tmp_path / cabsc.TABLE_11
    table.parent.mkdir(parents=True, exist_ok=True)
    table.write_text('RS($3n$) & 1 & 1 & 1 & 1 & 314 & 224 & 1 & 1 & 1 & 1 \\\\\n'
                     '2-COV & 1 & 1 & 1 & 1 & 1 & 1 & 1 & 1 & 6{,}634 & 7 \\\\\n')
    seen, check = recorder('semantic F1 difference at its largest, as printed')
    with pytest.raises(Stop):
        cabsc.run(check, tmp_path)
    return seen


def test_cabsc_condition_leaves_an_unusable_fold_out(tmp_path, capsys):
    rows = [_cabsc_row(0, (0.5, 1.0), (0.25, 1.0)),
            _cabsc_row(1, (1.0, 1.0), (0.0, 0.0), usable=False)]
    folds = [usable_fold(0, 0.5, n_kb=4), unusable_fold(1, n_kb=40)]
    seen = _cabsc(tmp_path, rows, folds)
    assert seen['folds measured'] == 2               # the measurement covers every fold
    assert cabsc.table11_printed(tmp_path)[('arcade-game', 'rs_3n')] == (8, 4)
    want = cabsc.half_up(abs(_f1(0.25, 1.0) - _f1(0.5, 1.0)), 3)
    assert seen['semantic F1 difference at its largest, as printed'] == want
    assert 'unusable fold(s) left out' in capsys.readouterr().out


def test_cabsc_condition_reads_an_undefined_precision_as_f1_zero(tmp_path):
    rows = [_cabsc_row(0, (None, 0.0), (0.25, 1.0))]
    seen = _cabsc(tmp_path, rows, [usable_fold(0, 0.5)])
    want = cabsc.half_up(_f1(0.25, 1.0), 3)
    assert seen['semantic F1 difference at its largest, as printed'] == want


# ------------------------------------------- recompute only where a fold is unusable
def _committed_cells():
    """Every committed CV result whose folds are all usable and scored."""
    out = []
    for p in sorted({*REPO.glob('data/results_sosym_r1/**/*_cv_incremental*.json'),
                     *REPO.glob('data/results_sosym_r2/**/*_cv_incremental*.json')}):
        try:
            d = json.loads(p.read_text())
        except ValueError:
            continue
        fs = d.get('folds') or []
        if fs and all(f.get('evaluation') is not None and er.usable(f) for f in fs):
            out.append((p.relative_to(REPO), d))
    return out


def test_recomputing_a_cell_without_unusable_folds_gives_the_stored_values():
    """extract_results recomputes accuracy, its SD and |MSS| only where a cell has an
    unusable fold. The rule is sound only if the recompute is the run's own formula:
    on cells with no unusable fold it must give the stored values bit for bit, so a
    recomputed cell and a stored one are never on different bases."""
    cells = _committed_cells()
    assert len(cells) > 200
    off = []
    for path, d in cells:
        acc, sd, mss, _kb = er.fold_aggregates(d['folds'])
        stored = ((d.get('performance') or {}).get('kb_size') or {})
        for name, got, want in (('mean_accuracy', acc, d.get('mean_accuracy')),
                                ('std_accuracy', sd, d.get('std_accuracy')),
                                ('n_mss_mean', mss, stored.get('n_mss_mean'))):
            if want is not None and got != want:
                off.append(f'{path} {name}: {got!r} != {want!r}')
    assert off == []


def _fold_mean_n_kb(folds):
    kept = [f['statistics']['n_kb'] for f in folds if er.usable(f)]
    return sum(kept) / len(kept) if kept else None


def test_round_one_kb_size_is_the_stored_aggregate_which_counts_retained_ne():
    """Round 1's results_tables print the stored performance.kb_size.n_kb_mean
    (reproduce_tables_sosym.sh passes --kb-size stored) and stay byte-identical. That
    aggregate is len(Reduce's output), so since ff4566b it also counts the memorized
    negative examples Reduce retained: on every Round 1 ConGen cell it equals the fold
    mean of len(kb_constraints) + len(ne_constraints), not the article's |KB|."""
    cells = sorted((REPO / R1 / 'congen').glob('*_cv_incremental.json'))
    assert len(cells) == 28
    with_ne = 0
    for path in cells:
        d = json.loads(path.read_text())
        stored = d['performance']['kb_size']['n_kb_mean']
        assert er.load_cv_result(path, er.KB_STORED).n_kb_mean == stored, path.name
        folds = d['folds']
        assert stored == pytest.approx(
            sum(len(f['kb_constraints']) + len(f.get('ne_constraints') or []) for f in folds)
            / len(folds), abs=1e-9), path.name
        with_ne += stored != _fold_mean_n_kb(folds)
    assert with_ne == 19          # the cells where Reduce kept a negative example


def test_round_one_results_tables_regenerate_byte_identical(tmp_path):
    import subprocess
    subprocess.run([sys.executable, '-m', 'apps.extract_results', '--results-dir', str(R1),
                    '--output-dir', str(tmp_path), '--kb-size', 'stored'],
                   cwd=REPO, check=True, capture_output=True,
                   env={**__import__('os').environ, 'PYTHONPATH': str(REPO)})
    for name in ('results_tables.md', 'results_tables.tex'):
        assert (tmp_path / name).read_bytes() == (REPO / R1 / 'tables' / name).read_bytes()


def test_round_two_kb_size_is_the_per_fold_mean_over_usable_folds():
    """From Round 2 on, |KB| is the fold mean of statistics.n_kb over usable folds, as
    the article prints it, whatever the stored aggregate says."""
    paths = sorted({*REPO.glob('data/results_sosym_r2/**/*_cv_incremental*.json')})
    seen_ne = seen_unusable = 0
    for path in paths:
        d = json.loads(path.read_text())
        folds = d.get('folds') or []
        if not folds or any(f.get('evaluation') is None for f in folds):
            continue
        r = er.load_cv_result(path)
        if r is None:
            continue
        want = _fold_mean_n_kb(folds)
        assert r.n_kb_mean == want, path
        stored = ((d.get('performance') or {}).get('kb_size') or {}).get('n_kb_mean')
        seen_ne += stored is not None and stored != want
        seen_unusable += any(not er.usable(f) for f in folds)
    assert seen_ne >= 24 and seen_unusable >= 1   # both cases are exercised


# ------------------------------------------------ check_paper_numbers, section 4
def test_check_paper_numbers_leaves_unusable_folds_out_of_the_accuracy_comparison(tmp_path):
    """Section 4 compares each cell's mean accuracy with the accept-everything share.
    An unusable fold is left out of both means and counted. Here the usable fold is
    above the baseline (0.9 vs 0.5) and the unusable one far below (0.0 vs 0.9), so
    reading it would put the cell below the baseline."""
    import subprocess

    def fold(i, acc, pos, neg, unusable):
        return {'fold_index': i, 'accuracy': acc,
                'test_size': {'positive': pos, 'negative': neg},
                'evaluation': dict(UNUSABLE_EVALUATION) if unusable else {}}
    write(tmp_path / 'congen' / 'X_rs_1n_cv_incremental.json',
          {'folds': [fold(0, 0.9, 5, 5, False), fold(1, 0.0, 9, 1, True)]})
    out = subprocess.run(
        [sys.executable, str(REPO / 'apps' / 'sosym_r1' / 'check_paper_numbers.py'),
         '--tree', str(tmp_path)],
        cwd=REPO, capture_output=True, text=True,
        env={**__import__('os').environ, 'PYTHONPATH': str(REPO)}).stdout
    line = next(ln for ln in out.splitlines()
                if 'below the accept-everything baseline' in ln)
    assert 'got 0,' in line
    assert '1 unusable fold(s) left out of the accuracy comparison' in out
