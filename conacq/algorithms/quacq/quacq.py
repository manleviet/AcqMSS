"""
QuAcq algorithm for interactive constraint acquisition (IJCAI 2013).

Supports three modes via single learn() method:
- 'oracle': QueryProvider.generate_from_sat() + oracle.is_valid()
- 'example_only': QueryProvider.generate_from_pool() (paper-filtered)
- 'example_first': QueryProvider.generate() (pool first, SAT fallback)

All collaborators injected at construction (DI pattern).
Also contains QuAcqResult (co-located: algorithm produces its own result type).
"""

import logging
import time
from dataclasses import dataclass, field
from typing import List, Dict, Mapping, Optional, Sequence, Tuple, Literal

from conacq.oracle import MembershipOracle
from conacq.example_generators import QueryProvider
from .findscope import FindScope
from .sat_utils import add_guarded_clause, prune_rejecting
from .findc import FindC
from .discriminating_generator import DiscriminatingGenerator
from conacq.algorithms.acqmss.reduce import Reduce
from explanation.api import ConsistencyChecker
from profiling import (
    get_global_profiler, measure_time, count_calls, AbstractProfiler
)
from .quacq_model import QuAcqModel


@dataclass
class QuAcqResult:
    """Result of QuAcq constraint acquisition."""
    kb_assumption_ids: List[int] = field(default_factory=list)
    n_queries: int = 0
    convergence_reason: str = ""
    # Bias ids removed by the liveness band-aid (never learned, never refuted by the oracle).
    bandaid_dropped_ids: List[int] = field(default_factory=list)
    # Collapse handling (``QuAcq.collapse_fallback``): QuAcq stops at the first collapse (Δ = ∅);
    # its state there is kept beside the continued run, as learned: Reduce is NOT applied, the
    # caller does that outside the run it times. ``fallback_configs`` are the negative queries
    # whose ¬e⁻ was added as a fallback clause, one per collapse.
    first_collapse_learned_ids: Optional[List[int]] = None
    first_collapse_n_queries: Optional[int] = None
    fallback_configs: List[Dict[str, bool]] = field(default_factory=list)
    learned_before_reduce_ids: List[int] = field(default_factory=list)
    remaining_ids: List[int] = field(default_factory=list)
    query_history: List[Tuple[Dict[str, bool], bool, str]] = field(default_factory=list)

    def __repr__(self) -> str:
        return (f"QuAcqResult(n_kb={len(self.kb_assumption_ids)}, "
                f"n_queries={self.n_queries}, "
                f"convergence_reason='{self.convergence_reason}')")


class QueryBudgetExhausted(Exception):
    """A membership query was about to exceed the run's ``max_queries``."""


class _CappedOracle:
    """The run's oracle, limited to ``max_queries`` answers: the next one raises."""

    def __init__(self, oracle: MembershipOracle, max_queries: int) -> None:
        self.oracle = oracle
        self.max_queries = max_queries
        self.n_answers = 0

    def is_valid(self, assignments: Dict[str, bool]) -> bool:
        if self.n_answers >= self.max_queries:
            raise QueryBudgetExhausted
        answer = self.oracle.is_valid(assignments)
        self.n_answers += 1
        return answer


class QuAcq:
    """
    QuAcq algorithm for interactive constraint acquisition.

    Collaborators injected at construction (DI pattern).
    Single learn() method with mode dispatch.

    Args:
        oracle: Oracle for membership queries
        query_provider: Unified query provider (pool + SAT strategies)
        discriminating_generator: For FindC discriminating examples (required for oracle mode)
        profiler_instance: Optional profiler
    """

    # True: on a FindC collapse (Δ = ∅) remove nothing, snapshot the first collapse and add the
    # negative query's ¬e⁻ as a fallback clause the query generator must satisfy (all modes).
    # False (default, the submitted Round 1 behaviour): the liveness band-aid (oracle mode drops
    # the tested constraint). Defaults are the submitted values for every direct caller; the
    # corrected variants are selected by name through ``QuAcqRunner(quacq_variant=...)``.
    # True also makes ``max_queries`` a hard cap: no oracle call after it, so q counts every answer
    # the run used. The submitted runs finish the FindScope/FindC in flight without counting it.
    collapse_fallback = False
    # False: the fallback is ¬e⁻ over the whole negative query (excludes one configuration).
    # True: ¬e⁻[Y] over FindScope's scope Y only (sound — e[Y] is a negative partial query —
    # and it excludes every configuration that repeats the same uncovered violation).
    fallback_on_scope = False

    def __init__(self, checker: ConsistencyChecker,
                 oracle: MembershipOracle,
                 model: Optional[QuAcqModel] = None,
                 query_provider: QueryProvider = None,
                 discriminating_generator: DiscriminatingGenerator = None,
                 profiler_instance: AbstractProfiler = None,
                 task=None,
                 assignment_map=None) -> None:
        self.checker = checker
        self.oracle = oracle
        self.model = model  # QuAcqModel (optional, enables SAT-based pruning)
        self.profiler = profiler_instance if profiler_instance else get_global_profiler()
        self.result: Optional[QuAcqResult] = None

        self.query_provider = query_provider
        self.discriminating_generator = discriminating_generator
        # Prepared task + assignment map (the model is stateless; the run-time
        # helpers read these, not stored model state). None for the empty-bias path.
        self.task = task
        self.assignment_map = assignment_map

    @classmethod
    def for_oracle(cls, checker: ConsistencyChecker,
                   oracle: MembershipOracle,
                   query_provider: QueryProvider,
                   discrim_gen: DiscriminatingGenerator,
                   model: QuAcqModel = None,
                   profiler: AbstractProfiler = None,
                   task=None,
                   assignment_map=None) -> 'QuAcq':
        """Factory for oracle-based learning. discrim_gen required."""
        return cls(checker, oracle, model=model,
                   query_provider=query_provider,
                   discriminating_generator=discrim_gen,
                   profiler_instance=profiler,
                   task=task, assignment_map=assignment_map)

    @classmethod
    def for_examples(cls, checker: ConsistencyChecker,
                     oracle: MembershipOracle,
                     query_provider: QueryProvider,
                     discrim_gen: DiscriminatingGenerator = None,
                     model: QuAcqModel = None,
                     profiler: AbstractProfiler = None,
                     task=None,
                     assignment_map=None) -> 'QuAcq':
        """Factory for example-based learning."""
        return cls(checker, oracle, model=model,
                   query_provider=query_provider,
                   discriminating_generator=discrim_gen,
                   profiler_instance=profiler,
                   task=task, assignment_map=assignment_map)

    @measure_time('quacq_runtime')
    @count_calls('quacq_calls')
    def learn(self,
              set_c: Sequence[int],
              set_b: Sequence[int],
              negation_map: Mapping[int, int],
              mode: Literal['oracle', 'example_only', 'example_first'] = 'oracle',
              max_queries: int = 1000,
              deadline: Optional[float] = None,
              ) -> QuAcqResult:
        """
        Run QuAcq learning with specified mode.

        Args:
            set_c: Bias constraint assumption IDs
            set_b: BG assumption IDs
            negation_map: {assumption_id -> negated_assumption_id}
            mode: 'oracle', 'example_only', or 'example_first'
            max_queries: Maximum queries before stopping (primary, deterministic rail)
            deadline: Optional ``time.monotonic()`` timestamp; when reached, learning stops
                in ANY mode and returns the partial KB with convergence_reason='timeout'. A
                machine-load-dependent safety net, checked between outer iterations only, so
                an in-flight FindScope/FindC may overrun it — max_queries is the reproducible
                bound and the only one results may depend on. ``None`` (default) disables it.

        Returns:
            QuAcqResult with learned KB
        """
        # Mode validation
        self._validate_mode(mode)

        convergence_reason = ''

        # Local mutable state.
        # Insertion-ordered membership: dict keys preserve set_c order (the runner's
        # shuffle) for iteration — which drives the constraint-test order — while
        # keeping O(1) ``in`` / ``pop``. A plain set() would iterate in hash order and
        # silently discard the shuffle (values are unused).
        remaining_bias = dict.fromkeys(set_c)
        learned_kb: List[int] = []
        bandaid_dropped: List[int] = []
        fallback_sels: List[int] = []                 # selectors of the ¬e⁻ fallback clauses
        fallback_configs: List[Dict[str, bool]] = []
        first_collapse: Optional[Tuple[List[int], int]] = None
        n_queries = 0
        query_history: List[Tuple[Dict[str, bool], bool, str]] = []

        def record_query(config: Dict[str, bool], answer: bool, source: str = 'main'):
            nonlocal n_queries
            if n_queries < max_queries:
                n_queries += 1
                query_history.append((config.copy(), answer, source))

        all_variables = set(self.model.name_to_id.keys()) if self.model else set()
        oracle = _CappedOracle(self.oracle, max_queries) if self.collapse_fallback else self.oracle

        logging.info('QuAcq starting: Bias=%d constraints, mode=%s', len(remaining_bias), mode)

        while remaining_bias:
            if n_queries >= max_queries:
                convergence_reason = 'max_queries'
                logging.info('Reached max queries limit: %d', max_queries)
                break

            # Wall-clock safety net, every mode. Checked between outer iterations only:
            # an in-flight FindScope/FindC finishes first, so this is a soft ceiling. The
            # deterministic bound is max_queries above; deadline is None for existing callers.
            if deadline is not None and time.monotonic() >= deadline:
                convergence_reason = 'timeout'
                logging.info('QuAcq wall-clock timeout hit (deadline reached)')
                break

            # Step 1: Get next query (mode-dependent)
            if mode == 'oracle':
                query, tested_c_id = self.query_provider.generate_from_sat(
                    remaining_bias=remaining_bias,
                    learned_kb=learned_kb + fallback_sels,
                    set_b=set_b,
                    negation_map=negation_map)
            elif mode == 'example_only':
                query, tested_c_id = self.query_provider.generate_from_pool(
                    remaining_bias=remaining_bias,
                    learned_kb=learned_kb + fallback_sels,
                    set_b=set_b)
            else:  # example_first
                query, tested_c_id = self.query_provider.generate(
                    remaining_bias=remaining_bias,
                    learned_kb=learned_kb + fallback_sels,
                    set_b=set_b,
                    negation_map=negation_map)

            if query is None:
                if mode == 'oracle':
                    convergence_reason = 'no_query'
                elif mode == 'example_only':
                    convergence_reason = 'pool_exhausted'
                else:
                    convergence_reason = 'no_query'
                logging.info('No more queries: %s', convergence_reason)
                break

            # Step 2: Check with oracle
            self.profiler.increment("paper_consistency_checks")
            answer = oracle.is_valid(query)

            record_query(query, answer)
            logging.debug('Query %d: answer=%s, mode=%s', n_queries, answer, mode)

            # Step 3: Process answer
            if answer:
                pruned = prune_rejecting(self.checker, self.assignment_map, remaining_bias, query, set_b[0], self.profiler)
                logging.debug('Pruned %d constraints', len(pruned))
            else:
                if n_queries >= max_queries:
                    convergence_reason = 'max_queries'
                    break

                find_scope = FindScope(oracle, self.checker, self.assignment_map, self.profiler,
                                       record_query, set_b[0])
                find_c = FindC(oracle, self.checker, self.model,
                               self.profiler, record_query, set_b[0],
                               generator=self.discriminating_generator,
                               task=self.task, assignment_map=self.assignment_map)
                find_c.fallbacks = tuple(fallback_sels)
                c_id = None
                try:
                    scope = set(find_scope.run(
                        e=query, R=set(), Y=all_variables,
                        ask_query=False,
                        remaining_bias=remaining_bias,
                    ))
                    if scope:
                        c_id = find_c.run(
                            e=query, scope=scope,
                            remaining_bias=remaining_bias,
                            learned_kb=learned_kb,
                        )
                except QueryBudgetExhausted:
                    convergence_reason = 'max_queries'
                    logging.info('Reached max queries limit inside FindScope/FindC: %d', max_queries)
                    break

                # Adds scope-derived constraint to knowledge base or falls back to tested constraint
                if scope:
                    if c_id is not None:
                        if c_id not in learned_kb:
                            self.profiler.increment('quacq_learned_additions')  # diagnostic counter
                            learned_kb.append(c_id)
                        remaining_bias.pop(c_id, None)
                        logging.debug('FindScope/FindC added constraint: %s', c_id)
                    else:
                        logging.warning('FindC returned no constraint for scope %s', scope)
                        if self.collapse_fallback:
                            # Collapse: the violated constraint is not in what remains of the bias.
                            # Remove nothing; QuAcq would stop here (snapshot), we continue with ¬e⁻.
                            # FindC's depth limit is not a collapse, but it too needs ¬e⁻: without
                            # it the same query could come back forever.
                            collapsed = not find_c.depth_limit_hit
                            if collapsed and first_collapse is None:
                                first_collapse = (list(learned_kb), n_queries)
                            n2i = self.model.name_to_id
                            negated = ({f: v for f, v in query.items() if f in scope}
                                       if self.fallback_on_scope else dict(query))
                            fallback_sels.append(add_guarded_clause(
                                self.checker, [-n2i[f] if v else n2i[f] for f, v in negated.items()]))
                            fallback_configs.append(negated)
                            if collapsed:
                                self.profiler.increment('quacq_collapse_fallbacks')  # diagnostic
                            continue
                        # Liveness (oracle mode only): FindC could not isolate a bias constraint for
                        # the localized scope, so drop tested_c_id to force progress — else
                        # generate_from_sat re-proposes the identical query forever (max_queries spin
                        # → KB=0). This is a liveness BAND-AID, not a correctness fix: FindScope can
                        # mislocalize a multi-violation query, so the dropped candidate may be a TRUE,
                        # bias-representable constraint → a recall trade-off (the proper fix is
                        # FindScope multi-violation localization). Scoped to oracle mode; example_only
                        # never hits this (finite pool), but example_first's SAT fallback (generate())
                        # shares the same spin and is NOT covered here — a separate, pre-existing issue.
                        if mode == 'oracle' and tested_c_id is not None:
                            self.profiler.increment('quacq_bandaid_drops')  # diagnostic counter
                            logging.warning('QuAcq band-aid drops tested constraint %s', tested_c_id)
                            bandaid_dropped.append(tested_c_id)
                            remaining_bias.pop(tested_c_id, None)
                else:
                    logging.warning('FindScope returned empty scope for negative example')
                    if mode == 'oracle' and tested_c_id:
                        if tested_c_id not in learned_kb:
                            self.profiler.increment('quacq_empty_scope_appends')  # diagnostic counter
                            learned_kb.append(tested_c_id)
                        remaining_bias.pop(tested_c_id, None)

        if not remaining_bias:
            convergence_reason = 'empty_bias'
            logging.info('Bias exhausted - converged')

        if isinstance(oracle, _CappedOracle) and not (
                oracle.n_answers == n_queries == len(query_history) <= max_queries):
            raise RuntimeError(f'QuAcq counted {n_queries} queries and recorded {len(query_history)}, '
                               f'but the oracle gave {oracle.n_answers} answers (cap {max_queries})')

        reduce = Reduce(self.checker, self.profiler)
        redundant, kb = reduce.reduce(
            set_b_prime=learned_kb,
            set_neg_tv=[],
            set_bg=set_b,
            negation_map=negation_map
        )

        self.result = QuAcqResult(
            kb_assumption_ids=kb,
            n_queries=n_queries,
            convergence_reason=convergence_reason,
            bandaid_dropped_ids=bandaid_dropped,
            first_collapse_learned_ids=None if first_collapse is None else first_collapse[0],
            first_collapse_n_queries=None if first_collapse is None else first_collapse[1],
            fallback_configs=fallback_configs,
            learned_before_reduce_ids=list(learned_kb),
            remaining_ids=list(remaining_bias),
            query_history=query_history
        )

        logging.info('QuAcq finished: KB=%d, queries=%d, reason=%s',
                     len(kb), n_queries, convergence_reason)
        return self.result

    def _validate_mode(self, mode: str) -> None:
        """Validate mode and required dependencies."""
        valid_modes = ('oracle', 'example_only', 'example_first')
        if mode not in valid_modes:
            raise ValueError(f"Unknown mode '{mode}'. Use one of: {valid_modes}")
        if self.query_provider is None:
            raise ValueError("query_provider is required (use for_oracle() or for_examples())")
        if mode == 'oracle' and self.discriminating_generator is None:
            raise ValueError("Oracle mode requires discriminating_generator (use for_oracle())")
        if mode == 'example_first' and self.discriminating_generator is None:
            raise ValueError("example_first mode requires discriminating_generator")
