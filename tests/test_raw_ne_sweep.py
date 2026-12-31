"""The sweep of ConGen with raw negatives: its configs, its oracle guard and its resume."""
import json
import subprocess
import sys
import tomllib

import pytest

from apps.sosym_r2 import raw_ne_sweep as sweep
from apps.sosym_r2.interactive_units import BY_LABEL

REPO = sweep.REPO


def cell(spec):
    return sweep.parse_cell(spec)[0]


def test_plan_order():
    assert [(c.kb.label, c.strategy) for c in sweep.PLAN] == [
        (kb, s) for kb in ('KB7', 'KB6')
        for s in ('2cov', 'rs_m', 'ff', 'rs_1n', 'rs_2n', 'rs_3n')] + [('KB5', 'rs_1n')]


@pytest.mark.parametrize('spec', [f'{kb}:{s}' for kb in ('KB6', 'KB7') for s in sweep.ORDER])
def test_config_is_the_reduced_one_plus_neg_mode(spec):
    c = cell(spec)
    raw = tomllib.loads(sweep.config_text(c))
    reduced = tomllib.loads(
        (sweep.REDUCED / c.kb.name / 'conf' / f'run_cv_{c.model}.toml').read_text())
    assert raw['evaluation'].pop('congen') == {'neg_mode': 'raw'}
    raw['general'].pop('output_dir'), reduced['general'].pop('output_dir')
    assert raw == reduced


def test_round_one_cells_get_the_config_of_the_committed_raw_run():
    committed = REPO / 'data/results_sosym_r1_rawne/configs/congen_busybox-1.18.0_ff.toml'
    assert sweep.config_text(cell('KB5:ff')) == committed.read_text()
    assert BY_LABEL['KB5'].name in sweep.config_text(cell('KB5:rs_1n'))


def run_module(module, config, out):
    return subprocess.run([sys.executable, '-m', module, str(config), '-o', str(out),
                           '--folds', '0'], cwd=REPO, capture_output=True, text=True,
                          env={'PYTHONPATH': str(REPO), 'PATH': '/usr/bin:/bin'})


def test_guard_fails_a_fold_that_minimizes_and_passes_a_raw_one(tmp_path):
    raw = tmp_path / 'raw.toml'
    raw.write_text(sweep.config_text(cell('KB1:rs_3n')))
    reduced = tmp_path / 'reduced.toml'
    reduced.write_text(raw.read_text().replace('neg_mode = "raw"', 'neg_mode = "reduced"'))
    failed = run_module('apps.sosym_r2.raw_ne_fold', reduced, tmp_path / 'a')
    assert failed.returncode != 0 and 'OracleUsed' in failed.stderr
    assert run_module('apps.sosym_r2.raw_ne_fold', raw, tmp_path / 'b').returncode == 0


def test_finished_fold_is_checked_then_skipped(tmp_path, monkeypatch):
    monkeypatch.setattr(sweep, 'conmin_runs', lambda: [])
    c = cell('KB1:rs_3n')
    assert sweep.sweep([c], tmp_path, [0]) == 0
    before = c.partial(tmp_path, 0).stat().st_mtime_ns
    assert sweep.sweep([c], tmp_path, [0]) == 0
    assert c.partial(tmp_path, 0).stat().st_mtime_ns == before
    assert len((tmp_path / 'runs.jsonl').read_text().splitlines()) == 1
    assert 'skipped' in (tmp_path / 'logs' / 'sweep.log').read_text()

    partial = json.loads(c.partial(tmp_path, 0).read_text())
    assert sweep.oracle_free(partial) == []
    partial['fold']['performance']['profiler']['shared_preprocessing_quickxplain_checks'] = 4
    assert sweep.oracle_free(partial) == ['shared_preprocessing_quickxplain_checks = 4']


def test_a_rejected_fold_is_not_taken_for_a_finished_one(tmp_path, monkeypatch):
    monkeypatch.setattr(sweep, 'conmin_runs', lambda: [])
    c = cell('KB1:rs_3n')
    with monkeypatch.context() as m:
        m.setattr(sweep, 'oracle_free', lambda partial: ['oracle used'])
        assert sweep.sweep([c], tmp_path, [0]) == sweep.EXIT_FAILED
        assert not c.partial(tmp_path, 0).exists()
    assert sweep.sweep([c], tmp_path, [0]) == 0         # runs it again
    assert len((tmp_path / 'runs.jsonl').read_text().splitlines()) == 2
    with monkeypatch.context() as m:                    # a stored fold is checked too
        m.setattr(sweep, 'oracle_free', lambda partial: ['oracle used'])
        assert sweep.sweep([c], tmp_path, [0]) == sweep.EXIT_FAILED


def test_missing_merge_is_made_and_a_foreign_result_is_kept(tmp_path, monkeypatch):
    monkeypatch.setattr(sweep, 'conmin_runs', lambda: [])
    c = cell('KB1:rs_3n')
    assert sweep.sweep([c], tmp_path, [0, 1, 2]) == 0
    text = c.merged(tmp_path).read_text()
    c.merged(tmp_path).unlink()
    assert sweep.sweep([c], tmp_path, [0, 1, 2]) == 0
    assert json.loads(c.merged(tmp_path).read_text())['folds'] == json.loads(text)['folds']
    c.partial(tmp_path, 0).unlink()
    before = c.merged(tmp_path).read_text()
    assert sweep.sweep([c], tmp_path, [0, 1, 2]) == sweep.EXIT_FAILED
    assert c.merged(tmp_path).read_text() == before


@pytest.mark.parametrize('spec', ['KB7:rsm', 'KB5:rs_2n', 'KB9'])
def test_unknown_cell_is_refused(spec):
    with pytest.raises(SystemExit):
        sweep.parse_cell(spec)


def test_crash_is_logged_and_status_tells_it_is_not_running(tmp_path, monkeypatch):
    def crash():
        raise PermissionError('ps')
    monkeypatch.setattr(sweep, 'conmin_runs', crash)
    with pytest.raises(PermissionError):
        sweep.sweep([cell('KB1:rs_3n')], tmp_path, [0])
    assert 'NOT running' in sweep.status(tmp_path) and 'PermissionError' in sweep.status(tmp_path)


def test_sweep_stops_for_a_conmin_run(tmp_path, monkeypatch):
    monkeypatch.setattr(sweep, 'conmin_runs', lambda: ['python -m apps.run_conmin x'])
    assert sweep.sweep([cell('KB1:rs_3n')], tmp_path, [0]) == sweep.EXIT_CONMIN
    assert not cell('KB1:rs_3n').partial(tmp_path, 0).exists()
