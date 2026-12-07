"""Construct-aware FindC and the oracle read a partial query the same way: the root is selected.

FindC decides which candidates reject a partial query under root = true. The oracle tests
only the clauses a partial query assigns completely, so it skips every clause with the root
in it when the query leaves the root out. Unless the query carries the root, the two sides
answer different questions.

Both cases use optional-looking features w, x, y, z under R and four candidates that all
reject the negative example {R, w, x, y, z}: an alternative group {x, y} under z, under w
and under R, and x excludes y. Only the groups' parents differ.
"""
import itertools
import json

import pytest
from pysat.solvers import Solver

from conacq.oracle.fm import FMOracle
from conacq.oracle.ground_truth import GroundTruthData
from conacq.runners import QuAcqRunner

NO_GROUP = """features
	R
		optional
			w
			x
			y
			z

constraints
	!x | !y
	w => x | y | z
"""
GROUP_UNDER_ROOT = """features
	R
		optional
			w
			z
		alternative
			x
			y
"""
NEGATIVE = dict.fromkeys('Rwxyz', True)


def _alternative(ids, parent, children):
    p, kids = ids[parent], [ids[c] for c in children]
    return ([[-p] + kids] + [[-k, p] for k in kids]
            + [[-a, -b] for a, b in itertools.combinations(kids, 2)])


def _learn(tmp_path, uvl, variant):
    """Run QuAcq on the one negative example. Returns (result, {constraint: entailed?})."""
    fm, bias = tmp_path / 'fm.uvl', tmp_path / 'bias.json'
    fm.write_text(uvl)
    ids = FMOracle(str(fm)).get_variable_ids()
    constraints = {f'group_{p}': ('alternative', p, ['x', 'y'], _alternative(ids, p, 'xy'))
                   for p in 'zwR'}
    constraints['x_excludes_y'] = ('excludes', 'x', ['y'], [[-ids['x'], -ids['y']]])
    bias.write_text(json.dumps({
        'features': [{'name': n, 'id': i} for n, i in sorted(ids.items(), key=lambda t: t[1])],
        'constraints': [
            {'id': cid, 'operator': op, 'parent': parent, 'children': children,
             'clauses': clauses, 'description': cid}
            for cid, (op, parent, children, clauses) in constraints.items()]}))

    runner = QuAcqRunner(str(bias), str(fm), 'glucose4', query_mode='example_only',
                         quacq_variant=variant)
    try:
        res = runner.run([], [NEGATIVE])
    finally:
        runner.cleanup()

    target = [list(c) for c in GroundTruthData.from_uvl(fm).clauses]
    with Solver(name='glucose4', bootstrap_with=target) as solver:
        entailed = {cid: not any(solver.solve(assumptions=[-lit for lit in clause])
                                 for clause in spec[3])
                    for cid, spec in constraints.items()}
    return res, entailed


@pytest.mark.parametrize('variant', ['v2', 'v2y'])
def test_a_group_the_oracle_refutes_under_the_root_is_not_learned(tmp_path, variant):
    """{w, ¬x, ¬y, ¬z} is negative because of w → x ∨ y ∨ z. Its part {¬x, ¬y} is allowed and
    refutes the group under R, but only when the query says that R is selected."""
    res, entailed = _learn(tmp_path, NO_GROUP, variant)
    assert entailed == {'group_z': False, 'group_w': False, 'group_R': False,
                        'x_excludes_y': True}
    assert res.learned_before_reduce == ['x_excludes_y']


@pytest.mark.parametrize('variant', ['v2', 'v2y'])
def test_a_target_group_under_the_root_is_not_discarded(tmp_path, variant):
    """{w, ¬x, ¬y, ¬z} violates R → x ∨ y. Without R in the query the oracle calls it valid,
    and every candidate rejecting it, the target group included, leaves the bias."""
    res, entailed = _learn(tmp_path, GROUP_UNDER_ROOT, variant)
    assert entailed == {'group_z': False, 'group_w': False, 'group_R': True,
                        'x_excludes_y': True}
    assert res.learned_before_reduce == ['group_R']


@pytest.mark.parametrize('variant', ['v2', 'v2y'])
@pytest.mark.parametrize('uvl', [NO_GROUP, GROUP_UNDER_ROOT], ids=['no_group', 'group_under_root'])
def test_every_findc_query_selects_the_root(tmp_path, uvl, variant):
    res, _ = _learn(tmp_path, uvl, variant)
    # One main query, so everything after FindC's first is FindC's own or its nested FindScope's.
    sources = [source for _, _, source in res.query_history]
    asked = [config for config, _, _ in res.query_history[sources.index('findc'):]]
    assert 'findscope' in sources[sources.index('findc'):]
    assert all(config.get('R') is True for config in asked)
