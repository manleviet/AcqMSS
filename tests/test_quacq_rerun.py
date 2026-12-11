"""The tooling of the iterative-baseline re-run: run configs, soundness check, sweep, table."""
import copy
import io
import json
import tomllib
from datetime import datetime, timedelta
from pathlib import Path

import pytest

from apps.sosym_r2 import quacq_sweep
from apps.sosym_r2.interactive_units import BY_LABEL, KBS, Cell, cells
from apps.sosym_r2.quacq_soundness import DELIVERED, SNAPSHOT, check_fold, target_of
from apps.sosym_r2.quacq_sweep import EXIT_FAILED, EXIT_FLAG, EXIT_WINDOW, Stop, Sweep, flags
from apps.sosym_r2.quacq_unit_table import delivered_row, fold_windows, snapshot_row
from conacq.examples import ExampleIO
from tests.resource_paths import BIAS_PATH, DATA_DIR, EXAMPLES_RS_1N_PATH, REPO_ROOT

KB1 = BY_LABEL['KB1']
# A Round 1 ConGen fold that is exactly equivalent to its target: every constraint is entailed.
CV_FILE = DATA_DIR / 'results_sosym_r1' / 'congen' / 'REAL-FM-7_rs_3n_cv_incremental.json'
CLEAN = {'quacq_findc_collapse': 0, 'quacq_collapse_fallbacks': 0, 'quacq_findc_depth_limit': 0,
         'quacq_findc_max_depth': 2, 'quacq_learned_not_entailed': 0}


@pytest.fixture(autouse=True)
def repo_root(monkeypatch):
    monkeypatch.chdir(REPO_ROOT)        # the units' input paths are relative to it


@pytest.fixture
def fold():
    (f, *_) = [f for f in json.loads(CV_FILE.read_text())['folds']
               if f['evaluation']['exact_equiv']]
    return {**copy.deepcopy(f), 'quacq_variant': 'v2y', 'n_queries': 130,
            'convergence_reason': 'no_query', 'consistent_with_root': True,
            'fallback_clauses': [], 'first_collapse_kb': None, 'first_collapse_n_queries': None,
            'quacq_diagnostics': dict(CLEAN)}


@pytest.fixture(scope='module')
def unsound():
    """A bias constraint and a clause that some valid configuration violates."""
    bias = json.loads(BIAS_PATH.read_text())
    valid = ExampleIO.load_json(str(EXAMPLES_RS_1N_PATH)).positive[0].assignments
    true = {f['id'] if valid[f['name']] else -f['id'] for f in bias['features']}
    constraint = next(c['id'] for c in bias['constraints']
                      if any(not true & set(cl) for cl in c['clauses']))
    return constraint, [-lit for lit in sorted(true)[:3]]


# --- the soundness check ---

def test_a_sound_theory_has_no_unsound_item(fold):
    (verdict,) = check_fold(target_of(KB1), fold)
    assert (verdict.theory, verdict.unsound) == (DELIVERED, [])
    assert verdict.n_constraints == len(fold['kb_constraints']) > 0


def test_soundness_check_flags_unsound(fold, unsound):
    constraint, clause = unsound
    fold['kb_constraints'].append(constraint)
    fold['fallback_clauses'].append(clause)
    (verdict,) = check_fold(target_of(KB1), fold)
    assert len(verdict.unsound) == 2
    assert verdict.unsound_constraints[0].startswith(f'{constraint} (')
    assert len(verdict.unsound_clauses) == 1


def test_the_snapshot_is_checked_on_its_own(fold, unsound):
    fold['first_collapse_kb'] = [unsound[0]]
    delivered, snapshot = check_fold(target_of(KB1), fold)
    assert (delivered.theory, delivered.unsound) == (DELIVERED, [])
    assert snapshot.theory == SNAPSHOT
    assert len(snapshot.unsound) == 1


def test_an_entailed_fallback_clause_is_sound(fold):
    fold['fallback_clauses'] = [[-2, 1]]          # feature 1 is the root
    (verdict,) = check_fold(target_of(KB1), fold)
    assert (verdict.n_fallback_clauses, verdict.unsound) == (1, [])


# --- the run configs ---

def test_the_configs_are_round_1s_plus_the_variant():
    n = 0
    for kb in KBS:
        if kb.inputs != Path('data'):
            continue
        for cell in cells(kb, 'v2y'):
            r1 = tomllib.loads((DATA_DIR / 'results_sosym' / 'configs'
                                / f'interactive_{cell.mode}_{cell.model}.toml').read_text())
            ours = tomllib.loads(cell.config_text())
            assert ours['evaluation']['interactive'].pop('quacq_variant') == 'v2y'
            if (kb.label, cell.mode) == ('KB5', 'example_first'):
                # Round 1 capped busybox at 1,000 to save time; the re-run caps no KB below 5,000.
                assert r1['evaluation']['interactive'].pop('max_queries') == 1000
                assert ours['evaluation']['interactive'].pop('max_queries') == 5000
            assert ours == r1
            n += 1
    assert n == 56


def test_the_rerun_has_240_v2y_folds_and_every_input_exists():
    all_cells = [c for kb in KBS for c in cells(kb, 'v2y')]
    assert 3 * len(all_cells) == 240
    for cell in all_cells:
        for path in (cell.kb.fm, cell.kb.bias, cell.examples, cell.folds_path):
            assert path.exists(), path
    assert [kb.label for kb in KBS] == ['KB1', 'KB2', 'KB3', 'KB4', 'KB5', 'KB7', 'KB6']


# --- the sweep ---

@pytest.mark.parametrize('counter', quacq_sweep.FLAG_COUNTERS)
def test_every_counter_raises_a_flag(fold, counter):
    assert flags(KB1, fold) == {}
    fold['quacq_diagnostics'][counter] = 1
    assert flags(KB1, fold) == {counter: 1}


def test_an_unsound_theory_raises_a_flag(fold, unsound):
    fold['kb_constraints'].append(unsound[0])
    assert list(flags(KB1, fold)) == ['unsound']


class FakeSweep(Sweep):
    """A sweep whose run_cv writes the partial it is given instead of learning."""

    def __init__(self, root, fold, until=None, status=0):
        for name in ('logs', 'configs', 'phases'):
            (root / name).mkdir(parents=True)
        super().__init__(root, until or datetime.now() + timedelta(days=1), io.StringIO())
        self.result, self.status, self.calls = fold, status, []

    def _run_cv(self, cell, *extra):
        self.calls.append((cell.id, *extra[:2]))
        if extra[0] == '--folds' and not self.status:
            path = cell.partial(extra[1], self.root)
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps({'fold': {**self.result, 'fold_index': extra[1]}}))
        if len(list(cell.partial(0, self.root).parent.glob(f'{cell.model}_*{cell.mode}*'))) == 3:
            cell.cv_file(self.root).write_text(json.dumps(
                {'folds': [cell.fold(i, self.root) for i in range(3)]}))
        return self.status


CELL = Cell(KB1, 'rs_1n', 'example_only', 'v2y')


def test_a_finished_fold_is_never_rerun(tmp_path, fold):
    sweep = FakeSweep(tmp_path, fold)
    sweep.run_fold(CELL, 1)
    sweep.run_cell(CELL)
    assert [c[2] for c in sweep.calls] == [1, 0, 2]
    sweep.run_cell(CELL)
    CELL.partial(0, tmp_path).unlink()       # a fresh clone has CV files and no partials
    sweep.run_cell(CELL)
    assert len(sweep.calls) == 3


def test_a_flag_on_a_covered_kb_stops_the_sweep_after_the_fold(tmp_path, fold):
    fold['quacq_diagnostics']['quacq_findc_collapse'] = 1
    sweep = FakeSweep(tmp_path, fold)
    with pytest.raises(Stop) as stop:
        sweep.run_cell(CELL)
    assert stop.value.status == EXIT_FLAG
    assert len(sweep.calls) == 1 and CELL.fold(0, tmp_path) is not None


def test_a_flag_on_an_uncovered_kb_does_not_stop_it(tmp_path, fold, monkeypatch):
    fold['quacq_diagnostics']['quacq_findc_collapse'] = 1
    monkeypatch.setattr(quacq_sweep, 'check_fold', lambda target, f: [])
    monkeypatch.setattr(quacq_sweep, 'target_of', lambda kb: None)
    sweep = FakeSweep(tmp_path, fold)
    sweep.run_cell(Cell(BY_LABEL['KB4'], 'rs_1n', 'example_only', 'v2y'))
    assert len(sweep.calls) == 3
    assert sweep.log.getvalue().count('FLAG') == 3


@pytest.mark.parametrize('variants', [('v2y', 'v2'), ('v2y',)])
def test_v2_runs_exactly_the_cells_in_which_v2y_collapsed(tmp_path, fold, monkeypatch, variants):
    kb4 = BY_LABEL['KB4']
    sweep = FakeSweep(tmp_path, fold)
    monkeypatch.setattr(quacq_sweep, 'flags', lambda kb, f: {})
    monkeypatch.setattr(sweep, 'score', lambda kb: None)
    run_cv = sweep._run_cv

    def collapses_in_one_fold(cell, *extra):
        hit = (cell.strategy, cell.mode, extra[1]) == ('rs_m', 'example_first', 2)
        sweep.result = {**fold, 'quacq_diagnostics': {**CLEAN, 'quacq_collapse_fallbacks': int(hit)}}
        return run_cv(cell, *extra)

    monkeypatch.setattr(sweep, '_run_cv', collapses_in_one_fold)
    sweep.variants = variants
    sweep.run_kb(kb4)
    if 'v2' not in variants:            # v2 left for later: that sweep runs it and no v2y fold
        assert len(sweep.calls) == 36
        sweep.variants = ('v2',)
        sweep.run_kb(kb4)
    assert sweep.calls[-3:] == [(f'v2_example_first_{kb4.name}_rs_m', '--folds', i)
                                for i in range(3)]
    assert len(sweep.calls) == 36 + 3


def test_a_v2_sweep_does_not_rescore_the_v2y_files(tmp_path, fold, monkeypatch):
    sweep = FakeSweep(tmp_path, fold)
    monkeypatch.setattr(sweep, '_call_or_stop', lambda kb, *args: None)
    for variant in ('v2y', 'v2'):
        sweep.run_cell(Cell(KB1, 'rs_1n', 'example_only', variant))
    sweep.variants = ('v2',)
    sweep.score(KB1)
    assert [m['name'] for m in tomllib.loads(
        (tmp_path / 'configs' / 'score_KB1_v2.toml').read_text())['models']] == [
        'v2/REAL-FM-7_rs_1n_cv_incremental_example_only']


def test_no_fold_starts_that_may_outlive_the_window(tmp_path, fold):
    sweep = FakeSweep(tmp_path, fold, until=datetime.now() + timedelta(hours=5, minutes=59))
    with pytest.raises(Stop) as stop:
        sweep.run_cell(CELL)
    assert stop.value.status == EXIT_WINDOW
    assert sweep.calls == []


def test_the_timing_fold_is_a_finished_fold_and_its_time_is_recorded(tmp_path, fold, monkeypatch):
    sweep = FakeSweep(tmp_path, {**fold, 'convergence_reason': 'timeout'})
    monkeypatch.setattr(sweep, 'tabulate', lambda kb: None)
    monkeypatch.setattr(quacq_sweep, 'flags', lambda kb, f: {'quacq_findc_collapse': 1})
    kb7 = Cell(BY_LABEL['KB7'], 'rs_1n', 'example_first', 'v2y')
    with pytest.raises(Stop):           # KB7 is covered: a flag stops the sweep, after the timing
        sweep.timing_fold(kb7, 0)
    (timing,) = json.loads((tmp_path / 'kb7_first_folds_timing.json').read_text())
    assert (timing['cell'], timing['fold']) == (kb7.id, 0)
    assert (timing['n_queries'], timing['convergence_reason']) == (130, 'timeout')
    assert (timing['max_queries'], timing['timeout_s']) == (5000, 21600)
    monkeypatch.setattr(quacq_sweep, 'flags', lambda kb, f: {})
    sweep.run_cell(kb7)
    assert [c[2] for c in sweep.calls] == [0, 1, 2]


def test_a_failed_run_stops_the_sweep(tmp_path, fold):
    sweep = FakeSweep(tmp_path, fold, status=1)
    with pytest.raises(Stop) as stop:
        sweep.run_cell(CELL)
    assert stop.value.status == EXIT_FAILED


# --- the unit table ---

def test_a_row_reports_the_fold(fold):
    row = delivered_row(CELL, fold)
    assert (row['KB'], row['queries'], row['stop'], row['max_depth']) == ('KB1', 130, 'no_query', 2)
    assert row['n_kb'] == fold['statistics']['n_kb']
    assert row['sem_F1'] == fold['evaluation']['semantic']['metrics']['f1_score']
    assert row['cut_off'] is None
    assert row['test_neg'] == fold['test_size']['negative'] > 0
    assert snapshot_row(CELL, fold) is None


@pytest.mark.parametrize('stop, mark', [('max_queries', 'cap'), ('timeout', 'timeout'),
                                        ('pool_exhausted', None)])
def test_a_fold_that_was_cut_off_is_marked(fold, stop, mark):
    fold['convergence_reason'] = stop
    assert delivered_row(CELL, fold)['cut_off'] == mark


def test_the_snapshot_row_scores_the_snapshot(fold):
    """A snapshot equal to the whole theory scores like it, an empty one does not."""
    fold['fold_index'] = 0          # the only rs_1n test set of REAL-FM-7 with a negative example
    fold['first_collapse_n_queries'] = 40
    fold['first_collapse_kb'] = [c['id'] for c in fold['kb_constraints']]
    full = snapshot_row(CELL, fold, 'home')
    assert (full['theory'], full['queries'], full['sem_F1']) == (SNAPSHOT, 40, 1.0)
    assert full['window'] == 'home'
    assert full['accuracy'] == 1.0
    fold['first_collapse_kb'] = []
    empty = snapshot_row(CELL, fold)
    assert empty['n_kb'] == 0
    assert empty['sem_R'] < 1.0 and empty['accuracy'] < 1.0


def _write_jsonl(path, records):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(''.join(json.dumps(r) + '\n' for r in records))


def test_a_fold_takes_the_window_of_the_launch_it_started_in(tmp_path):
    _write_jsonl(tmp_path / 'logs' / 'windows.jsonl', [
        {'sweep_pgid': 1, 'window': 'home', 'launched': '2026-12-10T20:11:29+01:00',
         'until': '2026-12-11T08:00'},
        {'sweep_pgid': 2, 'window': 'office', 'launched': '2026-12-11T08:31:00+01:00',
         'until': '2026-12-11T16:30:00+01:00'}])
    _write_jsonl(tmp_path / 'runs.jsonl', [
        {'cell': 'a', 'fold': 0, 'start': '2026-12-10T14:08:37+01:00'},   # before the log began
        {'cell': 'a', 'fold': 1, 'start': '2026-12-10T20:11:29+01:00'},
        {'cell': 'a', 'fold': 2, 'start': '2026-12-11T02:12:11+01:00'},
        {'cell': 'a', 'fold': 2, 'start': '2026-12-11T08:31:05+01:00'},   # re-run: the last one counts
        {'cell': 'b', 'fold': 0, 'start': '2026-12-10T21:00:00+01:00'},
        {'cell': 'b', 'fold': 0, 'start': '2026-12-11T17:00:00+01:00'}])  # re-run outside every launch
    assert fold_windows(tmp_path) == {('a', 1): 'home', ('a', 2): 'office'}


def test_without_a_window_log_no_fold_has_a_window(tmp_path, fold):
    _write_jsonl(tmp_path / 'runs.jsonl', [{'cell': 'a', 'fold': 0, 'start': '2026-12-10T20:11:29+01:00'}])
    assert fold_windows(tmp_path) == {}
    assert delivered_row(CELL, fold)['window'] is None
    assert delivered_row(CELL, fold, 'office')['window'] == 'office'
