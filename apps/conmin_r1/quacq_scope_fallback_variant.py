"""QuAcq-active with the scope-localised fallback (variant ``v2y``: on a collapse, ¬e⁻[Y] over
FindScope's scope instead of ¬e⁻ over the whole query) for the KBs whose bias lacks target
constructs (REAL-FM-4, busybox). Learned once per KB at the committed budget, then scored on
every fold exactly like the v2 batch; resumable (complete outputs are skipped).

Run it ALONE on the machine (wall-clock budget): it is meant to be chained after the batch.
QuAcq-ex is not re-run: no v2 QuAcq-ex fold on these KBs collapsed, so a fallback never fires.

usage: python -m apps.conmin_r1.quacq_scope_fallback_variant REAL-FM-4 busybox-1.18.0
"""
from __future__ import annotations

import logging
import sys
import time

from . import R1_DIR
from .quacq_fixed_jobs import Job, _learn_captured, _scores, _write, folds_of, load_complete
from .quacq_fixed_learn import learn_active
from .quacq_fixed_score import fold_ctx

OUT = R1_DIR / 'quacq_fixed_v2y'


def run_kb(kb: str) -> None:
    learn_path = OUT / kb / 'active_learn.json'
    run = load_complete(learn_path)
    if run is None:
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
