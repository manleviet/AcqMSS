"""Starts the QuAcq sweep for a machine window, then the tail filler, and records the launch.

    .venv/bin/python apps/sosym_r2/launch_window.py office      # until 16:25 today
    .venv/bin/python apps/sosym_r2/launch_window.py home        # until 07:55 on the next weekday
    .venv/bin/python apps/sosym_r2/launch_window.py tail        # only the filler, in the open window

Both run in one detached process group under ``caffeinate``, so they outlive the terminal. The
filler starts only if the sweep exits 4, its stop for lack of time. A window ends 5 minutes before
the machine is needed; ``--until`` gives another end.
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
KBS = ('KB7', 'KB6')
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


def command(python: str, until: Optional[datetime]) -> str:
    """The shell command: the sweep, then the filler if time ran out; only the filler without end."""
    py = shlex.quote(python)
    fill = f'exec {py} -u -m apps.sosym_r2.tail_fill'
    if until is None:
        return fill
    return (f'{py} -u -m apps.sosym_r2.quacq_sweep {" ".join(KBS)} --variants v2y '
            f'--until {until:%Y-%m-%dT%H:%M}; s=$?; [ $s -eq {EXIT_WINDOW} ] || exit $s; {fill}')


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
                'until': until.astimezone().isoformat(timespec='seconds')}) + '\n')
    print(f'launched pgid {proc.pid}, waiting {WAIT_S} s for its first lines', flush=True)
    time.sleep(WAIT_S)
    with log.open() as fh:
        fh.seek(offset)
        new = fh.read()
    print(new or f'nothing logged: see {LOGS / "launcher.log"}', flush=True)
    return 0 if new else 1


if __name__ == '__main__':
    sys.exit(main())
