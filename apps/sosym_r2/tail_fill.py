"""Fills the idle end of a machine window with example_only folds, after the QuAcq sweep.

    PYTHONPATH=. python -m apps.sosym_r2.tail_fill

The sweep (``quacq_sweep``) starts a fold only if its whole 6 h timeout, plus the 20 min a fold's
process may run past it (``launch_window.OVERRUN``), fits in the window, so up to 6 h 20 min stay
idle at the end. This runs there, as long as one fits, the next example_only fold
of KB7, else of KB6, in the sweep's order within the KB: v2y first, then, once neither KB has a
v2y example_only fold left, v2 on each example_only cell in which a v2y fold collapsed, the cells
the sweep's v2 part would run. A fold fits if the time left is at least 1.5 times the longest
example_only fold of either variant measured so far on its KB, or 2 h if there is none yet.
example_first folds are left to the sweep.

It starts only if the sweep log ends with the sweep's own stop for lack of time (``SWEEP stopped
(4)``): not after a flag, a failure or a killed sweep. It holds the sweep's lock, and passes it to
the fold, so that a fold that outlives this process still keeps the next sweep from starting. The
window and its end are those of the last launch in ``logs/windows.jsonl``, where this adds a line
of its own, with the commit of this module, before its first fold.

A fold still running at the end of the window is killed and discarded: its partial, merged file
and phase log are removed, and the sweep runs it again later. ``runs.jsonl`` keeps a line for it,
with a non-zero return code, and the sweep log says ``discarded``. When the last two attempts at
a KB's next fold were both cut at the deadline, the filler leaves that KB alone and logs it: the
fold runs in the sweep, where 6 h fit, and the KB can fill tails again once the fold has a result.

Exit codes: 0 when nothing fits any more, also after a discarded fold; 2 when it must not start;
otherwise the sweep's (1 for a failed run, 3 for a flag on a covered KB).
"""
from __future__ import annotations

import argparse
import fcntl
import json
import os
import signal
import subprocess
import sys
from datetime import datetime, timedelta
from pathlib import Path
from typing import List, Optional, Sequence, Tuple

from apps.sosym_r2.interactive_units import (
    BY_LABEL, KB, N_FOLDS, ROOT, TIMEOUT_S, VARIANTS, Cell, cells)
from apps.sosym_r2.launch_window import OVERRUN
from apps.sosym_r2.quacq_sweep import EXIT_WINDOW, Stop, Sweep
from apps.sosym_r2.run_untimed import (
    GRACE_S, POLL_S, STOP_SIGNALS, Interrupted, interrupted, stop_group, wait_until)

FILL_KBS = (BY_LABEL['KB7'], BY_LABEL['KB6'])
MODE = 'example_only'
MARGIN = 1.5
UNMEASURED = timedelta(hours=2)
MAX_CUTS = 2
CUT = 'cut at the deadline'
EXIT_NOT_STARTED = 2


def _records(path: Path) -> List[dict]:
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()] \
        if path.exists() else []


def fill_cells(kb: KB, variant: str, root: Path) -> List[Cell]:
    """The KB's example_only cells of a variant: every one for v2y; for v2, as in the sweep, those
    in which a v2y fold collapsed."""
    v2y = [cell for cell in cells(kb, 'v2y') if cell.mode == MODE]
    if variant == 'v2y':
        return v2y
    return [Cell(kb, cell.strategy, MODE, variant) for cell in v2y if cell.collapsed(root)]


def first_missing(cells_: Sequence[Cell], root: Path) -> Optional[Tuple[Cell, int]]:
    for cell in cells_:
        if not cell.cv_file(root).exists():
            for fold in range(N_FOLDS):
                if cell.fold(fold, root) is None:
                    return cell, fold
    return None


def next_fold(kb: KB, root: Path, kbs: Sequence[KB] = FILL_KBS) -> Optional[Tuple[Cell, int]]:
    """The KB's first example_only fold without a result: of v2y, else of v2 once none of the
    KBs has a v2y one left."""
    if (pick := first_missing(fill_cells(kb, 'v2y', root), root)) is not None:
        return pick
    if any(first_missing(fill_cells(other, 'v2y', root), root) for other in kbs):
        return None
    return first_missing(fill_cells(kb, 'v2', root), root)


def needed(kb: KB, root: Path) -> timedelta:
    """The time that must be left to start an example_only fold of the KB."""
    ids = {cell.id for variant in VARIANTS for cell in cells(kb, variant) if cell.mode == MODE}
    walls = [run['wall_s'] for run in _records(root / 'runs.jsonl')
             if run['cell'] in ids and run['returncode'] == 0]
    return MARGIN * timedelta(seconds=max(walls)) if walls else UNMEASURED


def cut_too_often(kb: KB, root: Path) -> Optional[Tuple[Cell, int]]:
    """The KB's next fold, if the deadline cut its last two attempts; else None."""
    log = root / 'logs' / 'sweep.log'
    if (pick := next_fold(kb, root)) is None or not log.exists():
        return None
    cell, fold = pick
    attempts = [CUT in line for line in log.read_text().splitlines()
                if f' discarded {cell.id} fold {fold}, ' in line][-MAX_CUTS:]
    return pick if len(attempts) == MAX_CUTS and all(attempts) else None


def choose(left: timedelta, root: Path, kbs: Sequence[KB] = FILL_KBS) -> Optional[Tuple[Cell, int]]:
    """The fold to start with this much time left; None if nothing fits."""
    for kb in kbs:
        if left >= needed(kb, root) and (pick := next_fold(kb, root)) is not None \
                and cut_too_often(kb, root) is None:
            return pick
    return None


def why_not(log_text: str, window: Optional[dict], now: datetime) -> Optional[str]:
    """Why the tail must not be filled now; None if it may be."""
    lines = [line for line in log_text.splitlines() if line.strip() and ' UNTIMED ' not in line]
    if not lines or f' SWEEP stopped ({EXIT_WINDOW})' not in lines[-1]:
        return f'the sweep did not stop for lack of time: {lines[-1] if lines else "empty log"}'
    if window is None:
        return 'no launch in windows.jsonl'
    left = window_end(window) - now
    if left <= timedelta(0):
        return f'the window closed at {window["until"]}'
    if left >= timedelta(seconds=TIMEOUT_S) + OVERRUN:
        return f'{left} left: the sweep itself can still start a fold'
    return None


def window_end(window: dict) -> datetime:
    """The end of a launch's window, as naive local time like the sweep's ``--until``."""
    return datetime.fromisoformat(window['until']).astimezone().replace(tzinfo=None)


def module_commit() -> str:
    """The commit of this module; the folds it starts must be traceable to one."""
    def git(*args: str) -> str:
        return subprocess.run(['git', *args, '--', __file__], capture_output=True, text=True,
                              check=True).stdout.strip()
    commit = git('log', '-1', '--format=%H')
    if not commit or git('status', '--porcelain'):
        raise SystemExit(f'{__file__} is not committed: not started')
    return commit


class TailFill(Sweep):
    """The sweep's way to run, record and check a fold, with a deadline instead of the 6 h check."""

    def __init__(self, root: Path, deadline: datetime, log) -> None:
        super().__init__(root, datetime.max, log, variants=VARIANTS)
        self.deadline = deadline
        self.cut = False

    def _call(self, kb: KB, *args: object) -> int:
        with (self.root / 'logs' / f'{kb.label}.log').open('a') as out:
            cmd = [sys.executable, '-u', '-m', *map(str, args)]
            print(f'\n$ {" ".join(cmd)}', file=out, flush=True)
            proc = subprocess.Popen(cmd, stdout=out, stderr=subprocess.STDOUT,
                                    stdin=subprocess.DEVNULL, start_new_session=True,
                                    pass_fds=(self.log.fileno(),))
            try:
                self.cut = wait_until(proc, self.deadline, POLL_S) is None
            finally:
                if proc.poll() is None:         # the deadline, or a signal to this process
                    stop_group(proc, GRACE_S)
            self.cut = self.cut and proc.returncode != 0        # it may have ended just in time
            return proc.returncode

    def run_fold(self, cell: Cell, fold: int) -> None:
        self.cut = False
        cell.config_path(self.root).write_text(cell.config_text())
        try:
            super().run_fold(cell, fold)
        except Stop:
            if not self.cut:
                raise
            self.discard(cell, fold, f'{CUT} {self.deadline}')
        except Interrupted as stop:
            self.discard(cell, fold, f'stopped by signal {stop.signum}')
            raise

    def discard(self, cell: Cell, fold: int, reason: str) -> None:
        # The fold had no result when it started, so all three files are this run's.
        for path in (cell.partial(fold, self.root), cell.cv_file(self.root),
                     self.root / 'phases' / f'{cell.id}_fold{fold}.jsonl'):
            path.unlink(missing_ok=True)
        self.event(f'discarded {cell.id} fold {fold}, to be run again: {reason}')

    def report_left_to_the_sweep(self, kbs: Sequence[KB] = FILL_KBS) -> None:
        for kb in kbs:
            if (pick := cut_too_often(kb, self.root)) is not None:
                self.event(f'TAIL leaves {kb.label} to the sweep: {pick[0].id} fold {pick[1]} was '
                           f'{CUT} {MAX_CUTS} times in a row')

    def fill(self, before_first=lambda: None) -> int:
        """Runs folds until none fits; returns how many finished."""
        self.report_left_to_the_sweep()
        n_started = n_done = 0
        while (pick := choose(self.deadline - datetime.now(), self.root)) is not None:
            if not n_started:
                before_first()
            n_started += 1
            self.run_fold(*pick)
            if self.cut:
                self.report_left_to_the_sweep([pick[0].kb])
                break
            n_done += 1
        return n_done


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=(__doc__ or '').split('\n\n')[0])
    ap.add_argument('--root', type=Path, default=ROOT)
    root = ap.parse_args(argv).root
    if 'ACQMSS_TRACEMALLOC' in os.environ:
        raise SystemExit('ACQMSS_TRACEMALLOC is set: the folds run with tracemalloc on')
    commit = module_commit()
    log_path, windows_path = root / 'logs' / 'sweep.log', root / 'logs' / 'windows.jsonl'
    with log_path.open('a') as log:
        try:
            fcntl.flock(log, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            print('a sweep is running: not started', file=sys.stderr)
            return EXIT_NOT_STARTED
        window = (_records(windows_path) or [None])[-1]
        if (reason := why_not(log_path.read_text(), window, datetime.now())) is not None:
            print(f'not started: {reason}', file=sys.stderr)
            return EXIT_NOT_STARTED

        def record_launch() -> None:
            with windows_path.open('a') as fh:
                fh.write(json.dumps({
                    'sweep_pgid': os.getpgid(0), 'window': window['window'],
                    'launched': datetime.now().astimezone().isoformat(timespec='seconds'),
                    'until': window['until'], 'tail_fill_commit': commit}) + '\n')

        for sig in STOP_SIGNALS:
            signal.signal(sig, interrupted)
        tail = TailFill(root, window_end(window), log)
        tail.event(f'TAIL start pid {os.getpid()}: until {tail.deadline}, commit {commit}')
        try:
            n_done = tail.fill(record_launch)
        except Stop as stop:
            tail.event(f'TAIL stopped ({stop.status}): {stop}')
            return stop.status
        except Interrupted as stop:
            tail.event(f'TAIL stopped by signal {stop.signum}')
            return 128 + stop.signum
        except BaseException as exc:
            tail.event(f'TAIL died: {exc!r}')
            raise
        tail.event(f'TAIL done: {n_done} folds finished, '
                   f'{"one discarded" if tail.cut else "nothing more fits"}')
        return 0


if __name__ == '__main__':
    sys.exit(main())
