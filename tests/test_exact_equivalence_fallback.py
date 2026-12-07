"""Exact equivalence is a verdict on the DELIVERED theory, QuAcq's fallback clauses included.

A QuAcq v2/v2y fold delivers its learned constraints together with the ¬e⁻ clauses added
at each FindC collapse. Accuracy and the root-consistency gate already read both; an
equivalence verdict that left the fallback clauses out would be about another theory.
"""
import copy
import json

import pytest

from apps.run_compare import exact_equivalence
from conacq.eval.kb_comparator import KBComparator
from tests.resource_paths import BIAS_PATH, DATA_DIR, FM_PATH

# The one Round 1 ConGen fold that is exactly equivalent to its target.
CV_FILE = DATA_DIR / 'results_sosym_r1' / 'congen' / 'REAL-FM-7_rs_3n_cv_incremental.json'
NEEDED = 'c162'          # without it that fold's theory is no longer equivalent
WRONG = [-2, -3]         # excludes valid configurations of REAL-FM-7


@pytest.fixture(scope='module')
def comparator():
    return KBComparator.from_files(FM_PATH, BIAS_PATH)


@pytest.fixture
def fold(comparator):
    folds = [f for f in json.loads(CV_FILE.read_text())['folds']
             if f['evaluation']['exact_equiv']]
    assert len(folds) == 1
    assert exact_equivalence(folds[0], comparator, comparator.bias) is True
    return copy.deepcopy(folds[0])


def test_equivalent_only_with_its_fallback_clauses(fold, comparator):
    fold['kb_constraints'] = [c for c in fold['kb_constraints'] if c['id'] != NEEDED]
    assert exact_equivalence(fold, comparator, comparator.bias) is False

    fold['fallback_clauses'] = [list(c) for c in comparator.bias.get_clauses(NEEDED)]
    assert exact_equivalence(fold, comparator, comparator.bias) is True


def test_wrong_fallback_clause_breaks_equivalence(fold, comparator):
    fold['fallback_clauses'] = [WRONG]
    assert exact_equivalence(fold, comparator, comparator.bias) is False
