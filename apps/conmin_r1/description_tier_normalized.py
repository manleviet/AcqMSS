"""Normalised description tier (``desc_norm``) beside the shipped one (``desc``), shipped numbers
unchanged.

The shipped ground-truth descriptions (``conacq/oracle/constraint_description.py``) recognise
cross-tree constraints written ``A => B`` / ``!(A & B)`` / ``A => !B`` only; a UVL constraint
written ``A | !B`` keeps flamapy's raw string ``(Constraint i) OR[A][NOT[B][]]`` and can never
equal the bias's ``B requires A``. ``desc_norm`` rewrites exactly that 2-literal form to
``B requires A``. Wider raw forms (3–4 literals: REAL-FM-4 1, busybox 9) are left as they are —
no bias construct expresses them, so no description could match.

Gate: with identity normalisation the computation reproduces the shipped desc F1 of every
persisted record and the committed CSV's desc P/R of the same row (asserted). Outputs ``description_tier_normalized.csv`` (per record) and
``description_tier_normalized_summary.csv`` (Table-5 view: no 2-COV, fold means).

usage: python -m apps.conmin_r1.description_tier_normalized
"""
from __future__ import annotations

import csv
import re
import statistics
from collections import defaultdict
from functools import lru_cache
from pathlib import Path
from typing import Iterable, Optional, Set, Tuple

import conacq.eval.conmin_cv_evaluator as ev

from . import COMMITTED_LONG_CSV, R1_DIR, bias_path, fm_path
from .kb_store import iter_records

RAW_REQUIRES = re.compile(r'^\(Constraint \d+\) OR\[([^\[\]]+)\]\[NOT\[([^\[\]]+)\]\[\]\]$')


def normalize(desc: str) -> str:
    """``(Constraint i) OR[A][NOT[B][]]`` (= ¬B ∨ A) → ``B requires A``; anything else unchanged."""
    m = RAW_REQUIRES.match(desc)
    return f'{m.group(2)} requires {m.group(1)}' if m else desc


@lru_cache(maxsize=None)
def _kb(kb: str):
    gt = ev.GroundTruthData.from_uvl(Path(fm_path(kb)))
    return frozenset(gt.descriptions), ev.BiasIO.load_from_json(bias_path(kb))


def prf(names: Iterable[str], kb: str, normalise: bool = True) -> Tuple[Optional[float], float, float]:
    """Description-tier P/R/F1 of the learned bias names (same sets as the shipped tier)."""
    gt_desc, bias = _kb(kb)
    fm: Set[str] = {normalize(d) for d in gt_desc} if normalise else set(gt_desc)
    acq = {bias.get_description(n) for n in names if bias.has_constraint(n)}
    tp = len(acq & fm)
    p = tp / len(acq) if acq else None
    r = tp / len(fm) if fm else 0.0
    f1 = 2 * p * r / (p + r) if p and r else 0.0
    return p, r, f1


def _close(a, b) -> bool:
    return (a is None and b in (None, 0, 0.0, 1.0)) or (a is not None and abs(a - (b or 0)) < 1e-9)


def _key(kb, es, fold, cond, neg, k):
    return (kb, es, str(fold), cond, neg, '' if k in (None, '') else str(k))


def main():
    committed = {_key(r['kb'], r['example_set'], r['fold'], r['condition'], r['negatives'],
                      r['k']): r for r in csv.DictReader(COMMITTED_LONG_CSV.open())}
    rows = []
    for rec in iter_records():
        p0, r0, f0 = prf(rec['names'], rec['kb'], normalise=False)
        sh = rec['shipped']
        c = committed[_key(rec['kb'], rec['example_set'], rec['fold'], rec['condition'],
                           rec['negatives'], rec['k'])]
        cp = float(c['desc_p']) if c['desc_p'] not in ('', None) else None
        assert _close(f0, sh['desc_f1']) and _close(p0, cp) and _close(r0, float(c['desc_r'])), \
            (rec['kb'], rec['example_set'], rec['fold'], rec['condition'], rec['k'], p0, cp)
        sh = {**sh, 'desc_p': cp, 'desc_r': float(c['desc_r'])}
        p, r, f = prf(rec['names'], rec['kb'])
        rows.append({'kb': rec['kb'], 'example_set': rec['example_set'], 'fold': rec['fold'],
                     'condition': rec['condition'], 'negatives': rec['negatives'],
                     'k': '' if rec['k'] is None else rec['k'],
                     'desc_p': sh['desc_p'], 'desc_r': sh['desc_r'], 'desc_f1': sh['desc_f1'],
                     'desc_norm_p': '' if p is None else p, 'desc_norm_r': r, 'desc_norm_f1': f})
    out = R1_DIR / 'description_tier_normalized.csv'
    with out.open('w', newline='') as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    groups = defaultdict(list)
    for r in rows:
        if r['example_set'] != '2cov':
            groups[(r['kb'], r['condition'], r['negatives'], r['k'])].append(r)
    summary = []
    for (kb, cond, neg, k), rr in sorted(groups.items()):
        mean = lambda c: statistics.mean(float(x[c]) for x in rr if x[c] not in ('', None))
        summary.append({'kb': kb, 'condition': cond, 'negatives': neg, 'k': k, 'n_folds': len(rr),
                        **{c: round(mean(c), 4) for c in ('desc_r', 'desc_norm_r', 'desc_f1',
                                                          'desc_norm_f1')}})
    with (R1_DIR / 'description_tier_normalized_summary.csv').open('w', newline='') as fh:
        w = csv.DictWriter(fh, fieldnames=list(summary[0]))
        w.writeheader()
        w.writerows(summary)
    print(f'{len(rows)} records: shipped desc P/R/F1 reproduced (identity normalisation) → {out}')
    for s in summary:
        if s['condition'] in ('A', 'QuAcq-active') or (s['condition'] == 'C∪S' and str(s['k']) == '1'):
            print(f"  {s['kb']:12} {s['condition']:12} k={s['k'] or '-':2} desc R {s['desc_r']:.3f}"
                  f" → {s['desc_norm_r']:.3f}   F1 {s['desc_f1']:.3f} → {s['desc_norm_f1']:.3f}")


if __name__ == '__main__':
    main()
