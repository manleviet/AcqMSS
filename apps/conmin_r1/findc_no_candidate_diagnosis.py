"""Why does faithful FindC find no candidate for FindScope's scope Y (the only path left to the
band-aid)? Re-runs QuAcq-active (faithful FindC) with the query rail only (no wall clock, so the
trajectory is the reported one regardless of machine load), captures every "no candidate"
exit (full query e, Y, remaining bias) and classifies it. Cτ is used for the diagnosis only.

Per exit: V = Cτ clauses the full query e violates; V_Y = those e[Y] alone violates (all their
variables in Y); R_Y = remaining bias constructs c with root ∧ e[Y] ∧ c UNSAT (own solver).
Classes, first match wins (the flags of every class are kept):
  A  some c ∈ R_Y has scope ⊋ Y                       construct-granularity gap
  B  |V| ≥ 2 and no clause of V has scope exactly Y   multi-violation mislocalisation
  C  Y ⊆ scope of exactly one clause of V             bias coverage gap
  D  other
Writes ``quacq_fixed/findc_no_candidate/<kb>.json`` and regenerates the NO-CANDIDATE block of
``quacq_fixed.md``.

usage: python -m apps.conmin_r1.findc_no_candidate_diagnosis REAL-FM-7 fqa
"""
from __future__ import annotations

import collections
import json
import logging
import sys
from pathlib import Path

from pysat.solvers import Solver

import conacq.eval.conmin_cv_evaluator as ev
from conacq.algorithms.quacq.quacq_model_builder import QuAcqModelBuilder
from conacq.algorithms.quacq.task_preparation import QuAcqTaskInput

from . import SOLVER, bias_path, fm_path
from .quacq_fixed_jobs import NO_CANDIDATE_LOGGER, OUT_DIR, active_learn_path, load_complete
from .quacq_fixed_learn import ACTIVE_BUDGET, learn_active
from .quacq_fixed_score import bias_entries_for_clauses

DIAG_DIR = OUT_DIR / 'findc_no_candidate'
MD = OUT_DIR.parent / 'quacq_fixed.md'
BEGIN, END = '<!-- BEGIN NO-CANDIDATE -->', '<!-- END NO-CANDIDATE -->'
CLASSES = {'A': 'construct-granularity gap (e[Y] rejects a construct with scope ⊋ Y)',
           'B': 'multi-violation mislocalisation (|V| ≥ 2, no violated clause has scope Y)',
           'C': 'bias coverage gap (Y within the scope of exactly one violated clause)',
           'D': 'other'}


class _Capture(logging.Handler):
    def __init__(self):
        super().__init__(logging.INFO)
        self.events = []

    def emit(self, r):
        self.events.append({'scope': r.findc_scope, 'query': r.findc_query,
                            'remaining': r.findc_remaining})


def _learn(kb):
    log, cap = logging.getLogger(NO_CANDIDATE_LOGGER), _Capture()
    log.addHandler(cap), log.setLevel(logging.INFO)
    log.propagate = False
    try:
        run = learn_active(kb, timeout_s=10 ** 9)            # query rail only
    finally:
        log.removeHandler(cap)
    return run, cap.events


def _context(kb):
    oracle = ev.FMOracle(fm_path(kb), solver_name=SOLVER, use_incremental=True)
    try:
        model = (QuAcqModelBuilder.from_bias(bias_path(kb))
                 .with_oracle_data(oracle.oracle_data).build())
        prepared = model.prepare_task(QuAcqTaskInput(oracle.oracle_data))
        root = [list(c) for c in oracle.oracle_data.get_root_clauses()]
    finally:
        oracle.cleanup()
    gt = ev.GroundTruthData.from_uvl(Path(fm_path(kb)))
    return model, prepared, root, [list(c) for c in gt.clauses]


def _vars(clauses):
    return {abs(lit) for cl in clauses for lit in cl}


def classify(ev_, kb, model, prepared, root, target):
    n2i, i2n = model.name_to_id, {v: k for k, v in model.name_to_id.items()}
    y = {n2i[f] for f in ev_['scope']}
    full = {n2i[f] if v else -n2i[f] for f, v in ev_['query'].items()}
    e_y = [lit for lit in full if abs(lit) in y]
    viol = [cl for cl in target if all(-lit in full for lit in cl)]
    viol_y = [cl for cl in viol if _vars([cl]) <= y]
    rej = []
    for aid in ev_['remaining']:
        cl = [list(c) for c in prepared.task.constraint_clauses.get(aid, ())]
        if not cl or not (_vars(cl) & y):
            continue
        with Solver(name=SOLVER, bootstrap_with=root + cl) as s:
            if not s.solve(assumptions=e_y):
                rej.append((aid, cl))
    flags = {'A': any(_vars(cl) > y for _, cl in rej),
             'B': len(viol) >= 2 and not any(_vars([cl]) == y for cl in viol),
             'C': sum(y <= _vars([cl]) for cl in viol) == 1}
    cls = next((k for k in 'ABC' if flags[k]), 'D')
    lit = lambda l: ('' if l > 0 else '¬') + i2n[abs(l)]
    construct = lambda aid, cl: {
        'id': prepared.describe.get_description(aid),
        **{k: e.get(k) for e in bias_entries_for_clauses(kb, cl)[:1]
           for k in ('operator', 'description')}}
    return {'class': cls, 'flags': flags, 'Y': sorted(ev_['scope']),
            'violated_full': [' ∨ '.join(map(lit, cl)) for cl in viol],
            'violated_by_e_Y': [' ∨ '.join(map(lit, cl)) for cl in viol_y],
            'e_Y_rejects': [construct(a, cl) for a, cl in rej],
            'e_Y_rejects_superset': [construct(a, cl) for a, cl in rej if _vars(cl) > y]}


def diagnose(kb):
    run, events = _learn(kb)
    model, prepared, root, target = _context(kb)
    rows = [classify(e, kb, model, prepared, root, target) for e in events]
    reported = load_complete(active_learn_path(kb)) or {}
    same = (reported.get('names'), reported.get('n_queries')) == (run['names'], run['n_queries'])
    out = {'kb': kb, 'n_queries': run['n_queries'], 'convergence_reason': run['convergence_reason'],
           'n_kb': len(run['names']), 'bandaid_drops': run['diagnostics']['quacq_bandaid_drops'],
           'max_queries': ACTIVE_BUDGET[kb][0], 'timeout_s': None,
           'same_as_reported_run': same, 'events': rows,
           'counts': dict(collections.Counter(r['class'] for r in rows)),
           'flag_counts': {k: sum(r['flags'][k] for r in rows) for k in 'ABC'}}
    DIAG_DIR.mkdir(parents=True, exist_ok=True)
    (DIAG_DIR / f'{kb}.json').write_text(json.dumps(out, indent=1, ensure_ascii=False))
    print(f"{kb}: {len(rows)} no-candidate exits {out['counts']} flags {out['flag_counts']} "
          f"band-aid {out['bandaid_drops']} same_as_reported={same}", flush=True)
    return out


def _example(r):
    sup = ', '.join(f"{c['id']} {c.get('operator')} ({c.get('description')})"
                    for c in r['e_Y_rejects_superset'][:2]) or '—'
    return (f"  - Y = {{{', '.join(r['Y'])}}}; e violates {len(r['violated_full'])} target "
            f"clause(s): {'; '.join(r['violated_full'][:3])}"
            f"{' …' if len(r['violated_full']) > 3 else ''}; e[Y] alone violates "
            f"{'; '.join(r['violated_by_e_Y']) or 'none'}; superset constructs e[Y] rejects: {sup}")


def render(results):
    lines = [BEGIN, '## FindC "no candidate" exits — classification (diagnostic)', '',
             'Re-run of QuAcq-active with faithful FindC on the query rail only (identical '
             'trajectory to the reported run, checked); Cτ used for diagnosis only. '
             '`python -m apps.conmin_r1.findc_no_candidate_diagnosis`.', '',
             '| KB | exits (= band-aid) | A | B | C | D | flags A / B / C | queries | stop |',
             '|---|---|---|---|---|---|---|---|---|']
    for o in results:
        c, f = o['counts'], o['flag_counts']
        lines.append(f"| {o['kb']} | {len(o['events'])} ({o['bandaid_drops']}) | "
                     + ' | '.join(str(c.get(k, 0)) for k in 'ABCD')
                     + f" | {f['A']} / {f['B']} / {f['C']} | {o['n_queries']} | "
                     f"{o['convergence_reason']} |")
    lines += ['', 'Classes (first match): ' + '; '.join(f'**{k}** {v}' for k, v in CLASSES.items())
              + '. Flags count every class an exit satisfies.', '']
    for o in results:
        for k in 'ABCD':
            ex = [r for r in o['events'] if r['class'] == k][:3]
            if ex:
                lines += [f"- {o['kb']}, class {k}:"] + [_example(r) for r in ex]
    lines.append(END)
    text = MD.read_text()
    if BEGIN in text:
        text = text.split(BEGIN)[0] + '\n'.join(lines) + text.split(END)[1]
    else:
        gen = text.index('<!-- BEGIN GENERATED -->')
        text = text[:gen] + '\n'.join(lines) + '\n\n' + text[gen:]
    MD.write_text(text)


def main():
    logging.basicConfig(level=logging.ERROR)
    render([diagnose(kb) for kb in (sys.argv[1:] or ['REAL-FM-7', 'fqa'])])


if __name__ == '__main__':
    main()
