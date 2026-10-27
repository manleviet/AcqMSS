"""Gate for the corrected QuAcq (v2): with the change disabled, QuAcq-ex and QuAcq-active on
REAL-FM-7 rs_1n fold 0 must reproduce the persisted names (``kbs/REAL-FM-7/rs_1n_fold0.json``)
and the committed query counts / stop reasons / diagnostic counters
(``data/results_conmin/conmin_eval_long.csv``). Then the same two runs with the change enabled,
for the record. Writes ``quacq_fixed/gate.json``; exits non-zero on a mismatch.

usage: python -m apps.conmin_r1.quacq_fixed_gate
"""
from __future__ import annotations

import csv
import json
import sys

from . import COMMITTED_LONG_CSV, R1_DIR
from .kb_store import record_path
from .quacq_fixed_learn import learn_active, learn_ex

KB, ES, FOLD = 'REAL-FM-7', 'rs_1n', 0
OUT = R1_DIR / 'quacq_fixed' / 'gate.json'
CONDITIONS = {'QuAcq': lambda v: learn_ex(KB, ES, FOLD, variant=v),
              'QuAcq-active': lambda v: learn_active(KB, variant=v)}


def _expected(condition: str) -> dict:
    rec = next(r for r in json.loads(record_path(KB, ES, FOLD).read_text())
               if r['condition'] == condition)
    row = next(r for r in csv.DictReader(COMMITTED_LONG_CSV.open())
               if (r['kb'], r['example_set'], r['fold'], r['condition']) ==
               (KB, ES, str(FOLD), condition))
    return {'names': rec['names'], 'n_queries': int(row['oracle_queries']),
            'convergence_reason': row['convergence_reason'],
            'quacq_bandaid_drops': int(row['quacq_bandaid_drops']),
            'quacq_findc_unconfirmed': int(row['quacq_findc_unconfirmed'])}


def _observed(run: dict) -> dict:
    return {'names': run['names'], 'n_queries': run['n_queries'],
            'convergence_reason': run['convergence_reason'],
            'quacq_bandaid_drops': run['diagnostics']['quacq_bandaid_drops'],
            'quacq_findc_unconfirmed': run['diagnostics']['quacq_findc_unconfirmed']}


def main() -> int:
    report, ok = {'kb': KB, 'example_set': ES, 'fold': FOLD}, True
    for cond, learn in CONDITIONS.items():
        exp, off = _expected(cond), learn('submitted')
        mism = {k: (exp[k], v) for k, v in _observed(off).items() if exp[k] != v}
        ok &= not mism
        on = learn('v2')
        report[cond] = {'expected': exp, 'disabled': off, 'mismatches': mism, 'enabled': on}
        print(f"{cond}: disabled {'REPRODUCES' if not mism else f'MISMATCH {mism}'} "
              f"(|KB|={len(off['names'])}, q={off['n_queries']}, {off['convergence_reason']}); "
              f"enabled |KB|={len(on['names'])}, q={on['n_queries']}, "
              f"{on['convergence_reason']}, pick_any={on['diagnostics']['quacq_findc_pick_any']}, no_cand={on['diagnostics']['quacq_findc_no_candidate']}, "
              f"bandaid={on['diagnostics']['quacq_bandaid_drops']}", flush=True)
    report['gate'] = 'PASS' if ok else 'FAIL'
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(report, indent=1))
    print(f"gate: {report['gate']} → {OUT}")
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main())
