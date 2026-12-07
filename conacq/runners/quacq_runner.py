"""
Run QuAcq (interactive) learning and collect performance metrics.

Supports three modes:
- Oracle mode ('automated'/'interactive'): via QuAcqModel + QuAcq.learn(mode='oracle')
- Example mode ('example_only'/'example_first'): via QuAcqModel + QuAcq.learn(mode=...)

Builds model once in __init__(), re-prepares per run() for fresh task.
"""

import logging
import random
import time
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import List, Dict, Optional, Tuple

from conacq.example_generators import QueryProvider
from explanation.api import build_checker, SolverBackend
from pysat.solvers import Solver
from profiling import NullProfiler, profiler_session, ProfilerPreset
from .base_runner import BaseRunResult, BaseRunner, start_memory_trace, stop_memory_trace
from .metrics import QUACQ_METRICS, collect
from ..algorithms import QuAcq
from ..algorithms.acqmss.reduce import Reduce
from ..algorithms.quacq.discriminating_generator import DiscriminatingGenerator
from ..algorithms.quacq.findc import FindC
from ..algorithms.quacq.task_preparation import QuAcqTaskInput
from ..oracle.ground_truth import GroundTruthData

# The four QuAcq switches, in the order of the variant tuples below.
_SWITCHES = ((FindC, 'faithful'), (FindC, 'construct_aware'),
             (QuAcq, 'collapse_fallback'), (QuAcq, 'fallback_on_scope'))
# Named variants as (faithful, construct_aware, collapse_fallback, fallback_on_scope);
# the same table as feat/conmin-r1 apps/conmin_r1/quacq_fixed_learn.py.
QUACQ_VARIANTS: Dict[str, Tuple[bool, bool, bool, bool]] = {
    'submitted': (False, False, False, False),
    'v1': (True, False, False, False),
    'v2': (True, True, True, False),
    'v2y': (True, True, True, True),
}
# The variants a run may request. v1 is named for reading back, not offered for runs.
SELECTABLE_VARIANTS = ('submitted', 'v2', 'v2y')


def effective_quacq_variant() -> str:
    """Name of the variant the four class switches currently select.

    A combination outside ``QUACQ_VARIANTS`` (a test toggling one switch) is named by its
    bits, so a fold can never be recorded under a variant it did not run."""
    state = tuple(bool(getattr(cls, name)) for cls, name in _SWITCHES)
    for variant, bits in QUACQ_VARIANTS.items():
        if bits == state:
            return variant
    return 'custom:' + ''.join('T' if b else 'F' for b in state)


@dataclass
class QuAcqRunResult(BaseRunResult):
    """
    Result of running QuAcq (interactive) learning with metrics.

    Inherits 9 shared fields from BaseRunResult.
    Adds: n_queries, convergence_reason, query_history.
    """
    n_queries: int = 0
    convergence_reason: str = ''

    # Diagnostic counters for the paper's fairness disclosure (band-aid drops, FindC-unconfirmed
    # declines, empty-scope appends, prune split by call-site). Plain dict, NOT in QUACQ_METRICS:
    # adding them to the CV aggregate would break the frozen on-disk ConGen schema test against
    # un-regenerable recorded data. Surfaced in the per-row CSV; not serialized in to_dict.
    diagnostics: Dict[str, int] = field(default_factory=dict)
    # Names of the bias constraints removed by QuAcq's liveness band-aid (oracle mode).
    bandaid_dropped: List[str] = field(default_factory=list)
    # Collapse handling (QuAcq.collapse_fallback): names learned at the FIRST collapse (QuAcq
    # stops there; Reduce applied) and its query count — None if no collapse; the ¬e⁻ fallback
    # clauses (feature variables) added at the collapses; learned-before-Reduce and remaining bias.
    first_collapse_kb: Optional[List[str]] = None
    first_collapse_n_queries: Optional[int] = None
    fallback_clauses: List[List[int]] = field(default_factory=list)
    learned_before_reduce: List[str] = field(default_factory=list)
    remaining_bias: List[str] = field(default_factory=list)
    # Variant the run actually used, read back from the four switches while it ran.
    quacq_variant: Optional[str] = None

    # The extended profiler metrics live in the inherited ``metrics`` RunMetrics
    # bundle (built via ``collect(profiler, QUACQ_METRICS)``), not hand-listed here.

    # Query history: (config, answer, source) tuples for progressive pipeline
    query_history: List[Tuple[Dict[str, bool], bool, str]] = field(default_factory=list)

    def to_dict(self) -> dict:
        """Convert to dictionary for JSON serialization."""
        d = self._base_to_dict()
        d['n_queries'] = self.n_queries
        d['convergence_reason'] = self.convergence_reason
        d['query_history'] = [
            {'config': config, 'answer': answer, 'source': source}
            for config, answer, source in self.query_history
        ]
        return d


def _learn_params_from_task(task) -> dict:
    """Extract flat learn() params from QuAcqTask."""
    return dict(
        set_c=task.set_c,
        set_b=task.set_b,
        negation_map=task.negation_map,
    )


class QuAcqRunner(BaseRunner):
    """
    Run QuAcq (interactive) learning and collect performance metrics.

    Uses QuAcqModel + QuAcq with assumption-based constraint IDs.
    File-path-based constructor, dual-mode run():
    - Oracle mode: run(mode='automated') or run(mode='interactive')
    - Example mode: run(pos, neg, mode='example_only') or run(pos, neg, mode='example_first')
    """

    ORACLE_MODES = ('automated', 'interactive')
    EXAMPLE_MODES = ('example_only', 'example_first')

    def __init__(
            self,
            bias_path: str,
            fm_path: str,
            solver_name: str = 'glucose4',
            max_queries: int = 1000,
            query_mode: str = 'example_only',
            use_incremental: bool = True,
            timeout_s: Optional[float] = None,
            quacq_variant: Optional[str] = None
    ):
        """
        Initialize runner with file paths. Builds model once (expensive negation here).

        Args:
            bias_path: Path to bias file (.json)
            fm_path: Path to feature model (.uvl)
            solver_name: SAT solver name
            max_queries: Maximum membership queries per run
            query_mode: Default query mode for example-based learning
            use_incremental: Use incremental solver mode for Oracle
            timeout_s: Optional per-run wall-clock guard (seconds), applied in every mode.
                An OPERATIONAL safety net, not a stopping rule: it is checked between outer
                iterations, so an in-flight FindScope/FindC overruns it, and it depends on
                machine load, which makes it irreproducible. ``max_queries`` is the
                scientific bound and must be the one that fires. When this guard fires it
                is recorded as convergence_reason='timeout', which is distinct from
                'max_queries' precisely so a run stopped by the clock can never be mistaken
                for a run stopped by the budget. ``None`` (default) disables it.
            quacq_variant: One of ``SELECTABLE_VARIANTS``, applied to the four QuAcq class
                switches for the duration of each ``run()`` and restored afterwards, also
                on an exception. ``None`` (default) leaves the switches as they are, which
                with the class defaults is ``submitted``. The switches are process-global
                class attributes, so two runners must not run concurrently in one process.
        """
        if quacq_variant is not None and quacq_variant not in SELECTABLE_VARIANTS:
            raise ValueError(f"quacq_variant must be one of {SELECTABLE_VARIANTS} or None, "
                             f"got {quacq_variant!r}")
        super().__init__(bias_path, fm_path, solver_name, use_incremental=use_incremental)

        # Build model once (expensive negation computed here, not per run)
        from conacq.algorithms.quacq.quacq_model_builder import QuAcqModelBuilder
        self.model = (QuAcqModelBuilder
                      .from_bias(bias_path)
                      .with_oracle_data(self.oracle.oracle_data)
                      .build())
        self.max_queries = max_queries
        self.query_mode = query_mode
        self.timeout_s = timeout_s
        self.quacq_variant = quacq_variant

    @property
    def feature_ids(self) -> Dict[str, int]:
        """Feature name -> SAT variable ID mapping from bias (a plain dict — see ADR-0007)."""
        return self.model.name_to_id

    def run(
            self,
            positive_examples: Optional[List[Dict[str, bool]]] = None,
            negative_examples: Optional[List[Dict[str, bool]]] = None,
            mode: Optional[str] = None,
            shuffle_seed: Optional[int] = None
    ) -> QuAcqRunResult:
        """Run QuAcq under ``self.quacq_variant`` (see ``_run`` for the arguments).

        A named variant is set on the class switches before the run and the previous
        values are put back in ``finally``; ``None`` touches nothing."""
        if self.quacq_variant is None:
            return self._run(positive_examples, negative_examples, mode, shuffle_seed)
        saved = [getattr(cls, name) for cls, name in _SWITCHES]
        try:
            for (cls, name), value in zip(_SWITCHES, QUACQ_VARIANTS[self.quacq_variant]):
                setattr(cls, name, value)
            return self._run(positive_examples, negative_examples, mode, shuffle_seed)
        finally:
            for (cls, name), value in zip(_SWITCHES, saved):
                setattr(cls, name, value)

    def _run(
            self,
            positive_examples: Optional[List[Dict[str, bool]]] = None,
            negative_examples: Optional[List[Dict[str, bool]]] = None,
            mode: Optional[str] = None,
            shuffle_seed: Optional[int] = None
    ) -> QuAcqRunResult:
        """
        Run QuAcq learning and collect metrics.

        Mode dispatch:
        - 'automated'/'interactive' -> oracle path
        - 'example_only'/'example_first' -> example path

        Args:
            positive_examples: List of E+ (required for example modes)
            negative_examples: List of E- (required for example modes)
            mode: Learning mode. Defaults to self.query_mode for example modes.
            shuffle_seed: If provided, shuffle bias keys with this seed

        Returns:
            QuAcqRunResult with KB and performance metrics
        """
        # Default mode: use query_mode (for CV backward compat)
        if mode is None:
            mode = self.query_mode

        is_oracle_mode = mode in self.ORACLE_MODES
        is_example_mode = mode in self.EXAMPLE_MODES

        if not is_oracle_mode and not is_example_mode:
            raise ValueError(
                f"Unknown mode '{mode}'. Use one of: "
                f"{self.ORACLE_MODES + self.EXAMPLE_MODES}"
            )

        if is_example_mode and (positive_examples is None or negative_examples is None):
            raise ValueError(
                f"Mode '{mode}' requires positive_examples and negative_examples"
            )

        variant = effective_quacq_variant()
        logging.debug('>>> QuAcqRunner.run(mode=%s, variant=%s)', mode, variant)

        # Create profiler to collect metrics
        with profiler_session(ProfilerPreset.BENCHMARK) as profiler:
            # Start memory tracking
            memory_traced = start_memory_trace()
            with profiler.timer("quacq_total_time"):
                checker = None
                try:
                    # Re-prepare model for this run (fresh task, reuses negation).
                    # Pure prepare_task consumes the frozen snapshot (ADR-0009) and
                    # returns a new PreparedTask; the model stores nothing.
                    prepared = self.model.prepare_task(
                        QuAcqTaskInput(self.oracle.oracle_data))
                    task = prepared.task

                    # Task is frozen: shuffle a copy and rebind, never mutate in place.
                    if shuffle_seed is not None:
                        shuffled_set_c = list(task.set_c)
                        random.Random(shuffle_seed).shuffle(shuffled_set_c)
                        task = replace(task, set_c=shuffled_set_c)
                        logging.debug('Shuffled bias (set_c) with seed=%d', shuffle_seed)

                    # Build the checker from the running task. Solver mode is the
                    # runner's, passed straight through (no via-model round-trip).
                    checker = build_checker(
                        task,
                        SolverBackend.from_flags(use_incremental=self.use_incremental),
                        self.solver_name, profiler
                    )

                    # Extract flat params from task
                    task_data = _learn_params_from_task(task)

                    if is_oracle_mode:
                        result = self._run_oracle_mode(
                            checker, task, prepared.assignment_map, task_data, profiler, mode)
                    else:
                        result = self._run_example_mode(
                            checker, task, prepared.assignment_map, task_data, profiler,
                            positive_examples, negative_examples,
                            mode, shuffle_seed)

                finally:
                    memory_peak_mb = stop_memory_trace(memory_traced)

                    # Cleanup checker
                    if checker is not None:
                        checker.cleanup()

            # Collect metrics declaratively from the profiler + memory (tracemalloc).
            run_metrics = collect(profiler, QUACQ_METRICS, extra={
                'memory_peak_mb': memory_peak_mb,
            })
            runtime_ms = run_metrics.values['runtime_ms']
            consistency_checks = run_metrics.values['consistency_checks']

            profiler_snapshot = profiler.to_dict()

            first_collapse_kb_ids = self._reduce_first_collapse(
                task, result.first_collapse_learned_ids)

            # Diagnostic counters (cheap; read straight off the profiler, no extra SAT calls).
            diagnostics = {k: profiler.get_metric(k, 0) for k in (
                'quacq_bandaid_drops', 'quacq_findc_unconfirmed', 'quacq_findc_pick_any',
                'quacq_findc_no_candidate', 'quacq_findc_no_candidate_superset',
                'quacq_learned_additions', 'quacq_findc_collapse', 'quacq_findc_no_rejecting',
                'quacq_collapse_fallbacks', 'quacq_findc_unresolved', 'quacq_findc_inner_learned',
                'quacq_findc_inner_collapse',
                'quacq_empty_scope_appends',
                'quacq_prune_partial_pruned', 'quacq_prune_complete_pruned')}
            if FindC.construct_aware:     # the submitted runs' record keeps its keys
                for k in ('quacq_findc_depth_limit', 'quacq_findc_max_depth'):
                    diagnostics[k] = profiler.get_metric(k, 0)
                diagnostics['quacq_learned_not_entailed'] = self._count_not_entailed(
                    task, result.learned_before_reduce_ids)
                logging.info('QuAcq %s: collapses=%d, depth-limit hits=%d, max nesting depth=%d, '
                             'learned constraints not entailed by the target=%d', variant,
                             *(diagnostics[k] for k in (
                                 'quacq_findc_collapse', 'quacq_findc_depth_limit',
                                 'quacq_findc_max_depth', 'quacq_learned_not_entailed')))

            # Resolve KB names and clauses, get BG clauses
            kb_names, kb_clauses = self.model.resolve_kb(prepared.describe, result.kb_assumption_ids)
            bg_clauses = self.oracle.oracle_data.get_root_clauses()

            run_result = QuAcqRunResult(
                kb_constraints=kb_names,
                kb_clauses=kb_clauses,
                bg_clauses=bg_clauses,
                n_bias=len(self.model.constraint_map),
                n_kb=len(result.kb_assumption_ids),
                n_queries=result.n_queries,
                convergence_reason=result.convergence_reason,
                runtime_ms=runtime_ms,
                consistency_checks=consistency_checks,
                memory_peak_mb=memory_peak_mb,
                metrics=run_metrics,
                profiler_data=profiler_snapshot,
                query_history=result.query_history,
                diagnostics=diagnostics,
                bandaid_dropped=[prepared.describe.get_description(i)
                                 for i in result.bandaid_dropped_ids],
                first_collapse_kb=(None if first_collapse_kb_ids is None else
                                   [prepared.describe.get_description(i)
                                    for i in first_collapse_kb_ids]),
                first_collapse_n_queries=result.first_collapse_n_queries,
                fallback_clauses=[[-self.model.name_to_id[f] if v else self.model.name_to_id[f]
                                   for f, v in sorted(cfg.items())]
                                  for cfg in result.fallback_configs],
                learned_before_reduce=[prepared.describe.get_description(i)
                                       for i in result.learned_before_reduce_ids],
                remaining_bias=[prepared.describe.get_description(i)
                                for i in result.remaining_ids],
                quacq_variant=variant,
            )

            logging.debug('<<< QuAcqRunner: KB=%d, queries=%d, runtime=%.2fms',
                          len(result.kb_assumption_ids), result.n_queries, runtime_ms)

        return run_result

    def _reduce_first_collapse(self, task, learned_ids: Optional[List[int]]
                               ) -> Optional[List[int]]:
        """Reduce the KB as it stood at the first collapse; None if the run had none.

        Bookkeeping about the run, not part of it: called after the run's timer, memory
        trace and metrics are closed, with its own checker and a NullProfiler, so no cost
        the run reports includes it. The checker has none of the run's fallback clauses,
        which Reduce never enables.
        """
        if learned_ids is None:
            return None
        checker = build_checker(
            task, SolverBackend.from_flags(use_incremental=self.use_incremental),
            self.solver_name, NullProfiler())
        try:
            _, kb_ids = Reduce(checker, NullProfiler()).reduce(
                set_b_prime=learned_ids, set_neg_tv=[],
                set_bg=task.set_b, negation_map=task.negation_map)
            return kb_ids
        finally:
            checker.cleanup()

    def _count_not_entailed(self, task, learned_ids: List[int]) -> int:
        """How many learned constraints (before Reduce) the target feature model does not entail.

        Bookkeeping about the run, like ``_reduce_first_collapse``: not part of its cost. Not
        necessarily a failure of the run: when a target clause is in no bias constraint that
        the target supports, FindC can learn a constraint that only resembles it.
        """
        with Solver(name='glucose4',
                    bootstrap_with=GroundTruthData.from_uvl(Path(self.fm_path)).clauses) as target:
            return sum(any(target.solve(assumptions=[-lit for lit in clause])
                           for clause in task.constraint_clauses[c_id])
                       for c_id in learned_ids)

    def _deadline(self) -> Optional[float]:
        """Wall-clock guard expiry, or None when disabled.

        Computed at the call boundary so model build and checker setup — already done in
        __init__/run — are not charged against the learning budget. The guard exists so a
        pathological fold cannot hold a sweep window open indefinitely; it is not a
        stopping rule and nothing reported may depend on it.
        """
        return (time.monotonic() + self.timeout_s
                if self.timeout_s is not None else None)

    def _run_oracle_mode(self, checker, task, assignment_map, task_data, profiler, mode):
        """Run oracle-based learning via QuAcq.learn(mode='oracle')."""
        if mode == 'interactive':
            from conacq.oracle import UserPromptOracle
            # learn_oracle = UserPromptOracle(list(task.feature_ids.keys()))
            learn_oracle = UserPromptOracle(list(self.model.name_to_id.keys()))
        else:
            learn_oracle = self.oracle

        query_provider = QueryProvider(checker=checker,
                                       model=self.model,
                                       assignment_map=assignment_map,
                                       profiler_instance=profiler)
        discrim_gen = DiscriminatingGenerator(
            checker=checker,
            model=self.model,
            profiler=profiler,
            root_assumption=task.set_b[0],
            task=task)

        quacq = QuAcq.for_oracle(checker, learn_oracle, query_provider, discrim_gen,
                                 model=self.model, profiler=profiler,
                                 task=task, assignment_map=assignment_map)

        return quacq.learn(
            **task_data, mode='oracle',
            max_queries=self.max_queries, deadline=self._deadline())

    def _run_example_mode(self, checker, task, assignment_map, task_data, profiler,
                          positive_examples, negative_examples,
                          mode, shuffle_seed):
        """Run example-based learning via QuAcq.learn(mode=...)."""
        mixed_examples = list(positive_examples) + list(negative_examples)
        query_provider = QueryProvider(
            pool=mixed_examples,
            seed=shuffle_seed,
            checker=checker,
            model=self.model,
            assignment_map=assignment_map,
            profiler_instance=profiler)

        # example_first needs discrim_gen; so does QuAcq's faithful FindC (it discriminates the
        # candidates of a scope by partial queries, as FindScope already does in example_only).
        discrim_gen = None
        if mode == 'example_first' or FindC.faithful:
            discrim_gen = DiscriminatingGenerator(
                checker=checker,
                model=self.model,
                profiler=profiler,
                root_assumption=task.set_b[0],
                task=task)

        quacq = QuAcq(
            checker=checker,
            oracle=self.oracle,
            model=self.model,
            query_provider=query_provider,
            discriminating_generator=discrim_gen,
            profiler_instance=profiler,
            task=task, assignment_map=assignment_map)

        return quacq.learn(
            **task_data, mode=mode,
            max_queries=self.max_queries, deadline=self._deadline())
