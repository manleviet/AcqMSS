"""QuAcq's faithful FindC (both discrimination directions, partial query on Y, pick-any only
on pairwise-indistinguishable candidates) on REAL-FM-7 in oracle mode: the learned theory is
equivalent to the target under the root axiom, and the disabled path reproduces the submitted
run (12 constraints, 272 queries)."""
from pathlib import Path

import pytest
from pysat.solvers import Solver

from conacq.algorithms.quacq.findc import FindC
from conacq.eval.conmin_cv_evaluator import GroundTruthData, _learn_quacq_active

_FM, _BIAS = Path('data/fms/REAL-FM-7.uvl'), Path('data/bias/REAL-FM-7-bias.json')


def _entails(premise, clauses) -> bool:
    with Solver(name='glucose4', bootstrap_with=[list(c) for c in premise]) as s:
        return all(not s.solve(assumptions=[-lit for lit in cl]) for cl in clauses)


@pytest.fixture
def paths():
    for p in (_FM, _BIAS):
        if not p.exists():
            pytest.skip(f'missing test data: {p}')
    return str(_BIAS), str(_FM)


def test_faithful_findc_learns_target_equivalent_theory(paths):
    res = _learn_quacq_active(*paths, 'glucose4', True, 5000, 600.0)
    assert FindC.faithful
    assert res.convergence_reason == 'no_query'
    assert res.diagnostics['quacq_bandaid_drops'] == 0
    assert res.diagnostics['quacq_findc_unconfirmed'] == 0
    theory = [list(c) for c in res.kb_clauses] + [list(c) for c in res.bg_clauses]
    target = [list(c) for c in GroundTruthData.from_uvl(_FM).clauses] + theory[len(res.kb_clauses):]
    assert _entails(theory, target) and _entails(target, theory)


def test_disabled_findc_reproduces_submitted_run(paths, monkeypatch):
    monkeypatch.setattr(FindC, 'faithful', False)
    res = _learn_quacq_active(*paths, 'glucose4', True, 5000, 600.0)
    assert (len(res.kb_constraints), res.n_queries, res.convergence_reason) == \
        (12, 272, 'no_query')
    assert res.diagnostics['quacq_bandaid_drops'] == 10



_FQA_FM, _FQA_BIAS = Path('data/fms/fqa.uvl'), Path('data/bias/fqa-bias.json')


def _trail_identity(res):
    """Negative main queries vs their outcomes: +1 learned constraint, or one collapse (Δ = ∅:
    the violated constraint is not in the bias), or an empty scope. Only the last trail may be
    cut by the query rail."""
    neg_main = sum(1 for _, ans, src in res.query_history if src == 'main' and not ans)
    d = res.diagnostics
    resolved = (d['quacq_learned_additions'] + d['quacq_findc_collapse']
                + d['quacq_empty_scope_appends'])
    return neg_main - resolved


def test_faithful_findc_every_negative_trail_learns_kb1(paths):
    """Target in the bias: no collapse, so every negative main query adds exactly one
    constraint, and the band-aid never fires."""
    res = _learn_quacq_active(*paths, 'glucose4', True, 5000, 600.0)
    d = res.diagnostics
    assert d['quacq_findc_collapse'] == 0 and d['quacq_bandaid_drops'] == 0
    assert d['quacq_empty_scope_appends'] == 0
    assert _trail_identity(res) == 0


@pytest.fixture(scope='module')
def fqa_run():
    for p in (_FQA_FM, _FQA_BIAS):
        if not p.exists():
            pytest.skip(f'missing test data: {p}')
    import logging
    from apps.conmin_r1 import findc_no_candidate_diagnosis as diag
    log, cap = logging.getLogger(diag.NO_CANDIDATE_LOGGER), diag._Capture()
    log.addHandler(cap)
    log.setLevel(logging.INFO)
    try:                                                   # query rail only, one learn
        res = _learn_quacq_active(str(_FQA_BIAS), str(_FQA_FM), 'glucose4', True, 5000, 10 ** 9)
    finally:
        log.removeHandler(cap)
    model, prepared, root, target = diag._context('fqa')
    return res, [diag.classify(e, 'fqa', model, prepared, root, target)['class']
                 for e in cap.events]


@pytest.mark.slow
def test_faithful_findc_fqa_trail_is_constraint_or_collapse(fqa_run):
    res, _ = fqa_run
    assert _trail_identity(res) in ((0, 1) if res.convergence_reason == 'max_queries' else (0,))
    assert res.diagnostics['quacq_findc_collapse'] == res.diagnostics['quacq_bandaid_drops']


@pytest.mark.slow
@pytest.mark.xfail(strict=True, reason=(
    'fqa (2026-10-27, 5,000 queries): 191 collapses = 191 band-aid drops; class A 16 '
    '(construct-granularity: e[Y] rejects a remaining group construct with scope ⊋ Y), B 0, '
    'C 175 (coverage: no construct of scope Y in the bias, 4 distinct scopes), D 0 — '
    'data/results_conmin_r1/quacq_fixed.md § FindC "no candidate" exits. Expected to pass with '
    'construct-aware FindC candidates (v2).'))
def test_faithful_findc_fqa_every_collapse_is_a_coverage_gap(fqa_run):
    _, classes = fqa_run
    assert classes.count('A') == 0
