"""Secondary scoring: the learned constraints plus the clauses the algorithm added itself."""
import json

import pytest

pytest.importorskip("scipy")

from apps.sosym_r1 import significance_tests as sig  # noqa: E402
from apps.sosym_r2 import secondary_scoring as sec  # noqa: E402
from apps.sosym_r2.secondary_significance import compare  # noqa: E402
from conacq.eval.kb_comparator import KBComparator  # noqa: E402
from tests.resource_paths import BIAS_PATH, DATA_DIR, FM_PATH  # noqa: E402

CV_FILE = DATA_DIR / 'results_sosym_r2' / 'r1_rescore' / 'congen' / 'REAL-FM-7_rs_3n_cv_incremental.json'
WRONG = [-2, -3]         # excludes valid configurations of REAL-FM-7


@pytest.fixture(scope='module')
def comparator():
    return KBComparator.from_files(FM_PATH, BIAS_PATH)


@pytest.fixture
def fold():
    f = json.loads(CV_FILE.read_text())['folds'][0]
    f['ne_clauses'], f['fallback_clauses'] = [], []
    return f


@pytest.fixture
def entailed(comparator, fold):
    """A clause the target implies, which is neither learned nor given."""
    known = {frozenset(c) for c in sec.learned_clauses(fold, comparator.bias)}
    clause = next(list(c) + [v] for c in comparator.ground_truth.clauses for v in (5, 6, 7, 8)
                  if len(c) == 2 and v not in map(abs, c) and frozenset([*c, v]) not in known)
    return clause


def test_no_extra_clause_gives_the_main_scores(comparator, fold):
    row = sec.score_fold(fold, comparator)
    m = fold['evaluation']['semantic']['metrics']
    assert (row['main_P'], row['main_R'], row['main_F1']) == (
        m['precision'], m['recall'], m['f1_score'])
    assert (row['sec_P'], row['sec_R'], row['sec_F1']) == (
        m['precision'], m['recall'], m['f1_score'])
    assert row['n_extra'] == row['n_counted'] == 0


@pytest.mark.parametrize('field', ['ne_clauses', 'fallback_clauses'])
def test_one_entailed_and_one_wrong_clause_move_precision(comparator, fold, entailed, field):
    s = fold['evaluation']['semantic']['standard_precision']
    n, ok = s['n_kb_checked'], s['n_kb_entailed']

    fold[field] = [entailed]
    assert sec.score_fold(fold, comparator)['sec_P'] == (ok + 1) / (n + 1)
    fold[field] = [WRONG]
    assert sec.score_fold(fold, comparator)['sec_P'] == ok / (n + 1)
    fold[field] = [entailed, WRONG]
    row = sec.score_fold(fold, comparator)
    assert row['sec_P'] == (ok + 1) / (n + 2)
    assert row['main_P'] == ok / n                    # the main score does not move


def test_repeated_learned_and_background_clauses_are_dropped_and_counted(
        comparator, fold, entailed):
    learned = sec.learned_clauses(fold, comparator.bias)[0]
    background = fold['bg_clauses'][0]
    fold['fallback_clauses'] = [entailed, entailed[::-1], learned[::-1], background]
    row = sec.score_fold(fold, comparator)
    assert (row['n_extra'], row['n_counted']) == (4, 1)
    assert (row['dropped_repeated'], row['dropped_learned'], row['dropped_background']) == (1, 1, 1)


def test_stored_main_score_that_does_not_recompute_is_refused(comparator, fold):
    fold['evaluation']['semantic']['metrics']['recall'] += 0.01
    with pytest.raises(ValueError, match='main score'):
        sec.score_fold(fold, comparator)


def test_unusable_fold_has_no_score(comparator, fold):
    fold['evaluation'] = {'usable': False}
    row = sec.score_fold(fold, comparator)
    assert row['usable'] is False
    assert row['main_F1'] is None and row['sec_F1'] is None


def _cells(n, cg, eo, ef):
    c = lambda v, s: sig.Cell(v, source=s)  # noqa: E731
    return {f'm{i}_ff': {'cg': c(cg + i / 1000, 'congen'), 'cg_desc': c(.2 + i / 500, 'congen'),
                         'eo': c(eo, 'example_only'), 'ef': c(ef - i / 700, 'example_first')}
            for i in range(n)}


def test_only_the_two_iterative_claims_take_the_secondary_values():
    main = _cells(12, .8, .1, .5)
    second = {(cell, side): main[cell][side].value + (.45 if side == 'ef' else 0)
              for cell in main for side in ('cg', 'eo', 'ef')}
    out = {r['name'].split()[0]: r for r in compare(main, second)}
    assert set(out) == {'1a', '1b'}
    assert out['1a']['main']['median'] == out['1a']['secondary']['median']
    assert not out['1a']['differs']
    assert out['1b']['main']['median'] > 0 > out['1b']['secondary']['median']
    assert out['1b']['differs']
    # Same family size on both sides: claims 3 and 5 keep their main p-values.
    for r in out.values():
        for side in ('main', 'secondary'):
            assert r[side]['holm'] >= r[side]['p']


def test_a_paired_cell_without_a_secondary_value_is_refused():
    main = _cells(12, .8, .1, .5)
    with pytest.raises(KeyError):
        compare(main, {})
