---
phase: 1
title: "Phase 1: Semantic precision (P1)"
status: todo
priority: P1
effort: "3h"
dependencies: []
---

# Phase 1: Semantic precision (P1)

## Goal
The semantic tier reports the standard precision P = TP_kb / (TP_kb + FP_kb). Recall, the description tier and the clause tier keep their current values.

## Evidence
- `conacq/eval/kb_comparator.py:282-334` holds `_compare_by_semantic`.
  - Lines 313-322 build `EvaluationMetrics(true_positives=n_ct_entailed, false_negatives=|unentailed_ct|, false_positives=|unentailed_kb|)`.
  - `n_kb_entailed` (line 315) is computed and never used.
  - So precision is TP_ct / (TP_ct + FP_kb).
- `conacq/eval/metrics.py:19` defines `EvaluationMetrics`. It has one TP slot, which both `precision` (l.48) and `recall` (l.60) read.
  - **Swapping TP would therefore move recall.** The fix needs a precision term separate from recall.
- The description tier (`_compare_by_description`, l.136-189) and the clause tier (`_compare_by_clause`, l.191-243) do not call `SemanticEquivalenceChecker`. The fix cannot reach them.
- The rule-learner path already uses the standard form: `conacq/baselines/evaluation.py:138-141`.
- `feat/conmin-r1` commit bf4bde2 adds `SemanticStandardPrecision` beside the old P. The fix here replaces the reported P instead.
- Decision adopted 2026-10-25 (`feat/conmin-r1:data/results_conmin_r1/sosym_r1_precision_check.md`, Addendum 2026-10-25): **on an empty KB, P is undefined ("—") and F1 = 0.**

## Starting point: `feat/conmin-r1` commit bf4bde2 (one formula on both branches) <!-- Gate edit 4 -->
- **Taken over unchanged** from `bf4bde2:conacq/eval/kb_comparator.py`:
  - the frozen dataclass `SemanticStandardPrecision`, with fields `n_kb_checked`, `n_kb_entailed`, `n_ct_checked` and `n_ct_entailed`;
  - its properties `precision` (None on an empty KB), `recall` and `f1` (0 on an empty KB);
  - its `to_dict`;
  - the optional `ComparationResult.standard_precision` field. It is serialised only when set, so the description and clause tiers keep their exact serialisation;
  - the construction of that field in `_compare_by_semantic`.
  - The formula therefore exists once, in the same class, on both branches.
- **Different on this branch.** bf4bde2 keeps the submitted P as `metrics.precision` and puts P_std beside it. Here, P_std becomes the reported value:
  - the semantic tier's `metrics.precision` and `metrics.f1_score` are **read from** the `SemanticStandardPrecision` instance, not computed a second time.
  - This is done by the `SemanticMetrics(EvaluationMetrics)` subclass below. It holds the `SemanticStandardPrecision` and overrides `precision` and `f1_score` to delegate to it.
  - `recall` and the confusion counts keep the base-class formula. `true_positives` is still TP_ct, so recall cannot move.
- **Tests taken over** from `bf4bde2:tests/test_semantic_standard_precision.py`:
  - `TestSemanticStandardPrecisionArithmetic` (l.16-28): unchanged.
  - `TestSemanticStandardPrecisionComparator` (l.31-69): kept. Where it asserts the submitted `metrics.precision`, the assertion changes to P_std:
    - l.48: unchanged, because both values are 1.0;
    - l.58: an empty KB gave 1.0 and now gives `None`.
  - A new assertion that `metrics.precision == standard_precision.precision` on every case.

## Files to Modify
- `conacq/eval/kb_comparator.py`: the semantic branch only.
- `conacq/eval/metrics.py` (or `kb_comparator.py`, beside the dataclass): a subclass `SemanticMetrics(EvaluationMetrics)`.
  - It holds one `SemanticStandardPrecision`.
  - `precision` and `f1_score` delegate to it.
  - `recall` keeps TP_ct / (TP_ct + FN).
  - `to_dict` is the base dict with `precision` and `f1_score` taken from the delegate. The full breakdown sits under `evaluation.semantic.standard_precision`, the same key as on `feat/conmin-r1`.
- `tests/test_semantic_scorer_positive_control.py:40-49`: its local formula mirrors the comparator and is updated to P_std.
- `apps/run_compare.py` <!-- Red team #2 -->
  - `compute_summary` (l.131-140) currently appends `m.get('precision', 0.0)` and calls `statistics.mean`, so `None` raises TypeError. It must skip `None` explicitly and record `n_precision_defined`.
  - `compare_entry` (l.81-82) logs `P=%.4f`. It must print "—" for `None`.
  - Every re-scored `evaluation.semantic` block gets `precision_formula: "std"` and `scorer_commit` (the HEAD SHA), so a re-scored value can never be mistaken for an R1 value. <!-- Red team #12 -->
- Readers of `evaluation.semantic.metrics.precision` must accept `None`. `read_results.py:80-83` and `audit_tables/reread.py:33-35` already filter `None` and are only verified. The others are checked:
  - `apps/sosym_r1/paper_tables/read_results.py:43,81-84`;
  - `apps/sosym_r1/paper_tables/fragments_congen.py:225-226`;
  - `apps/sosym_r1/check_paper_tables.py:238-245`.
  - They print "—" and exclude the value from P means only.

## Tests that can fail (new)
1. `test_semantic_precision_uses_kb_side`: hand-built case with Cτ = 4 clauses (3 entailed by the KB) and a KB of 2 clauses (1 entailed by Cτ ∪ BG).
   - Old code gives P = 3/4. New code gives P = 1/2.
   - R = 3/4 in both. **Fails on the current code.**
2. `test_semantic_empty_kb_precision_undefined`: empty KB gives P `None`, F1 0.0, and R unchanged.
   - Also: `run_compare.compute_summary` on a two-fold file with one empty-KB fold. It must not raise, P's mean is the other fold's P, and `n_precision_defined` = 1. **Fails on the current code with TypeError.** <!-- Red team #2 -->
3. `test_semantic_recall_and_other_tiers_unchanged`: over a fixed sample of stored R1 folds (REAL-FM-7 and arcade-game, all strategies), re-scoring keeps:
   - semantic recall,
   - description P/R/F1,
   - clause P/R/F1
   identical to the stored `evaluation` block, with tolerance 0. **Fails if the fix leaks into recall or another tier.**

## Tests touched by the change (expected to stay green; verify)
- `tests/test_evaluation.py:70-79`: generic TP/(TP+FP) on the base class. Unchanged.
- `tests/test_conmin.py:1288-1289`: asserts only that F1 with BG is at least F1 without BG. Run it.
- `tests/test_t9_metrics_safety_net.py:133,140,179`: these test the `performance` schema, not `evaluation`. They are unaffected. <!-- Red team #15 -->
- Red set unchanged: 12 failed in `tests/test_diagnosis_hsdag.py` plus 1 skipped.

## Side effect to record (accepted at the plan gate, 2026-12-05)
- `conacq/eval/conmin_slice_scorer.py:62` writes ConMin `{prefix}_p` from the same comparator. It keeps the behaviour the fix gives it, which is P_std.
- ConMin results are **not** re-scored in this effort.
- **The phase report names the affected ConMin files:** every committed file whose semantic P or F1 came through that scorer. They are found by grepping `data/results_conmin*` and `apps/make_tables` for the columns that scorer writes.

## Acceptance check
Phase 3 (re-scoring R1) carries the data acceptance. This phase is done when:
- the three new tests pass on the fix and test 1 fails on the parent commit (shown with `git stash`);
- the suite gives the red set plus the new passes, and nothing else.

## Result files that change
None in this phase (code only). The data files change in Phase 3.
