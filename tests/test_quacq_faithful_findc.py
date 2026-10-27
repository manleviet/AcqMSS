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
