"""Which folds fill the end of a machine window, and what happens to one that is cut."""
import io
import json
from datetime import datetime, timedelta
from typing import Optional

import pytest

from apps.sosym_r2 import quacq_sweep, tail_fill
from apps.sosym_r2.interactive_units import BY_LABEL, Cell
from apps.sosym_r2.quacq_sweep import EXIT_FAILED, EXIT_FLAG, Stop
from apps.sosym_r2.tail_fill import TailFill, choose, needed, next_fold, why_not
from tests.resource_paths import REPO_ROOT

KB6, KB7 = BY_LABEL['KB6'], BY_LABEL['KB7']
HOUR = timedelta(hours=1)
RESULT = {'n_queries': 100, 'convergence_reason': 'pool_exhausted',
          'statistics': {'n_kb': 2}, 'accuracy': 1.0,
          'quacq_diagnostics': {'quacq_collapse_fallbacks': 0}}
COLLAPSED = {**RESULT, 'quacq_diagnostics': {'quacq_collapse_fallbacks': 1}}
OUT_OF_TIME = '2026-12-14 02:10:00 SWEEP stopped (4): x fold 0 may not finish before ...\n'


def cell(kb, strategy, mode='example_only', variant='v2y'):
    return Cell(kb, strategy, mode, variant)


@pytest.fixture(autouse=True)
def root(tmp_path, monkeypatch):
    monkeypatch.chdir(REPO_ROOT)
    monkeypatch.setattr(quacq_sweep, 'flags', lambda kb, fold: {})
    for name in ('logs', 'configs', 'phases', 'v2y/partials', 'v2/partials'):
        (tmp_path / name).mkdir(parents=True)
    return tmp_path


def finish(root, c, *folds, result: Optional[dict] = None):
    for fold in folds:
        c.partial(fold, root).write_text(json.dumps({'fold': result or RESULT}))


def ran(root, c, wall_s, returncode=0):
    with (root / 'runs.jsonl').open('a') as fh:
        fh.write(json.dumps({'cell': c.id, 'kb': c.kb.label, 'fold': 0, 'wall_s': wall_s,
                             'returncode': returncode}) + '\n')


# --- the selection rule ---

def test_a_fold_fits_at_one_and_a_half_times_the_longest_fold_of_its_kb(root):
    ran(root, cell(KB7, 'rs_1n'), 1000)
    ran(root, cell(KB7, 'rs_2n'), 2000)
    assert needed(KB7, root) == timedelta(seconds=3000)
    assert choose(timedelta(seconds=3000), root) == (cell(KB7, 'rs_1n'), 0)
    assert choose(timedelta(seconds=2999), root) is None


def test_only_finished_example_only_folds_of_the_same_kb_are_measurements(root):
    ran(root, cell(KB7, 'rs_1n'), 1000)
    ran(root, cell(KB7, 'rs_1n', 'example_first'), 6000)
    ran(root, cell(KB7, 'rs_2n'), 5000, returncode=-15)
    ran(root, cell(BY_LABEL['KB5'], 'rs_1n'), 4300)
    assert needed(KB7, root) == timedelta(seconds=1500)


def test_a_kb_without_a_measurement_needs_two_hours(root):
    ran(root, cell(KB7, 'rs_1n'), 7200)             # KB7 needs 3 h
    assert needed(KB6, root) == 2 * HOUR
    assert choose(2 * HOUR, root) == (cell(KB6, 'rs_1n'), 0)
    assert choose(2 * HOUR - timedelta(seconds=1), root) is None


def test_kb7_comes_before_kb6(root):
    ran(root, cell(KB7, 'rs_1n'), 1000)
    ran(root, cell(KB6, 'rs_1n'), 10)
    assert choose(5 * HOUR, root)[0].kb is KB7
    assert choose(timedelta(seconds=1000), root)[0].kb is KB6


def test_the_order_within_a_kb_is_the_sweeps(root):
    finish(root, cell(KB7, 'rs_1n'), 0, 1, 2)
    cell(KB7, 'rs_2n').cv_file(root).write_text('{}')           # merged: no fold is missing
    finish(root, cell(KB7, 'rs_3n'), 0)
    assert next_fold(KB7, root) == (cell(KB7, 'rs_3n'), 1)
    finish(root, cell(KB7, 'rs_3n'), 1, 2)
    assert next_fold(KB7, root) == (cell(KB7, 'rs_m'), 0)


def test_example_first_is_never_chosen(root):
    chosen = []
    while (pick := choose(5 * HOUR, root)) is not None:
        chosen.append(pick)
        finish(root, pick[0], pick[1])
    assert len(chosen) == 2 * 6 * 3
    assert {c.mode for c, _ in chosen} == {'example_only'}
    assert [c.kb.label for c, _ in chosen] == ['KB7'] * 18 + ['KB6'] * 18


def finish_v2y_example_only(root, collapsed=()):
    """Every v2y example_only fold of KB7 and KB6; fold 0 collapses in each cell named as
    (kb, strategy, mode), which for example_first is that cell's only fold."""
    for kb in (KB7, KB6):
        for strategy in kb.strategies:
            finish(root, cell(kb, strategy), 1, 2)
            finish(root, cell(kb, strategy), 0, result=COLLAPSED
                   if (kb, strategy, 'example_only') in collapsed else RESULT)
    for kb, strategy, mode in collapsed:
        if mode == 'example_first':
            finish(root, cell(kb, strategy, mode), 0, result=COLLAPSED)


def test_v2_comes_only_after_every_v2y_example_only_fold_of_both_kbs(root):
    finish_v2y_example_only(root, collapsed=[(KB6, 'rs_2n', 'example_only')])
    cell(KB7, 'ff').partial(2, root).unlink()
    assert next_fold(KB6, root) is None                 # KB7 still has a v2y fold
    assert choose(5 * HOUR, root) == (cell(KB7, 'ff'), 2)
    finish(root, cell(KB7, 'ff'), 2)
    assert next_fold(KB6, root) == (cell(KB6, 'rs_2n', variant='v2'), 0)


def test_v2_runs_the_collapsed_example_only_cells_in_the_sweeps_order(root):
    finish_v2y_example_only(root, collapsed=[(KB6, 'ff', 'example_only'),
                                             (KB6, 'rs_1n', 'example_only'),
                                             (KB6, 'rs_3n', 'example_first')])
    tail = FakeTail(root, datetime.now() + 5 * HOUR, io.StringIO())
    assert tail.fill() == 6
    runs = [json.loads(line)['cell'] for line in (root / 'runs.jsonl').read_text().splitlines()]
    assert runs == [cell(KB6, 'rs_1n', variant='v2').id] * 3 + [cell(KB6, 'ff', variant='v2').id] * 3
    assert cell(KB6, 'ff', variant='v2').fold(2, root) == RESULT
    assert (root / 'configs' / f'{cell(KB6, "rs_1n", variant="v2").id}.toml').exists()
    assert next_fold(KB6, root) is None and next_fold(KB7, root) is None


def test_a_v2_fold_is_measured_with_the_v2y_folds_of_its_kb(root):
    ran(root, cell(KB6, 'rs_3n'), 2400)
    ran(root, cell(KB6, 'rs_1n', variant='v2'), 3000)
    ran(root, cell(KB6, 'rs_2n', 'example_first', variant='v2'), 9000)
    assert needed(KB6, root) == timedelta(seconds=4500)


def test_a_v2_fold_cut_twice_in_a_row_leaves_its_kb_to_the_sweep(root):
    finish_v2y_example_only(root, collapsed=[(KB6, 'rs_1n', 'example_only')])
    first = cell(KB6, 'rs_1n', variant='v2')
    for _ in range(2):
        discarded(root, first, 0, 'cut at the deadline x')
    assert choose(5 * HOUR, root) is None
    tail = FakeTail(root, datetime.now() + 5 * HOUR, io.StringIO())
    assert tail.fill() == 0
    assert f'TAIL leaves KB6 to the sweep: {first.id} fold 0' in tail.log.getvalue()


def discarded(root, c, fold, reason):
    with (root / 'logs' / 'sweep.log').open('a') as fh:
        fh.write(f'2026-12-14 07:55:00 discarded {c.id} fold {fold}, to be run again: {reason}\n')


def test_a_kb_whose_next_fold_was_cut_twice_in_a_row_is_left_to_the_sweep(root):
    ran(root, cell(KB7, 'rs_1n'), 14400)                        # KB7 needs 6 h: only KB6 can fit
    first = cell(KB6, 'rs_1n')
    discarded(root, first, 0, 'cut at the deadline x')
    assert choose(3 * HOUR, root) == (first, 0)
    discarded(root, first, 0, 'stopped by signal 15')           # not the deadline: the row is broken
    discarded(root, first, 0, 'cut at the deadline x')
    assert choose(3 * HOUR, root) == (first, 0)
    discarded(root, first, 0, 'cut at the deadline x')
    assert choose(3 * HOUR, root) is None
    tail = FakeTail(root, datetime.now() + 3 * HOUR, io.StringIO())
    assert tail.fill() == 0
    assert f'TAIL leaves KB6 to the sweep: {first.id} fold 0' in tail.log.getvalue()
    finish(root, first, 0)                                      # the sweep ran it
    assert choose(3 * HOUR, root) == (first, 1)


def test_a_kb_left_to_the_sweep_does_not_hold_back_the_other(root):
    for _ in range(2):
        discarded(root, cell(KB7, 'rs_1n'), 0, 'cut at the deadline x')
    assert choose(5 * HOUR, root) == (cell(KB6, 'rs_1n'), 0)


# --- when it may start ---

def test_it_starts_only_after_a_sweep_that_ran_out_of_time():
    now = datetime(2026, 12, 14, 2, 10)
    window = {'window': 'home', 'until': '2026-12-14T07:55:00'}
    assert why_not(OUT_OF_TIME, window, now) is None
    assert why_not(OUT_OF_TIME + '2026-12-14 02:11:00 UNTIMED end pid 1: exit 0\n', window, now) is None
    for last in ('SWEEP stopped (3): KB7 is covered by its bias', 'SWEEP stopped (1): run_cv exit 1',
                 'SWEEP done', 'start v2y_example_only_decisional_rs_3n fold 0', 'TAIL stopped (3): x'):
        assert why_not(f'{OUT_OF_TIME}2026-12-14 02:11:00 {last}\n', window, now)
    assert why_not('', window, now)
    assert why_not(OUT_OF_TIME, None, now)
    assert why_not(OUT_OF_TIME, window, datetime(2026, 12, 14, 7, 55))
    assert why_not(OUT_OF_TIME, window, datetime(2026, 12, 14, 1, 35))      # the sweep's last start
    assert why_not(OUT_OF_TIME, window, datetime(2026, 12, 14, 1, 36)) is None


# --- running the folds ---

class FakeTail(TailFill):
    """A filler whose run_cv writes a result at once, or fails."""
    status = 0

    def _run_cv(self, c, *extra):
        if not self.status:
            finish(self.root, c, extra[1])
        return self.status


def test_it_fills_until_nothing_fits_and_records_the_launch_once(root):
    launches = []
    tail = FakeTail(root, datetime.now() + 5 * HOUR, io.StringIO())
    assert tail.fill(lambda: launches.append(1)) == 36
    assert launches == [1]
    assert len((root / 'runs.jsonl').read_text().splitlines()) == 36
    assert tail.log.getvalue().count(' done ') == 36


def test_nothing_is_launched_when_nothing_fits(root):
    tail = FakeTail(root, datetime.now() + HOUR, io.StringIO())
    assert tail.fill(lambda: pytest.fail('launched')) == 0
    assert tail.log.getvalue() == ''


def test_a_flag_on_kb7_stops_the_filler_and_keeps_the_fold(root, monkeypatch):
    monkeypatch.setattr(quacq_sweep, 'flags', lambda kb, fold: {'quacq_findc_collapse': 1})
    tail = FakeTail(root, datetime.now() + 5 * HOUR, io.StringIO())
    with pytest.raises(Stop) as stop:
        tail.fill()
    assert stop.value.status == EXIT_FLAG
    assert cell(KB7, 'rs_1n').fold(0, root) == RESULT


def test_a_failed_run_stops_the_filler(root):
    tail = FakeTail(root, datetime.now() + 5 * HOUR, io.StringIO())
    tail.status = 1
    with pytest.raises(Stop) as stop:
        tail.fill()
    assert stop.value.status == EXIT_FAILED


def test_a_fold_cut_at_the_deadline_leaves_no_result(root, monkeypatch):
    """The run is killed after it wrote its partial, the merged file and a phase log."""
    c = cell(KB7, 'rs_m')
    written = [c.partial(0, root), c.cv_file(root), root / 'phases' / f'{c.id}_fold0.jsonl']
    (root / 'slow_run.py').write_text(
        'import pathlib, sys, time\n'
        'for path in sys.argv[1:]:\n    pathlib.Path(path).write_text(\'{"fold": {}}\')\n'
        'print("written", flush=True)\ntime.sleep(60)\n')
    monkeypatch.setenv('PYTHONPATH', str(root))
    monkeypatch.setattr(tail_fill, 'POLL_S', 0.1)
    finish(root, c, 1)
    with (root / 'logs' / 'sweep.log').open('a') as log:
        tail = TailFill(root, datetime.now() + timedelta(seconds=3), log)
        monkeypatch.setattr(tail, '_run_cv', lambda c_, *_: tail._call(c_.kb, 'slow_run', *written))
        tail.run_fold(c, 0)
    assert tail.cut
    assert 'written' in (root / 'logs' / 'KB7.log').read_text()
    assert not any(path.exists() for path in written)
    assert c.fold(1, root) is not None
    assert next_fold(KB7, root) == (cell(KB7, 'rs_1n'), 0)
    events = (root / 'logs' / 'sweep.log').read_text()
    assert f'discarded {c.id} fold 0' in events and ' done ' not in events
    (run,) = map(json.loads, (root / 'runs.jsonl').read_text().splitlines())
    assert run['returncode'] != 0
