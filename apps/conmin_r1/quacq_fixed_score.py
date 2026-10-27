"""Scoring of the corrected QuAcq theories — the same path as every other r1 condition
(``reduce_a_ablation._score``): description and clause tiers, semantic tier under both
contracts (bg = ∅ and root; P_code and P_std), exact_equiv, accuracy, and solution-set P/R by
exact SDD model counting; UNSAT theories flagged and not scored (``theory_consistency``).
busybox-1.18.0 has no exact count (never measured, see PROVENANCE Step 1): its rows carry the
same columns without models_* / sol_*.

Also: the target check of band-aid-dropped constraints (target ⇔ Cτ ∪ root ⊨ all its clauses)
and the operator lookup for the FindC no-candidate diagnostic.
"""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Dict, Iterable, List, Sequence

from pysat.solvers import Solver

import conacq.eval.conmin_cv_evaluator as ev

from . import SOLVER, bias_path, examples_path, fm_path, folds_path
from .exact_sdd_model_counter import ExactSddCounter
from .reduce_a_ablation import _score
from .semantic_tier_corrected import score_record
from .theory_consistency import consistent_with_root

NO_MODEL_COUNT = {'busybox-1.18.0'}


def fold_ctx(kb: str, es: str, fold: int) -> dict:
    """The ``ctx`` of ``reduce_a_ablation.load_fold`` without persisted records or Stage 1."""
    oracle = ev.FMOracle(fm_path(kb), solver_name=SOLVER, use_incremental=True)
    try:
        model = (ev.ConMinModelBuilder.from_bias(bias_path(kb))
                 .with_oracle_data(oracle.oracle_data).build())
        root = [list(c) for c in oracle.oracle_data.get_root_clauses()]
    finally:
        oracle.cleanup()
    ex = ev.ExampleIO.load_json(examples_path(kb, es))
    _, _, te_pos, te_neg = ev.apply_folds(
        ev.load_folds(folds_path(kb, es)), [e.assignments for e in ex.positive],
        [e.assignments for e in ex.negative], fold)
    gt = ev.GroundTruthData.from_uvl(Path(fm_path(kb)))
    bias = ev.BiasIO.load_from_json(bias_path(kb))
    ctx = dict(kb=kb, es=es, fold=fold, gt=gt, bias_pair=(None, bias),
               comparator=ev.KBComparator(gt, bias), variables=model.name_to_id,
               te_pos=te_pos, te_neg=te_neg, root=root, counter=None)
    if kb not in NO_MODEL_COUNT:
        counter = ExactSddCounter(len(gt.feature_map))
        ct = counter.compile(gt.clauses)
        ctx.update(counter=(counter, ct), n_ct_models=counter.count(ct))
    return ctx


def _score_uncounted(ctx: dict, cond: str, names: List[str], fallback=()) -> dict:
    """``_score`` minus the model counts (busybox)."""
    _, bias = ctx['bias_pair']
    clauses = [list(c) for n in names for c in bias.get_clauses(n)]
    flag = consistent_with_root(clauses, fallback)
    out = {'condition': cond, 'n_kb': len(names), 'consistent_with_root': flag}
    if not flag:
        return out
    shipped = ev.score_named_kb(
        names, clauses, comparator=ctx['comparator'], ground_truth=ctx['gt'],
        variables=ctx['variables'], test_pos=ctx['te_pos'], test_neg=ctx['te_neg'],
        bg_clauses=ctx['root'], n_bias=len(bias), solver_name=SOLVER,
        fallback_clauses=[list(c) for c in fallback])
    rec = {'kb': ctx['kb'], 'example_set': ctx['es'], 'fold': ctx['fold'], 'condition': cond,
           'negatives': 'n/a', 'k': None, 'names': list(names), 'root_clauses': ctx['root'],
           'shipped': shipped}
    sem = score_record(rec)
    out.update({k: shipped[k] for k in ('desc_p', 'desc_r', 'desc_f1', 'clause_p', 'clause_r',
                                        'clause_f1', 'exact_equiv', 'accuracy')})
    out.update({k: sem[k] for k in sem if k.startswith(('P_', 'R_', 'F1_'))})
    return out


def score_theory(ctx: dict, label: str, names: Sequence[str], fallback=()) -> dict:
    """Fallback clauses (¬e⁻) are excluded from the description, clause and semantic tiers and
    included in accuracy, exact_equiv and the solution-set counts (the delivered theory), as for
    ConMin's fallbacks."""
    fallback = [list(c) for c in fallback]
    row = (_score_uncounted(ctx, label, list(names), fallback) if ctx['counter'] is None
           else _score(ctx, label, list(names), fallback))
    return {'kb': ctx['kb'], 'example_set': ctx['es'], 'fold': ctx['fold'], **row}


def score_fold(kb: str, es: str, fold: int, theories: Dict[str, Sequence[str]]) -> List[dict]:
    """One scored row per (label → constraint names) on this fold's test split."""
    ctx = fold_ctx(kb, es, fold)
    return [score_theory(ctx, label, names) for label, names in theories.items()]


def target_constraints(names: Iterable[str], gt, bias, root) -> List[str]:
    """Names among ``names`` whose clauses are all entailed by Cτ ∪ root."""
    out = []
    with Solver(name=SOLVER, bootstrap_with=[list(c) for c in gt.clauses] +
                [list(c) for c in root]) as s:
        for n in names:
            if all(not s.solve(assumptions=[-lit for lit in cl]) for cl in bias.get_clauses(n)):
                out.append(n)
    return out


def literal_target_constructs(kb: str, gt) -> List[str]:
    """Bias constructs every clause of which is literally a Cτ clause (target UVL relations and
    their weaker sub-constructs; implied-only constructs excluded)."""
    target = {frozenset(c) for c in gt.clauses}
    return [c['id'] for c in json.loads(Path(bias_path(kb)).read_text())['constraints']
            if all(frozenset(cl) in target for cl in c['clauses'])]


def collapse_coverage(kb: str, gt, fallback_clauses) -> List[dict]:
    """Per collapse (its ¬e⁻ clause): the Cτ clauses the collapsed query violates that NO
    construct of the original bias contains. A collapse with none is a remaining bug."""
    bias = json.loads(Path(bias_path(kb)).read_text())['constraints']
    covered = {frozenset(cl) for c in bias for cl in c['clauses']}
    out = []
    for fb in fallback_clauses:
        e = {-lit for lit in fb}                      # the collapsed query's literals
        viol = [cl for cl in gt.clauses if all(-lit in e for lit in cl)]
        out.append({'violated': [list(c) for c in viol],
                    'uncovered': [list(c) for c in viol if frozenset(c) not in covered]})
    return out


@lru_cache(maxsize=None)
def _bias_by_clauses(kb: str) -> Dict[frozenset, List[dict]]:
    out: Dict[frozenset, List[dict]] = {}
    for c in json.loads(Path(bias_path(kb)).read_text())['constraints']:
        out.setdefault(frozenset(tuple(sorted(cl)) for cl in c['clauses']), []).append(c)
    return out


def bias_entries_for_clauses(kb: str, clauses) -> List[dict]:
    """Bias entries (id, operator, parent, children) whose clause set equals ``clauses``."""
    return _bias_by_clauses(kb).get(frozenset(tuple(sorted(cl)) for cl in clauses), [])
