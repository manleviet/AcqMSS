"""Runs one untimed measurement under the QuAcq sweep's lock, and stops it at a deadline.

    PYTHONPATH=. python -m apps.sosym_r2.run_untimed --until 2026-12-10T07:55 -- \
        python apps/sosym_r1/measure_reduce_order_sensitivity.py --cv-dirs ... --out ...

The sweep reports each fold's runtime, so nothing may run beside a timed fold. Holding the
sweep's own lock (``logs/sweep.log``) for the whole run makes the two exclusive both ways:
this exits if a sweep is running, and a sweep started meanwhile refuses to start. The
deadline keeps that second case from costing a sweep window: at ``--until`` the command's
whole process group is stopped (SIGTERM, then SIGKILL after a grace period) and the lock
is released.

The lock is also passed to the command, so it is held for as long as the command runs,
even if this launcher dies first: an orphaned command can cost a sweep window but never
overlap a timed fold. The deadline is checked against the wall clock every few seconds,
because the clock behind ``Popen.wait(timeout)`` stops while the machine sleeps.

Start, end and kill are written to the sweep log, so it shows every use of the machine.

Exit codes: the command's own; 3 when a sweep holds the lock; 4 when the deadline has
already passed; 124 when the command was stopped at the deadline.
"""
from __future__ import annotations

import argparse
import fcntl
import os
import signal
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from typing import List, Optional

from apps.sosym_r2.interactive_units import ROOT

REPO = Path(__file__).resolve().parents[2]
EXIT_LOCKED, EXIT_LATE, EXIT_DEADLINE = 3, 4, 124
GRACE_S = 30.0
POLL_S = 5.0
STOP_SIGNALS = (signal.SIGTERM, signal.SIGINT, signal.SIGHUP, signal.SIGQUIT)


class Interrupted(Exception):
    def __init__(self, signum: int) -> None:
        super().__init__(signum)
        self.signum = signum


def interrupted(signum, _frame):
    raise Interrupted(signum)


def event(log, text: str) -> None:
    print(f'{datetime.now():%Y-%m-%d %H:%M:%S} {text}', file=log, flush=True)


def stop_group(proc: subprocess.Popen, grace_s: float) -> None:
    for sig, wait_s in ((signal.SIGTERM, grace_s), (signal.SIGKILL, None)):
        try:
            os.killpg(proc.pid, sig)
        except ProcessLookupError:
            return
        try:
            proc.wait(timeout=wait_s)
            return
        except subprocess.TimeoutExpired:
            continue


def exit_status(returncode: int) -> int:
    """A command killed by signal n exits 128 + n, as a shell reports it."""
    return 128 - returncode if returncode < 0 else returncode


def wait_until(proc: subprocess.Popen, until: datetime, poll_s: float) -> Optional[int]:
    """The command's return code, or None once the wall clock has passed ``until``."""
    while True:
        remaining = (until - datetime.now()).total_seconds()
        if remaining <= 0:
            return proc.poll()
        try:
            return proc.wait(timeout=min(poll_s, remaining))
        except subprocess.TimeoutExpired:
            continue


def parse(argv: Optional[List[str]] = None) -> argparse.Namespace:
    ap = argparse.ArgumentParser(description=(__doc__ or '').split('\n\n')[0])
    ap.add_argument('--until', type=datetime.fromisoformat, required=True,
                    help='local time by which the command must have stopped')
    ap.add_argument('--lock', type=Path, default=REPO / ROOT / 'logs' / 'sweep.log',
                    help="the sweep's lock and event log; its directory must exist")
    ap.add_argument('--grace', type=float, default=GRACE_S,
                    help='seconds between SIGTERM and SIGKILL at the deadline')
    ap.add_argument('--poll', type=float, default=POLL_S, help=argparse.SUPPRESS)
    ap.add_argument('command', nargs=argparse.REMAINDER,
                    help='the command, after --')
    args = ap.parse_args(argv)
    if args.command[:1] == ['--']:
        args.command = args.command[1:]
    if not args.command:
        ap.error('no command given')
    return args


def main(argv: Optional[List[str]] = None) -> int:
    args = parse(argv)
    if not args.lock.parent.is_dir():
        # A missing directory means the path is not the sweep's: locking a fresh file
        # there would exclude nothing.
        print(f'{args.lock.parent} does not exist: not started', file=sys.stderr)
        return EXIT_LOCKED
    with args.lock.open('a') as log:
        try:
            fcntl.flock(log, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            print('a sweep is running: not started', file=sys.stderr)
            return EXIT_LOCKED
        if datetime.now() >= args.until:
            print(f'deadline {args.until} has passed: not started', file=sys.stderr)
            return EXIT_LATE

        previous = {sig: signal.signal(sig, interrupted) for sig in STOP_SIGNALS}
        proc = None
        try:
            proc = subprocess.Popen(args.command, start_new_session=True,
                                    pass_fds=(log.fileno(),))
            event(log, f'UNTIMED start pid {proc.pid}, until {args.until}: '
                       f'{" ".join(args.command)}')
            returncode = wait_until(proc, args.until, args.poll)
            if returncode is None:
                stop_group(proc, args.grace)
                event(log, f'UNTIMED killed at deadline {args.until}: pid {proc.pid}')
                return EXIT_DEADLINE
            event(log, f'UNTIMED end pid {proc.pid}: exit {returncode}')
            return exit_status(returncode)
        except Interrupted as stop:
            if proc is not None:
                stop_group(proc, args.grace)
                event(log, f'UNTIMED stopped by signal {stop.signum}: pid {proc.pid}')
            return 128 + stop.signum
        finally:
            for sig, handler in previous.items():
                signal.signal(sig, handler)


if __name__ == '__main__':
    sys.exit(main())
