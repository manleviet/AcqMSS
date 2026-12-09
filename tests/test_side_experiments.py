"""The CABSC-condition and Reduce-order scripts, their checker, and the untimed launcher.

Measured on REAL-FM-7 (KB1), whose Round 1 results and re-scored CV files are committed:
the scripts must give Round 1's numbers back wherever the semantic precision formula
does not enter, and the delivered KB's scores must equal the committed evaluation.
"""
from __future__ import annotations

import fcntl
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import time
from datetime import datetime, timedelta
from pathlib import Path

import pytest

from apps.sosym_r1 import measure_mss_as_cabsc_condition as cabsc
from apps.sosym_r1 import measure_reduce_order_sensitivity as order
from apps.sosym_r2 import run_untimed, side_experiment_gate as gate

REPO = Path(__file__).resolve().parents[1]
RESCORED = REPO / 'data' / 'results_sosym_r2' / 'r1_rescore' / 'congen'
R1 = REPO / 'data' / 'results_sosym_r1'
R1_ORDER = R1 / 'order_sensitivity' / 'order_sensitivity.json'
R1_CABSC = R1 / 'cabsc_condition' / 'cabsc_condition.json'


def cv_dir(tmp_path: Path, *cells: str, name: str = 'cv') -> Path:
    d = tmp_path / name
    d.mkdir()
    for cell in cells:
        shutil.copy(RESCORED / f'{cell}_cv_incremental.json', d)
    return d


def load(path: Path) -> dict:
    return json.loads(path.read_text())


# ---------------------------------------------------------------- inputs and failures

def test_cabsc_accepts_a_relative_cv_dir(tmp_path, monkeypatch):
    cv_dir(tmp_path, 'REAL-FM-7_ff')
    monkeypatch.chdir(tmp_path)
    assert cabsc.main(['--cv-dir', 'cv', '--out', 'out/cabsc.json']) == 0
    doc = load(tmp_path / 'out' / 'cabsc.json')
    assert len(doc['folds']) == 3
    assert doc['provenance']['source'] == str((tmp_path / 'cv').resolve())


def test_order_creates_a_missing_output_directory(tmp_path):
    d = cv_dir(tmp_path, 'REAL-FM-7_ff')
    out = tmp_path / 'not' / 'yet' / 'there.json'
    assert order.main(['--cv-dirs', str(d), '--perms', '1', '--out', str(out)]) == 0
    assert len(load(out)['folds']) == 3


@pytest.mark.parametrize('script', ['cabsc', 'order'])
def test_nothing_to_measure_fails(tmp_path, script):
    empty = tmp_path / 'empty'
    empty.mkdir()
    out = tmp_path / 'out.json'
    with pytest.raises(SystemExit) as stop:
        run_script(script, empty, out)
    assert stop.value.code not in (0, None)
    assert not out.exists()


@pytest.mark.parametrize('script', ['cabsc', 'order'])
def test_an_unmatched_cell_name_fails(tmp_path, script):
    d = cv_dir(tmp_path, 'REAL-FM-7_ff')
    with pytest.raises(SystemExit) as stop:
        run_script(script, d, tmp_path / 'out.json', '--cells', 'REAL-FM-7_ff', 'REAL-FM-7_rs_9n')
    assert 'REAL-FM-7_rs_9n' in str(stop.value.code)


@pytest.mark.parametrize('script', ['cabsc', 'order'])
def test_a_kb_without_inputs_fails_before_measuring(tmp_path, script):
    d = cv_dir(tmp_path, 'REAL-FM-7_ff')
    shutil.copy(RESCORED / 'REAL-FM-7_ff_cv_incremental.json',
                d / 'no-such-kb_ff_cv_incremental.json')
    out = tmp_path / 'out.json'
    with pytest.raises(SystemExit) as stop:
        run_script(script, d, out)
    assert 'no-such-kb_ff' in str(stop.value.code)
    assert not out.exists()


def run_script(script: str, d: Path, out: Path, *extra: str) -> int:
    if script == 'cabsc':
        return cabsc.main(['--cv-dir', str(d), '--out', str(out), *extra])
    return order.main(['--cv-dirs', str(d), '--perms', '1', '--out', str(out), *extra])


# ---------------------------------------------------------------- usable folds

def test_unusable_folds_are_rows_but_not_summary(tmp_path):
    # REAL-FM-7 2-COV: all three folds contradict the root.
    d = cv_dir(tmp_path, 'REAL-FM-7_2cov', 'REAL-FM-7_ff')
    assert cabsc.main(['--cv-dir', str(d), '--out', str(tmp_path / 'b.json')]) == 0
    assert order.main(['--cv-dirs', str(d), '--perms', '2',
                       '--out', str(tmp_path / 'c.json')]) == 0
    for name in ('b.json', 'c.json'):
        doc = load(tmp_path / name)
        assert [r['usable'] for r in doc['folds']] == [False] * 3 + [True] * 3
        assert doc['summary']['folds'] == 3
    assert load(tmp_path / 'b.json')['summary_all_folds']['folds'] == 6


def test_only_unusable_folds_give_a_null_summary(tmp_path):
    d = cv_dir(tmp_path, 'REAL-FM-7_2cov')
    assert cabsc.main(['--cv-dir', str(d), '--out', str(tmp_path / 'b.json')]) == 0
    assert order.main(['--cv-dirs', str(d), '--perms', '1',
                       '--out', str(tmp_path / 'c.json')]) == 0
    assert load(tmp_path / 'b.json')['summary'] is None
    assert load(tmp_path / 'b.json')['summary_all_folds']['folds'] == 3
    assert load(tmp_path / 'c.json')['summary'] is None


# ---------------------------------------------------------------- Round 1 reproduced

def test_order_summary_reproduces_round_1_and_the_article():
    doc = load(R1_ORDER)
    rows = [{**r, 'usable': True} for r in doc['folds']]
    summary = order.summarize(rows)
    assert {k: summary[k] for k in doc['summary']} == doc['summary']
    semantic = summary['f1_spread']['semantic']
    assert len(semantic['above_threshold']) == 12
    assert round(semantic['max'], 2) == 0.71
    assert round(semantic['others_median'], 3) == 0.004
    assert round(semantic['others_max'], 3) == 0.077
    assert round(summary['f1_spread']['description']['max'], 2) == 0.46


def test_two_orders_give_round_1s_first_two_and_the_committed_shipped_scores(tmp_path):
    d = cv_dir(tmp_path, 'REAL-FM-7_ff')
    out = tmp_path / 'c.json'
    assert order.main(['--cv-dirs', str(d), '--perms', '2', '--out', str(out)]) == 0
    new = gate.by_fold(load(out)['folds'])
    old = gate.by_fold(load(R1_ORDER)['folds'])
    differences = gate.order_vs_round1(new, old)
    assert differences == [f'REAL-FM-7_ff f{i} n_perms: 2 != 20' for i in range(3)]
    assert gate.against_committed(new, 'shipped', RESCORED, 3, 3) == []
    assert gate.replay_checks(new) == []
    # Semantic precision is the one number allowed to move: Round 1 used the old formula.
    assert any(new[k]['perms'][0]['semantic'][0] != old[k]['perms'][0]['semantic'][0]
               for k in new)


def test_cabsc_reproduces_round_1_and_the_committed_scores(tmp_path):
    d = cv_dir(tmp_path, 'REAL-FM-7_ff', 'REAL-FM-7_rs_1n')
    out = tmp_path / 'b.json'
    assert cabsc.main(['--cv-dir', str(d), '--out', str(out)]) == 0
    assert gate.run('cabsc', out, R1_CABSC, RESCORED, 6, 6) == []


def test_a_wrong_stored_kb_or_ne_fails_the_replay_checks(tmp_path):
    d = cv_dir(tmp_path, 'REAL-FM-7_2cov')
    path = d / 'REAL-FM-7_2cov_cv_incremental.json'
    doc = load(path)
    f0, f1, f2 = doc['folds']
    # f0: a memorized negative the task does not prepare.
    f0['redundant_ne_constraints'][0] = 'NOT(some = other)'
    # f1: a kept bias constraint stored as removed.
    moved = f1['kb_constraints'].pop(0)
    f1['redundant_constraints'].insert(0, moved['id'] if isinstance(moved, dict) else moved)
    # f2: the same negatives, but a removed one stored as kept and the kept one as removed.
    assert f2['ne_constraints'][0] != f2['redundant_ne_constraints'][0]
    f2['ne_constraints'][0], f2['redundant_ne_constraints'][0] = (
        f2['redundant_ne_constraints'][0], f2['ne_constraints'][0])
    path.write_text(json.dumps(doc))

    out = tmp_path / 'c.json'
    assert order.main(['--cv-dirs', str(d), '--perms', '1', '--out', str(out)]) == 1
    rows = load(out)['folds']
    assert [(r['ne_match'], r['replay_matches_kb']) for r in rows] == [
        (False, True), (True, False), (True, False)]


def test_a_fold_whose_bprime_cannot_be_recovered_stops_before_measuring(tmp_path):
    d = cv_dir(tmp_path, 'REAL-FM-7_ff')
    path = d / 'REAL-FM-7_ff_cv_incremental.json'
    doc = load(path)
    doc['folds'][2]['statistics']['n_mss'] += 1
    path.write_text(json.dumps(doc))
    with pytest.raises(SystemExit) as stop:
        order.main(['--cv-dirs', str(d), '--perms', '1', '--out', str(tmp_path / 'c.json')])
    assert 'REAL-FM-7_ff f2' in str(stop.value.code)


def test_gate_fails_on_an_empty_file_and_refuses_counts_without_cv_dir(tmp_path):
    empty = tmp_path / 'empty.json'
    empty.write_text(json.dumps({'folds': []}))
    assert gate.run('order', empty, R1_ORDER, None) == ['no folds in the file']
    with pytest.raises(SystemExit):
        gate.main(['order', str(empty), '--round1', str(R1_ORDER), '--folds', '18'])


# ---------------------------------------------------------------- the launcher

def test_launcher_does_not_start_while_the_sweep_holds_the_lock(tmp_path):
    lock = tmp_path / 'sweep.log'
    marker = tmp_path / 'ran'
    until = (datetime.now() + timedelta(minutes=5)).isoformat()
    with lock.open('a') as held:
        fcntl.flock(held, fcntl.LOCK_EX | fcntl.LOCK_NB)
        status = run_untimed.main(['--until', until, '--lock', str(lock), '--',
                                   sys.executable, '-c', f'open({str(marker)!r}, "w")'])
    assert status == run_untimed.EXIT_LOCKED
    assert not marker.exists()


def test_launcher_runs_the_command_and_returns_its_status(tmp_path):
    lock = tmp_path / 'sweep.log'
    until = (datetime.now() + timedelta(minutes=5)).isoformat()
    status = run_untimed.main(['--until', until, '--lock', str(lock), '--',
                               sys.executable, '-c', 'raise SystemExit(7)'])
    assert status == 7
    log = lock.read_text()
    assert 'UNTIMED start' in log and 'exit 7' in log


def test_launcher_kills_the_command_at_the_deadline(tmp_path):
    lock = tmp_path / 'sweep.log'
    until = (datetime.now() + timedelta(seconds=2)).isoformat()
    started = time.monotonic()
    status = run_untimed.main(['--until', until, '--lock', str(lock), '--grace', '1', '--',
                               sys.executable, '-c', 'import time; time.sleep(60)'])
    assert status == run_untimed.EXIT_DEADLINE
    assert time.monotonic() - started < 15
    assert 'killed at deadline' in lock.read_text()
    with lock.open('a') as again:        # released: a sweep could start now
        fcntl.flock(again, fcntl.LOCK_EX | fcntl.LOCK_NB)


def test_launcher_reports_a_command_killed_by_a_signal_as_the_shell_does(tmp_path):
    until = (datetime.now() + timedelta(minutes=5)).isoformat()
    status = run_untimed.main(['--until', until, '--lock', str(tmp_path / 'l'), '--',
                               sys.executable, '-c',
                               'import os, signal; os.kill(os.getpid(), signal.SIGTERM)'])
    assert status == 128 + signal.SIGTERM


def test_launcher_refuses_a_lock_whose_directory_does_not_exist(tmp_path):
    until = (datetime.now() + timedelta(minutes=5)).isoformat()
    lock = tmp_path / 'not-the-sweep' / 'sweep.log'
    assert run_untimed.main(['--until', until, '--lock', str(lock), '--',
                             sys.executable, '-c', 'pass']) == run_untimed.EXIT_LOCKED
    assert not lock.parent.exists()


def launch(tmp_path: Path, seconds: int = 60):
    lock = tmp_path / 'sweep.log'
    until = (datetime.now() + timedelta(minutes=5)).isoformat()
    launcher = subprocess.Popen(
        [sys.executable, '-m', 'apps.sosym_r2.run_untimed', '--until', until,
         '--lock', str(lock), '--grace', '1', '--',
         sys.executable, '-c', f'import time; time.sleep({seconds})'],
        cwd=REPO)
    for _ in range(100):
        found = re.search(r'UNTIMED start pid (\d+)', lock.read_text() if lock.exists() else '')
        if found:
            return launcher, lock, int(found.group(1))
        time.sleep(0.1)
    launcher.kill()
    raise AssertionError('the launcher did not start its command')


def lock_is_free(lock: Path) -> bool:
    with lock.open('a') as probe:
        try:
            fcntl.flock(probe, fcntl.LOCK_EX | fcntl.LOCK_NB)
            return True
        except BlockingIOError:
            return False


def test_launcher_stops_its_command_on_hangup(tmp_path):
    launcher, lock, child = launch(tmp_path)
    launcher.send_signal(signal.SIGHUP)
    assert launcher.wait(timeout=15) == 128 + signal.SIGHUP
    with pytest.raises(ProcessLookupError):
        os.killpg(child, 0)
    assert 'stopped by signal' in lock.read_text()
    assert lock_is_free(lock)


def test_an_orphaned_command_keeps_the_lock(tmp_path):
    launcher, lock, child = launch(tmp_path)
    try:
        launcher.kill()
        launcher.wait(timeout=15)
        assert not lock_is_free(lock)          # a sweep still cannot start beside it
    finally:
        os.killpg(child, signal.SIGKILL)
    for _ in range(100):
        if lock_is_free(lock):
            break
        time.sleep(0.1)
    assert lock_is_free(lock)


def test_launcher_refuses_a_deadline_already_past(tmp_path):
    until = (datetime.now() - timedelta(seconds=1)).isoformat()
    assert run_untimed.main(['--until', until, '--lock', str(tmp_path / 'l'), '--',
                             sys.executable, '-c', 'pass']) == run_untimed.EXIT_LATE


# ---------------------------------------------------------------- pooled figures

def test_pooled_kb1_to_kb5_equal_the_values_converted_before_the_run():
    """The plan converted Round 1's stored P and R to the corrected precision on the
    usable folds, without a run. The re-measured files must give the same figures."""
    from apps.sosym_r2 import side_experiment_pool as pool
    figures = pool.pool()['kb1-kb5']
    semantic = figures['order_sensitivity']['f1_spread']['semantic']
    assert figures['order_sensitivity']['folds'] == 76
    assert len(semantic['above_threshold']) == 12
    # 0.37497: the plan's "0.38" rounded the converted 0.375 a second time.
    assert round(semantic['max'], 3) == 0.375
    assert round(semantic['others_median'], 3) == 0.006
    assert round(semantic['others_max'], 3) == 0.052
    assert round(figures['order_sensitivity']['f1_spread']['description']['max'], 2) == 0.46
    b = figures['cabsc_condition']
    assert (b['usable_folds'], b['kb_equivalent_to_bprime_given_bg_and_ne']['all']) == (76, 84)
    assert (b['folds_with_a_training_positive'], b['a_equals_bprime_on_those']) == (73, 73)
    assert round(b['semantic_f1_abs_difference']['median'], 3) == 0.084
    assert round(b['semantic_f1_abs_difference']['max'], 3) == 0.576
