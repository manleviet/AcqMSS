"""The per-phase log streams checks and time and leaves the run's result untouched."""
import json
from pathlib import Path

from apps.phase_log import PhaseLog
from conacq.algorithms.acqmss.acqmss import AcqMSS
from conacq.algorithms.acqmss.congen_model import ConGenModel
from conacq.algorithms.acqmss.reduce import Reduce
from conacq.examples import ExampleIO
from conacq.runners import ConGenRunner

REPO = Path(__file__).resolve().parents[1]


def run_once():
    runner = ConGenRunner(bias_path=str(REPO / 'data/bias/REAL-FM-7-bias.json'),
                          fm_path=str(REPO / 'data/fms/REAL-FM-7.uvl'))
    examples = ExampleIO.load_json(str(REPO / 'data/examples/REAL-FM-7_2cov.json'))
    result = runner.run([e.assignments for e in examples.positive],
                        [e.assignments for e in examples.negative], shuffle_seed=7)
    return (result.kb_constraints, result.ne_constraints, result.redundant_constraints)


def test_phase_log_changes_nothing_and_logs_each_phase(tmp_path):
    baseline = run_once()
    originals = (ConGenModel.prepare_task, AcqMSS.find_mss, Reduce.reduce)
    log = tmp_path / 'phases.jsonl'
    with PhaseLog(log, interval=0.01):
        logged = run_once()
    assert logged == baseline
    assert (ConGenModel.prepare_task, AcqMSS.find_mss, Reduce.reduce) == originals

    events = [json.loads(line) for line in log.read_text().splitlines()]
    edges = [(e['event'], e['phase']) for e in events if e['event'] != 'heartbeat']
    assert edges == [('start', 'generate_ne'), ('end', 'generate_ne'), ('start', 'acqmss'),
                     ('end', 'acqmss'), ('start', 'reduce'), ('end', 'reduce')]
    end = {e['phase']: e['counters'] for e in events if e['event'] == 'end'}
    assert end['generate_ne']['shared_preprocessing_quickxplain_checks'] > 0
    assert end['reduce']['redundancy_consistency_checks'] > 0
