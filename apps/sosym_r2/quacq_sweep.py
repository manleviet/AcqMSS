"""Runs the iterative-baseline re-run, one fold at a time, each in its own process.

    PYTHONPATH=. python -m apps.sosym_r2.quacq_sweep KB1 KB2 KB3 --until 2026-12-09T08:00

For each KB: v2y on every cell, then v2 on every cell in which a v2y fold collapsed, then
run_compare, the soundness check and the unit table. A finished fold is never re-run: a cell
with a CV file is skipped, and so is a fold with a partial. ``--variants v2y`` or ``--variants v2``
does only that variant's part, so that v2 can come after v2y on every KB.

``--timing-fold KB7 rs_1n example_first 0`` then runs that one v2y fold, which counts as a
finished fold, and writes its time and stop reason to ``kb7_first_folds_timing.json``.

It stops
* (exit 3) after a fold of a KB whose bias covers its target, if that fold has a collapse, a
  depth-limit hit or a constraint that the target does not entail;
* (exit 4) before a fold that could still be running at ``--until``, the time left being
  compared with the fold timeout;
* (exit 1) when a run fails.

Events go to ``logs/sweep.log``, which is also the lock that keeps sweeps one at a time, and
each KB's run output to ``logs/<KB>.log``. ``runs.jsonl`` has one line per fold process.
"""
from __future__ import annotations

import argparse
import fcntl
import json
import os
import subprocess
import sys
import time
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

from apps.run_cv import current_commit
from apps.sosym_r2.interactive_units import (
    BY_LABEL, KB, MAX_QUERIES, N_FOLDS, ROOT, TIMEOUT_S, VARIANTS, Cell, cells)
from apps.sosym_r2.quacq_soundness import check_fold, target_of

EXIT_FAILED, EXIT_FLAG, EXIT_WINDOW = 1, 3, 4
FLAG_COUNTERS = ('quacq_findc_collapse', 'quacq_collapse_fallbacks', 'quacq_findc_depth_limit',
                 'quacq_learned_not_entailed')


class Stop(Exception):
    def __init__(self, status: int, reason: str) -> None:
        super().__init__(reason)
        self.status = status


def flags(kb: KB, fold: dict) -> Dict[str, object]:
    """What in a fold must not happen when the bias covers the target."""
    found: Dict[str, object] = {k: n for k in FLAG_COUNTERS
                                if (n := fold['quacq_diagnostics'][k])}
    unsound = [f'{v.theory}: {item}' for v in check_fold(target_of(kb), fold)
               for item in v.unsound]
    if unsound:
        found['unsound'] = unsound
    return found


class Sweep:
    def __init__(self, root: Path, until: datetime, log,
                 strategies: Optional[Sequence[str]] = None,
                 variants: Sequence[str] = VARIANTS) -> None:
        self.root = root
        self.until = until
        self.log = log
        self.strategies = strategies
        self.variants = variants

    def event(self, text: str) -> None:
        print(f'{datetime.now():%Y-%m-%d %H:%M:%S} {text}', file=self.log, flush=True)

    def _call(self, kb: KB, *args: object) -> int:
        with (self.root / 'logs' / f'{kb.label}.log').open('a') as out:
            cmd = [sys.executable, '-u', '-m', *map(str, args)]
            print(f'\n$ {" ".join(cmd)}', file=out, flush=True)
            return subprocess.run(cmd, stdout=out, stderr=subprocess.STDOUT,
                                  stdin=subprocess.DEVNULL).returncode

    def _run_cv(self, cell: Cell, *extra: object) -> int:
        return self._call(cell.kb, 'apps.run_cv', cell.config_path(self.root),
                          '-o', self.root / cell.variant, '--no-algorithm-subdir', *extra)

    def run_fold(self, cell: Cell, fold: int) -> None:
        if datetime.now() + timedelta(seconds=TIMEOUT_S) > self.until:
            raise Stop(EXIT_WINDOW, f'{cell.id} fold {fold} may not finish before {self.until}')
        self.event(f'start {cell.id} fold {fold}')
        started, t0, load = datetime.now().astimezone(), time.monotonic(), os.getloadavg()
        status = self._run_cv(cell, '--folds', fold, '--phase-log',
                              self.root / 'phases' / f'{cell.id}_fold{fold}.jsonl')
        wall = time.monotonic() - t0
        with (self.root / 'runs.jsonl').open('a') as fh:
            fh.write(json.dumps({
                'cell': cell.id, 'kb': cell.kb.label, 'fold': fold, 'commit': current_commit(),
                'start': started.isoformat(timespec='seconds'), 'wall_s': round(wall, 1),
                'returncode': status, 'loadavg_before': [round(x, 2) for x in load]}) + '\n')
        result = cell.fold(fold, self.root)
        if status or result is None:
            raise Stop(EXIT_FAILED, f'{cell.id} fold {fold}: run_cv exit {status}, '
                                    f'partial {"missing" if result is None else "written"}')
        self.event(f'done {cell.id} fold {fold}: {wall:.0f} s, q={result["n_queries"]}, '
                   f'{result["convergence_reason"]}, |KB|={result["statistics"]["n_kb"]}, '
                   f'accuracy={result["accuracy"]:.4f}')
        found = flags(cell.kb, result)
        if found:
            self.event(f'FLAG {cell.id} fold {fold}: {found}')
            if cell.kb.covered:
                raise Stop(EXIT_FLAG, f'{cell.kb.label} is covered by its bias: {found}')

    def run_cell(self, cell: Cell) -> None:
        if cell.cv_file(self.root).exists():
            return
        cell.config_path(self.root).write_text(cell.config_text())
        for fold in range(N_FOLDS):
            if cell.fold(fold, self.root) is None:
                self.run_fold(cell, fold)
        # The last fold's run has merged the cell, unless the sweep died between the two.
        if not cell.cv_file(self.root).exists() and self._run_cv(cell, '--merge-only'):
            raise Stop(EXIT_FAILED, f'{cell.id}: merge failed')

    def cells(self, kb: KB, variant: str) -> List[Cell]:
        return [c for c in cells(kb, variant)
                if self.strategies is None or c.strategy in self.strategies]

    def score(self, kb: KB) -> None:
        # Only this sweep's variants: a CV file that an earlier sweep scored stays as it is.
        files = [c.cv_file(self.root) for v in self.variants for c in self.cells(kb, v)
                 if c.cv_file(self.root).exists()]
        suffix = '' if 'v2y' in self.variants else '_v2'
        config = self.root / 'configs' / f'score_{kb.label}{suffix}.toml'
        # One block per CV file: run_compare scores a whole kb_dir with its block's oracle.
        config.write_text('# Generated by apps/sosym_r2/quacq_sweep.py -- do not edit by hand.\n'
                          '[general]\nverbose = false\n\n[compare]\nstrategy = "all"\n'
                          + ''.join(f'\n[[models]]\nname = "{f.parent.name}/{f.stem}"\n'
                                    f'oracle = "{kb.fm}"\nbias = "{kb.bias}"\nkb_dir = "{f}"\n'
                                    for f in files))
        self._call_or_stop(kb, 'apps.run_compare', config)
        self.tabulate(kb)

    def tabulate(self, kb: KB) -> None:
        self._call_or_stop(kb, 'apps.sosym_r2.quacq_soundness', '--root', self.root)
        self._call_or_stop(kb, 'apps.sosym_r2.quacq_unit_table', '--root', self.root)

    def _call_or_stop(self, kb: KB, *args: object) -> None:
        status = self._call(kb, *args)
        if status:
            raise Stop(EXIT_FAILED, f'{args[0]}: exit {status}')

    def timing_fold(self, cell: Cell, fold: int) -> None:
        cell.config_path(self.root).write_text(cell.config_text())
        try:
            if cell.fold(fold, self.root) is None:
                self.run_fold(cell, fold)
        finally:                    # a flag stops the sweep, but the fold has been timed
            if (result := cell.fold(fold, self.root)) is not None:
                runs = [json.loads(line) for line in (self.root / 'runs.jsonl').open()]
                run = [r for r in runs if (r['cell'], r['fold']) == (cell.id, fold)][-1]
                (self.root / f'{cell.kb.label.lower()}_first_folds_timing.json').write_text(
                    json.dumps([{**run, 'max_queries': MAX_QUERIES, 'timeout_s': TIMEOUT_S,
                                 'n_queries': result['n_queries'],
                                 'convergence_reason': result['convergence_reason'],
                                 'n_kb': result['statistics']['n_kb'],
                                 'runtime_s': result['performance']['runtime_ms'] / 1000}],
                               indent=1) + '\n')
        self.tabulate(cell.kb)

    def run_kb(self, kb: KB) -> None:
        self.event(f'KB {kb.label} {kb.name}')
        if 'v2y' in self.variants:
            for cell in self.cells(kb, 'v2y'):
                self.run_cell(cell)
        if 'v2' in self.variants:
            for v2y in self.cells(kb, 'v2y'):
                if v2y.collapsed(self.root):
                    self.run_cell(Cell(kb, v2y.strategy, v2y.mode, 'v2'))
        self.score(kb)
        self.event(f'KB {kb.label} done')


def parse(argv: Optional[List[str]] = None) -> Tuple[List[KB], argparse.Namespace]:
    ap = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    ap.add_argument('kbs', nargs='+', choices=tuple(BY_LABEL), metavar='KB')
    ap.add_argument('--until', type=datetime.fromisoformat, required=True,
                    help='local time at which the machine is no longer free')
    ap.add_argument('--root', type=Path, default=ROOT)
    ap.add_argument('--strategies', nargs='+', help='only these sampling strategies (dry run)')
    ap.add_argument('--variants', nargs='+', choices=VARIANTS, default=VARIANTS,
                    help='only these QuAcq variants')
    ap.add_argument('--timing-fold', nargs=4, metavar=('KB', 'STRATEGY', 'MODE', 'FOLD'),
                    help='one v2y fold to time after the KBs')
    args = ap.parse_args(argv)
    return [BY_LABEL[k] for k in args.kbs], args


def main() -> int:
    kbs, args = parse()
    if 'ACQMSS_TRACEMALLOC' in os.environ:
        raise SystemExit('ACQMSS_TRACEMALLOC is set: the sweep runs with tracemalloc on')
    for name in ('logs', 'configs', 'phases'):
        (args.root / name).mkdir(parents=True, exist_ok=True)
    with (args.root / 'logs' / 'sweep.log').open('a') as log:
        try:
            fcntl.flock(log, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise SystemExit('another sweep is running')
        sweep = Sweep(args.root, args.until, log, args.strategies, args.variants)
        sweep.event(f'SWEEP start pid {os.getpid()}: {" ".join(k.label for k in kbs)}, '
                    f'{" ".join(args.variants)}, '
                    f'until {args.until}, commit {current_commit()}')
        try:
            for kb in kbs:
                sweep.run_kb(kb)
            if args.timing_fold:
                label, strategy, mode, fold = args.timing_fold
                sweep.timing_fold(Cell(BY_LABEL[label], strategy, mode, 'v2y'), int(fold))
        except Stop as stop:
            sweep.event(f'SWEEP stopped ({stop.status}): {stop}')
            return stop.status
        except BaseException as exc:
            sweep.event(f'SWEEP died: {exc!r}')
            raise
        sweep.event('SWEEP done')
        return 0


if __name__ == '__main__':
    sys.exit(main())
