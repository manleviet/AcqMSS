"""QuAcq-ex and QuAcq-active learning for the corrected QuAcq baseline (FindC pick-any).

The two learn calls are exactly the ones of the submitted sweep — QuAcq-ex:
``QuAcqRunner(..., query_mode='example_only').run(tr_pos, tr_neg, shuffle_seed=fold)``
(``conmin_cv_evaluator._eval_quacq_fold``); QuAcq-active: ``_learn_quacq_active`` with the
committed per-KB budget (``ACTIVE_BUDGET`` = the ``qa_max_queries``/``qa_timeout_s`` of the
committed QuAcq-active rows), learned once per KB
(fold-independent: no shuffle, no examples). ``variant`` sets the switches:
``submitted`` (all off — reproduces the submitted runs, the gate), ``v1`` (faithful FindC:
two-directional discrimination, partial queries on Y; example-only mode also gets the
discriminating generator), ``v2`` (v1 + construct-aware FindC candidates + collapse handling:
no band-aid, first-collapse snapshot, ¬e⁻ fallbacks) and ``v2y`` (v2 with the fallback ¬e⁻[Y]
over FindScope's scope instead of the whole query).
"""
from __future__ import annotations

import time

import conacq.eval.conmin_cv_evaluator as ev
from conacq.algorithms.quacq.findc import FindC
from conacq.algorithms.quacq.quacq import QuAcq
from conacq.runners import QuAcqRunner

from . import SOLVER, bias_path, examples_path, fm_path, folds_path

# (max_queries, wall-clock timeout s) as recorded in data/results_conmin/conmin_eval_long.csv.
ACTIVE_BUDGET = {'REAL-FM-7': (5000, 400.0), 'fqa': (5000, 400.0),
                 'arcade-game': (5000, 7200.0), 'REAL-FM-4': (5000, 20000.0),
                 'busybox-1.18.0': (5000, 36000.0)}


# FindC.faithful, FindC.construct_aware, QuAcq.collapse_fallback, QuAcq.fallback_on_scope
VARIANTS = {'submitted': (False, False, False, False), 'v1': (True, False, False, False),
            'v2': (True, True, True, False), 'v2y': (True, True, True, True)}


def set_variant(variant: str) -> None:
    (FindC.faithful, FindC.construct_aware, QuAcq.collapse_fallback,
     QuAcq.fallback_on_scope) = VARIANTS[variant]


def _payload(res, variant: str, wall_s: float, **extra) -> dict:
    return {'names': list(res.kb_constraints), 'n_queries': res.n_queries,
            'convergence_reason': res.convergence_reason, 'runtime_ms': res.runtime_ms,
            'wall_s': wall_s, 'diagnostics': dict(res.diagnostics),
            'bandaid_dropped': list(res.bandaid_dropped), 'variant': variant,
            'first_collapse_names': res.first_collapse_kb,
            'first_collapse_n_queries': res.first_collapse_n_queries,
            'fallback_clauses': res.fallback_clauses,
            'learned_before_reduce': res.learned_before_reduce,
            'remaining_bias': res.remaining_bias, 'solver': SOLVER, **extra}


def train_split(kb: str, es: str, fold: int):
    ex = ev.ExampleIO.load_json(examples_path(kb, es))
    tr_pos, tr_neg, _, _ = ev.apply_folds(
        ev.load_folds(folds_path(kb, es)), [e.assignments for e in ex.positive],
        [e.assignments for e in ex.negative], fold)
    return tr_pos, tr_neg


def learn_ex(kb: str, es: str, fold: int, variant: str = 'v2') -> dict:
    """QuAcq-ex: pool examples (training fold), oracle labels, pool shuffled by ``fold``."""
    set_variant(variant)
    tr_pos, tr_neg = train_split(kb, es, fold)
    t0 = time.time()
    runner = QuAcqRunner(bias_path(kb), fm_path(kb), SOLVER, query_mode='example_only',
                         use_incremental=True)
    try:
        res = runner.run(tr_pos, tr_neg, shuffle_seed=fold)
    finally:
        runner.cleanup()
    return _payload(res, variant, time.time() - t0, shuffle_seed=fold,
                    max_queries=runner.max_queries)


def learn_active(kb: str, variant: str = 'v2', timeout_s: float | None = None) -> dict:
    """QuAcq-active: generated queries, committed budget (``timeout_s`` overrides the clock)."""
    set_variant(variant)
    maxq, committed_timeout = ACTIVE_BUDGET[kb]
    timeout = committed_timeout if timeout_s is None else timeout_s
    t0 = time.time()
    res = ev._learn_quacq_active(bias_path(kb), fm_path(kb), SOLVER, True, maxq, timeout)
    return _payload(res, variant, time.time() - t0, max_queries=maxq, timeout_s=timeout)
