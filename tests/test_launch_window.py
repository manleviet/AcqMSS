"""When a machine window ends, and that the filler follows only a sweep that ran out of time."""
import subprocess
from datetime import datetime, timedelta

import pytest

from apps.sosym_r2.interactive_units import TIMEOUT_S
from apps.sosym_r2.launch_window import command, sweep_until, window_end


@pytest.mark.parametrize('window, now, end', [
    ('office', '2026-12-14T08:40', '2026-12-14T16:25'),
    ('home', '2026-12-14T17:05', '2026-12-15T07:55'),
    ('home', '2026-12-15T01:10', '2026-12-15T07:55'),
    ('home', '2026-12-18T17:05', '2026-12-21T07:55'),           # Friday evening to Monday
    ('home', '2026-12-20T12:00', '2026-12-21T07:55'),
])
def test_the_end_of_a_window(window, now, end):
    assert window_end(window, datetime.fromisoformat(now)) == datetime.fromisoformat(end)


@pytest.mark.parametrize('now', ['2026-12-14T16:25', '2026-12-19T10:00'])
def test_there_is_no_office_window_in_the_evening_or_at_the_weekend(now):
    with pytest.raises(SystemExit):
        window_end('office', datetime.fromisoformat(now))


V2Y = 'quacq_sweep KB7 KB6 --variants v2y --until 2026-12-14T16:05'
V2 = 'quacq_sweep KB5 KB6 --variants v2 --until 2026-12-14T16:05'


@pytest.mark.parametrize('v2y, v2, runs, returncode', [
    (4, None, [V2Y, 'tail_fill'], 0),
    (1, None, [V2Y], 1),
    (3, None, [V2Y], 3),
    (0, 4, [V2Y, V2, 'tail_fill'], 0),
    (0, 0, [V2Y, V2], 0),
    (0, 1, [V2Y, V2], 1),
    (0, 3, [V2Y, V2], 3),
])
def test_v2_follows_a_finished_v2y_and_the_filler_only_a_sweep_out_of_time(
        tmp_path, v2y, v2, runs, returncode):
    python, calls = tmp_path / 'fake python', tmp_path / 'calls'
    python.write_text(f'#!/bin/sh\necho "$@" >> "{calls}"\n'
                      f'case "$*" in *"--variants v2y "*) exit {v2y};; '
                      f'*"--variants v2 "*) exit {v2 if v2 is not None else 99};; esac\n')
    python.chmod(0o755)
    result = subprocess.run(['/bin/sh', '-c', command(str(python), datetime(2026, 12, 14, 16, 25))])
    lines = calls.read_text().splitlines()
    assert len(lines) == len(runs)
    assert all(line.endswith(run) for line, run in zip(lines, runs))
    assert result.returncode == returncode


@pytest.mark.parametrize('end, last_start', [
    ('2026-12-14T16:25', '2026-12-14T10:05'), ('2026-12-15T07:55', '2026-12-15T01:35')])
def test_the_last_fold_start_is_6_h_20_min_before_the_window_ends(end, last_start):
    # The sweep stops before a fold when now + its timeout is past the --until it was given.
    last = sweep_until(datetime.fromisoformat(end)) - timedelta(seconds=TIMEOUT_S)
    assert last == datetime.fromisoformat(last_start)


def test_the_tail_alone_runs_only_the_filler():
    assert 'quacq_sweep' not in command('python', None)
