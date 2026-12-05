# Phase 2 report: root-consistency gate (P2)

Date 2026-12-05. Branch `feat/sosym-r2`, parent `cbda860` (Phase 1).

## Outcome
A delivered theory that is UNSAT together with the root axiom is flagged unusable. It
gets no tier metrics and no equivalence verdict, it is left out of every quality mean,
and it is counted. Over the 252 stored R1 folds the gate flags exactly the 8 diagnostic
folds. Every new fold records `consistent_with_root`, and the flag survives the partial,
the merge and a resume.

## What changed
- New `conacq/eval/theory_consistency.py`:
  - `consistent_with_root(kb, ne, bg, root_var=1)`: one glucose4 call on
    kb ∪ ne ∪ bg ∪ {[root]}.
  - `unusable_evaluation(commit)`: the evaluation block of an unusable fold,
    `{usable: false, unusable_reason: "inconsistent_with_root", scorer_commit}`.
  - `is_usable(fold)`: a fold never gated counts as usable.
- `conacq/eval/cross_validation.py`
  - `CrossValidationFoldResult.consistent_with_root: Optional[bool] = None`. It is
    serialised only when set, so an older fold re-serialises unchanged.
  - `_compute_fold` builds the delivered theory once and gives the same list to the gate
    and to `AccuracyCalculator`. The gate runs right after learning, for every algorithm
    that goes through `_compute_fold` (ConGen, ConMin and QuAcq alike).
- `conacq/eval/cv_partials.py`: `fold_result_from_dict` reads the flag with `.get`, so a
  partial written before this change still loads. `PARTIAL_SCHEMA` stays `/1`.
- `apps/run_compare.py`, config mode:
  - The gate runs before `compare_entry` and `exact_equivalence` on every fold and on
    `intersected_kb`.
  - `theory_is_usable` re-derives the delivered theory from the fold: bias clauses of
    `kb_constraints`, `ne_clauses`, `fallback_clauses` where the fold has them (none
    before the FindC port), and `bg_clauses`. If the fold recorded a flag at learning
    time and the re-check disagrees, it raises instead of scoring.
  - `compute_summary` skips unusable folds in the tier means and the exact-equivalence
    count, and writes `summary.n_unusable`.
  - The summary log loop now selects tier blocks by type. It crashed on the new integer
    `n_unusable`.
  - `compare_kb` (CLI path) is not touched, as the plan says.
- Paper-table generator (`apps/sosym_r1/paper_tables/`) and the independent checker
  (`check_paper_tables.py` + `audit_tables/reread.py`), each with its own one-line
  `usable` predicate, because the checker must not share code with the generator:
  - Quality means drop unusable folds: accuracy, the tier F1s, semantic P and R,
    `kb_size` and `statistic` (|KB| and |B'|).
  - Cost means keep all folds: runtime, checks and queries.
  - Every quality cell of a unit with unusable folds carries " (n UNSAT)". A unit where
    every fold is unusable prints `-- (3 UNSAT)`. This applies to `tab_accuracy_all`,
    `tab_comparison_strategies` (all five columns), `tab_kb_size` (both columns),
    `tab_iterative_accuracy` (both columns), and the F1 of `tab_iterative_semantic`.

## Evidence
- Tests (new `tests/test_theory_consistency_gate.py`):
  1. `test_root_negating_theory_is_inconsistent`: [-1] gives False; a toy KB gives
     True; an NE clause that forces ¬root gives False, and True under another root.
  2. `test_unusable_fold_is_not_scored`: config mode on a two-fold file (R1 REAL-FM-7
     2cov fold 0, unusable, plus rs_1n fold 0). Fold 0 has no tier metrics; every
     summary P/R/F1 mean equals fold 1's value; `n_unusable` = 1; exact-equivalence
     scored = 1.
  3. `test_r1_unusable_folds_match_diagnostic`: over all 252 R1 folds (28 congen and 56
     interactive files) the flagged set equals the 8 SoSyM-R1 rows with
     `consistent_with_root = 0` in `7a827e6:data/results_conmin_r1/consistency_check.csv`:
     REAL-FM-7 2cov folds 0-2, busybox-1.18.0 2cov folds 0-2, arcade-game 2cov fold 0,
     REAL-FM-4 2cov fold 0. No interactive fold is flagged.
  4. `test_new_congen_run_records_consistency`: a real `run_cv` of REAL-FM-7 2cov fold 0
     records False in the partial, after `load_partials`, and in the merged CV file
     written by a second window that restores fold 0 from its partial.
- Fails when not wired: removing the `consistent_with_root` read-back from
  `fold_result_from_dict` fails test 4 (`assert None is False`) and two existing tests
  in `test_cv_fold_partials.py` (merge divergence and partial round-trip). Test 2 fails
  on the parent by construction (the parent scores fold 0).
- Submitted tables unchanged: `check_paper_tables` on the default tree gives 1041 cells
  checked, 0 mismatched; `make_paper_tables` regenerates all 11 fragments
  byte-identical to `data/results_sosym_r1/tables/paper/`. The submitted tree has no
  gated fold, so neither side can see a difference there.

## Suite
`PYTHONPATH=. uv run --no-sync pytest tests/`: 12 failed, 762 passed, 1 skipped.
The red set (failures and skips by test id) is identical to the baseline measured at
`1012b59`. The 4 extra passes over Phase 1's 758 are the new file.

Code commit: `408b04a`.

## Decisions taken inside the plan's latitude
- The solver is `pysat` glucose4 directly, not an `explanation.api` checker. The
  sibling modules in `conacq/eval` (`semantic_equivalence`, `accuracy`) and the
  feat/conmin-r1 reference do the same, so the check is the reference's check.
- |B'| (`n_mss`) is left out together with |KB|. `statistic()` serves both columns of
  `tab_kb_size`, and printing a |B'| mean over 3 folds beside a |KB| mean over 2 in one
  cell would mix populations.
- The annotation is on every quality cell of an affected unit, as the phase says ("each
  cell carries the count"). How the manuscript sets it (per cell or per row) is a
  Cowork decision for the table work.

## Not changed (noted)
- The run-level `mean_accuracy` / `fold_accuracies` that `run_cv` writes still include
  an unusable fold. The only reader is the legacy `apps/extract_results.py`; the paper
  tables average per-fold `accuracy` through the gated readers.
- `significance_tests.py` and `check_paper_numbers.py` read the tree through their own
  code. Whether they need the gate is a Phase 3 finding: an unusable fold has no tier
  metrics, so tier-based readers skip it, but a fold-level read would not.

## Note for Phase 4
QuAcq's `fallback_clauses` are part of the delivered theory. When the port adds them to
the run result, they must go into `delivered` in `_compute_fold`, so the gate and the
accuracy keep seeing one theory. `run_compare` already reads `fallback_clauses` from the
fold.
