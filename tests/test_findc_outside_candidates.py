"""A "no" narrows FindC's candidates only when it can only be about one of them.

Target: an `or` group b, c, d under R, and b excludes c. The negative example {R, b, c, ¬d}
violates `b excludes c`; `alternative R [b, c, d]` rejects it too, and the target does not entail
that one. Telling the two apart asks {R, ¬b, ¬c, ¬d}, negative because of the `or` group, which
is no candidate. FindC used to keep the alternative, the only candidate rejecting that query.
"""
import itertools
import json

import pytest
from pysat.solvers import Solver

from apps.sosym_r2.findc_pattern_check import pattern_pairs
from conacq.algorithms.quacq.discriminating_generator import DiscriminatingGenerator
from conacq.oracle.ground_truth import GroundTruthData
from conacq.runners import QuAcqRunner
from tests.findc_fuzz import Fuzz

UVL = """features
	R
		or
			b
			c
			d

constraints
	!b | !c
"""
NEGATIVE = {'R': True, 'b': True, 'c': True, 'd': False}
NONE_OF_THE_GROUP = {'R': True, 'b': False, 'c': False, 'd': False}


@pytest.mark.parametrize('variant', ['v2', 'v2y'])
def test_a_no_about_a_group_that_is_no_candidate(tmp_path, monkeypatch, variant):
    generate, first = DiscriminatingGenerator.generate, []

    def first_query(self, *args):
        """Several assignments tell the two candidates apart; the solver may return this one."""
        e = generate(self, *args)
        if e is None or first:
            return e
        first.append(e)
        return dict(NONE_OF_THE_GROUP)

    monkeypatch.setattr(DiscriminatingGenerator, 'generate', first_query)
    fm, bias = tmp_path / 'fm.uvl', tmp_path / 'bias.json'
    fm.write_text(UVL)
    truth = GroundTruthData.from_uvl(fm)
    ids = truth.feature_map
    r, kids = ids['R'], [ids[n] for n in 'bcd']
    group = [[-r] + kids] + [[-k, r] for k in kids]
    constraints = {
        'excludes': ('excludes', 'b', ['c'], [[-ids['b'], -ids['c']]]),
        'alternative': ('alternative', 'R', list('bcd'),
                        group + [[-x, -y] for x, y in itertools.combinations(kids, 2)]),
        'or': ('or', 'R', list('bcd'), group)}
    bias.write_text(json.dumps({
        'features': [{'name': n, 'id': i} for n, i in sorted(ids.items(), key=lambda t: t[1])],
        'constraints': [{'id': cid, 'operator': op, 'parent': parent, 'children': children,
                         'clauses': clauses, 'description': cid}
                        for cid, (op, parent, children, clauses) in constraints.items()]}))

    runner = QuAcqRunner(str(bias), str(fm), 'glucose4', query_mode='example_only',
                         quacq_variant=variant)
    try:
        res = runner.run([], [NEGATIVE])
    finally:
        runner.cleanup()

    asked = [(config, answer) for config, answer, source in res.query_history if source == 'findc']
    assert asked[0] == (NONE_OF_THE_GROUP, False)
    with Solver(name='glucose4', bootstrap_with=truth.clauses) as solver:
        unsound = [cid for cid in res.learned_before_reduce for clause in constraints[cid][3]
                   if solver.solve(assumptions=[-lit for lit in clause])]
    assert unsound == []
    assert sorted(res.learned_before_reduce) == ['excludes', 'or']


@pytest.mark.parametrize('model, mode', [
    (14, 'example_first'), (159, 'automated'), (165, 'automated'), (206, 'automated')])
def test_an_or_group_with_an_exclusion_is_learned_exactly(tmp_path, model, mode):
    fuzz = Fuzz(model, tmp_path, pattern=True)
    assert fuzz.uncovered == []
    pairs, _ = pattern_pairs(fuzz.target, [c['clauses'] for c in fuzz.constructs.values()],
                             fuzz.ids['R'])
    assert pairs                   # the static check sees where it could go wrong
    assert fuzz.run('v2y', mode).problems == []
