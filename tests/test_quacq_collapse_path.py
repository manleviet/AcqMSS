"""QuAcq v2/v2y when FindC collapses (Δ = ∅): the snapshot and the ¬e⁻ fallback clauses.

REAL-FM-7's bias contains every target construct, so no run on it collapses. Here the
constructs in ``DROPPED`` (all entailed by the target) are taken out of the bias: a query
that violates one of them leaves FindC with no candidate.
"""
import json

import pytest

from conacq.algorithms.acqmss.reduce import Reduce
from conacq.examples import ExampleIO
from conacq.runners import QuAcqRunner
from profiling import get_global_profiler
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
