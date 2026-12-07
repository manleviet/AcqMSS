"""QuAcq variant selection, recording and resume.

The four QuAcq switches are process-global class attributes. A runner that names a
variant must apply it for its run only and put the previous values back, also when the
run raises; the variant a fold actually ran must be recorded with it; and the fold's
QuAcq fields (variant, first-collapse snapshot, fallback clauses, diagnostic counters)
must survive the partial file and the merge, because a resumed sweep is assembled from
partials. A run must refuse to resume from partials learned under another variant.
"""
from pathlib import Path

import pytest

from conacq.bias import BiasIO
from conacq.eval.cross_validation import CrossValidationFoldResult, _assemble_cv_result
from conacq.eval.cv_partials import load_partials, write_partial
from conacq.eval.metrics import EvaluationMetrics
from conacq.eval.report import generate_unified_cv_dict
from conacq.examples import ExampleIO
from conacq.runners import QuAcqRunner
from conacq.runners.metrics import QUACQ_METRICS, RunMetrics
from conacq.runners.quacq_runner import _SWITCHES, QUACQ_VARIANTS, effective_quacq_variant
from tests.resource_paths import REPO_ROOT

BIAS = str(REPO_ROOT / 'data/bias/REAL-FM-7-bias.json')
FM = str(REPO_ROOT / 'data/fms/REAL-FM-7.uvl')
EXAMPLES = ExampleIO.load_json(str(REPO_ROOT / 'data/examples/REAL-FM-7_rs_1n.json'))
POS = [e.assignments for e in EXAMPLES.positive]
NEG = [e.assignments for e in EXAMPLES.negative]

QUACQ_KEYS = ('quacq_variant', 'first_collapse_kb', 'first_collapse_n_queries',
              'fallback_clauses', 'quacq_diagnostics')


def _switch_state():
    return tuple(getattr(cls, name) for cls, name in _SWITCHES)


def test_class_defaults_are_submitted():
    assert _switch_state() == QUACQ_VARIANTS['submitted']
    assert effective_quacq_variant() == 'submitted'


def test_quacq_variant_recorded_and_restored(monkeypatch):
    before = _switch_state()
    runner = QuAcqRunner(BIAS, FM, 'glucose4', query_mode='example_only',
                         max_queries=200, quacq_variant='v2y')
    try:
        result = runner.run(POS, NEG, shuffle_seed=7)
        assert result.quacq_variant == 'v2y'
        assert _switch_state() == before

        seen = []

        def boom(*_args, **_kwargs):
            seen.append(_switch_state())
            raise RuntimeError('learning failed')

        monkeypatch.setattr(runner, '_run_example_mode', boom)
        with pytest.raises(RuntimeError, match='learning failed'):
            runner.run(POS, NEG, shuffle_seed=7)
        assert seen == [QUACQ_VARIANTS['v2y']]
        assert _switch_state() == before
    finally:
        runner.cleanup()


def test_runner_without_variant_records_the_switches(monkeypatch):
    monkeypatch.setattr(_SWITCHES[1][0], _SWITCHES[1][1], True)   # construct_aware alone
    runner = QuAcqRunner(BIAS, FM, 'glucose4', query_mode='example_only', max_queries=200)
    try:
        assert runner.run(POS, NEG, shuffle_seed=7).quacq_variant == 'custom:FTFF'
    finally:
        runner.cleanup()


def test_unknown_variant_refused():
    with pytest.raises(ValueError, match='quacq_variant'):
        QuAcqRunner(BIAS, FM, 'glucose4', quacq_variant='v1')


def _fold(idx: int, variant: str = 'v2y') -> CrossValidationFoldResult:
    perf = RunMetrics(QUACQ_METRICS, {m.key: float(idx + 1) for m in QUACQ_METRICS})
    return CrossValidationFoldResult(
        fold_index=idx, accuracy=0.5, metrics=EvaluationMetrics(1, 1, 1, 1),
        performance=perf, kb_constraints=['c1', 'c2'], bg_clauses=[[1]],
        redundant_constraints=[], n_bias=10, n_kb=2,
        n_train_pos=2, n_train_neg=2, n_test_pos=1, n_test_neg=1,
        n_queries=40, convergence_reason='no_query', consistent_with_root=True,
        quacq_variant=variant, first_collapse_kb=['c1'], first_collapse_n_queries=17,
        fallback_clauses=[[-3, 4], [5]],
        quacq_diagnostics={'quacq_collapse_fallbacks': 2, 'quacq_findc_collapse': 2},
        profiler_data={'counters': {}})


def test_quacq_fold_fields_round_trip(tmp_path: Path):
    folds = [_fold(i) for i in range(3)]
    for fr in folds:
        write_partial(tmp_path, 'm', 'incremental', 'interactive', 3, fr,
                      query_mode='example_only')

    restored = load_partials(tmp_path, 'm', 'incremental', 'interactive', 3,
                             query_mode='example_only', quacq_variant='v2y')
    assert sorted(restored) == [0, 1, 2]
    for fr in folds:
        assert restored[fr.fold_index].to_dict() == fr.to_dict()

    merged = generate_unified_cv_dict(_assemble_cv_result(list(restored.values()), 0.0),
                                      BiasIO.load_from_json(BIAS))
    for fold in merged['folds']:
        assert {k: fold[k] for k in QUACQ_KEYS} == {
            'quacq_variant': 'v2y', 'first_collapse_kb': ['c1'],
            'first_collapse_n_queries': 17, 'fallback_clauses': [[-3, 4], [5]],
            'quacq_diagnostics': {'quacq_collapse_fallbacks': 2, 'quacq_findc_collapse': 2}}

    with pytest.raises(ValueError, match="quacq_variant 'v2y', this run is 'v2'"):
        load_partials(tmp_path, 'm', 'incremental', 'interactive', 3,
                      query_mode='example_only', quacq_variant='v2')


def test_pre_variant_partial_counts_as_submitted(tmp_path: Path):
    """A QuAcq partial written before the variant was recorded carries no QuAcq keys;
    it was learned under the only behaviour there was."""
    old = _fold(0)
    old.quacq_variant = None
    assert not set(QUACQ_KEYS) & set(old.to_dict())
    write_partial(tmp_path, 'm', 'incremental', 'interactive', 3, old,
                  query_mode='example_only')
    assert 0 in load_partials(tmp_path, 'm', 'incremental', 'interactive', 3,
                              query_mode='example_only', quacq_variant='submitted')
    with pytest.raises(ValueError, match="'submitted', this run is 'v2y'"):
        load_partials(tmp_path, 'm', 'incremental', 'interactive', 3,
                      query_mode='example_only', quacq_variant='v2y')
