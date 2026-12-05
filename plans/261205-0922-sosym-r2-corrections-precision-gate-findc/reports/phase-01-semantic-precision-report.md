# Phase 1 report: semantic precision (P1)

Date 2026-12-05. Branch `feat/sosym-r2`, parent `1012b59`.

## Outcome
The semantic tier now reports P = TP_kb / (TP_kb + FP_kb). Recall and the description and
clause tiers are unchanged. An empty KB gives P `None` (printed "—") and F1 0.

## What changed
- `conacq/eval/kb_comparator.py`
  - `SemanticStandardPrecision`, taken over unchanged from `feat/conmin-r1` `bf4bde2`.
  - New `SemanticMetrics(EvaluationMetrics)`. It keeps TP = TP_ct, so recall is the
    base-class formula. Its `precision` and `f1_score` are read from the
    `SemanticStandardPrecision` it holds. The base `to_dict` reads the properties, so
    the serialised `metrics.precision` and `metrics.f1_score` are the standard values
    with no second computation.
  - `ComparationResult.standard_precision` (optional). It is serialised only when set,
    in `to_dict` **and** in `to_enriched_dict`. `bf4bde2` added it to `to_dict` only.
    `run_compare` writes `to_enriched_dict`, so without this the breakdown would never
    reach `evaluation.semantic.standard_precision` in a CV file.
- `apps/run_compare.py`
  - `compute_summary` leaves `None` out of the P mean only and records
    `n_precision_defined` per tier. With no defined fold, P is `{mean: None, std: None}`,
    not 0.0.
  - Both log lines that formatted P with `%.4f` print "—" for `None`. The plan named
    `compare_entry`; the CLI path `compare_kb` had the same crash and is fixed too.
  - Every semantic block, in config mode and in CLI mode, gets
    `precision_formula: "std"` and `scorer_commit` (HEAD SHA, reusing
    `apps.run_cv.current_commit`).
- `apps/sosym_r1/check_paper_tables.py`: semantic P/R cell prints `--` when the unit
  has no defined P, as the generator's `latex.quality` does.
- Readers verified without change: `paper_tables/read_results.py` (`semantic()` filters
  `None`), `paper_tables/fragments_congen.py` (goes through it, and `latex.quality(None)`
  prints `--`), `audit_tables/reread.py` (`tier_mean` filters `None`).
- `tests/test_semantic_scorer_positive_control.py`: local formula now P_std.
- `tests/test_semantic_standard_precision.py`: new. It holds the `bf4bde2` arithmetic
  and comparator cases (P assertions moved to the reported value) and the three tests
  the phase names.

## Evidence
- Red on the parent (scratch copy of the new test file run against `1012b59` source):
  - `test_semantic_precision_uses_kb_side`: `assert 0.75 == 0.5` (old P = 3/4).
  - `test_semantic_empty_kb_precision_undefined`: `assert 1.0 is None`.
  - The two summary tests fail the same way (P was 1.0, never `None`, so the TypeError
    path is not reachable on the parent).
  - The 12 stored-fold cases of `test_semantic_recall_and_other_tiers_unchanged`
    (REAL-FM-7 and arcade-game × 6 samplings, every fold) pass on the parent and after
    the fix, with tolerance 0.
- Green after the fix: the new file, the positive control, `test_evaluation.py` and
  `test_conmin.py` pass.
- Full suite: see "Suite" below.
- `apps.sosym_r1.check_paper_tables` on the default tree: 1041 cells checked,
  0 mismatched.

## Suite
`PYTHONPATH=. uv run --no-sync pytest tests/`: 12 failed, 758 passed, 1 skipped.
The red set (junit XML, failures + skips by test id) is identical to the baseline
measured at `1012b59` (12 failed, 736 passed, 1 skipped): the 12 `test_diagnosis_hsdag`
failures and the skip of `test_extraction_tables_are_byte_identical`. The 22 extra passes
are the new file.

## Side effect: ConMin (accepted at the plan gate, not re-scored)
`conacq/eval/conmin_slice_scorer.py:62` writes `{prefix}_p` and `{prefix}_f1` from the
same comparator, so a ConMin re-score would now give `sem_p` = P_std, `sem_f1` from it,
and an empty `sem_p` for an empty slice. Committed files that carry these columns and
would change on re-scoring:
- `data/results_conmin/{REAL-FM-4,REAL-FM-7,arcade-game,busybox-1.18.0,fqa}_{cv,long}.csv`
- `data/results_conmin/conmin_eval_{cv,long}.csv`
- the tables `apps/make_tables/tables.py` builds from `sem_p`/`sem_f1` (l.340-341,
  390-420, 444, 463) into `data/results_conmin/tables/`, and the pinned values in
  `apps/make_tables/selfcheck.py:23-38`.

## Readers outside the plan's file list (not edited)
These index `evaluation.semantic.metrics.precision` directly and would fail or mis-average
on a `None`. All read the frozen R1 tree or older trees, where P is never `None`, so
nothing breaks today. Pointing any of them at a re-scored tree needs a `None` filter:
- `apps/sosym_r1/revision_minimal_review.py:200,214`
- `apps/sosym_r1/revision_headline_claims.py:91`
- `apps/extract_results.py:253,322,366,453` (legacy pipeline)
- `apps/sosym_r1/compare_ne_raw_vs_reduced.py:64`, `summarize_ne_raw_vs_reduced.py:79`
  (one-off NE comparison)

## Note for Phase 3
`scorer_commit` is the HEAD SHA, not a working-tree hash. The re-score must therefore
run on a committed tree (Phases 1 and 2 committed, clean `conacq/` and `apps/`),
or the recorded SHA would not name the code that scored.
