"""
Standalone SAT utility functions for QuAcq algorithm.

Pure functions extracted from QuAcqTask — shared by FindScope, FindC,
DiscriminatingGenerator, and QuAcq.learn().
"""

from explanation.api import config_to_assignment_assumptions
from profiling import count_calls, get_global_profiler


@count_calls('prune_calls')
def prune_rejecting(
        checker,
        assignment_map,
        remaining_bias: dict,
        assignment: dict,
        root_assumption: int,
        profiler=None,
        include_bg: bool = True
) -> list:
    """Remove constraints from remaining_bias that reject the given assignment.

    ``include_bg=True`` (default — COMPLETE-assignment callers, e.g. the main loop): a constraint
    is pruned if root(BG) + assignment + constraint is UNSAT. Sound because a complete positive
    assignment already satisfies BG, so BG cannot flip the verdict.

    ``include_bg=False`` (PARTIAL-assignment callers, e.g. FindScope): drop root, so a constraint
    is pruned ONLY when the partial assignment fully assigns and falsifies one of its clauses
    (``assignment + constraint`` UNSAT without BG ⟺ some clause of the constraint has all literals
    fixed-false by the partial). This is the paper's fully-assigned-clause rule; with BG the check
    is extension-SAT and wrongly condemns FM-entailed candidates whose scope the partial does not
    fully assign (the same defect class as the is_valid fix, at a second call site).

    Stateless: the assignment→assumption map is passed in (from the prepared task),
    not read from a live model.

    Returns list of pruned constraint assumption IDs.
    Mutates remaining_bias in-place.
    """
    if profiler is None:
        profiler = get_global_profiler()
    config_assumptions = config_to_assignment_assumptions(assignment, assignment_map)
    base = ([root_assumption] if include_bg else []) + config_assumptions
    pruned = []
    for c_id in list(remaining_bias):
        profiler.increment('prune_is_consistent_calls')
        if not checker.is_consistent(base + [c_id]):
            pruned.append(c_id)
    for c_id in pruned:
        remaining_bias.pop(c_id, None)
    if pruned:  # diagnostic counters: constraints pruned, split by call site (sound vs paper-faithful)
        profiler.increment('quacq_prune_complete_pruned' if include_bg else 'quacq_prune_partial_pruned',
                           len(pruned))
    return pruned


def add_guarded_clause(checker, clause) -> int:
    """Add ``sel → clause`` to the checker under a fresh selector ``sel`` and return it.

    The selector is used like a learned constraint's assumption id: passed in ``set_c`` it
    enforces ``clause``; left out it is free (``find_model`` only pins the task's own
    assumptions), so it never constrains a call that does not ask for it. The checker protocol
    has no clause-addition method, so this extends the PySAT backends' ``set_kb`` (rebuilt by the
    non-incremental backend on every call, and by ``copy``) and the incremental backend's live
    solver. Raises if the backend exposes neither.
    """
    if not hasattr(checker, 'set_kb'):
        raise TypeError(f'{type(checker).__name__} cannot take guarded clauses')
    top = getattr(checker, '_guarded_top_var', None)
    if top is None:
        top = max([abs(lit) for cl in checker.set_kb for lit in cl] +
                  [abs(a) for a in getattr(checker, 'assumptions', ())] + [0])
    sel = top + 1
    checker._guarded_top_var = sel
    guarded = [-sel] + [int(lit) for lit in clause]
    checker.set_kb = list(checker.set_kb) + [guarded]
    if getattr(checker, 'solver', None) is not None:
        checker.solver.add_clause(guarded)
    return sel
