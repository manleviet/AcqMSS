"""Regenerates the generated section of ``data/results_conmin_r1/quacq_fixed.md`` from whatever
the batch has finished (pending cells say so), plus ``quacq_fixed/summary.csv``.

Table 5 view: exclude 2-COV, fold means (make_tables' ``cv_mean``: non-converged folds excluded
unless all are, then marked †); UNSAT theories excluded and counted. Table 4 view: queries and
time. Diagnostics per KB: convergence, queries at convergence, pick-any, band-aid drops, target
constraints dropped, FindC no-candidate exits (with a proper-superset rejector, by operator).

usage: python -m apps.conmin_r1.quacq_fixed_report
"""
from __future__ import annotations

import collections
import csv
import datetime as dt
import statistics

from . import R1_DIR
from .quacq_fixed_aggregate import (V1_DIR, corrected_rows, empty_root_rows, reference_rows,
                                    run_records)
from .quacq_fixed_jobs import KB_ORDER, folds_of
from .table5_aggregation import cell
from .theory_consistency import unsat_note

MD = R1_DIR / 'quacq_fixed.md'
BEGIN, END = '<!-- BEGIN GENERATED -->', '<!-- END GENERATED -->'
KB_LABEL = dict(zip(KB_ORDER, ('KB₁ REAL-FM-7', 'KB₂ fqa', 'KB₃ arcade-game', 'KB₄ REAL-FM-4',
                               'KB₅ busybox')))
METRICS = (('n_kb', '|KB|', 1), ('desc_f1', 'desc F1', 3), ('desc_norm_f1', 'desc_norm F1', 3),
           ('clause_f1', 'clause F1', 3),
           ('P_std_bg_root', 'sem P_std', 3), ('P_code_bg_root', 'sem P_code', 3),
           ('R_bg_root', 'sem R', 3), ('F1_std_bg_root', 'sem F1_std', 3),
           ('exact_equiv', 'exact_equiv', 2), ('accuracy', 'accuracy', 3),
           ('sol_precision', 'sol P', 3), ('sol_recall', 'sol R', 3),
           ('oracle_queries', 'queries', 0), ('time_ms', 'time s', 1),
           ('n_collapses', 'collapses', 1), ('n_fallbacks', 'fallbacks', 1))
VARIANTS = (('submitted', 'QuAcq'), ('v1', 'QuAcq'), ('v2-first', 'QuAcq'), ('v2', 'QuAcq'),
            ('submitted', 'QuAcq-active'), ('pick-any', 'QuAcq-active'), ('v1', 'QuAcq-active'),
            ('v2-first', 'QuAcq-active'), ('v2', 'QuAcq-active'), ('v2y', 'QuAcq-active'),
            ('ConMin', 'ConMin k=1'),
            ('empty', '∅ + root'))
VARIANT_LABEL = {'submitted': 'submitted', 'v1': 'v1 faithful FindC',
                 'v2-first': 'v2 stop at first collapse', 'v2': 'v2 with fallback',
                 'pick-any': 'pick-any (rejected)', 'v2y': 'v2 with ¬e[Y] fallback'}
NONCONV = {'max_queries', 'timeout'}


def _fmt(stat, nd, col):
    if stat.value is None:
        return '—'
    v = stat.value / 1000 if col == 'time_ms' else stat.value
    s = f'{v:,.{nd}f}' if nd else f'{v:,.0f}'
    if col == 'accuracy' and stat.std:
        s += f' ± {stat.std:.3f}'
    return s + ('†' if stat.nonconverged else '')


def _table5(rows, kb):
    sel = [r for r in rows if r['kb'] == kb and r['example_set'] != '2cov']
    head = '| variant | n | ' + ' | '.join(m[1] for m in METRICS) + ' |'
    out = [head, '|' + '---|' * (len(METRICS) + 2)]
    for variant, cond in VARIANTS:
        rr = [r for r in sel if r['variant'] == variant and r['condition'] == cond]
        label = (f'{cond} (ref.)' if variant in ('ConMin', 'empty')
                 else f'{cond} {VARIANT_LABEL[variant]}')
        if not rr:
            if (variant != 'pick-any' or kb == 'REAL-FM-7') and (
                    variant != 'v2y' or kb in V1_NOT_RUN):
                out.append(f'| {label} | pending |' + ' |' * len(METRICS))
            continue
        ok = [r for r in rr if r.get('consistent_with_root', 1)]
        note = unsat_note(len(rr) - len(ok)) + (' (committed CSV, sem bg = ∅)'
                                                 if rr[0].get('committed_only') else '')
        out.append(f'| {label}{note} | {len(rr)}/{len(folds_of(kb)) - 3} | ' +
                   ' | '.join(_fmt(cell(ok, c), nd, c) for c, _, nd in METRICS) + ' |')
    return out


V1_NOT_RUN = {'REAL-FM-4', 'busybox-1.18.0'}   # v1 active learns stopped when v2 was decided


def _history(rows, kb, runs):
    """QuAcq-active per implementation: the reversal the revision text must explain."""
    out = ['QuAcq-active history (one theory per KB; Table-5 folds for the scores):', '',
           '| implementation | \\|KB\\| | stop | queries | exact_equiv | sem F1_std (root) | desc F1 |',
           '|---|---|---|---|---|---|---|']
    for variant, label in (('submitted', 'submitted'), ('v1', 'v1 faithful FindC'),
                           ('v2', 'v2 (construct-aware, no band-aid)'),
                           ('v2y', 'v2, ¬e[Y] fallback')):
        rr = [r for r in rows if r['kb'] == kb and r['variant'] == variant and
              r['condition'] == 'QuAcq-active' and r['example_set'] != '2cov']
        if not rr and variant == 'v2y' and kb not in V1_NOT_RUN:
            continue                          # v2y only where the bias lacks target constructs
        if not rr:
            note = ('not run (v1 superseded by v2 before this KB)'
                    if variant == 'v1' and kb in V1_NOT_RUN else 'pending')
            out.append(f'| {label} | {note} | | | | | |')
            continue
        f = lambda col, nd: _fmt(cell(rr, col), nd, col)
        out.append(f"| {label} | {rr[0].get('n_kb', '—')} | {rr[0]['convergence_reason']} | "
                   f"{rr[0]['oracle_queries']:,} | {f('exact_equiv', 2)} | "
                   f"{f('F1_std_bg_root', 3)} | {f('desc_f1', 3)} |")
    act = [r for r in runs if r['kb'] == kb and r['condition'] == 'QuAcq-active']
    ex = [r for r in runs if r['kb'] == kb and r['condition'] == 'QuAcq']
    if act or ex:
        col = sum(r['diagnostics'].get('quacq_findc_collapse', 0) for r in act + ex)
        fb = sum(len(r.get('fallback_clauses') or []) for r in act + ex)
        out += ['', (f'v2 adaptations on this KB: {col} collapse(s), {fb} fallback clause(s) over '
                     f'{len(act)} active and {len(ex)} QuAcq-ex run(s)' +
                     (' — the fallback and the first-collapse snapshot never fired, so the two v2 '
                      'rows coincide and the adaptations were dormant.' if col == 0 else '.'))]
    return out + ['']


def _diagnostics(runs, kb, rows=(), tag='v2'):
    ex = [r for r in runs if r['kb'] == kb and r['condition'] == 'QuAcq']
    act = [r for r in runs if r['kb'] == kb and r['condition'] == 'QuAcq-active']
    out = []
    for cond, rr in ((f'{tag} QuAcq-ex', ex), (f'{tag} QuAcq-active', act)):
        if not rr:
            out.append(f'- {cond}: pending')
            continue
        d = lambda k: sum(r['diagnostics'].get(k, 0) for r in rr)
        conv = [r for r in rr if r['convergence_reason'] not in NONCONV]
        reasons = collections.Counter(r['convergence_reason'] for r in rr)
        nc = [x for r in rr for x in r.get('no_candidate', [])]
        sup = [x for x in nc if x['superset_rejectors']]
        ops = collections.Counter(s['operator'] for x in sup for s in x['superset_rejectors'])
        target = sum(len(r.get('bandaid_dropped_target', [])) for r in rr)
        q = (f"{statistics.mean(r['n_queries'] for r in conv):,.0f}" if conv else '—')
        out.append(
            f"- {cond} ({len(rr)} run{'s' if len(rr) > 1 else ''}): converged {len(conv)}/{len(rr)} "
            f"({', '.join(f'{k} {v}' for k, v in reasons.items())}); mean queries at convergence "
            f"{q}; pick-any {d('quacq_findc_pick_any')}; band-aid drops "
            f"{d('quacq_bandaid_drops')}; target constraints dropped {target}; FindC "
            f"no-candidate exits {len(nc)}, with a proper-superset rejector {len(sup)}"
            + (f" (operators: {', '.join(f'{k} {v}' for k, v in ops.most_common())})" if ops else '')
            + (_stop_vs_submitted(rows, kb, tag) if cond.endswith('QuAcq-active') else '')
            + (_collapse_line(rr) if tag == 'v2' else ''))
    return out


def _collapse_line(rr):
    col = sum(r['diagnostics'].get('quacq_findc_collapse', 0) for r in rr)
    fb = sum(len(r.get('fallback_clauses') or []) for r in rr)
    first = [r['first_collapse_n_queries'] for r in rr if r.get('first_collapse_n_queries')]
    dropped = sorted({c for r in rr for c in r.get('target_dropped', [])})
    cov = [c for r in rr for c in r.get('collapse_coverage', [])]
    bad = sum(1 for c in cov if not c['uncovered'])
    return (f"; collapses {col}, fallbacks {fb}, first collapse at "
            f"{'—' if not first else f'{min(first)}–{max(first)} queries'}; target constructs "
            f"dropped {len(dropped)}{' ' + str(dropped[:5]) if dropped else ''}; collapses with no "
            f"uncovered target clause (bugs) {bad}/{len(cov)}")


def _stop_vs_submitted(rows, kb, tag='v2'):
    sub = next((r['convergence_reason'] for r in rows if r['kb'] == kb and
                r['variant'] == 'submitted' and r['condition'] == 'QuAcq-active'), None)
    cor = next((r['convergence_reason'] for r in rows if r['kb'] == kb and
                r['variant'] == tag and r['condition'] == 'QuAcq-active'), None)
    note = f'; stop {cor} (submitted: {sub or "—"})'
    if cor == 'timeout' and sub != 'timeout':
        note += ' — stopped on the wall clock where the submitted run hit the query rail'
    return note


def _verdict(rows, runs):
    """Draft qualitative sentence (sem F1_std root and exact_equiv vs ConMin k=1, Table-5 folds)."""
    conv, lead, match, trail, exact = [], [], [], [], []
    for kb in KB_ORDER:
        act = [r for r in runs if r['kb'] == kb and r['condition'] == 'QuAcq-active']
        if not act:
            continue
        if act[0]['convergence_reason'] not in NONCONV:
            conv.append(KB_LABEL[kb].split()[0])
        sel = lambda v, c: [r for r in rows if r['kb'] == kb and r['variant'] == v and
                            r['condition'] == c and r['example_set'] != '2cov' and
                            r.get('consistent_with_root', 1)]
        if cell(sel('v2', 'QuAcq-active'), 'exact_equiv').value == 1:
            exact.append(KB_LABEL[kb].split()[0])
        a = cell(sel('v2', 'QuAcq-active'), 'F1_std_bg_root').value
        b = cell(sel('ConMin', 'ConMin k=1'), 'F1_std_bg_root').value
        if a is None or b is None:
            continue
        (lead if a > b + 0.01 else trail if a < b - 0.01 else match).append(KB_LABEL[kb].split()[0])
    j = lambda xs: ', '.join(xs) if xs else 'none'
    return (f'Draft: the corrected (v2) QuAcq-active baseline converges on {j(conv)} and learns a '
            f'theory equivalent to the target on {j(exact)}; '
            f'on semantic F1 (root as premise, Table-5 folds) it leads ConMin on {j(lead)}, '
            f'matches it on {j(match)} and trails it on {j(trail)} — always with an oracle '
            f'budget ConMin does not use.')


def main():
    rows, runs = reference_rows() + empty_root_rows() + corrected_rows(), run_records()
    runs_v1 = run_records(V1_DIR)
    gen = [BEGIN, f'_Generated {dt.datetime.now():%Y-%m-%d %H:%M} by '
                  '`python -m apps.conmin_r1.quacq_fixed_report` from the finished jobs._', '']
    from .quacq_fixed_jobs import OUT_DIR, build_jobs, is_complete
    jobs = build_jobs(KB_ORDER)
    gen += [f'Jobs finished: {sum(is_complete(j) for j in jobs)} / {len(jobs)}.', '',
            '### Verdict (draft, qualitative)', '', _verdict(rows, runs), '']
    for kb in KB_ORDER:
        gen += [f'### {KB_LABEL[kb]}', '', *_history(rows, kb, runs), *_table5(rows, kb), '',
                *_diagnostics(runs_v1, kb, rows, 'v1'), *_diagnostics(runs, kb, rows, 'v2'), '']
    gen.append(END)
    text = MD.read_text() if MD.exists() else f'# Corrected QuAcq baselines\n\n{BEGIN}\n{END}\n'
    head, tail = text.split(BEGIN)[0], text.split(END)[1]
    MD.write_text(head + '\n'.join(gen) + tail)
    with (OUT_DIR / 'summary.csv').open('w', newline='') as f:
        keys = sorted({k for r in rows for k in r})
        w = csv.DictWriter(f, fieldnames=keys)
        w.writeheader()
        w.writerows(rows)
    print(f'wrote {MD} ({len(rows)} rows)')


if __name__ == '__main__':
    main()
