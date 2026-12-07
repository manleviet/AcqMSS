"""
FindC algorithm from IJCAI13 paper (Algorithm 3).

Given a scope (from FindScope), finds the specific constraint
that is violated by the negative example.

Uses oracle.is_valid() for membership queries, ConsistencyChecker
for SAT-based rejection filtering, and DiscriminatingGenerator
for SAT-based discriminating examples from C_L[Y] (learned KB).

Complexity: O(|Gamma|) queries where Gamma = candidate constraints with scope.
"""

import itertools
import logging

from explanation.api import ConsistencyChecker, config_to_assignment_assumptions
from conacq.oracle import MembershipOracle
from profiling import measure_time, count_calls
from .sat_utils import add_guarded_clause


class FindC:
    """Finds constraint with given scope violated by example.

    All collaborators and invariants (oracle, checker, model, record_query,
    root_assumption, generator, task, assignment_map) injected at construction;
    per-call data passed to run(). The model's scope helper is stateless — it reads
    the injected prepared task, not stored state.

    ``faithful = True`` selects QuAcq's FindC (IJCAI13 Alg. 3): candidates are
    discriminated in BOTH directions, e' is asked as a partial query on Y, a positive answer
    removes the candidates rejecting e', a negative one keeps only those, and once no pair
    can be told apart on sol(L[Y]) any remaining candidate is returned ("pick c in Δ").
    ``False`` (the default) is the one-directional narrowing and decline (return None,
    counter ``quacq_findc_unconfirmed``) of the submitted Round 1 runs. Both switches default
    to the submitted values so every direct QuAcq caller keeps Round 1 behaviour; the
    corrected variants are selected by name through ``QuAcqRunner(quacq_variant=...)``.
    """

    faithful = False
    # Construct-aware candidates (adaptation to a multi-clause construct bias, not QuAcq
    # verbatim): Δ = remaining constructs whose scope contains Y or lies within it AND that e[Y]
    # alone rejects (root ∧ e[Y] ∧ c UNSAT). A group construct spans more variables than the
    # child → parent clause FindScope localises, so an exact/subset scope match misses it.
    construct_aware = False
    depth = 0         # > 0: a FindC called by FindC to learn the constraint behind a negative e'
    # Selectors of the ¬e⁻ fallback clauses added at earlier collapses. The target entails them,
    # so FindC's queries satisfy them like the learned constraints: the answer to a query
    # that violates one is already known.
    fallbacks = ()
    # Selectors of ¬e[Y] for the negatives the enclosing FindC calls are explaining. A query
    # that repeats one is already known to be negative, so a nested call never asks it: no
    # chain of nested calls can come back to the same negative (termination).
    known_negatives = ()
    negative = None           # e[Y], the negative this call explains
    negative_sel = None       # selector of its ¬e[Y], added when the call first nests
    # Safety net only. The published FindC has no depth limit, and known_negatives already
    # makes the nesting finite; but it can grow with the number of target clauses, and on a
    # large KB that could exceed Python's recursion limit. Reaching it is NOT a collapse (Δ is
    # not empty): FindC returns no constraint and sets depth_limit_hit.
    MAX_DEPTH = 64
    depth_limit_hit = False

    def __init__(self, oracle: MembershipOracle, checker: ConsistencyChecker, model, profiler,
                 record_query, root_assumption: int, generator=None,
                 task=None, assignment_map=None):
        self.oracle = oracle
        self.checker = checker
        self.model = model
        self.profiler = profiler
        self.record_query = record_query
        self.root_assumption = root_assumption
        self.generator = generator
        self.task = task
        self.assignment_map = assignment_map
        # The root is selected in every configuration and ``_rejects`` assumes it. The oracle
        # reads only what a partial query lists, so construct-aware FindC lists the root in
        # every query it asks: both sides then judge "root = true plus the rest".
        self.root_vars = self._background_features() if self.construct_aware else frozenset()

    def _background_features(self) -> frozenset:
        """Names of the features in the background (root) clause; empty without a task."""
        guard = -self.root_assumption
        clause = next((cl for cl in getattr(self.task, 'set_kb', ()) if guard in cl), ())
        return frozenset(self.model.id_to_name[abs(lit)] for lit in clause if lit != guard)

    @measure_time('findc_runtime')
    @count_calls('findc_calls')
    def run(
            self,
            e: dict,
            scope: set,
            remaining_bias: dict,
            learned_kb: list,
    ):
        """
        Find constraint with given scope violated by e.

        Uses ConsistencyChecker for SAT-based rejection filtering and
        DiscriminatingGenerator to narrow down which constraint
        in the scope is the one in the target (paper Algorithm 3).

        Args:
            e: Negative example
            scope: Variable scope from FindScope (set of feature names)
            remaining_bias: Mutable set of remaining bias assumption IDs
            learned_kb: Currently learned constraint IDs (for DiscriminatingGenerator)

        Returns:
            Constraint ID (int) or None
        """
        self.depth_limit_hit = False
        self.negative = self.negative_sel = None
        # Get candidate constraints: bias constraints whose scope matches
        if self.faithful and self.construct_aware:
            candidates = self._construct_candidates(e, scope, remaining_bias)
        else:
            candidates = self.model.get_constraints_with_scope(self.task, scope, remaining_bias)

        if not candidates:
            logging.debug('FindC: no candidates with scope %s', scope)
            self.profiler.increment('quacq_findc_collapse' if self.depth == 0
                                    else 'quacq_findc_inner_collapse')  # Δ = ∅
            if self.depth == 0:
                self._log_no_candidate(e, scope, remaining_bias)
            return None

        if len(candidates) == 1:
            return candidates[0]

        if self.faithful and self.construct_aware:   # every candidate already rejects e[Y] ⊆ e
            self.negative = {f: e[f] for f in sorted(scope)}   # known negative: e[Y]
            return self._find_c_faithful(list(candidates), remaining_bias, learned_kb, scope)

        # Filter to constraints that actually reject e (SAT-based)
        rejecting = []
        e_assumptions = config_to_assignment_assumptions(e, self.assignment_map)
        base = [self.root_assumption] + e_assumptions

        for c_id in candidates:
            self.profiler.increment("findc_consistency_checks")
            if not self.checker.is_consistent(base + [c_id]):
                rejecting.append(c_id)

        if not rejecting:
            logging.debug('FindC: no rejecting constraint found')
            self.profiler.increment('quacq_findc_collapse' if self.depth == 0
                                    else 'quacq_findc_inner_collapse')  # Δ = ∅
            self.profiler.increment('quacq_findc_no_rejecting')
            return None

        if len(rejecting) == 1:
            return rejecting[0]

        # Use DiscriminatingGenerator to narrow down
        remaining = list(rejecting)

        if self.faithful:
            return self._find_c_faithful(remaining, remaining_bias, learned_kb, scope)

        if self.generator is not None:
            result = self._narrow_with_generator(
                remaining, remaining_bias, learned_kb, scope)
            if result is not None:
                return result

        # Conservative (paper-faithful): discrimination could not confirm a SINGLE constraint.
        # Returning an unconfirmed guess (remaining[0]) can learn an OVER-STRONG constraint that
        # rejects e but is not in the target → precision <1.0. Learn nothing here; the caller's
        # band-aid advances progress. Soundness over recall.
        self.profiler.increment('quacq_findc_unconfirmed')  # diagnostic counter (fix-iii decline)
        logging.debug('FindC: %d candidates, none confirmed by discrimination → None', len(remaining))
        return None

    def _rejects(self, c_id: int, e_y: dict) -> bool:
        """c rejects the (partial) example e_y: root ∧ e_y ∧ c is UNSAT."""
        self.profiler.increment("findc_consistency_checks")
        base = [self.root_assumption] + config_to_assignment_assumptions(e_y, self.assignment_map)
        return not self.checker.is_consistent(base + [c_id])

    def _find_c_faithful(self, candidates: list, remaining_bias: dict, learned_kb: list,
                         scope: set) -> int:
        """QuAcq FindC on Δ = candidates (all reject e). Requires the generator."""
        while len(candidates) > 1:
            e_y, rejecting = None, None
            known = learned_kb + list(self.fallbacks) + list(self.known_negatives)
            for c_i, c_j in itertools.permutations(candidates, 2):
                # e ⊨ c_i, e ⊭ c_j. A construct may span more than Y, so the query is wider than
                # Y and must satisfy L on all of it, or a "no" may be about a learned constraint.
                e = self.generator.generate(c_i, c_j, known, None if self.construct_aware else scope)
                if e is None:
                    continue
                keys = scope
                if self.construct_aware:          # a construct may span more than Y
                    keys = (scope | self.model.get_constraint_vars(self.task, c_i)
                            | self.model.get_constraint_vars(self.task, c_j)
                            | self.root_vars)
                e_y = {f: v for f, v in e.items() if f in keys}
                rejecting = [c for c in candidates if self._rejects(c, e_y)]
                break
            if e_y is None:
                # No e' satisfying L separates any pair: the candidates are equivalent given L.
                self.profiler.increment('quacq_findc_pick_any')  # diagnostic counter
                logging.debug('FindC: %d indistinguishable candidates → pick %s',
                              len(candidates), candidates[0])
                return candidates[0]
            is_valid = self.oracle.is_valid(e_y)
            self.profiler.increment("paper_consistency_checks")
            self.record_query(e_y, is_valid, 'findc')
            if is_valid:
                # Every candidate rejecting a positive partial example is not in the target.
                for c in rejecting:
                    candidates.remove(c)
                    remaining_bias.pop(c, None)
            else:
                if self.construct_aware:
                    # QuAcq's FindC on a negative e': localise it first. A violation on a strictly
                    # smaller scope is another target constraint — learn it, then discriminate
                    # again under the larger L; only a violation needing the whole asked scope,
                    # by a constraint of Δ, licenses Δ ∩ κ_Δ(e'). (Without this, e' over Y ∪ scopes
                    # can be negative for an unrelated clause and the wrong group is kept.)
                    outcome, c = self._localise_negative(e_y, keys, candidates, remaining_bias,
                                                         learned_kb)
                    if outcome == 'found':
                        return c
                    # A call nested more than one level down may have learned one of Δ. It left
                    # the bias because it was learned, not refuted, and it explains e[Y].
                    learned = next((c for c in candidates if c in learned_kb), None)
                    if learned is not None:
                        return learned
                    # The localisation's positive sub-queries may have refuted candidates, and
                    # a refuted constraint must be neither kept nor returned: Δ stays ⊆ bias.
                    candidates[:] = [c for c in candidates if c in remaining_bias]
                    rejecting = [c for c in rejecting if c in remaining_bias]
                    if outcome == 'unresolved' or not candidates:
                        if candidates and self.depth_limit_hit:
                            return None         # gave up with Δ ≠ ∅: not a collapse
                        self.depth_limit_hit = False
                        self.profiler.increment('quacq_findc_unresolved')  # diagnostic counter
                        if self.depth == 0:     # ends this negative trail like a collapse
                            self.profiler.increment('quacq_findc_collapse')
                        return None
                    if outcome == 'learned' or not rejecting:   # e' says nothing about Δ
                        continue
                # Negative on the asked scope: a candidate's violation — Δ ∩ κ_Δ(e').
                candidates[:] = rejecting
        return candidates[0]

    def _localise_negative(self, e_q: dict, keys: set, candidates: list, remaining_bias: dict,
                           learned_kb: list):
        """FindScope on the negative partial e_q within ``keys``, then a FindC on the violated
        scope S, unless e_q is about Δ itself. Returns ('here', None) | ('found', c ∈ Δ) |
        ('learned', c ∉ Δ, appended to L) | ('unresolved', None).

        'here' licenses Δ ← Δ ∩ κ_Δ(e_q), QuAcq2's FindC line 15 (arXiv 2003.06649, Algorithm 3).
        There S = Y, and Δ holds every remaining constraint on Y (line 2), so one of them is the
        violated one. Here the query may be wider than Y, so S ⊇ ``keys`` is not enough: a
        remaining constraint outside Δ may reject e_q[S] too, and the "no" may be about it.
        Then, as for a smaller S, the constraint on S is learned first (line 14)."""
        from .findscope import FindScope
        free = set(keys) - self.root_vars      # the root stays in every sub-query, as R
        sub = set(FindScope(self.oracle, self.checker, self.assignment_map, self.profiler,
                            self.record_query, self.root_assumption).run(
            e=e_q, R=set(self.root_vars), Y=free, ask_query=False, remaining_bias=remaining_bias))
        if not sub or (sub >= free and set(candidates).issuperset(
                self._construct_candidates(e_q, sub, remaining_bias))):
            return 'here', None
        if self.depth + 1 > self.MAX_DEPTH:
            self.profiler.increment('quacq_findc_depth_limit')  # diagnostic counter
            self.depth_limit_hit = True
            return 'unresolved', None
        inner = FindC(self.oracle, self.checker, self.model, self.profiler, self.record_query,
                      self.root_assumption, generator=self.generator, task=self.task,
                      assignment_map=self.assignment_map)
        inner.depth = self.depth + 1
        if inner.depth > self.profiler.get_metric('quacq_findc_max_depth', 0):
            self.profiler.increment('quacq_findc_max_depth')  # deepest nesting (grows by 1)
        if self.negative_sel is None:
            n2i = self.model.name_to_id
            self.negative_sel = add_guarded_clause(
                self.checker, [-n2i[f] if v else n2i[f] for f, v in self.negative.items()])
        inner.fallbacks = self.fallbacks
        inner.known_negatives = self.known_negatives + (self.negative_sel,)
        c = inner.run(e=e_q, scope=sub, remaining_bias=remaining_bias, learned_kb=learned_kb)
        if c is None:
            self.depth_limit_hit = inner.depth_limit_hit
            return 'unresolved', None
        if c in candidates:
            return 'found', c
        if c not in learned_kb:
            self.profiler.increment('quacq_findc_inner_learned')  # diagnostic counter
            learned_kb.append(c)
        remaining_bias.pop(c, None)
        return 'learned', c

    def _construct_candidates(self, e: dict, scope: set, remaining_bias: dict) -> list:
        """Remaining constructs related to Y by scope (⊇, or ⊆ given the root) that e[Y] alone
        rejects."""
        e_y = {f: v for f, v in e.items() if f in scope}
        base = [self.root_assumption] + config_to_assignment_assumptions(e_y, self.assignment_map)
        out = []
        for aid in remaining_bias:
            c_vars = self.model.get_constraint_vars(self.task, aid)
            if c_vars and (c_vars >= scope or c_vars <= scope | self.root_vars):
                self.profiler.increment("findc_consistency_checks")
                if not self.checker.is_consistent(base + [aid]):
                    out.append(aid)
        return out

    def _log_no_candidate(self, e: dict, scope: set, remaining_bias: dict) -> None:
        """Diagnostic only (no SAT call, no state change): is the scope a PROPER subset of the
        scope of a remaining bias constraint that rejects e (FindScope under-localisation)?
        Rejection is clause evaluation on e; only full assignments are evaluated."""
        self.profiler.increment('quacq_findc_no_candidate')
        name_to_id = self.model.name_to_id
        if self.task is None or len(e) != len(name_to_id):
            return
        true_lits = {name_to_id[f] if v else -name_to_id[f] for f, v in e.items()}
        supersets = []
        for aid in remaining_bias:
            c_vars = self.model.get_constraint_vars(self.task, aid)
            if scope < c_vars and any(not true_lits.intersection(cl)
                                      for cl in self.task.constraint_clauses.get(aid, ())):
                supersets.append(aid)
        if supersets:
            self.profiler.increment('quacq_findc_no_candidate_superset')
        logging.getLogger('conacq.quacq.findc.no_candidate').info(
            'FindC no candidate: scope=%s superset_rejectors=%s', sorted(scope), supersets,
            extra={'findc_scope': sorted(scope), 'findc_query': dict(e),
                   'findc_remaining': list(remaining_bias), 'findc_superset_clauses': [
                [list(cl) for cl in self.task.constraint_clauses.get(a, ())] for a in supersets]})

    def _narrow_with_generator(
            self,
            candidates: list,
            remaining_bias: dict,
            learned_kb: list,
            scope: set
    ):
        """Try to narrow candidates using DiscriminatingGenerator (C_L[Y])."""
        i = 0
        while i < len(candidates) and len(candidates) > 1:
            c_i = candidates[i]
            j = i + 1
            # Narrows candidates by generating and testing discriminating examples between pairs
            while j < len(candidates):
                c_j = candidates[j]
                disc_e = self.generator.generate(c_i, c_j, learned_kb, scope)
                if disc_e is None:
                    j += 1
                    continue

                self.profiler.increment("paper_consistency_checks")
                is_valid = self.oracle.is_valid(disc_e)
                self.record_query(disc_e, is_valid, 'findc')

                if is_valid:
                    # c_j rejects a valid example -> c_j not in target
                    candidates.remove(c_j)
                    remaining_bias.pop(c_j, None)
                    # don't increment j — next element shifted into position
                else:
                    j += 1

                if len(candidates) == 1:
                    return candidates[0]
            i += 1

        # Only a SINGLE surviving candidate is a confirmed match; >1 means discrimination was
        # inconclusive → return None (unconfirmed), never guess the first (precision guard).
        return candidates[0] if len(candidates) == 1 else None
