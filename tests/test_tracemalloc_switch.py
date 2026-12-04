"""ACQMSS_TRACEMALLOC=0 removes only the memory measurement from a run.

The ConGen and QuAcq runners trace allocations to report memory_peak_mb, and that tracing
is part of every reported runtime. The switch exists to measure its overhead, so with it
off a run must learn, check and score exactly as with it on; only runtime and
memory_peak_mb (then NaN) may move. Left unset, tracing stays on.
"""
import math
from pathlib import Path

import pytest

from conacq.examples import ExampleIO
from conacq.runners import ConGenRunner, QuAcqRunner
from conacq.runners.base_runner import TRACEMALLOC_ENV

REPO = Path(__file__).resolve().parents[1]
BIAS = str(REPO / 'data/bias/REAL-FM-7-bias.json')
FM = str(REPO / 'data/fms/REAL-FM-7.uvl')
EXAMPLES = ExampleIO.load_json(str(REPO / 'data/examples/REAL-FM-7_rs_1n.json'))
POS = [e.assignments for e in EXAMPLES.positive]
NEG = [e.assignments for e in EXAMPLES.negative]


def _without_timing(value):
    if isinstance(value, dict):
        return {k: _without_timing(v) for k, v in value.items()
                if not any(s in k for s in ('runtime', 'time', '_ms', 'memory_peak_mb'))}
    if isinstance(value, list):
        return [_without_timing(v) for v in value]
    return value


def _congen():
    runner = ConGenRunner(BIAS, FM)
    try:
        return runner.run(POS, NEG, shuffle_seed=7)
    finally:
        runner.cleanup()


def _quacq_example_only():
    runner = QuAcqRunner(BIAS, FM, 'glucose4', query_mode='example_only', max_queries=1000)
    try:
        return runner.run(POS, NEG, shuffle_seed=7)
    finally:
        runner.cleanup()


@pytest.mark.parametrize('run', [_congen, _quacq_example_only], ids=['congen', 'quacq'])
def test_switch_off_changes_only_runtime_and_memory(run, monkeypatch):
    monkeypatch.delenv(TRACEMALLOC_ENV, raising=False)
    traced = run()
    monkeypatch.setenv(TRACEMALLOC_ENV, '0')
    untraced = run()

    assert traced.memory_peak_mb > 0
    assert math.isnan(untraced.memory_peak_mb)
    assert _without_timing(untraced.to_dict()) == _without_timing(traced.to_dict())
