"""FindC never returns a constraint that its own FindScope has just refuted.

On a negative discriminating query, construct-aware FindC runs FindScope on it. A positive
sub-query there removes from the bias every constraint it falsifies, and that constraint
may be one of the candidates FindC is choosing between.

Target (optional features a, b, c, d under R):  a → b   and   d → a ∨ b ∨ c.
The negative example {a, ¬b, ¬c, ¬d} violates a → b. ``g1``, ``g2`` and ``q`` all reject it;
only ``q`` is in the target. Telling them apart asks {¬a, ¬b, ¬c, d}, negative because of
d → a ∨ b ∨ c on all four features. FindScope's sub-queries on it include {¬a, ¬b, d},
positive, which refutes ``g2`` (it contains d → b).
"""
import json

import pytest
from pysat.solvers import Solver

from conacq.algorithms.quacq.findc import FindC
from conacq.oracle.ground_truth import GroundTruthData
from conacq.runners import QuAcqRunner

UVL = """features
	R
		optional
			a
			b
			c
			d

constraints
	a => b
	d => a | b | c
"""
IDS = {'R': 1, 'a': 2, 'b': 3, 'c': 4, 'd': 5}
CONSTRAINTS = {
    'g1': ('optional', 'b', ['a', 'c'], [[-2, 3], [-4, 3]]),
    'g2': ('optional', 'b', ['a', 'd'], [[-2, 3], [-5, 3]]),
    'q': ('requires', 'a', ['b'], [[-2, 3]]),
}
NEGATIVE = {'R': True, 'a': True, 'b': False, 'c': False, 'd': False}


@pytest.fixture
def problem(tmp_path):
    fm, bias = tmp_path / 'fm.uvl', tmp_path / 'bias.json'
    fm.write_text(UVL)
    bias.write_text(json.dumps({
        'features': [{'name': n, 'id': i} for n, i in IDS.items()],
        'constraints': [
            {'id': cid, 'operator': op, 'parent': parent, 'children': children,
             'clauses': clauses, 'description': cid}
            for cid, (op, parent, children, clauses) in CONSTRAINTS.items()]}))
    return fm, bias


@pytest.fixture
def refuted(monkeypatch):
    """How many candidates each localisation refuted."""
    counts = []
    localise = FindC._localise_negative

    def spy(self, e_q, keys, candidates, remaining_bias, learned_kb):
        before = list(candidates)
        outcome = localise(self, e_q, keys, candidates, remaining_bias, learned_kb)
        counts.append(sum(c not in remaining_bias and c not in learned_kb for c in before))
        return outcome

    monkeypatch.setattr(FindC, '_localise_negative', spy)
    return counts


@pytest.mark.parametrize('variant', ['v2', 'v2y'])
def test_refuted_candidate_is_not_learned(problem, refuted, variant):
    fm, bias = problem
    runner = QuAcqRunner(str(bias), str(fm), 'glucose4', query_mode='example_only',
                         quacq_variant=variant)
    try:
        res = runner.run([], [NEGATIVE])
    finally:
        runner.cleanup()
    assert sum(refuted) == 1, 'no candidate was refuted: the test exercises nothing'

    target = [list(c) for c in GroundTruthData.from_uvl(str(fm)).clauses]
    with Solver(name='glucose4', bootstrap_with=target) as solver:
        unsound = [cid for cid in res.learned_before_reduce for clause in CONSTRAINTS[cid][3]
                   if solver.solve(assumptions=[-lit for lit in clause])]
    assert unsound == []
    assert res.learned_before_reduce == ['q']


class _Stub:
    """A FindC whose oracle says no, whose discriminating query is rejected by exactly the
    candidates in ``rejecting``, and whose localisation refutes those in ``refutes``."""

    def __new__(cls, rejecting, refutes, outcome):
        noop = type('Profiler', (), {'increment': lambda *_: None})()
        findc = FindC(oracle=type('Oracle', (), {'is_valid': lambda *_: False})(), checker=None,
                      model=type('Model', (), {'get_constraint_vars': lambda *_: {'x'}})(),
                      profiler=noop, record_query=lambda *_: None, root_assumption=0,
                      generator=type('Gen', (), {'generate': lambda *_: {'x': True}})())
        findc.faithful = findc.construct_aware = True
        findc._rejects = lambda c, e_y: c in rejecting

        def localise(e_q, keys, candidates, remaining_bias, learned_kb):
            if not refutes & remaining_bias.keys():
                pytest.fail('asked again about candidates already refuted')
            for c in refutes:
                remaining_bias.pop(c, None)
            return outcome, None
        findc._localise_negative = localise
        return findc


@pytest.mark.parametrize('outcome', ['here', 'learned'])
def test_all_candidates_refuted_is_a_collapse(outcome):
    findc = _Stub(rejecting={1}, refutes={1, 2}, outcome=outcome)
    assert findc._find_c_faithful([1, 2], {1: None, 2: None}, [], {'x'}) is None


@pytest.mark.parametrize('outcome', ['here', 'learned'])
def test_the_candidate_left_unrefuted_is_returned(outcome):
    """All rejecting candidates refuted: e' says nothing about the others."""
    findc = _Stub(rejecting={1}, refutes={1}, outcome=outcome)
    assert findc._find_c_faithful([1, 2], {1: None, 2: None}, [], {'x'}) == 2
