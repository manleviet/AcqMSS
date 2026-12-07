"""Construct-aware FindC (v2, v2y) learns only what the target entails, and always ends.

The guarantee holds when the bias covers the target: every target clause except the root
belongs to a bias construct made only of target clauses. ``tests/findc_fuzz.py`` generates the
models and runs any range of them; the cases here are the ones that broke an earlier FindC.
"""
import logging

import pytest

from conacq.algorithms.quacq.findc import FindC
from conacq.algorithms.quacq.quacq_model_builder import QuAcqModelBuilder
from conacq.algorithms.quacq.task_preparation import QuAcqTaskInput
from conacq.oracle.fm import FMOracle
from explanation.api import SolverBackend, build_checker
from profiling import NullProfiler
from tests.findc_fuzz import Fuzz


@pytest.fixture(autouse=True)
def _quiet():
    logging.disable(logging.WARNING)
    yield
    logging.disable(logging.NOTSET)


@pytest.mark.parametrize('model, variant, mode', [
    (4, 'v2y', 'automated'), (5, 'v2', 'automated'), (6, 'v2y', 'example_first'),
    (12, 'v2', 'automated'), (20, 'v2', 'example_first'), (20, 'v2y', 'automated'),
    (43, 'v2', 'example_first'), (53, 'v2y', 'automated'),
])
def test_a_covered_target_is_learned_exactly(tmp_path, model, variant, mode):
    """FindC used to ask queries that a learned constraint already answered, and nested calls
    skipped queries that would have told the remaining candidates apart."""
    fuzz = Fuzz(model, tmp_path)
    assert fuzz.uncovered == []
    assert fuzz.run(variant, mode).problems == []


@pytest.mark.parametrize('variant', ['v2', 'v2y'])
def test_the_target_group_learned_by_a_nested_call_is_kept(tmp_path, variant):
    """The target's `alternative R [a, b, d]` is learned several calls below the one that has it
    among its candidates. That call dropped it and returned `alternative R [a, c, d]`."""
    fuzz = Fuzz(180, tmp_path)
    assert fuzz.uncovered == []
    outcome = fuzz.run(variant, 'automated')
    assert outcome.problems == []
    learned = [fuzz.constructs[c]['description'] for c in outcome.result.learned_before_reduce]
    assert "alternative R ['a', 'b', 'd']" in learned


def _findc_told_no(localise):
    """A FindC whose oracle always says no and whose localisation of a "no" is ``localise``.
    Of its candidates 1, 2 and 3, only 1 rejects the query."""
    findc = FindC(oracle=type('Oracle', (), {'is_valid': lambda *_: False})(), checker=None,
                  model=type('Model', (), {'get_constraint_vars': lambda *_: {'x'}})(),
                  profiler=NullProfiler(), record_query=lambda *_: None, root_assumption=0,
                  generator=type('Generator', (), {'generate': lambda *_: {'x': True}})())
    findc.faithful = findc.construct_aware = True
    findc._rejects = lambda c, e_y: c == 1
    findc._localise_negative = localise
    return findc


def test_a_learned_candidate_is_not_taken_for_a_refuted_one():
    """Both leave the bias. Candidate 2 is learned during the localisation, by a call deeper
    than the one whose result the localisation reports."""
    def localise(e_q, keys, candidates, remaining_bias, learned_kb):
        for c in (2, 9):
            remaining_bias.pop(c)
            learned_kb.append(c)
        return 'learned', 9

    findc = _findc_told_no(localise)
    assert findc._find_c_faithful([1, 2, 3], dict.fromkeys([1, 2, 3, 9]), [], {'x'}) == 2


@pytest.mark.parametrize('refuted, collapse', [((1, 2, 3), True), ((1, 2), False)])
def test_a_depth_limit_hit_without_candidates_left_is_a_collapse(refuted, collapse):
    """The limit excuses a call that still has candidates. One whose candidates were all
    refuted on the way there has collapsed."""
    def localise(e_q, keys, candidates, remaining_bias, learned_kb):
        for c in refuted:
            remaining_bias.pop(c)
        findc.depth_limit_hit = True
        return 'unresolved', None

    findc = _findc_told_no(localise)
    assert findc._find_c_faithful([1, 2, 3], dict.fromkeys([1, 2, 3]), [], {'x'}) is None
    assert findc.depth_limit_hit is not collapse


@pytest.mark.parametrize('model', [33, 213])
def test_not_covered(tmp_path, model):
    """Two models whose bias lacks `d excludes e`, a target clause. In 33 only constructs implied
    through a dead feature contain it; in 213 the rest of the target implies it."""
    assert Fuzz(model, tmp_path).uncovered


def test_the_depth_limit_is_not_a_collapse(tmp_path, monkeypatch):
    """At the limit FindC returns no constraint. QuAcq goes on, and records no collapse."""
    monkeypatch.setattr(FindC, 'MAX_DEPTH', 0)
    stopped, run = [], FindC.run

    def spy(self, *args, **kwargs):
        c = run(self, *args, **kwargs)
        if self.depth_limit_hit:
            stopped.append(c)
        return c

    monkeypatch.setattr(FindC, 'run', spy)
    outcome = Fuzz(6, tmp_path).run('v2', 'automated')
    diagnostics = outcome.result.diagnostics
    assert stopped and set(stopped) == {None}
    assert diagnostics['quacq_findc_depth_limit'] == len(stopped)
    assert diagnostics['quacq_findc_max_depth'] == 0
    assert diagnostics['quacq_findc_collapse'] == diagnostics['quacq_collapse_fallbacks'] == 0
    assert outcome.result.first_collapse_kb is None
    assert len(outcome.result.fallback_clauses) == len(stopped)   # or the query would come back
    assert outcome.unsound == []


@pytest.mark.parametrize('model, learns_wrong', [(6, False), (271, True)])
def test_a_run_records_how_many_learned_constraints_are_not_entailed(tmp_path, model, learns_wrong):
    outcome = Fuzz(model, tmp_path).run('v2', 'automated')
    assert bool(outcome.unsound) is learns_wrong
    assert outcome.result.diagnostics['quacq_learned_not_entailed'] == len(outcome.unsound)


@pytest.mark.parametrize('limit', [1, 2])
def test_the_depth_limit_of_a_nested_call_is_not_a_collapse(tmp_path, monkeypatch, limit):
    """The call that reaches the limit is not the one QuAcq made; what stopped it is passed up."""
    fuzz = Fuzz(6, tmp_path)
    assert fuzz.run('v2', 'automated').result.diagnostics['quacq_findc_max_depth'] > limit
    monkeypatch.setattr(FindC, 'MAX_DEPTH', limit)
    outcome = fuzz.run('v2', 'automated')
    diagnostics = outcome.result.diagnostics
    assert diagnostics['quacq_findc_depth_limit'] > 0
    assert diagnostics['quacq_findc_max_depth'] == limit
    assert diagnostics['quacq_findc_collapse'] == diagnostics['quacq_collapse_fallbacks'] == 0
    assert outcome.result.first_collapse_kb is None
    assert outcome.unsound == []


def test_findc_may_nest_deeply(tmp_path):
    """The depth limit is a safety net: an ordinary run that nests deeply does not reach it."""
    outcome = Fuzz(60, tmp_path).run('v2', 'automated')
    assert outcome.result.diagnostics['quacq_findc_max_depth'] > 8
    assert outcome.problems == []


def test_findc_keeps_nothing_from_an_earlier_negative(tmp_path, monkeypatch):
    """QuAcq makes a new FindC for every negative. One FindC for all of them does the same,
    in a run with both collapses and depth-limit hits."""
    monkeypatch.setattr(FindC, 'MAX_DEPTH', 1)
    fuzz = Fuzz(35, tmp_path)
    fresh = fuzz.run('v2y', 'example_first').result
    assert fresh.diagnostics['quacq_findc_depth_limit'] > 0
    assert fresh.diagnostics['quacq_findc_collapse'] > 0

    shared = []

    def same_findc(*args, **kwargs):
        shared[:] = shared or [FindC(*args, **kwargs)]
        return shared[0]

    monkeypatch.setattr('conacq.algorithms.quacq.quacq.FindC', same_findc)
    reused = fuzz.run('v2y', 'example_first').result
    assert reused.query_history == fresh.query_history
    assert reused.diagnostics == fresh.diagnostics
    assert (reused.first_collapse_kb, reused.first_collapse_n_queries) == \
        (fresh.first_collapse_kb, fresh.first_collapse_n_queries)


@pytest.mark.parametrize('model, mode', [(15, 'automated'), (85, 'example_first')])
def test_findc_does_not_ask_what_a_fallback_clause_answers(tmp_path, model, mode):
    """The bias does not cover these models, so they collapse. Each collapse adds a clause that
    the target entails; no later query violates it."""
    outcome = Fuzz(model, tmp_path).run('v2y', mode)
    assert outcome.result.fallback_clauses
    assert outcome.reasked == []


def test_the_candidates_are_related_to_the_scope_the_root_aside(tmp_path, monkeypatch):
    """A nested FindC's scope never lists the root, which every query selects. A construct over
    the root and part of the scope is as much a candidate as one over part of the scope."""
    fuzz = Fuzz(6, tmp_path)
    oracle = FMOracle(str(fuzz.uvl))
    model = QuAcqModelBuilder.from_bias(str(fuzz.bias)).with_oracle_data(oracle.oracle_data).build()
    prepared = model.prepare_task(QuAcqTaskInput(oracle.oracle_data))
    task = prepared.task
    monkeypatch.setattr(FindC, 'construct_aware', True)
    with build_checker(task, SolverBackend.from_flags(use_incremental=True), 'glucose4',
                       NullProfiler()) as checker:
        findc = FindC(oracle, checker, model, NullProfiler(), None, task.set_b[0], task=task,
                      assignment_map=prepared.assignment_map)
        found = findc._construct_candidates({'R': True, 'a': False, 'b': False}, {'a', 'b'},
                                            dict.fromkeys(task.set_c))
    names = [fuzz.constructs[prepared.describe.get_description(c)]['description'] for c in found]
    assert {"mandatory R ['a']", "mandatory R ['b']", "or R ['a', 'b']"} <= set(names)
    assert "mandatory R ['c']" not in names
