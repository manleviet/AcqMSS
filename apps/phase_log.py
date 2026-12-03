"""Append-only per-phase log of a ConGen run: checks and elapsed time, streamed.

A fold's result is written only when the fold ends, so a run stopped inside its only
fold leaves nothing. With ``run_cv --phase-log FILE`` every ConGen phase -- GenerateNE
(``prepare_task``), AcqMSS (the outermost ``find_mss``) and Reduce -- appends a JSON
line when it starts and when it ends, and a heartbeat line every ``interval`` seconds
while one runs. Each line carries the profiler's check counters at that moment.

Logging only: the wrappers call the original methods with the same arguments and
return their results untouched, and the heartbeat thread only reads counters.

    with PhaseLog(Path('phases.jsonl')):
        ...   # run folds as usual
"""
from __future__ import annotations

import functools
import json
import threading
import time
from pathlib import Path
from typing import Optional

COUNTERS = ('shared_preprocessing_quickxplain_checks', 'paper_consistency_checks',
            'redundancy_consistency_checks', 'is_consistent_test_cases_calls',
            'is_consistent_calls', 'acqmss_calls')


def _counters(profiler) -> dict:
    return {c: profiler.get_metric(c, 0) or 0 for c in COUNTERS} if profiler is not None else {}


class PhaseLog:
    def __init__(self, path: Path, interval: float = 300.0) -> None:
        self.path = path
        self.interval = interval
        self._lock = threading.Lock()
        self._phase: Optional[tuple] = None   # (name, start, profiler)
        self._depth = 0
        self._stop = threading.Event()
        self._patched: list = []

    def _write(self, event: str, phase: str, start: float, profiler) -> None:
        line = {'event': event, 'phase': phase, 'wall': round(time.time(), 1),
                'elapsed_s': round(time.monotonic() - start, 3), 'counters': _counters(profiler)}
        with self._lock, self.path.open('a') as fh:
            fh.write(json.dumps(line) + '\n')

    def _wrap(self, owner, attr: str, phase: str, profiler_of) -> None:
        original = getattr(owner, attr)
        log = self

        @functools.wraps(original)
        def wrapper(*args, **kwargs):
            log._depth += 1
            outermost = log._depth == 1
            profiler = profiler_of(args, kwargs)
            start = time.monotonic()
            if outermost:
                log._phase = (phase, start, profiler)
                log._write('start', phase, start, profiler)
            try:
                return original(*args, **kwargs)
            finally:
                if outermost:
                    log._write('end', phase, start, profiler)
                    log._phase = None
                log._depth -= 1

        setattr(owner, attr, wrapper)
        self._patched.append((owner, attr, original))

    def _heartbeat(self) -> None:
        while not self._stop.wait(self.interval):
            current = self._phase
            if current is not None:
                self._write('heartbeat', current[0], current[1], current[2])

    def __enter__(self) -> 'PhaseLog':
        from conacq.algorithms.acqmss.acqmss import AcqMSS
        from conacq.algorithms.acqmss.congen_model import ConGenModel
        from conacq.algorithms.acqmss.reduce import Reduce
        self._wrap(ConGenModel, 'prepare_task', 'generate_ne', lambda a, k: k.get('profiler'))
        self._wrap(AcqMSS, 'find_mss', 'acqmss', lambda a, k: a[0].profiler)
        self._wrap(Reduce, 'reduce', 'reduce', lambda a, k: a[0].profiler)
        threading.Thread(target=self._heartbeat, daemon=True).start()
        return self

    def __exit__(self, *exc) -> None:
        self._stop.set()
        for owner, attr, original in reversed(self._patched):
            setattr(owner, attr, original)
