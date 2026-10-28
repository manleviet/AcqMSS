"""QuAcq-active with the scope-localised fallback (variant ``v2y``: on a collapse, ¬e⁻[Y] over
FindScope's scope instead of ¬e⁻ over the whole query) for the KBs whose bias lacks target
constructs (REAL-FM-4, busybox). Learned once per KB at the committed budget, then scored on
every fold exactly like the v2 batch; resumable (complete outputs are skipped).

Run it ALONE on the machine (wall-clock budget): it is meant to be chained after the batch.
QuAcq-ex is not re-run: no v2 QuAcq-ex fold on these KBs collapsed, so a fallback never fires.

A learn is started only if its committed wall-clock budget (+5 %, + 10 min scoring) ends before
the local time in ``quacq_fixed_v2y/UNTIL`` (HH:MM, next occurrence) when that file exists — the
laptop is moved twice a day; a skipped KB is learned by the next launch.

usage: python -m apps.conmin_r1.quacq_scope_fallback_variant REAL-FM-4 busybox-1.18.0
"""
from __future__ import annotations

import datetime as dt
import logging
import sys
import time

from . import R1_DIR
from .quacq_fixed_jobs import Job, _learn_captured, _scores, _write, folds_of, load_complete
from .quacq_fixed_learn import ACTIVE_BUDGET, learn_active
from .quacq_fixed_score import fold_ctx

OUT = R1_DIR / 'quacq_fixed_v2y'
UNTIL_FILE = OUT / 'UNTIL'


def _fits(kb: str) -> bool:
    if not UNTIL_FILE.exists():
        return True
    h, m = map(int, UNTIL_FILE.read_text().strip().split(':'))
    now = dt.datetime.now()
    until = now.replace(hour=h, minute=m, second=0, microsecond=0)
    until = until if until > now else until + dt.timedelta(days=1)
    need = dt.timedelta(seconds=ACTIVE_BUDGET[kb][1] * 1.05 + 600)
    ok = now + need <= until
    if not ok:
        print(f'{kb}: skipped — budget {need} does not end before {until:%Y-%m-%d %H:%M}', flush=True)
    return ok


def run_kb(kb: str) -> None:
    learn_path = OUT / kb / 'active_learn.json'
    run = load_complete(learn_path)
    if run is None:
        if not _fits(kb):
            return
        t0 = time.time()
        run, _ = _learn_captured(Job('QuAcq-active', kb), lambda: learn_active(kb, 'v2y'))
        _write(learn_path, {'job': f'QuAcq-active-v2y/{kb}', **run})
        print(f'{kb}: learned {len(run["names"])} constraints, {run["n_queries"]} queries, '
              f'{run["convergence_reason"]}, {time.time() - t0:.0f}s', flush=True)
    for es, f in folds_of(kb):
        path = OUT / kb / f'{es}_fold{f}_QuAcq-active.json'
        if load_complete(path) is None:
            _write(path, {'job': f'QuAcq-active-v2y/{kb}', 'learn_file': learn_path.name,
                          'n_queries': run['n_queries'],
                          'convergence_reason': run['convergence_reason'],
                          **_scores(fold_ctx(kb, es, f), 'QuAcq-active', run)})
    print(f'{kb}: scored {len(folds_of(kb))} folds', flush=True)


def main():
    logging.basicConfig(level=logging.ERROR)
    for kb in sys.argv[1:] or ['REAL-FM-4', 'busybox-1.18.0']:
        run_kb(kb)


if __name__ == '__main__':
    main()
