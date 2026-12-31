"""ConGen with raw negatives against its other runs: pairing, equivalence, incomplete data."""
import csv

import pytest

from apps.sosym_r1.significance_tests import signed_rank_test
from apps.sosym_r2 import raw_ne_compare as cmp


class Bias:
    """Constraint i is the unit clause [i]; constraint 9 is (1 or 2)."""

    def has_constraint(self, cid):
        return True

    def get_clauses(self, cid):
        return [[1, 2]] if cid == 9 else [[cid]]


def fold(kb, ne=(), usable=True, **extra):
    return {'fold_index': 0, 'train_size': {'positive': 1}, 'test_size': {'positive': 1},
            'accuracy': 0.5, 'kb_constraints': list(kb), 'ne_constraints': list(ne),
            'ne_clauses': [list(c) for c in ne], 'bg_clauses': [[1]],
            'performance': {'profiler': {}},
            'evaluation': {} if usable else {'usable': False}, **extra}


@pytest.fixture
def toy_bias(monkeypatch):
    monkeypatch.setattr(cmp, 'load_bias', lambda stem: Bias())


@pytest.mark.parametrize('raw, reduced, same', [
    (fold([2, 3]), fold([2], ne=[[3]]), True),      # retained negated example counts
    (fold([2, 9]), fold([2]), True),                # redundant constraint changes nothing
    (fold([9]), fold([]), True),                    # follows from the root axiom alone
    (fold([2, 3]), fold([2]), False),
    (fold([2]), fold([2, 3]), False),
])
def test_equivalence_of_delivered_theories(raw, reduced, same):
    assert cmp.equivalent(raw, reduced, Bias()) is same


def test_unusable_fold_is_not_compared(toy_bias):
    row = cmp.fold_row('decisional', 'ff', fold([2], usable=False), fold([2]))
    assert (row['usable_raw'], row['usable_reduced']) == (False, True)
    assert row['equivalent'] is None and row['same_accuracy'] is None
    assert cmp.growth([row])['folds'] == []


def test_folds_of_different_splits_are_refused(toy_bias):
    with pytest.raises(ValueError, match='train_size'):
        cmp.fold_row('decisional', 'ff', fold([2], train_size={'positive': 2}), fold([2]))


def test_growth_counts_only_folds_with_a_retained_negative(toy_bias):
    rows = [cmp.fold_row('decisional', 'ff', fold([2, 3, 4]), fold([2], ne=[[3]])),
            cmp.fold_row('decisional', 'ff', fold([2, 3, 4]), fold([2]))]
    g = cmp.growth(rows)
    assert g['extra'] == [1] and g['growth'] == [1 / 2] and g['reduction'] == [1 / 3]


def test_paired_leaves_out_combinations_without_a_value():
    rows = [{'kb': 'KB1', 'sampling': s, 'f1_raw': a, 'f1_eo': b}
            for s, a, b in (('ff', .9, .5), ('rs_m', .3, .4), ('2cov', None, .4))]
    t = cmp.paired(rows, 'f1_eo')
    assert (t['n'], t['higher']) == (2, 1)
    assert t['not_higher'] == [('KB1 rs_m', .3, .4)] and t['close'] == []
    assert t['p'] == signed_rank_test([.9 - .5, .3 - .4])[1]


def test_missing_combination_is_named_and_blocks_the_summary(tmp_path, monkeypatch, capsys):
    rows, folds, missing = cmp.collect(['busybox-1.18.0'], root=tmp_path)
    assert rows == folds == []
    assert missing == ['KB5 rs_1n', 'KB5 rs_m', 'KB5 2cov', 'KB5 ff']
    monkeypatch.setattr(cmp, 'collect', lambda kbs: (rows, folds, missing))
    monkeypatch.setattr(cmp, 'RAW', tmp_path)
    assert cmp.main(['--write']) == 1
    assert 'KB5 rs_1n' in capsys.readouterr().err
    assert list(tmp_path.iterdir()) == []


def test_a_run_with_minimized_negatives_is_not_taken_for_a_raw_one(toy_bias):
    reduced = fold([2], performance={
        'profiler': {'shared_preprocessing_quickxplain_checks': 7}})
    with pytest.raises(ValueError, match='not a run with raw negatives'):
        cmp.fold_row('decisional', 'ff', reduced, fold([2]))


def test_fold_accuracy_is_compared(toy_bias):
    row = cmp.fold_row('decisional', 'ff', fold([2], accuracy=0.4), fold([2]))
    assert row['same_accuracy'] is False and row['equivalent'] is True


def combination(kb, sampling, start, usable_raw=3, usable_reduced=3):
    """Every value distinct, so a swapped column shows."""
    keys = ('p_raw', 'p_reduced', 'r_raw', 'r_reduced', 'f1_raw', 'f1_reduced', 'f1_eo',
            'f1_ef', 'acc_raw', 'acc_reduced')
    return {'kb': kb, 'sampling': sampling, 'usable_raw': usable_raw,
            'usable_reduced': usable_reduced,
            **{k: start + i / 100 for i, k in enumerate(keys)}, 'kb_raw': 12, 'kb_reduced': 7}


def test_report_names_every_exception(toy_bias):
    folds = [
        {**cmp.fold_row('REAL-FM-7', 'ff', fold([2, 3, 4]), fold([2], ne=[[3]])), 'fold': 0},
        {**cmp.fold_row('REAL-FM-7', 'ff', fold([2]), fold([2], accuracy=.1)), 'fold': 1},
        {**cmp.fold_row('decisional', 'rs_m', fold([2], usable=False), fold([2])), 'fold': 2}]
    rows = [combination('KB1', 'ff', .1), combination('KB7', 'rs_m', .5, 0, 1)]
    text = cmp.report(rows, folds, ['KB6 ff'], ['KB5 rs_2n'])
    assert ('| KB1 | ff | 3/3 | 0.100 | 0.110 | 0.120 | 0.130 | 0.140 | 0.150 | 0.160 | 0.170 '
            '| 0.180 | 0.190 | 12.0 | 7.0 |') in text
    for expected in (
            'usable folds differ between the two runs: KB7 rs_m.',
            'without a usable raw fold: KB7 rs_m.',
            'Not run in any setting: KB5 rs_2n.',
            'No scored raw result yet: KB6 ff.',
            'On 1 of 2 usable folds the raw theory is logically equivalent',
            'On 1 of 2 usable folds both have the same test-fold accuracy',
            'Not so: KB1 ff fold 0.', 'Not so: KB1 ff fold 1.',
            '| KB1 | 1 | +1 | +1 | +50.00% | +50.00% | +33.33% | +33.33% |',
            '| KB7 | 0 | -- |',
            '  - KB1 ff: raw 0.140, example-only 0.160, difference -0.0200',
            'differ by less than 0.01: none.',
            'higher on 0 of 2 combinations'):
        assert expected in text


def test_combinations_never_run_are_named():
    assert cmp.not_run(cmp.KB_STEMS) == ['KB5 rs_2n', 'KB5 rs_3n']


def test_committed_kb1_values():
    """Literals read from the ``summary`` blocks of the scored files."""
    rows, folds, missing = cmp.collect(['REAL-FM-7'])
    assert missing == [] and len(rows) == 6 and len(folds) == 18
    row = next(r for r in rows if r['sampling'] == 'rs_3n')
    expected = {'p_raw': .926219, 'p_reduced': .917065, 'r_raw': 1, 'r_reduced': .984848,
                'f1_raw': .960871, 'f1_reduced': .949063, 'acc_raw': .860317,
                'acc_reduced': .860317}
    assert {k: row[k] for k in expected} == pytest.approx(expected, abs=1e-6)
    of_cell = [f for f in folds if f['sampling'] == 'rs_3n']
    for side in ('raw', 'reduced'):
        assert row[f'kb_{side}'] == pytest.approx(sum(f[f'kb_{side}'] for f in of_cell) / 3)
    parsed = list(csv.DictReader(cmp.to_csv(rows).splitlines()))
    assert [p['sampling'] for p in parsed] == [r['sampling'] for r in rows]


def test_close_combinations_are_named_whichever_side_leads():
    rows = [{'kb': 'KB7', 'sampling': s, 'f1_raw': a, 'f1_eo': b}
            for s, a, b in (('rs_1n', .282, .276), ('rs_m', .270, .276), ('ff', .5, .2))]
    text = '\n'.join(cmp.exception_lines('example-only', cmp.paired(rows, 'f1_eo')))
    close = text.split('less than 0.01:')[1]
    assert 'KB7 rs_1n: raw 0.282, example-only 0.276, difference +0.0060' in close
    assert 'KB7 rs_m' in close and 'KB7 ff' not in close
