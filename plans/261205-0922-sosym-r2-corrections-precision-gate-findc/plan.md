---
title: "SoSyM R2: semantic precision, consistency gate, faithful FindC"
description: "Three Round 1 corrections folded into the SoSyM minor revision (due 2027-01-22): standard semantic precision (P1), root-consistency gate (P2), faithful QuAcq FindC for the iterative baselines (P3)."
status: in-progress
priority: P1
effort: "16h code/re-score + 205-335h machine time (P3 runs)"
tags: [sosym-r2, evaluation, quacq]
created: 2026-12-05
---

# SoSyM R2: semantic precision, consistency gate, faithful FindC

## Overview
Three corrections found after the Round 1 submission are folded into the revision, on branch `feat/sosym-r2`.
- **P1:** the semantic tier reports the standard precision TP_kb / (TP_kb + FP_kb).
- **P2:** a theory inconsistent with the root axiom is flagged unusable and never scored.
- **P3:** the iterative baselines (example-only and example-first) use the corrected, faithful FindC ported from `feat/conmin-r1`. A reproduction gate proves that the all-off path still gives the submitted R1 runs.

R1 is re-scored from its saved theories, with no re-learning (Phase 3). The P3 runs are planned here and run on their own go-ahead (Phase 5).

## Phases

| # | Phase | Item | Status |
|---|-------|------|--------|
| 1 | [Semantic precision](./phase-01-semantic-precision.md) | P1 code | Done ([report](./reports/phase-01-semantic-precision-report.md)) |
| 2 | [Consistency gate](./phase-02-consistency-gate.md) | P2 code | Done ([report](./reports/phase-02-consistency-gate-report.md)) |
| 3 | [Re-score R1](./phase-03-r1-rescore.md) | P1 + P2 data | Done ([report](./reports/phase-03-r1-rescore-report.md)) |
| 4 | [FindC port + reproduction gate](./phase-04-findc-port.md) | P3 code | Done ([report](./reports/phase-04-findc-port-report.md), [FindC soundness](./reports/findc-soundness-report.md)) |
| 5 | [Iterative re-run](./phase-05-iterative-rerun.md) | P3 runs | In progress: KB1-KB4 done ([KB1-KB3](./reports/phase-05-kb1-kb3-report.md), [KB4](./reports/phase-05-kb4-report.md)), KB5 running |
| 6 | [Side experiments on KB6 and KB7](./phase-06-side-experiments.md) | Rule learners, CABSC condition, Reduce order | Done ([report](./reports/phase-06-side-experiments-report.md)) |
| 7 | [Daytime untimed work](./phase-07-daytime-tables-gates-artifact.md) | C9, model table, precision readers, layout A, significance, R2 keep-list | Done 2026-12-09 (`150f939`..`2a4772b`); tables provisional until the sweep |

**Order:**
- Phases 1, 2 and 4 are independent code changes. They are done one at a time and each is committed separately.
- Phase 3 needs 1 and 2.
- Phase 5 needs 2 and 4.
- Phase 6 needs 1 and 2, and the S3 ConGen results (done). Its runs report no runtime, but never run beside a timed fold.
- Phase 7 needs 1, 2, 3 and 6. It is untimed, runs during office hours only, and stops by 16:10 so the sweep starts on an idle machine.
- No phase runs at the same time as an S3 ConGen sweep or another timing run.

## Per item

| Item | Files touched | Tests that can fail | Acceptance check | Result files that change |
|---|---|---|---|---|
| **P1** | `conacq/eval/kb_comparator.py`, `conacq/eval/metrics.py`, `apps/run_compare.py` (summary skips None, provenance keys); None-safe readers in `apps/sosym_r1/paper_tables/{read_results,fragments_congen}.py`, `apps/sosym_r1/check_paper_tables.py`; `tests/test_semantic_scorer_positive_control.py` | P-uses-kb-side (fails on the current code); empty KB gives P None and F1 0; recall and the other tiers unchanged on stored folds | Phase 3 A2: all 168 cells reproduce `7a827e6:sosym_r1_precision_check.csv` (bg_root) within 5e-5 (the CSV is rounded to 4 dp). Phase 3 A1: semantic recall and the description and clause tiers identical over the 244 usable folds. <!-- Gate edit 1, 2026-12-05 --> | New `data/results_sosym_r2/r1_rescore/**`. The manuscript cells listed in Phase 3. R1 data unchanged. |
| **P2** | new `conacq/eval/theory_consistency.py`; `apps/run_compare.py` config mode (`compare_model_unified` fold loop, `compute_summary`); `CrossValidationFoldResult` + `fold_result_from_dict` (new optional field); paper-table readers, including accuracy, and gate | root-negating theory gives False; unusable fold not scored and `n_unusable` = 1; R1 unusable set equals the 8 diagnostic rows; a new ConGen run records the flag | Phase 3 A3: exactly the 8 SoSyM-R1 UNSAT folds; the flag survives resume (all ConGen 2cov, 0 positives); annotations as in Addendum 2 | Same as P1. New partials carry `consistent_with_root`. |
| **P3** | `conacq/algorithms/quacq/{findc,quacq,sat_utils}.py`, `conacq/runners/quacq_runner.py`, `conacq/eval/{cross_validation,cv_partials}.py`, `apps/run_cv.py` (`quacq_variant` key); ported tests; new `apps/sosym_r2/{quacq_reproduction_gate,quacq_soundness}.py` | ported faithful-FindC tests; DIAG counters; variant recorded and restored; t11 golden; tracemalloc switch test | Reproduction gate: 8 of 8 units (KB1-KB4 × 2 modes, each with FindC calls > 0) equal the R1 fold exactly, on both the pre-port and post-port passes. Phase 5: 0 unsound, fallback clauses included. | `data/results_sosym_r2/findc_port/gate.json`; Phase 5 `data/results_sosym_r2/interactive/**` |

**P3 re-run time:** about 205-335 h of machine time. R1 took 61.2 h; KB6 and KB7 with max_queries 1,000 add about 140-185 h. Phase 5 has the breakdown and the calendar risk.

## Key decisions
1. **P1 cannot be done by swapping TP.** `EvaluationMetrics` has one TP slot, used by both precision and recall (`conacq/eval/metrics.py:48,60`). A `SemanticMetrics` subclass keeps TP_ct for recall and adds TP_kb for precision.
2. **Empty KB:** P is "—" and F1 = 0. This was adopted on 2026-10-25 in the precision-check report on `feat/conmin-r1`.
3. **P2's definition includes NE:** KB ∪ NE ∪ BG ∪ root, plus QuAcq's fallback clauses where they exist. This gives 8 unusable R1 folds; without NE it would be 6.
   - Unusable folds are left out of the quality means: accuracy, the three tiers and |KB|. Runtime and check counts keep them. Both points were confirmed in validation.
4. **The committed R1 results are not modified.** Re-scoring runs on copies under `data/results_sosym_r2/r1_rescore/`, because `run_compare` writes in place.
5. **P3 class defaults are ported as `submitted` (F,F,F,F).** The runner's `quacq_variant` is optional; `None` leaves the class alone. Every fold records the effective variant, and resume refuses a mismatch.
6. **The P3 reproduction gate compares against sosym's own R1 files,** not the ConMin files the conmin-r1 gate used. It runs before the port and after it.
7. **Provenance is pinned.**
   - Expected values: `7a827e6`.
   - Port source: `317f0dd` (fd84762..317f0dd).
   - Every re-scored or new output records the scorer or HEAD commit, and `precision_formula: "std"`.
8. **KB6/KB7 iterative `max_queries` = 1,000,** like busybox.

## Findings that differ from the handoff
- The expected-value files (`sosym_r1_precision_check.{csv,md}` and `consistency_check.csv`) are **not** in this working tree's `data/results_conmin_r1/`, which holds only logs and `quacq_fixed*`. They are committed on `feat/conmin-r1` and are read from there with `git show`.
- **"13 of 828"** covers both papers: 8 SoSyM-R1 folds (ConGen 2cov) and 5 AAAI-27 ConMin "A" folds. The SoSyM count is **8 of 252**.
- P1 also changes ConMin's semantic P through `conacq/eval/conmin_slice_scorer.py:62`. ConMin results are not re-scored in this plan.

## Success criteria
- [ ] Phases 1, 2 and 4: every listed test that can fail is shown to fail on the parent commit and pass after the change. Red set unchanged: 12 hsdag failures plus 1 skip. (Phase 4's part: shown, see its report.)
- [x] Phase 3: A1-A5 hold. Any expected value that cannot be reproduced is reported, not adjusted.
- [x] Phase 4: the reproduction gate passes 8 of 8 (before the port at `68a18c7` and after it at `3fcf720`).
- [ ] Phase 5 (own go-ahead): 240 v2y folds, the v2 folds for collapsed v2y folds, snapshots in every fold, 0 unsound on KB1, KB2, KB3 and KB7 (reported on KB4 to KB6).

## Scope
- **In scope:** this plan only adds files under `plans/`.
- **Implementation** (later, on its own go-ahead) touches `conacq/`, `apps/` and `tests/` as listed above. It never touches `../explanation`, `docs/`, committed R1 results, `plans/handoffs/` or `data/results_conmin_r1/`.

## Red Team Review

### Session — 2026-12-05
**Findings:** 15 after de-duplicating 26 from three reviewers (Failure Mode Analyst, Assumption Destroyer, integrity/Security). 15 accepted, 0 rejected.
**Severity breakdown:** 4 Critical, 6 High, 5 Medium.

| # | Finding | Severity | Disposition | Applied To |
|---|---------|----------|-------------|------------|
| 1 | P2 gate was in `compare_kb`, the CLI path for standalone files that refuses CV files | Critical | Accept | Phase 2 |
| 2 | P = None crashes `compute_summary` and the `compare_entry` log | Critical | Accept | Phase 1 |
| 3 | A runner default of `submitted` broke the ported tests; ported class defaults turned direct QuAcq callers into v2 | Critical | Accept (modified: class defaults = submitted, runner variant optional) | Phase 4 |
| 4 | New fold fields lost in `to_dict` and `fold_result_from_dict` (save and resume) | Critical | Accept (modified: optional keys, schema stays /1) | Phases 2, 4 |
| 5 | Resume ignores the variant; a single-fold v2 run produces nothing scorable | High | Accept | Phases 4, 5 |
| 6 | A2's 1e-9 against a CSV rounded to 4 dp | High | Accept | Phase 3 |
| 7 | A1 impossible on the 8 stripped folds | Medium | Accept | Phase 3 |
| 8 | Re-scored tree had no `baselines/`; hand-edited configs could overwrite R1; A5 relied on rtk-rewritten `git diff` | Medium | Accept | Phase 3 |
| 9 | Gate units without FindC calls; `consistency_checks` lives under `performance` | Medium | Accept | Phase 4 |
| 10 | No pre-port baseline for the gate | Medium | Accept | Phase 4 |
| 11 | Soundness check ignored v2y fallback clauses | High | Accept | Phases 2, 5 |
| 12 | Expected values and port source not pinned; no provenance tag | High | Accept | Phases 1, 3, 4 |
| 13 | Accuracy was missing from "every mean"; the claim about NE in `n_kb` was wrong | Medium | Accept | Phase 2 |
| 14 | Run-time estimate about 2× low (61.2 h, not 30 h, for R1); KB6/KB7 bound miscounted; Phase 5 overlapped S3 | High | Accept, verified | Phase 5 |
| 15 | DIAG has 10 new counters, not 3; t9 tests check the `performance` schema; `check_paper_numbers.py` had no `--tree` | Medium | Accept | Phases 1, 3, 4 |

One reviewer concern was rejected: that the red set of 12 hsdag failures conflicts with CLAUDE.md's baseline of 681 passed. The red set was measured on this branch in this session (736 passed, 12 failed, 1 skipped). CLAUDE.md's figure dates from `fff6a48`, 2026-09-20.

**Whole-plan sweep:**
- Phase numbering and dependencies are consistent: 3 needs 1 and 2; 5 needs 2 and 4.
- `compare_kb` remains only in the line that explains why it is not used.
- Every fold field the plan adds (`consistent_with_root`, `quacq_variant`, the snapshot fields and the counters) is listed together with its serialisation path.
- The run-time figures agree between plan.md and Phase 5.

### Session: 2026-12-09 (Phase 6 only)
Two reviewers (Assumption Destroyer, Failure Mode Analyst) gave 14 findings, 12 after de-duplicating: 0 Critical, 5 High, 7 Medium. All 12 are accepted and applied in the Phase 6 file. Viet-Man has not reviewed them yet.

| # | Finding | Severity | Applied as |
|---|---------|----------|-------------|
| 1 | "B and C cannot be converted to the corrected precision" was false; the conversion matches on 76 of 76 usable folds | High | Decision 1 (re-checked) |
| 2 | Decision 1 missed that the usability gate alone moves printed figures, and listed letter-only figures as the article's | High | Decision 1 (re-checked) |
| 3 | C's acceptance checks never looked at Reduce's output | High | Replay of the stored reduction; negative-example constraints compared by name |
| 4 | The rule behind C's article figures was not fixed before the run | High | C, "Figures" |
| 5 | Running in the idle gap had no lock and no deadline | High | Launcher |
| 6 | Importing `interactive_units.py` would break the released scripts and touch a module the sweep imports | Medium | `--inputs` option instead |
| 7 | C's output shape and summary were unspecified and unchecked | Medium | C, change 4, and a test |
| 8 | Two planned tests were weak; a cell with only unusable folds crashes the summary | Medium | Tests |
| 9 | The gate could not "simply continue to KB5" in one process; its input tree was not named | Medium | Reproduction gate |
| 10 | B's equivalence is trivial on unusable folds in one of its two forms only | Medium | B, acceptance |
| 11 | The gate's time was underestimated | Medium | Machine time |
| 12 | A had no check against Round 1 | Medium | A, acceptance |

## Validation Log

### Session 1 — 2026-12-05 (with Viet-Man)
1. **Red-team findings:** apply all 15. → Applied.
2. **P2 means:** leave unusable folds out of the quality means only (accuracy, the three tiers, |KB|). Runtime and checks keep all folds. → Phase 2.
3. **NE in the gate:** include it (KB ∪ NE ∪ BG ∪ root). This gives 8 unusable R1 folds and matches the 2026-10-25 diagnostic. → Phase 2.
4. **KB6/KB7 iterative max_queries:** 1,000, like busybox. → Phase 5.

**Verification results:**
- Claims checked by the red team and re-checked here: `run_compare.py:176-235/295-300`, `cross_validation.py:28-97`, `cv_partials.py:36,85,128-167`, `metrics.py:19,48,60,81-93`, `kb_comparator.py:282-334`; the R1 per-fold runtime of 61.2 h; the commits touching the port files; the expected-values commit 7a827e6.
- Failed: 0 remaining after the edits.

## Decisions after the plan gate (Cowork, 2026-12-05)
- **Calendar (was open question 1):**
  - This weekend (5-6 December) is available all day. Later weekends are not decided.
  - The plan counts on weekday nights (17:30-08:00) plus this weekend.
  - A shortfall is handled by the 2026-12-20 checkpoint in Phase 5.
- **ConMin (was open question 2):** answered. ConMin is not re-scored in this effort, and that is accepted.
  - `conacq/eval/conmin_slice_scorer.py` behaves as the P1 fix makes it.
  - The Phase 1 report names the ConMin files the fix would affect on re-scoring. <!-- Gate edit 3 -->

## Decisions of 2026-12-09 (Viet-Man)
- **Scoring of QuAcq's fallback clauses. REPLACED on 2026-12-27, see below; never applied to P, R and F1.** It read:
  - `sem_P`, `sem_R`, `sem_F1` and `exact_equiv` all score the **delivered theory, with its fallback clauses**, from the one-pass re-score on.
  - The first-collapse snapshot row stays the **bias-only** theory.
  - The unit table keeps `n_fallback_clauses` per fold.
  - Basis: [KB4 example-first, both scorings](./reports/kb4-fallback-scoring.md). There, v2 scores the same either way. For v2y the choice moves equivalence (18 of 18 with the clauses, 0 of 18 without) and recall (1.000 against 0.998).
- **Phase 6** is approved as written (`fb63a5f`). Its three decisions are recorded in the phase file.

## Decisions of 2026-12-27 (Viet-Man)
**Done 2026-12-30:** steps 0 to 6, see `reports/final-scoring-and-tables-report.md`. Left: the separate `uv.lock` and install-instruction commit.

**Scoring. This replaces the scoring decision of 2026-12-09.**
- **Reason:** with the fallback clauses scored, QuAcq would get credit for clauses outside the bias, while ConGen's retained negative-example constraints (NE) stay out of its semantic scores.
1. **Main tables:** semantic P, R and F1 score the **bias constraints only**, for QuAcq (v2, v2y and the first-collapse snapshot) and ConGen alike. `kb_comparator.py` already does this and the article states it for ConGen's NE, so the main scoring does not change.
2. **Accuracy and `exact_equiv`** score the **delivered theory** for both, as now: QuAcq with its fallback clauses, ConGen with its retained NE.
3. **Secondary scoring, run once, for checking only:** semantic P, R and F1 with QuAcq's fallback clauses **and** ConGen's retained NE included, on all seven KBs and on the same usable folds as the main scoring.
   - It is a separate option with separate columns or files, and never overwrites a main value.
   - Tests: with no extra clause it returns the main scores; one entailed and one non-entailed extra clause change P as expected.
4. **Significance:** claims 1a and 1b are tested on both scorings and reported side by side. If a direction or a verdict differs, stop and report before the final tables are built.
5. **Check:** v2y has fallback clauses only on KB4 (1 per example_first fold), KB5 (0 to 7 per example_first fold) and KB6 (5 to 19 per example_first fold, 0 to 2 per example_only fold). On KB1, KB2, KB3 and KB7 the secondary QuAcq scores must equal the main ones.
- **Timing:** nothing under `conacq/` or `apps/` is edited before the last KB6 v2 fold is done, because the sweep starts a new process per fold and would pick the change up.

**KB6 v2 scope:** all 18 example_first folds are kept.

**Untimed work after the last fold (agreed 2026-12-27, evening).** It starts without a further message once all of these hold; if a fold is missing, it does not start:
- `sweep.log` shows that the sweep has ended;
- all 18 KB6 v2 example_first folds and the 15 KB6 v2 example_only folds exist;
- no timed window is still needed.

Steps, in order:

0. **Added 2026-12-30: identity probe, before anything else.** The machine was reinstalled on 2026-12-28 and its Python environment rebuilt. Repeat KB3 2cov example_first fold 1, v2y, in a temporary folder. It must match the committed fold in every field except performance (the partial's commit stamp aside). If it differs, stop and report. Then record in `data/results_sosym_r2/ARTIFACT-NOTES.md`: the Python, python-sat and flamapy versions, and the folds that ran in the rebuilt Python environment (KB6 v2 example_first: 2cov fold 2, ff folds 0 to 2). The macOS upgrade is not recorded there (Viet-Man, 2026-12-29 and 2026-12-30).
1. Check soundness and the unit table; commit the last cell and the KB6 v2 scores.
2. **One-pass re-score of the main values, before any code of the secondary scoring is committed.** The stored scores carry about a dozen scorer commits (`466ce58` to `a592dec`). ConGen on seven KBs and the iterative v2y and v2 are scored again at one commit with `run_compare`, and `units.csv` is rebuilt from them. The rule has not changed, so every value must stay identical and only the stamp may differ. **If a value changes, stop and report before anything else.**
   - The side experiments (rule learners, CABSC condition, Reduce order) are **not** run again: their stored scores already come from today's scorer.
   - At the re-score commit, confirm that `git diff 189a2d4..HEAD -- conacq apps/run_compare.py` is still empty and that `../explanation` is at its commit of 2026-12-09 (`8750e17`, clean tree). Record both in `data/results_sosym_r2/ARTIFACT-NOTES.md` as the provenance of the side experiments. If the diff is not empty, report before running anything long.
3. Write the secondary scoring, tests first. **Commit code and tests before the run**, so that the output carries a clean commit.
4. Run the secondary scoring once, into its own CSV file.
   - Identical clauses count once, compared as sets of literals.
   - An extra clause that is already in the background (such as the root unit clause) is left out: it is given, not learned.
   - The number of dropped clauses is reported per KB and algorithm. Stored today: 29 of ConGen's 69 retained NE clauses are the unit clause of feature 1 (KB1 4, KB4 14, KB5 11); no fold holds a duplicate among its extra clauses.
5. Significance of 1a and 1b on both scorings, with the median and mean difference, n, and the raw and corrected p. For the Holm correction of the secondary scoring only 1a and 1b are replaced; the other claims keep their main values. If reject/retain changes after Holm or a median changes sign, stop and report.
6. Final tables and the number checks, then the report.

Each step is committed when it is done. On 2026-12-30 the laptop leaves the office at about 17:00: stop cleanly when Viet-Man says so, and continue in the evening.

## Open questions
None open at the plan gate.

<!-- slug: sosym-r2-corrections-precision-gate-findc -->
