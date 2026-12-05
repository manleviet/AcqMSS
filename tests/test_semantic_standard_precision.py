"""Semantic tier reports the standard precision P = TP_kb / (TP_kb + FP_kb).

Before this, the semantic tier put the target clauses the KB entails (TP_ct) into the one
TP slot of EvaluationMetrics, so its precision was TP_ct / (TP_ct + FP_kb) and mixed two
populations. Recall keeps TP_ct / (TP_ct + FN); only precision and F1 move. The arithmetic
class and the comparator cases are shared with feat/conmin-r1 (bf4bde2); there P_std sits
beside the submitted P, here it IS the reported P.
"""
import json
import unittest

import pytest

from apps.run_compare import compare_entry, compute_summary
from conacq.bias.data_structures import Bias, Constraint
from conacq.eval.kb_comparator import (ComparationStrategy, KBComparator,
                                       SemanticStandardPrecision)
from conacq.eval.result_loader import ConGenResultData
from conacq.oracle.ground_truth import GroundTruthData
from tests.resource_paths import BIAS_PATH, DATA_DIR, FM_PATH

ENABLED_TESTS = {
    'arithmetic': True,
    'comparator': True,
    'uses_kb_side': True,
    'empty_kb_undefined': True,
    'recall_and_other_tiers_unchanged': True,
}

# QuAcq-active (oracle mode, glucose4) on REAL-FM-7: logically equivalent to the target
# once the root axiom `jplug` (variable 1) is a premise.
QUACQ_ACTIVE_FM7 = ['c23', 'c4', 'c162', 'c16', 'c291', 'c100', 'c161', 'c103', 'c288',
                    'c242', 'c287', 'c165']

ALL_TIERS = [ComparationStrategy.DESCRIPTION, ComparationStrategy.CLAUSE,
             ComparationStrategy.SEMANTIC]


@pytest.mark.skipif(not ENABLED_TESTS['arithmetic'], reason="disabled")
class TestSemanticStandardPrecisionArithmetic(unittest.TestCase):
    def test_precision_counts_learned_clauses(self):
        s = SemanticStandardPrecision(n_kb_checked=4, n_kb_entailed=3,
                                      n_ct_checked=10, n_ct_entailed=5)
        self.assertAlmostEqual(s.precision, 0.75)
        self.assertAlmostEqual(s.recall, 0.5)
        self.assertAlmostEqual(s.f1, 2 * 0.75 * 0.5 / 1.25)

    def test_empty_kb_precision_undefined_f1_zero(self):
        s = SemanticStandardPrecision(0, 0, 10, 3)       # bg alone entails 3 Cτ clauses
        self.assertIsNone(s.precision)
        self.assertEqual(s.f1, 0.0)
        self.assertAlmostEqual(s.recall, 0.3)


@pytest.mark.skipif(not ENABLED_TESTS['comparator'], reason="disabled")
class TestSemanticStandardPrecisionComparator(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.comparator = KBComparator.from_files(FM_PATH, BIAS_PATH)

    def _compare(self, names, bg):
        data = ConGenResultData(kb_constraints=names, n_bias=295, n_kb=len(names),
                                bg_clauses=bg)
        res = self.comparator.compare(data, ComparationStrategy.SEMANTIC)
        # The reported values are READ from the breakdown, never computed twice.
        self.assertEqual(res.metrics.precision, res.standard_precision.precision)
        self.assertEqual(res.metrics.f1_score, res.standard_precision.f1)
        self.assertEqual(res.metrics.recall, res.standard_precision.recall)
        return res

    def test_same_call_counts(self):
        res = self._compare(QUACQ_ACTIVE_FM7, [])
        std, m = res.standard_precision, res.metrics
        self.assertEqual(std.n_kb_checked - std.n_kb_entailed, m.false_positives)
        self.assertEqual(std.n_ct_entailed, m.true_positives)
        self.assertAlmostEqual(m.recall, 16 / 22)      # submitted contract: root missing
        self.assertAlmostEqual(m.precision, 1.0)

    def test_root_as_background_gives_equivalence(self):
        res = self._compare(QUACQ_ACTIVE_FM7, [[1]])
        self.assertAlmostEqual(res.metrics.recall, 1.0)
        self.assertAlmostEqual(res.metrics.precision, 1.0)

    def test_empty_kb_with_root(self):
        res = self._compare([], [[1]])
        self.assertIsNone(res.metrics.precision)        # was 1.0: TP_ct = 1 (root), FP_kb = 0
        self.assertEqual(res.metrics.f1_score, 0.0)
        self.assertGreater(res.metrics.recall, 0.0)     # root unit + child → root

    def test_breakdown_is_serialised_on_the_semantic_tier_only(self):
        data = ConGenResultData(kb_constraints=QUACQ_ACTIVE_FM7, n_bias=295, n_kb=12,
                                bg_clauses=[])
        for strategy in (ComparationStrategy.DESCRIPTION, ComparationStrategy.CLAUSE):
            res = self.comparator.compare(data, strategy)
            self.assertIsNone(res.standard_precision)
            self.assertNotIn('standard_precision', res.to_dict())
            self.assertNotIn('standard_precision',
                             res.to_enriched_dict(self.comparator.bias))
        res = self.comparator.compare(data, ComparationStrategy.SEMANTIC)
        enriched = res.to_enriched_dict(self.comparator.bias)
        self.assertEqual(enriched['standard_precision'], res.standard_precision.to_dict())
        self.assertEqual(enriched['metrics']['precision'],
                         enriched['standard_precision']['precision'])


def _hand_built_comparator(kb_clauses):
    """Cτ = {1, 1∨2, 1∨3, 4}; one bias constraint per KB clause, ids k0, k1, ..."""
    gt = GroundTruthData(clauses=[[1], [1, 2], [1, 3], [4]])
    bias = Bias(constraints=[Constraint(id=f'k{i}', operator=None, clauses=[c])
                             for i, c in enumerate(kb_clauses)],
                features=[])
    return KBComparator(gt, bias), [f'k{i}' for i in range(len(kb_clauses))]


@pytest.mark.skipif(not ENABLED_TESTS['uses_kb_side'], reason="disabled")
def test_semantic_precision_uses_kb_side():
    """KB = {1, 5} entails 3 of the 4 target clauses; Cτ entails 1 of the 2 KB clauses.

    The ct-side formula gives 3 / (3 + 1) = 3/4; the standard one gives 1 / (1 + 1).
    Recall is 3/4 under both — the fix must not move it.
    """
    comparator, ids = _hand_built_comparator([[1], [5]])
    data = ConGenResultData(kb_constraints=ids, n_bias=len(ids), n_kb=len(ids),
                            bg_clauses=[])
    m = comparator.compare(data, ComparationStrategy.SEMANTIC).metrics
    assert m.precision == 0.5
    assert m.recall == 0.75
    assert m.f1_score == pytest.approx(2 * 0.5 * 0.75 / 1.25)
    assert (m.true_positives, m.false_negatives, m.false_positives) == (3, 1, 1)


@pytest.mark.skipif(not ENABLED_TESTS['empty_kb_undefined'], reason="disabled")
def test_semantic_empty_kb_precision_undefined():
    """Empty KB: P is undefined (None, printed "—"), F1 = 0, recall still counts bg."""
    comparator, _ = _hand_built_comparator([[1], [5]])
    data = ConGenResultData(kb_constraints=[], n_bias=2, n_kb=0, bg_clauses=[[1]])
    m = comparator.compare(data, ComparationStrategy.SEMANTIC).metrics
    assert m.precision is None
    assert m.f1_score == 0.0
    assert m.recall == 0.75                       # bg [1] entails 1, 1∨2, 1∨3
    json.dumps(m.to_dict())                       # None serialises as null


@pytest.mark.skipif(not ENABLED_TESTS['empty_kb_undefined'], reason="disabled")
def test_summary_skips_undefined_precision():
    """compute_summary over a fold with P None: no TypeError, P mean is the other fold's."""
    comparator, ids = _hand_built_comparator([[1], [5]])
    bias = comparator.bias
    folds = [{'fold_index': 0, 'kb_constraints': ids, 'bg_clauses': []},
             {'fold_index': 1, 'kb_constraints': [], 'bg_clauses': [[1]]}]
    for fold in folds:
        fold['evaluation'] = compare_entry(fold, comparator, bias, ALL_TIERS)
    assert folds[1]['evaluation']['semantic']['metrics']['precision'] is None

    for fold in folds:
        assert fold['evaluation']['semantic']['precision_formula'] == 'std'
        assert fold['evaluation']['semantic']['scorer_commit']
        for tier in ('description', 'clause'):
            assert 'precision_formula' not in fold['evaluation'][tier]

    sem = compute_summary({'folds': folds}, ALL_TIERS)['semantic']
    assert sem['precision']['mean'] == 0.5
    assert sem['n_precision_defined'] == 1
    assert sem['f1_score']['mean'] == pytest.approx((0.6 + 0.0) / 2, abs=1e-6)


@pytest.mark.skipif(not ENABLED_TESTS['empty_kb_undefined'], reason="disabled")
def test_summary_precision_undefined_on_every_fold_is_none_not_zero():
    comparator, _ = _hand_built_comparator([[1]])
    folds = [{'fold_index': i, 'kb_constraints': [], 'bg_clauses': [[1]]} for i in range(2)]
    for fold in folds:
        fold['evaluation'] = compare_entry(fold, comparator, comparator.bias,
                                           [ComparationStrategy.SEMANTIC])
    sem = compute_summary({'folds': folds}, [ComparationStrategy.SEMANTIC])['semantic']
    assert sem['precision'] == {'mean': None, 'std': None}
    assert sem['n_precision_defined'] == 0


# One small and one mid-size model, every sampling strategy, every fold: the stored R1
# evaluation blocks were written by the ct-side scorer, so every quantity this fix does
# NOT own must come back bit-identical.
STORED_SAMPLE = [(m, s) for m in ('REAL-FM-7', 'arcade-game')
                 for s in ('2cov', 'ff', 'rs_1n', 'rs_2n', 'rs_3n', 'rs_m')]
R1_CONGEN = DATA_DIR / 'results_sosym_r1' / 'congen'


@pytest.mark.skipif(not ENABLED_TESTS['recall_and_other_tiers_unchanged'],
                    reason="disabled")
@pytest.mark.parametrize('model,sampling', STORED_SAMPLE)
def test_semantic_recall_and_other_tiers_unchanged(model, sampling):
    comparator = KBComparator.from_files(DATA_DIR / 'fms' / f'{model}.uvl',
                                         DATA_DIR / 'bias' / f'{model}-bias.json')
    doc = json.loads((R1_CONGEN / f'{model}_{sampling}_cv_incremental.json').read_text())
    assert doc['folds'], f'{model} {sampling}: no folds stored'
    for fold in doc['folds']:
        stored = fold['evaluation']
        fresh = compare_entry(fold, comparator, comparator.bias, ALL_TIERS)
        where = f"{model} {sampling} fold {fold['fold_index']}"
        assert fresh['semantic']['metrics']['recall'] == \
            stored['semantic']['metrics']['recall'], where
        for tier in ('description', 'clause'):
            for key in ('precision', 'recall', 'f1_score'):
                assert fresh[tier]['metrics'][key] == stored[tier]['metrics'][key], \
                    f'{where} {tier} {key}'
