"""Construct-aware FindC (v2, v2y) learns only what the target entails, and always ends.

The guarantee holds when the bias covers the target: every target clause except the root
belongs to a bias construct made only of target clauses. ``tests/findc_fuzz.py`` generates the
models and runs any range of them; the cases here are the ones that broke an earlier FindC.
"""
import logging

import pytest

from conacq.algorithms.quacq.findc import FindC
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


def test_a_learned_candidate_is_not_taken_for_a_refuted_one():
    """Both leave the bias. Candidate 2 is learned during the localisation, by a call deeper
    than the one whose result the localisation reports."""
    findc = FindC(oracle=type('Oracle', (), {'is_valid': lambda *_: False})(), checker=None,
                  model=type('Model', (), {'get_constraint_vars': lambda *_: {'x'}})(),
                  profiler=type('Profiler', (), {'increment': lambda *_: None})(),
                  record_query=lambda *_: None, root_assumption=0,
                  generator=type('Generator', (), {'generate': lambda *_: {'x': True}})())
    findc.faithful = findc.construct_aware = True
    findc._rejects = lambda c, e_y: c == 1

    def localise(e_q, keys, candidates, remaining_bias, learned_kb):
        for c in (2, 9):
            remaining_bias.pop(c)
            learned_kb.append(c)
        return 'learned', 9

    findc._localise_negative = localise
    assert findc._find_c_faithful([1, 2, 3], dict.fromkeys([1, 2, 3, 9]), [], {'x'}) == 2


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
