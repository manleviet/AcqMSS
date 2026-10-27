"""Resumable batch for the corrected QuAcq baselines (faithful FindC) — built for a laptop that
is closed twice a day. Relaunching the same command resumes: finished jobs are skipped.

Job list (``quacq_fixed_jobs.build_jobs``): QuAcq-ex for every (kb, sampling, fold) incl. 2-COV,
then QuAcq-active once per KB (KB₁ … KB₄, then KB₅). Each job runs in its own process.

Stopping — no new job starts once any of these holds:
- Ctrl-C / SIGTERM (a second Ctrl-C aborts every running job at once);
- the file ``data/results_conmin_r1/quacq_fixed/STOP`` exists (remove it before relaunching);
- ``--until HH:MM`` (local time, next occurrence) is reached. Before that time a job is only
  launched if its estimated duration fits before it, so a 20,000 s learn is never started an
  hour before a move.
A running job then finishes if its estimated remaining wall-clock is under 15 min; otherwise it
is aborted and leaves no output file, so the next launch retries it. Estimates: the committed
wall-clock budget for an active learn, else the mean of the finished jobs of the same
(condition, kb), else of all finished jobs.

Exclusive jobs: an active learn (wall-clock bounded) starts only on an idle machine — the batch
drains the running jobs first — and nothing else starts beside it.

Progress: one line per job event in ``quacq_fixed/progress.log``; a summary (done / pending /
estimated remaining) at every start and stop.

usage: python -m apps.conmin_r1.quacq_fixed_batch [--workers 5] [--until HH:MM] [--kbs ...]
"""
from __future__ import annotations

import argparse
import datetime as dt
import multiprocessing as mp
import signal
import statistics
import time
from typing import Dict, List, Optional

from .quacq_fixed_jobs import (KB_ORDER, OUT_DIR, Job, build_jobs, fold_path, is_complete,
                               is_exclusive, load_complete, nominal_seconds, run_job)

STOP_FILE = OUT_DIR / 'STOP'
LOG = OUT_DIR / 'progress.log'
FINISH_WINDOW_S = 15 * 60
DEFAULT_S = 300.0


def _log(msg: str) -> None:
    line = f'{dt.datetime.now():%Y-%m-%d %H:%M:%S} {msg}'
    print(line, flush=True)
    LOG.parent.mkdir(parents=True, exist_ok=True)
    with LOG.open('a') as f:
        f.write(line + '\n')


def _until(hhmm: Optional[str]) -> Optional[float]:
    if not hhmm:
        return None
    h, m = map(int, hhmm.split(':'))
    now = dt.datetime.now()
    t = now.replace(hour=h, minute=m, second=0, microsecond=0)
    return (t if t > now else t + dt.timedelta(days=1)).timestamp()


def _job_seconds(job: Job) -> Optional[float]:
    """Wall time of a finished job, read back from its outputs."""
    if job.condition == 'QuAcq':
        data = load_complete(fold_path(job.kb, job.es, job.fold, 'QuAcq'))
        return data and data.get('job_wall_s')
    from .quacq_fixed_jobs import active_learn_path
    data = load_complete(active_learn_path(job.kb))
    return data and data.get('wall_s')


class Estimator:
    def __init__(self, jobs: List[Job]):
        self.by_kind: Dict[tuple, List[float]] = {}
        for j in jobs:
            s = is_complete(j) and _job_seconds(j)
            if s:
                self.add(j, s)

    def add(self, job: Job, seconds: float) -> None:
        self.by_kind.setdefault((job.condition, job.kb), []).append(seconds)

    def seconds(self, job: Job) -> float:
        nominal = nominal_seconds(job)
        if nominal is not None:
            return nominal
        same = self.by_kind.get((job.condition, job.kb))
        every = [s for v in self.by_kind.values() for s in v]
        return statistics.mean(same or every) if (same or every) else DEFAULT_S


def _summary(tag: str, jobs: List[Job], est: Estimator, workers: int) -> None:
    pending = [j for j in jobs if not is_complete(j)]
    remaining = sum(est.seconds(j) for j in pending)
    _log(f'SUMMARY {tag}: done {len(jobs) - len(pending)} / pending {len(pending)} / '
         f'est. remaining {remaining / 3600:.1f} h CPU ≈ {remaining / workers / 3600:.1f} h wall '
         f'on {workers} workers')


def _result_fields(job: Job) -> str:
    if job.condition == 'QuAcq':
        data = load_complete(fold_path(job.kb, job.es, job.fold, 'QuAcq')) or {}
        run = data.get('learn', {})
    else:
        from .quacq_fixed_jobs import active_learn_path
        run = load_complete(active_learn_path(job.kb)) or {}
    return f"queries={run.get('n_queries')} convergence_reason={run.get('convergence_reason')}"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument('--workers', type=int, default=5)
    ap.add_argument('--until', metavar='HH:MM', help='stop launching jobs at this local time')
    ap.add_argument('--kbs', nargs='+', default=list(KB_ORDER))
    a = ap.parse_args()
    jobs = build_jobs(a.kbs)
    est, until = Estimator(build_jobs(KB_ORDER)), _until(a.until)   # history of every KB
    pending = [j for j in jobs if not is_complete(j)]
    _log(f'START workers={a.workers} until={a.until or "-"}')
    _summary('start', jobs, est, a.workers)

    signals = {'n': 0}

    def on_signal(signum, _frame):
        signals['n'] += 1
        _log(f'signal {signal.Signals(signum).name} ({signals["n"]}) — '
             + ('winding down' if signals['n'] == 1 else 'aborting all running jobs'))

    signal.signal(signal.SIGINT, on_signal)
    signal.signal(signal.SIGTERM, on_signal)
    ctx = mp.get_context('spawn')
    running: Dict[Job, tuple] = {}            # job → (process, start, est. seconds, exclusive)
    stopping, stop_reason, failed = False, '', set()
    while True:
        now = time.time()
        if not stopping:
            stop_reason = ('signal' if signals['n'] else 'STOP file' if STOP_FILE.exists()
                           else '--until reached' if until and now >= until else '')
            if stop_reason:
                stopping = True
                _log(f'STOPPING ({stop_reason}): no new jobs; {len(running)} running')
                for job, (proc, t0, s, _) in list(running.items()):
                    left = s - (now - t0)
                    if left > FINISH_WINDOW_S:
                        proc.terminate()
                        _log(f'ABORT {job.id} (est. {left / 60:.0f} min left > 15)')
                    else:
                        _log(f'FINISHING {job.id} (est. {max(left, 0) / 60:.0f} min left)')
        if signals['n'] >= 2:
            for job, (proc, _, _, _) in running.items():
                if proc.is_alive():
                    proc.terminate()
        if not stopping and not any(excl for (_, _, _, excl) in running.values()):
            for job in [j for j in pending if j not in running and j not in failed]:
                if len(running) >= a.workers:
                    break
                s = est.seconds(job)
                if until and now + s > until:
                    continue                  # would not finish before the move
                excl = is_exclusive(job)
                if excl and running:
                    break                     # drain: the exclusive job starts on an idle machine
                proc = ctx.Process(target=run_job, args=(job, str(OUT_DIR / 'errors')),
                                   name=job.id)
                proc.start()
                running[job] = (proc, now, s, excl)
                _log(f'START {job.id} (est. {s / 60:.1f} min)' + (' EXCLUSIVE' if excl else ''))
                if excl:
                    break                     # nothing else runs beside it
        for job, (proc, t0, s, _) in list(running.items()):
            if stopping and proc.is_alive() and time.time() - t0 > s + FINISH_WINDOW_S:
                proc.terminate()              # overran its estimate while we wait
                _log(f'ABORT {job.id} (overran estimate while stopping)')
            if proc.is_alive():
                continue
            proc.join()
            del running[job]
            dur = time.time() - t0
            if proc.exitcode == 0 and is_complete(job):
                pending.remove(job)
                est.add(job, _job_seconds(job) or dur)
                _log(f'END {job.id} status=done {dur:.0f}s {_result_fields(job)}')
            elif proc.exitcode == 0 or proc.exitcode > 0:
                failed.add(job)
                _log(f'END {job.id} status=failed {dur:.0f}s exit={proc.exitcode} '
                     f'(see {OUT_DIR / "errors"})')
            else:
                _log(f'END {job.id} status=aborted {dur:.0f}s (no output; retried next launch)')
        launchable = [j for j in pending if j not in failed and j not in running and
                      not (until and time.time() + est.seconds(j) > until)]
        if not running and (stopping or not launchable):
            break
        time.sleep(2)
    _log(f'STOP ({stop_reason or ("all done" if not pending else "nothing launchable")}), '
         f'failed this session: {len(failed)}')
    _summary('stop', jobs, est, a.workers)


if __name__ == '__main__':
    main()
