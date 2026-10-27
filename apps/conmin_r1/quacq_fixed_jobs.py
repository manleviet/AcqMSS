"""Jobs of the corrected-QuAcq batch (v2): what a worker runs and where it persists.

Two kinds, in batch order:
- ``QuAcq``        (kb, es, fold): QuAcq-ex learn → score this fold → ``<es>_fold<f>_QuAcq.json``.
- ``QuAcq-active`` (kb): learn once (committed budget) → ``active_learn.json`` written the
  moment the learn returns → each of the KB's folds scored → ``<es>_fold<f>_QuAcq-active.json``.
  A relaunch with ``active_learn.json`` present only scores the missing folds.
Every file is written atomically with ``complete: true``; a job is done iff all its outputs are.
"""
from __future__ import annotations

import json
import logging
import os
import signal
import sys
import time
import traceback
from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional

from . import R1_DIR, folds_path
from .quacq_fixed_learn import ACTIVE_BUDGET, learn_active, learn_ex

OUT_DIR = R1_DIR / 'quacq_fixed'
KB_ORDER = ('REAL-FM-7', 'fqa', 'arcade-game', 'REAL-FM-4', 'busybox-1.18.0')
ALL_ES = ('2cov', 'ff', 'rs_1n', 'rs_2n', 'rs_3n', 'rs_m')
NO_CANDIDATE_LOGGER = 'conacq.quacq.findc.no_candidate'


@dataclass(frozen=True)
class Job:
    condition: str                 # 'QuAcq' (QuAcq-ex) | 'QuAcq-active'
    kb: str
    es: Optional[str] = None
    fold: Optional[int] = None

    @property
    def id(self) -> str:
        return '/'.join([self.condition, self.kb] +
                        ([self.es, f'fold{self.fold}'] if self.es else []))


def folds_of(kb: str) -> List[tuple]:
    return [(es, f) for es in ALL_ES if Path(folds_path(kb, es)).exists() for f in range(3)]


def fold_path(kb: str, es: str, fold: int, condition: str) -> Path:
    return OUT_DIR / kb / f'{es}_fold{fold}_{condition}.json'


def active_learn_path(kb: str) -> Path:
    return OUT_DIR / kb / 'active_learn.json'


LAST_KBS = ('busybox-1.18.0',)   # QuAcq-ex alone takes 1.5–3 h per fold: only after KB₁–KB₄


def build_jobs(kbs) -> List[Job]:
    """KB₁–KB₄: QuAcq-ex (cheap), then one QuAcq-active job per KB; then KB₅ the same way."""
    kbs = [kb for kb in KB_ORDER if kb in kbs]
    jobs = []
    for group in ([kb for kb in kbs if kb not in LAST_KBS], [kb for kb in kbs if kb in LAST_KBS]):
        jobs += [Job('QuAcq', kb, es, f) for kb in group for es, f in folds_of(kb)]
        jobs += [Job('QuAcq-active', kb) for kb in group]
    return jobs


def load_complete(path: Path) -> Optional[dict]:
    try:
        data = json.loads(path.read_text())
    except (OSError, ValueError):
        return None
    return data if data.get('complete') else None


def outputs(job: Job) -> List[Path]:
    if job.condition == 'QuAcq':
        return [fold_path(job.kb, job.es, job.fold, 'QuAcq')]
    return [active_learn_path(job.kb)] + [fold_path(job.kb, es, f, 'QuAcq-active')
                                          for es, f in folds_of(job.kb)]


def is_complete(job: Job) -> bool:
    return all(load_complete(p) is not None for p in outputs(job))


def is_exclusive(job: Job) -> bool:
    """An active learn is bounded by a WALL CLOCK: run alone, or machine load decides where it
    stops (fqa under load: 3,227 queries in 400 s vs 5,000 in 302 s alone). Scoring-only
    reruns of an already-learned KB are not exclusive."""
    return job.condition == 'QuAcq-active' and load_complete(active_learn_path(job.kb)) is None


def nominal_seconds(job: Job) -> Optional[float]:
    """Known upper estimate (active learn: committed clock + overrun margin), else None."""
    if job.condition == 'QuAcq-active' and load_complete(active_learn_path(job.kb)) is None:
        return ACTIVE_BUDGET[job.kb][1] * 1.05 + 600.0
    return None


def _write(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix('.json.tmp')
    tmp.write_text(json.dumps({**data, 'complete': True}, indent=1, ensure_ascii=False))
    tmp.replace(path)                      # atomic: an aborted job never leaves a half file


class _NoCandidateCapture(logging.Handler):
    """Collects FindC's 'no candidate with this scope' diagnostic records."""

    def __init__(self, kb: str):
        super().__init__(logging.INFO)
        self.kb, self.items = kb, []

    def emit(self, record):
        from .quacq_fixed_score import bias_entries_for_clauses
        rejectors = []
        for cl in getattr(record, 'findc_superset_clauses', []):
            entries = bias_entries_for_clauses(self.kb, cl)
            rejectors.append({'ids': [e['id'] for e in entries],
                              'operator': entries[0]['operator'] if entries else None,
                              'n_vars': len({abs(lit) for c in cl for lit in c})})
        self.items.append({'scope': getattr(record, 'findc_scope', []),
                           'superset_rejectors': rejectors})


def _learn_captured(job: Job, learn):
    log = logging.getLogger(NO_CANDIDATE_LOGGER)
    cap = _NoCandidateCapture(job.kb)
    log.addHandler(cap)
    log.setLevel(logging.INFO)
    log.propagate = False
    try:
        run = learn()
    finally:
        log.removeHandler(cap)
    from .quacq_fixed_score import collapse_coverage, fold_ctx, literal_target_constructs
    ctx = fold_ctx(job.kb, *(folds_of(job.kb)[0] if job.es is None else (job.es, job.fold)))
    run['no_candidate'] = cap.items
    kept = set(run['learned_before_reduce']) | set(run['remaining_bias'])
    run['target_dropped'] = [c for c in literal_target_constructs(job.kb, ctx['gt'])
                             if c not in kept]
    run['collapse_coverage'] = collapse_coverage(job.kb, ctx['gt'], run['fallback_clauses'])
    return run, ctx


def _scores(ctx, cond, run):
    """v2 delivered theory (bias constraints + ¬e⁻ fallbacks) and the first-collapse snapshot
    (QuAcq verbatim stops there; = the final theory when nothing collapsed)."""
    from .quacq_fixed_score import score_theory
    first = run['first_collapse_names']
    return {'score': score_theory(ctx, cond, run['names'], run['fallback_clauses']),
            'score_first_collapse': score_theory(ctx, cond, run['names'] if first is None
                                                 else first)}


def _execute(job: Job) -> None:
    from .quacq_fixed_score import fold_ctx
    t0 = time.time()
    if job.condition == 'QuAcq':
        run, ctx = _learn_captured(job, lambda: learn_ex(job.kb, job.es, job.fold))
        _write(fold_path(job.kb, job.es, job.fold, 'QuAcq'),
               {'job': job.id, 'learn': run, **_scores(ctx, 'QuAcq', run),
                'job_wall_s': time.time() - t0})
        return
    run = load_complete(active_learn_path(job.kb))
    if run is None:
        run, _ = _learn_captured(job, lambda: learn_active(job.kb))
        _write(active_learn_path(job.kb), {'job': job.id, **run})
    for es, f in folds_of(job.kb):
        path = fold_path(job.kb, es, f, 'QuAcq-active')
        if load_complete(path) is None:
            _write(path, {'job': job.id, 'learn_file': active_learn_path(job.kb).name,
                          'n_queries': run['n_queries'],
                          'convergence_reason': run['convergence_reason'],
                          **_scores(fold_ctx(job.kb, es, f), 'QuAcq-active', run)})


def run_job(job: Job, err_dir: str) -> None:
    """Worker entry (own process). Ctrl-C belongs to the batch runner, not to the job."""
    signal.signal(signal.SIGINT, signal.SIG_IGN)
    logging.basicConfig(level=logging.ERROR)
    try:
        _execute(job)
    except Exception:
        Path(err_dir).mkdir(parents=True, exist_ok=True)
        (Path(err_dir) / (job.id.replace('/', '__') + '.err')).write_text(traceback.format_exc())
        sys.stdout.flush()
        os._exit(1)
