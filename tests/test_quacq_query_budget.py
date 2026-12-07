"""v2 and v2y ask no query after ``max_queries``, and q counts every answer they used.

The submitted QuAcq checks the budget between main queries only: the FindScope and FindC in
flight go on asking, and learn from answers that q does not count.
"""
import pytest

from conacq.algorithms.quacq.findscope import FindScope
from tests.findc_fuzz import Fuzz, MODES, VARIANTS

CAP = 20


@pytest.mark.parametrize('mode', MODES)
@pytest.mark.parametrize('variant', VARIANTS)
def test_no_answer_after_the_cap(tmp_path, variant, mode):
    outcome = Fuzz(6, tmp_path).run(variant, mode, max_queries=CAP)
    res = outcome.result
    assert outcome.n_answers == res.n_queries == len(res.query_history) == CAP
    assert res.convergence_reason == 'max_queries'
    assert outcome.unsound == []


@pytest.mark.parametrize('variant', VARIANTS)
def test_the_cap_only_cuts_the_run_short(tmp_path, variant):
    """Up to the cap the run asks the same queries, and it keeps what it had learned by then."""
    fuzz = Fuzz(6, tmp_path)
    whole = fuzz.run(variant, 'automated').result
    for cap in range(1, whole.n_queries, 7):
        capped = fuzz.run(variant, 'automated', max_queries=cap).result
        assert capped.query_history == whole.query_history[:cap]
        n = len(capped.learned_before_reduce)
        assert capped.learned_before_reduce == whole.learned_before_reduce[:n]


def test_a_cap_is_not_a_collapse(tmp_path):
    """A budget that ends inside FindC leaves no snapshot and no fallback clause behind."""
    fuzz = Fuzz(6, tmp_path)
    whole = fuzz.run('v2', 'automated').result
    inside = [k for k, (*_, source) in enumerate(whole.query_history) if source == 'findc']
    res = fuzz.run('v2', 'automated', max_queries=inside[0]).result
    assert res.n_queries == inside[0]
    assert (res.first_collapse_kb, res.fallback_clauses) == (None, [])
    assert res.diagnostics['quacq_findc_collapse'] == 0


def test_submitted_still_finishes_the_search_in_flight(tmp_path):
    outcome = Fuzz(6, tmp_path).run('submitted', 'automated', max_queries=CAP)
    assert outcome.result.n_queries == len(outcome.result.query_history) == CAP
    assert outcome.n_answers > CAP


def test_an_answer_that_is_not_counted_stops_the_run(tmp_path, monkeypatch):
    run = FindScope.run

    def asks_without_recording(self, *args, **kwargs):
        self.oracle.is_valid({'R': True})
        return run(self, *args, **kwargs)

    monkeypatch.setattr(FindScope, 'run', asks_without_recording)
    with pytest.raises(RuntimeError, match='the oracle gave'):
        Fuzz(6, tmp_path).run('v2', 'automated')
