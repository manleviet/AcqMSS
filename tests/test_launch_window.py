"""When a machine window ends, and that the filler follows only a sweep that ran out of time."""
import subprocess
from datetime import datetime

import pytest

from apps.sosym_r2.launch_window import command, window_end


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


@pytest.mark.parametrize('status, modules', [
    (4, ['quacq_sweep', 'tail_fill']), (0, ['quacq_sweep']), (1, ['quacq_sweep']),
    (3, ['quacq_sweep'])])
def test_the_filler_follows_only_a_sweep_that_ran_out_of_time(tmp_path, status, modules):
    python, calls = tmp_path / 'fake python', tmp_path / 'calls'
    python.write_text(f'#!/bin/sh\necho "$@" >> "{calls}"\n'
                      f'case "$*" in *quacq_sweep*) exit {status};; esac\n')
    python.chmod(0o755)
    until = datetime(2026, 12, 14, 16, 25)
    result = subprocess.run(['/bin/sh', '-c', command(str(python), until)])
    lines = calls.read_text().splitlines()
    assert [line.split()[2].rsplit('.')[-1] for line in lines] == modules
    assert lines[0].endswith('quacq_sweep KB7 KB6 --variants v2y --until 2026-12-14T16:25')
    assert result.returncode == (0 if status == 4 else status)


def test_the_tail_alone_runs_only_the_filler():
    assert 'quacq_sweep' not in command('python', None)
