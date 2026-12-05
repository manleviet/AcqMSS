---
phase: 2
title: "Phase 2: Consistency gate (P2)"
status: done
priority: P1
effort: "4h"
dependencies: []
---

# Phase 2: Consistency gate (P2)

## Goal
Every delivered theory is checked against the root axiom. An inconsistent theory is flagged unusable and counted. It never enters a score or a mean, and the unusable count is reported per KB and strategy. The gate works both on saved Round 1 theories (by re-scoring, Phase 3) and in every new run.

## Definition (confirmed in validation, 2026-12-05)
- Unusable ⇔ `SAT(KB clauses ∪ NE clauses ∪ bg_clauses ∪ {[root]})` is UNSAT, checked with glucose4.
- This is the `consistent_with_root` column of `feat/conmin-r1:apps/conmin_r1/consistency_check.py`.
- For ConGen the delivered theory includes its NE constraints. **Confirmed in validation, 2026-12-05.**
  - `statistics.n_kb` counts bias constraints only. `performance.n_kb` includes NE: uClibc fold 0 has 1,131 and 1,132. <!-- Red team #13 -->
  - The gate reads `ne_clauses` explicitly and never infers NE from `n_kb`.
  - For QuAcq v2/v2y, the `fallback_clauses` are part of the delivered theory and are included too. <!-- Red team #11 -->
- Expected on SoSyM R1 (`consistency_check.csv`, paper = SoSyM-R1, 252 rows):
  - **8 UNSAT**, all congen 2cov, all with n_train_pos = 0;
  - by KB: REAL-FM-7 ×3, busybox-1.18.0 ×3, arcade-game ×1, REAL-FM-4 ×1;
  - 0 interactive.
  - Without NE the count would be 6.
- The handoff's "13 of 828" spans both papers: 8 SoSyM-R1 plus 5 AAAI-27 ConMin "A". Only the 8 are in scope here.

## Files to Create / Modify
- Create `conacq/eval/theory_consistency.py`. It holds `consistent_with_root(kb_clauses, ne_clauses, bg_clauses, root_var=1) -> bool`, using an `explanation.api` solver, one call per theory.
- `apps/run_compare.py`, **config mode** (the path Phase 3 uses): <!-- Red team #1 -->
  - in the fold loop of `compare_model_unified` (l.176-235), check before `compare_entry` and `exact_equivalence`. An inconsistent fold is written as `evaluation = {"usable": false, "unusable_reason": "inconsistent_with_root", "scorer_commit": ...}` with no tier metrics.
  - `intersected_kb` (l.211-214) gets the same check.
  - `compute_summary` (l.124-149) skips unusable folds and writes `n_unusable`.
  - `compare_kb` (l.271) is the standalone CLI path, which refuses CV files (l.295-300). It is not touched.
- **New runs:** the flag must survive serialisation and resume. <!-- Red team #4 -->
  - Add `consistent_with_root: Optional[bool] = None` to `CrossValidationFoldResult` (`conacq/eval/cross_validation.py:28-66`) and its `to_dict` (l.68-97).
  - Read it back in `conacq/eval/cv_partials.py` `fold_result_from_dict` (l.85-125), with `.get`, so partials written before this change still load. `PARTIAL_SCHEMA` stays `/1`.
  - Compute it in the fold builder right after learning ("after Stage 1"), for ConGen and QuAcq alike.
- **Means (decided in validation, 2026-12-05):** unusable folds are left out of every **quality** mean: accuracy, the three semantic tiers and |KB|. Runtime and check counts keep every fold, because that cost was spent. Each cell carries the count.
  - The accuracy readers are included: `read_results.py:73-74` `accuracy()`, `fragments_congen.py:181-186`, `fragments_comparison.py:116`. <!-- Red team #13 --> A cell where every fold is unusable prints "— (3 UNSAT)".
  - Readers: `apps/sosym_r1/paper_tables/read_results.py` (`tier_f1` l.76, `semantic` l.81, `kb_size` l.103).
  - The independent gate `apps/sosym_r1/check_paper_tables.py` mirrors the same rule.

## Tests that can fail (new)
1. `test_root_negating_theory_is_inconsistent`: KB with clause [-1] gives False; a consistent toy KB gives True; an NE that forces ¬root gives False.
2. `test_unusable_fold_is_not_scored`: `run_compare` in **config mode** on a two-fold CV file where fold 0 is inconsistent.
   - Fold 0 has no tier metrics.
   - The summary means equal fold 1's values, and `n_unusable` = 1.
3. `test_r1_unusable_folds_match_diagnostic`: over the 252 stored R1 folds, the set of (kb, strategy, fold) flagged unusable equals the 8 SoSyM-R1 rows of `consistency_check.csv` with `consistent_with_root = 0`. The expected list is written into the test, so no branch read is needed at test time.
4. `test_new_congen_run_records_consistency`: a ConGen fold of REAL-FM-7 2cov fold 0 (unusable in R1, a run of a few seconds) yields `consistent_with_root = false`
   - in the partial;
   - in the merged CV file;
   - after a resume (partial written, restored by `load_partials`, merged).
   **Fails while the field is not wired through `to_dict` and `fold_result_from_dict`.** <!-- Red team #4 -->

## Acceptance check
- Tests 1-4 pass.
- Test 3 is the data reproduction of the diagnostic (8 of 252).
- The red set is unchanged.

## Result files that change
None in this phase. Phase 3 writes the re-scored R1 copies. From this phase on, new partials (S3 sweeps, Phase 5 re-runs) carry `consistent_with_root`.

## Note for the ConGen sweeps (S3)
- S3 starts before this phase is implemented.
- KB6 and KB7 have 0 positives under 2cov (`data/results_sosym_r2/step2/evidence/step2-sampling-counts-and-2cov-times.json`), so their six 2cov folds are likely unusable.
- Those folds are flagged by running Phase 3's re-scoring step over the S3 results, without re-running them.
