"""Rows for the corrected-QuAcq report, one per (variant, condition, kb, sampling, fold), all
scored through ``quacq_fixed_score`` (the r1 path), so submitted and corrected are comparable:

- ``faithful``      corrected runs, read from ``quacq_fixed/<kb>/*_{QuAcq,QuAcq-active}.json``;
- ``submitted``     the persisted submitted theories (``kbs/``), re-scored (KB₁–KB₄); busybox has
                    no persisted theory, so its submitted row comes from the committed CSV
                    (description/clause tiers, exact_equiv, accuracy only; semantic tier bg = ∅);
- ``pick-any``      KB₁ QuAcq-active with the rejected pick-any-as-specified change;
- ``ConMin k=1``    C∪S raw k = 1 from ``kbs/`` (reference for the verdict);
- ``∅ + root``      the empty theory with the root axiom (floor of the semantic tier: root and
                    every child → root clause are entailed by bg alone), all five KBs.
Queries and time: committed ``oracle_queries`` / ``total_ms`` for submitted and ConMin, the
run's own ``n_queries`` / ``runtime_ms`` for the corrected rows. Reference rows are cached in
``quacq_fixed/reference_scores.json`` (delete it to recompute).
"""
from __future__ import annotations

import csv
import json
from concurrent.futures import ProcessPoolExecutor
from typing import List

from . import COMMITTED_LONG_CSV, KBS
from .kb_store import record_path
from .quacq_fixed_jobs import KB_ORDER, OUT_DIR, folds_of, load_complete

KB_NAMES = set(KB_ORDER)
from .quacq_fixed_score import fold_ctx, score_theory

CACHE = OUT_DIR / 'reference_scores.json'
EMPTY_CACHE = OUT_DIR / 'empty_root_scores.json'
PICK_ANY = OUT_DIR / 'REAL-FM-7_active_pick_any_as_specified.json'
COMMITTED_KEYS = ('desc_p', 'desc_r', 'desc_f1', 'clause_p', 'clause_r', 'clause_f1',
                  'sem_p', 'sem_r', 'sem_f1', 'exact_equiv', 'accuracy')


def _committed():
    out = {}
    for r in csv.DictReader(COMMITTED_LONG_CSV.open()):
        if r['condition'] in ('QuAcq', 'QuAcq-active') or (
                r['condition'] == 'C∪S' and r['negatives'] == 'raw' and r['k'] == '1'):
            cond = 'ConMin k=1' if r['condition'] == 'C∪S' else r['condition']
            out[(cond, r['kb'], r['example_set'], int(r['fold']))] = r
    return out


def _meta(variant, cond, kb, es, fold, queries, time_ms, reason):
    return {'variant': variant, 'condition': cond, 'kb': kb, 'example_set': es, 'fold': fold,
            'oracle_queries': queries, 'time_ms': time_ms, 'convergence_reason': reason or ''}


def _reference_fold(kb, es, fold):
    committed = _committed()
    recs = {(r['condition'], r['k']): r for r in json.loads(record_path(kb, es, fold).read_text())}
    ctx, rows = fold_ctx(kb, es, fold), []
    pick = json.loads(PICK_ANY.read_text()) if kb == 'REAL-FM-7' else None
    for cond, key in (('QuAcq', ('QuAcq', None)), ('QuAcq-active', ('QuAcq-active', None)),
                      ('ConMin k=1', ('C∪S', 1))):
        rec, c = recs[key], committed[(cond, kb, es, fold)]
        row = score_theory(ctx, cond, rec['names']) if cond != 'ConMin k=1' else \
            _score_with_fallback(ctx, rec)
        rows.append({**_meta('submitted' if cond != 'ConMin k=1' else 'ConMin', cond, kb, es,
                             fold, int(c['oracle_queries'] or 0), float(c['total_ms'] or 0),
                             c['convergence_reason']), **row, 'condition': cond})
    if pick:
        rows.append({**_meta('pick-any', 'QuAcq-active', kb, es, fold, pick['n_queries'],
                             pick['runtime_ms'], pick['convergence_reason']),
                     **score_theory(ctx, 'QuAcq-active', pick['names']), 'condition': 'QuAcq-active'})
    return rows


def _score_with_fallback(ctx, rec):
    from .reduce_a_ablation import _score
    return {'kb': ctx['kb'], 'example_set': ctx['es'], 'fold': ctx['fold'],
            **_score(ctx, 'ConMin k=1', rec['names'], rec['fallback_clauses'])}


def _busybox_submitted() -> List[dict]:
    rows = []
    for (cond, kb, es, fold), c in _committed().items():
        if kb == 'busybox-1.18.0':
            rows.append({**_meta('submitted' if cond != 'ConMin k=1' else 'ConMin', cond, kb, es,
                                 fold, int(c['oracle_queries'] or 0), float(c['total_ms'] or 0),
                                 c['convergence_reason']), 'n_kb': int(c['size'] or 0),
                         'committed_only': 1, **{k: float(c[k]) for k in COMMITTED_KEYS if c[k]}})
    return rows


def _desc_norm(names, kb) -> dict:
    from .description_tier_normalized import prf
    p, r, f1 = prf(names, kb)
    return {'desc_norm_p': p, 'desc_norm_r': r, 'desc_norm_f1': f1}


def _add_desc_norm(rows: List[dict]) -> List[dict]:
    """desc_norm for the cached reference rows, from the theories' names (busybox committed-only
    rows have none and stay without it)."""
    recs, pick = {}, json.loads(PICK_ANY.read_text())['names']
    for r in rows:
        if r.get('committed_only'):
            continue
        if r['variant'] == 'empty':
            names = []
        elif r['variant'] == 'pick-any':
            names = pick
        else:
            key = (r['kb'], r['example_set'], r['fold'])
            if key not in recs:
                recs[key] = {(x['condition'], x['k']): x for x in
                             json.loads(record_path(*key).read_text())}
            names = recs[key][('C∪S', 1) if r['condition'] == 'ConMin k=1'
                              else (r['condition'], None)]['names']
        r.update(_desc_norm(names, r['kb']))
    return rows


def reference_rows(workers: int = 2) -> List[dict]:
    if CACHE.exists():
        return _add_desc_norm(json.loads(CACHE.read_text()))
    jobs = [(kb, es, f) for kb in KBS for es, f in folds_of(kb)]
    with ProcessPoolExecutor(max_workers=workers) as pool:
        rows = [r for part in pool.map(_reference_fold, *zip(*jobs)) for r in part]
    rows += _busybox_submitted()
    CACHE.write_text(json.dumps(rows, indent=1))
    return _add_desc_norm(rows)


def _empty_fold(kb, es, fold):
    return {**_meta('empty', '∅ + root', kb, es, fold, 0, 0.0, ''),
            **score_theory(fold_ctx(kb, es, fold), '∅ + root', []), 'condition': '∅ + root'}


def empty_root_rows(workers: int = 2) -> List[dict]:
    if EMPTY_CACHE.exists():
        return _add_desc_norm(json.loads(EMPTY_CACHE.read_text()))
    from .quacq_fixed_jobs import KB_ORDER
    jobs = [(kb, es, f) for kb in KB_ORDER for es, f in folds_of(kb)]
    with ProcessPoolExecutor(max_workers=workers) as pool:
        rows = list(pool.map(_empty_fold, *zip(*jobs)))
    EMPTY_CACHE.write_text(json.dumps(rows, indent=1))
    return rows


V1_DIR = OUT_DIR.parent / 'quacq_fixed_v1'
V2Y_DIR = OUT_DIR.parent / 'quacq_fixed_v2y'      # active only: scope-localised fallback


def _kb_dirs(root):
    return sorted(p for p in root.iterdir() if p.is_dir() and p.name in KB_NAMES) \
        if root.exists() else []


def _variant_rows(meta_variant, cond, kb, es, f, run, out, key):
    first = key == 'score_first_collapse'
    names = run['first_collapse_names'] if first and run.get('first_collapse_names') is not None \
        else run['names']
    q = run['first_collapse_n_queries'] if first and run.get('first_collapse_n_queries') \
        else run['n_queries']
    reason = 'collapse' if first and run.get('first_collapse_names') is not None \
        else run['convergence_reason']
    return {**_meta(meta_variant, cond, kb, es, f, q, run['runtime_ms'], reason),
            **out[key], 'condition': cond, **_desc_norm(names, kb),
            'n_collapses': run['diagnostics'].get('quacq_findc_collapse', 0),
            'n_fallbacks': len(run.get('fallback_clauses') or [])}


def corrected_rows() -> List[dict]:
    """v1 (``quacq_fixed_v1/``) and v2 (``quacq_fixed/``: delivered theory with fallbacks, and
    the first-collapse snapshot as ``v2-first``)."""
    rows = []
    for root, variants in ((V1_DIR, (('v1', 'score'),)),
                           (OUT_DIR, (('v2', 'score'), ('v2-first', 'score_first_collapse'))),
                           (V2Y_DIR, (('v2y', 'score'),))):
        for kb_dir in _kb_dirs(root):
            kb = kb_dir.name
            learn = load_complete(kb_dir / 'active_learn.json')
            for es, f in folds_of(kb):
                ex = load_complete(kb_dir / f'{es}_fold{f}_QuAcq.json')
                act = load_complete(kb_dir / f'{es}_fold{f}_QuAcq-active.json')
                for variant, key in variants:
                    if ex and key in ex:
                        rows.append(_variant_rows(variant, 'QuAcq', kb, es, f, ex['learn'], ex, key))
                    if act and learn and key in act:
                        rows.append(_variant_rows(variant, 'QuAcq-active', kb, es, f, learn,
                                                  act, key))
    return rows


def run_records(root=OUT_DIR):
    """Per-run learn payloads (diagnostics) — QuAcq-ex per fold, QuAcq-active per KB."""
    out = []
    for kb_dir in _kb_dirs(root):
        for es, f in folds_of(kb_dir.name):
            ex = load_complete(kb_dir / f'{es}_fold{f}_QuAcq.json')
            if ex:
                out.append({'condition': 'QuAcq', 'kb': kb_dir.name, 'example_set': es,
                            'fold': f, **ex['learn']})
        learn = load_complete(kb_dir / 'active_learn.json')
        if learn:
            out.append({'condition': 'QuAcq-active', 'kb': kb_dir.name, **learn})
    return out
