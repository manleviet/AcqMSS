"""Starts the QuAcq sweep for a machine window, then the tail filler, and records the launch.

    .venv/bin/python apps/sosym_r2/launch_window.py office      # until 16:25 today
    .venv/bin/python apps/sosym_r2/launch_window.py home        # until 07:55 on the next weekday
    .venv/bin/python apps/sosym_r2/launch_window.py tail        # only the filler, in the open window

Both run in one detached process group under ``caffeinate``, so they outlive the terminal. The
sweep runs v2y on KB7 and KB6, and once that part is done (exit 0), v2 on KB5 and then KB6. The
filler starts only if a sweep exits 4, its stop for lack of time. A window ends 5 minutes before
the machine is needed; ``--until`` gives another end.

The sweep is told a window that ends ``OVERRUN`` earlier, so that its last fold start is the
window's end minus the 6 h fold timeout minus ``OVERRUN``: a fold's process can outlast its
timeout. ``windows.jsonl`` keeps the window's own end, which the filler uses.
"""
from __future__ import annotations

import argparse
import fcntl
import json
import os
import shlex
import subprocess
import sys
import time
from datetime import datetime, timedelta
from pathlib import Path
from typing import List, Optional

REPO = Path(__file__).resolve().parents[2]
LOGS = REPO / 'data' / 'results_sosym_r2' / 'interactive' / 'logs'
V2Y_KBS = ('KB7', 'KB6')
V2_KBS = ('KB5', 'KB6')
OVERRUN = timedelta(minutes=20)     # KB6 2cov example_first fold 1 ran 14 min past its timeout
EXIT_WINDOW = 4             # quacq_sweep's
WAIT_S = 30


def window_end(window: str, now: datetime) -> datetime:
    """When the window that is open at ``now`` ends (local time)."""
    if window == 'office':
        end = now.replace(hour=16, minute=25, second=0, microsecond=0)
        if now.weekday() > 4 or now >= end:
            raise SystemExit(f'no office window is open at {now:%a %H:%M}')
        return end
    end = now.replace(hour=7, minute=55, second=0, microsecond=0)
    while end <= now or end.weekday() > 4:
        end += timedelta(days=1)
    return end


def sweep_until(until: datetime) -> datetime:
    """The ``--until`` the sweep is given for a window that ends at ``until``."""
    return until - OVERRUN


def command(python: str, until: Optional[datetime]) -> str:
    """The shell command: the v2y sweep, the v2 sweep once v2y is done, then the filler if time
    ran out; only the filler without end."""
    py = shlex.quote(python)
    fill = f'exec {py} -u -m apps.sosym_r2.tail_fill'
    if until is None:
        return fill
    sweep = f'{py} -u -m apps.sosym_r2.quacq_sweep'
    end = f'--until {sweep_until(until):%Y-%m-%dT%H:%M}'
    return (f'{sweep} {" ".join(V2Y_KBS)} --variants v2y {end}; s=$?; '
            f'if [ $s -eq 0 ]; then {sweep} {" ".join(V2_KBS)} --variants v2 {end}; s=$?; fi; '
            f'[ $s -eq {EXIT_WINDOW} ] || exit $s; {fill}')


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=(__doc__ or '').split('\n\n')[0])
    ap.add_argument('window', choices=('office', 'home', 'tail'))
    ap.add_argument('--until', type=datetime.fromisoformat, help='local end of the window')
    args = ap.parse_args(argv)
    until = None if args.window == 'tail' else args.until or window_end(args.window, datetime.now())
    log = LOGS / 'sweep.log'
    with log.open('a') as fh:
        try:
            fcntl.flock(fh, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise SystemExit('a sweep is running: nothing launched')
    offset = log.stat().st_size
    with (LOGS / 'launcher.log').open('a') as out:
        proc = subprocess.Popen(['caffeinate', '-ims', '/bin/sh', '-c', command(sys.executable, until)],
                                cwd=REPO, stdout=out, stderr=subprocess.STDOUT,
                                stdin=subprocess.DEVNULL, start_new_session=True,
                                env={**os.environ, 'PYTHONPATH': '.'})
    if until is not None:       # at once: the filler reads it, and the sweep may stop in seconds
        with (LOGS / 'windows.jsonl').open('a') as fh:
            fh.write(json.dumps({
                'sweep_pgid': proc.pid, 'window': args.window,
                'launched': datetime.now().astimezone().isoformat(timespec='seconds'),
                'until': until.astimezone().isoformat(timespec='seconds'),
                'sweep_until': sweep_until(until).astimezone().isoformat(timespec='seconds')}) + '\n')
    print(f'launched pgid {proc.pid}, waiting {WAIT_S} s for its first lines', flush=True)
    time.sleep(WAIT_S)
    with log.open() as fh:
        fh.seek(offset)
        new = fh.read()
    print(new or f'nothing logged: see {LOGS / "launcher.log"}', flush=True)
    return 0 if new else 1


if __name__ == '__main__':
    sys.exit(main())
