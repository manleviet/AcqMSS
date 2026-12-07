"""QuAcq v2/v2y when FindC collapses (Δ = ∅): the snapshot and the ¬e⁻ fallback clauses.

REAL-FM-7's bias contains every target construct, so no run on it collapses. Here the
constructs in ``DROPPED`` (all entailed by the target) are taken out of the bias: a query
that violates one of them leaves FindC with no candidate.
"""
import json
from types import SimpleNamespace

import pytest
from pysat.solvers import Solver

from conacq.algorithms.acqmss.reduce import Reduce
from conacq.algorithms.quacq.sat_utils import add_guarded_clause
from conacq.examples import ExampleIO
from conacq.oracle.ground_truth import GroundTruthData
from conacq.runners import QuAcqRunner
from explanation.api import SolverBackend, build_checker
from profiling import NullProfiler, get_global_profiler
from tests.resource_paths import BIAS_PATH, EXAMPLES_RS_1N_PATH, FM_PATH

DROPPED = {'c1', 'c2', 'c3', 'c4', 'c6', 'c7'}
SEED = 3


@pytest.fixture(scope='module')
def collapse_bias(tmp_path_factory):
    bias = json.loads(BIAS_PATH.read_text())
    n_full = len(bias['constraints'])
    bias['constraints'] = [c for c in bias['constraints'] if c['id'] not in DROPPED]
    assert len(bias['constraints']) == n_full - len(DROPPED)
    path = tmp_path_factory.mktemp('bias') / 'REAL-FM-7-incomplete-bias.json'
    path.write_text(json.dumps(bias))
    return path


def _run(bias_path, variant):
    examples = ExampleIO.load_json(str(EXAMPLES_RS_1N_PATH))
    runner = QuAcqRunner(str(bias_path), str(FM_PATH), 'glucose4', query_mode='example_first',
                         max_queries=1500, quacq_variant=variant)
    try:
        return runner.run([e.assignments for e in examples.positive],
                          [e.assignments for e in examples.negative], shuffle_seed=SEED)
    finally:
        runner.cleanup()


@pytest.mark.parametrize('variant', ['v2', 'v2y'])
def test_snapshot_reduce_is_not_charged_to_the_run(collapse_bias, variant, monkeypatch):
    """The snapshot's Reduce is bookkeeping about the run. It starts only after the run's
    timer has closed, and none of the run's own counters sees it."""
    cost = {'reduce_calls': 'reduce_calls', 'consistency_checks': 'paper_consistency_checks',
            'is_consistent_calls': 'is_consistent_calls',
            'redundancy_consistency_checks': 'redundancy_consistency_checks'}
    run_timer_closed, counters_at_call = [], []
    reduce = Reduce.reduce

    def spy(self, *args, **kwargs):
        run_profiler = get_global_profiler()
        run_timer_closed.append(bool(run_profiler.get_metric('quacq_total_time', [])))
        counters_at_call.append({k: run_profiler.get_metric(src, 0) for k, src in cost.items()})
        return reduce(self, *args, **kwargs)

    monkeypatch.setattr(Reduce, 'reduce', spy)
    res = _run(collapse_bias, variant)

    assert res.first_collapse_kb is not None, 'no collapse: the test exercises nothing'
    assert run_timer_closed == [False, True]      # the run's own Reduce, then the snapshot's
    values = res.metrics.values
    assert values['reduce_calls'] == 1
    assert values['redundancy_consistency_checks'] == len(res.learned_before_reduce)
    assert {k: values[k] for k in cost} == counters_at_call[1]   # as they stood before it
    assert {k: get_global_profiler().get_metric(src, 0) for k, src in cost.items()} == \
        counters_at_call[1]                                      # and still after it


@pytest.fixture(scope='module')
def runs(collapse_bias):
    return {v: _run(collapse_bias, v) for v in ('submitted', 'v2', 'v2y')}


@pytest.fixture(scope='module')
def feature_ids():
    return {f['name']: f['id'] for f in json.loads(BIAS_PATH.read_text())['features']}


@pytest.fixture(scope='module')
def target():
    return [list(c) for c in GroundTruthData.from_uvl(FM_PATH).clauses]


def _main_negatives(history, feature_ids):
    """The negative main queries, in order, each as the set of literals it makes true."""
    return [{feature_ids[f] if v else -feature_ids[f] for f, v in config.items()}
            for config, answer, source in history if source == 'main' and not answer]


def _falsified(clause, literals):
    return all(-lit in literals for lit in clause)


def test_submitted_has_no_fallback_and_no_snapshot(runs):
    res = runs['submitted']
    assert (res.fallback_clauses, res.first_collapse_kb, res.first_collapse_n_queries) == \
        ([], None, None)


@pytest.mark.parametrize('variant', ['v2', 'v2y'])
def test_every_fallback_clause_is_entailed_by_the_target(runs, target, variant):
    res = runs[variant]
    assert len(res.fallback_clauses) == res.diagnostics['quacq_collapse_fallbacks'] > 0
    with Solver(name='glucose4', bootstrap_with=target) as solver:
        assert solver.solve()
        unsound = [c for c in res.fallback_clauses
                   if solver.solve(assumptions=[-lit for lit in c])]
    assert unsound == []


def test_v2_negates_the_whole_query(runs, feature_ids):
    negatives = _main_negatives(runs['v2'].query_history, feature_ids)
    assert len(negatives[0]) == len(feature_ids)
    for clause in runs['v2'].fallback_clauses:
        assert {-lit for lit in clause} in negatives, clause


def test_v2y_negates_the_query_on_the_violated_scope_only(runs, target, feature_ids):
    """FindScope's Y is the scope of one violated target clause, so ¬e⁻[Y] IS that clause."""
    negatives = _main_negatives(runs['v2y'].query_history, feature_ids)
    clauses = {frozenset(c) for c in target}
    for clause in runs['v2y'].fallback_clauses:
        assert len(clause) < len(feature_ids)
        assert frozenset(clause) in clauses, clause
        assert any(_falsified(clause, e) for e in negatives), clause


@pytest.mark.parametrize('variant', ['v2', 'v2y'])
def test_a_fallback_clause_holds_for_every_later_query(runs, feature_ids, variant):
    """Once added, the clause excludes its violation: exactly one negative main query, the
    one that collapsed, falsifies it."""
    negatives = _main_negatives(runs[variant].query_history, feature_ids)
    for clause in runs[variant].fallback_clauses:
        assert sum(_falsified(clause, e) for e in negatives) == 1, clause


@pytest.mark.parametrize('variant', ['v2', 'v2y'])
def test_snapshot_is_the_state_at_the_first_collapse(runs, feature_ids, variant):
    res = runs[variant]
    n = res.first_collapse_n_queries
    assert 0 < n < res.n_queries
    # Before the collapse each negative main query added one constraint; none is redundant. A
    # nested FindC may add a second one, but in these runs it does so only after the collapse.
    negatives = _main_negatives(res.query_history[:n], feature_ids)
    assert _falsified(res.fallback_clauses[0], negatives[-1])
    assert res.first_collapse_kb == res.learned_before_reduce[:len(negatives) - 1]
    assert 0 < len(res.first_collapse_kb) < len(res.learned_before_reduce)


def test_snapshot_does_not_depend_on_the_fallback_form(runs):
    """v2 and v2y differ only in what happens after a collapse."""
    v2, v2y = runs['v2'], runs['v2y']
    assert (v2.first_collapse_kb, v2.first_collapse_n_queries) == \
        (v2y.first_collapse_kb, v2y.first_collapse_n_queries)
    assert v2.fallback_clauses != v2y.fallback_clauses


@pytest.mark.parametrize('incremental', [True, False])
def test_guarded_clause_binds_only_when_its_selector_is_assumed(incremental):
    task = SimpleNamespace(set_kb=[[1, 2, 3]], assumptions=[])
    checker = build_checker(task, SolverBackend.from_flags(use_incremental=incremental),
                            'glucose4', NullProfiler())
    try:
        first = add_guarded_clause(checker, [-1])
        second = add_guarded_clause(checker, [-2])
        assert len({1, 2, 3, first, second}) == 5          # fresh, distinct selectors
        assert checker.is_consistent([1, 2])               # neither selector assumed
        assert not checker.is_consistent([first, 1])
        assert checker.is_consistent([first, 2])
        assert not checker.is_consistent([second, 2])
        model = checker.find_model([first, second])
        assert -1 in model and -2 in model and 3 in model
    finally:
        checker.cleanup()
