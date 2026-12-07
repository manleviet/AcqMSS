"""Corrected QuAcq (v2: faithful two-directional FindC, construct-aware candidates, no band-aid,
collapse → first-collapse snapshot + ¬e⁻ fallback) in oracle mode. REAL-FM-7: the learned theory
is equivalent to the target under root, and with every switch off this branch's submitted run
(12 constraints, 296 queries) is reproduced. Invariants on REAL-FM-7 and fqa, whose bias contains
every target construct: no collapse, no band-aid drop, no target construct dropped, every
negative main query adds exactly one constraint.

Ported from feat/conmin-r1 (317f0dd). There the class defaults were v2; here they are the
submitted values, so every test names its variant explicitly through ``_use_variant``."""
from pathlib import Path

import pytest
from pysat.solvers import Solver

from conacq.eval.conmin_cv_evaluator import GroundTruthData, _learn_quacq_active
from conacq.runners.quacq_runner import QUACQ_VARIANTS, _SWITCHES

_FM, _BIAS = Path('data/fms/REAL-FM-7.uvl'), Path('data/bias/REAL-FM-7-bias.json')


def _use_variant(monkeypatch, variant: str) -> None:
    for (cls, name), value in zip(_SWITCHES, QUACQ_VARIANTS[variant]):
        monkeypatch.setattr(cls, name, value)


def _entails(premise, clauses) -> bool:
    with Solver(name='glucose4', bootstrap_with=[list(c) for c in premise]) as s:
        return all(not s.solve(assumptions=[-lit for lit in cl]) for cl in clauses)


@pytest.fixture
def paths():
    for p in (_FM, _BIAS):
        if not p.exists():
            pytest.skip(f'missing test data: {p}')
    return str(_BIAS), str(_FM)


def test_faithful_findc_learns_target_equivalent_theory(paths, monkeypatch):
    _use_variant(monkeypatch, 'v2')
    res = _learn_quacq_active(*paths, 'glucose4', True, 5000, 600.0)
    assert res.quacq_variant == 'v2'   # read back from the four switches during the run
    assert res.convergence_reason == 'no_query'
    assert res.diagnostics['quacq_bandaid_drops'] == 0
    assert res.diagnostics['quacq_findc_unconfirmed'] == 0
    theory = [list(c) for c in res.kb_clauses] + [list(c) for c in res.bg_clauses]
    target = [list(c) for c in GroundTruthData.from_uvl(_FM).clauses] + theory[len(res.kb_clauses):]
    assert _entails(theory, target) and _entails(target, theory)


def test_disabled_findc_reproduces_submitted_run(paths, monkeypatch):
    """Pinned to what this branch gave before the port (68a18c7): 12 / 296 / 13 drops.
    feat/conmin-r1 pins 12 / 272 / 10 because it lacks fa9c990, whose repeat-skip in
    ``QueryProvider.generate_from_sat`` also serves oracle mode: fa9c990~1 gives 272 / 10,
    fa9c990 gives 296 / 13, and 317f0dd and fd84762 still give 272 / 10."""
    _use_variant(monkeypatch, 'submitted')
    res = _learn_quacq_active(*paths, 'glucose4', True, 5000, 600.0)
    assert res.quacq_variant == 'submitted'
    assert (len(res.kb_constraints), res.n_queries, res.convergence_reason) == \
        (12, 296, 'no_query')
    assert res.diagnostics['quacq_bandaid_drops'] == 13


_FQA_FM, _FQA_BIAS = Path('data/fms/fqa.uvl'), Path('data/bias/fqa-bias.json')


def _trail_identity(res):
    """Negative main queries minus their outcomes (+1 learned constraint, one collapse, or an
    empty scope). 0, or 1 when the query rail cut the last trail."""
    neg_main = sum(1 for _, ans, src in res.query_history if src == 'main' and not ans)
    d = res.diagnostics
    return neg_main - (d['quacq_learned_additions'] + d['quacq_findc_collapse']
                       + d['quacq_empty_scope_appends'])


def _target_dropped(res, bias_path, fm_path):
    """Target constructs (every clause literally a Cτ clause — the target UVL's relations and
    their weaker sub-constructs) neither learned nor still in the bias. Constructs only IMPLIED
    by Cτ may be pruned by a positive partial query, as in QuAcq (equivalence, not every implied
    bias constraint, is the guarantee), so they are not counted."""
    import json
    bias = json.loads(Path(bias_path).read_text())['constraints']
    kept = set(res.learned_before_reduce) | set(res.remaining_bias)
    target = {frozenset(c) for c in GroundTruthData.from_uvl(Path(fm_path)).clauses}
    return [c['id'] for c in bias if c['id'] not in kept and
            all(frozenset(cl) in target for cl in c['clauses'])]


def _unsound_learned(res, bias_path, fm_path):
    """Learned constraints not entailed by Cτ ∪ root (an over-strong pick)."""
    import json
    bias = {c['id']: c for c in json.loads(Path(bias_path).read_text())['constraints']}
    premise = [list(c) for c in GroundTruthData.from_uvl(Path(fm_path)).clauses] + \
        [list(c) for c in res.bg_clauses]
    return [n for n in res.learned_before_reduce if not _entails(premise, bias[n]['clauses'])]


def _assert_covered_bias_invariants(res, bias_path, fm_path):
    d = res.diagnostics
    assert _unsound_learned(res, bias_path, fm_path) == []
    assert d['quacq_findc_unresolved'] == 0
    assert d['quacq_bandaid_drops'] == 0
    assert d['quacq_findc_collapse'] == 0 and res.first_collapse_kb is None
    assert d['quacq_empty_scope_appends'] == 0
    assert _target_dropped(res, bias_path, fm_path) == []
    assert _trail_identity(res) in ((0, 1) if res.convergence_reason == 'max_queries' else (0,))


def test_corrected_quacq_invariants_kb1(paths, monkeypatch):
    _use_variant(monkeypatch, 'v2')
    res = _learn_quacq_active(*paths, 'glucose4', True, 5000, 600.0)
    _assert_covered_bias_invariants(res, *paths)
    assert _trail_identity(res) == 0


@pytest.mark.slow
def test_corrected_quacq_invariants_fqa(monkeypatch):
    for p in (_FQA_FM, _FQA_BIAS):
        if not p.exists():
            pytest.skip(f'missing test data: {p}')
    _use_variant(monkeypatch, 'v2')
    res = _learn_quacq_active(str(_FQA_BIAS), str(_FQA_FM), 'glucose4', True, 5000, 10 ** 9)
    _assert_covered_bias_invariants(res, str(_FQA_BIAS), str(_FQA_FM))


def test_scope_fallback_variant_equals_v2_without_collapse(paths, monkeypatch):
    """KB₁ never collapses, so the ¬e⁻[Y] fallback variant learns exactly the v2 theory."""
    _use_variant(monkeypatch, 'v2')
    v2 = _learn_quacq_active(*paths, 'glucose4', True, 5000, 600.0)
    _use_variant(monkeypatch, 'v2y')
    v2y = _learn_quacq_active(*paths, 'glucose4', True, 5000, 600.0)
    assert (v2.quacq_variant, v2y.quacq_variant) == ('v2', 'v2y')
    assert (v2y.kb_constraints, v2y.n_queries) == (v2.kb_constraints, v2.n_queries)
