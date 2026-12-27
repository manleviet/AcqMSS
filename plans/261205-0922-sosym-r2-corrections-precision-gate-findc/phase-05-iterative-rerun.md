---
phase: 5
title: "Phase 5: Iterative-baseline re-run plan (P3 runs, planned only)"
status: in_progress
priority: P2
effort: "205-335h machine time (estimate, recomputed)"
dependencies: [2, 4]
---

# Phase 5: Iterative-baseline re-run plan (P3 runs, planned only)

## Goal
Re-run both iterative modes (example_only and example_first) with faithful FindC on the five R1 KBs and on KB6 and KB7.
- Every unit uses v2y.
- v2 is run only where v2y collapsed.
- Every run keeps its first-collapse snapshot.
- Every delivered theory passes a soundness check.

**This phase is not run under this plan's handoff. It is run on its own go-ahead after Phases 1-4.**

## Units
- **KBs and strategies:**
  - REAL-FM-7, fqa, arcade-game, REAL-FM-4: 6 strategies each (rs_1n, rs_2n, rs_3n, rs_m, 2cov, ff);
  - busybox-1.18.0: 4 strategies, as in R1 (no rs_2n or rs_3n);
  - KB6 Mendonca2009-1204 and KB7 Mendonca2009: 6 strategies each, using the S2 inputs.
- **v2y:** 40 cells × 2 modes × 3 folds = **240 fold-runs**.
- **v2:** every **cell** (KB × strategy × mode) in which at least one v2y fold has `quacq_collapse_fallbacks > 0` is re-run with v2, all 3 folds. <!-- Red team #5 -->
  - A cell is the unit that assembles into a CV file `run_compare` can score (`cross_validation.py:403-407`, `run_compare.py:186`). A single fold would leave only an unscorable partial.
- **Configuration:**
  - as R1: seed 42, `shuffle_bias`, glucose4 incremental, `verbose = false`, tracemalloc on, `--phase-log`;
  - `timeout_s = 21600`;
  - `max_queries`: **5,000 on every KB and in both modes (decided by Viet-Man, 2026-12-08).**
    - This replaces 1,000 on KB5, KB6 and KB7 (decided in validation, 2026-12-05).
    - Reason: the cap of 1,000 was a runtime measure from Round 1. It would cut off KB7, whose bias covers the target. KB1 to KB3 needed 6 to 9 queries per target clause, which puts KB7 (286 clauses) at about 1,800 to 2,500 queries ([report](./reports/phase-05-kb1-kb3-report.md)).
    - The 6 h timeout per fold stays. The unit table marks every fold that ends at the cap or at the timeout.
- **P2 gate active:** every fold records `consistent_with_root`.
- **Scoring:** with P1, through `run_compare`.
- **Outputs:** `data/results_sosym_r2/interactive/<variant>/<KB>_<strategy>_cv_incremental_<mode>.json` and their partials.
- **Resume:** per fold, with the existing partials (`--folds`). A finished fold is never re-run.
  - Each variant has its own output directory.
  - Resume refuses a partial whose `quacq_variant` differs from the run's (Phase 4).
  - The partials of unfinished cells are force-added (`git add -f`) when committed. <!-- Red team #5 -->

## Run order and checkpoint (decided by Viet-Man, 2026-12-05) <!-- Gate edit 2 -->
- **Order:**
  1. the five Round 1 KBs (KB1-KB5);
  2. then KB7 (decisional);
  3. then KB6 (ubuntu).
- **Before KB5 (decided by Viet-Man, 2026-12-08):** one timing fold, KB7 rs_1n example_first fold 0, v2y, cap 5,000. It counts as a finished fold and is not re-run. Then a stop for the go-ahead.
- **After KB4 and the timing fold (decided by Viet-Man, 2026-12-08). This replaces "v2 after v2y within each KB":**
  1. v2y on KB5, then KB7, then KB6, without a go-ahead between them unless a stop rule applies;
  2. then the three side experiments of Round 1 on KB6 and KB7 (rule learners, the CABSC condition, Reduce-order sensitivity with 20 orders), so that every analysis in the article covers seven KBs. They get their own phase and run only once Viet-Man has checked it;
  3. then v2 on KB5, then KB6, for every cell in which a v2y fold collapsed, all 3 folds.
  - Reason: if time runs short, only v2 is cut. The first-collapse snapshot of each v2y fold then stands in for it.
- **Machine availability (from Viet-Man, 2026-12-08):**
  - until Wednesday 9 December 08:00, then weekdays 17:30-08:00 and weekends without interruption. Days worked from home are announced and are free too;
  - no fold starts less than 6 h before the next interruption. A fold still running when the lid closes is lost and re-run from scratch.
- **Stop and report if:**
  - KB7 raises a flag (unsound constraint, collapse or depth-limit hit);
  - a code defect appears;
  - after the first three KB5 example_first folds, the remaining v2y runs plus S3 no longer fit before 31 December.
  - A learned-not-entailed constraint on KB5 or KB6 does not stop the sweep. Each one is traced (fold, clause, query).
- **Measurement for the checkpoint:** the measured wall time of the first example_first folds on KB7 is recorded in `data/results_sosym_r2/interactive/kb7_first_folds_timing.json` as soon as they finish. It replaces the |B|-scaled estimate in the projection.
- **Checkpoint on 2026-12-20:**
  - Re-project the remaining Phase 5 work and S3, from measured fold times only, against the windows left before 2026-12-31.
  - **If it does not fit,** the KB6/KB7 baseline scope is cut to fewer sampling strategies. The cut is stated in the article, the same way RS(2n)/RS(3n) are stated as not run for KB5.
  - Which strategies are dropped is decided at the checkpoint, from the measured times, and recorded in this phase file.

## First-collapse snapshot
- Every fold result carries the fields from the port (`quacq_runner.py`, ported fields about l.47-52):
  - `first_collapse_kb` (after Reduce);
  - `first_collapse_n_queries`;
  - `fallback_clauses`.
- A run with no collapse stores `null`.
- The snapshot is also scored, as its own row in the score file, so the paper can report the theory as it stood before the first fallback.
- **Scoring (Viet-Man, 2026-12-27; replaces the decision of 2026-12-09, which was never applied):**
  - `sem_P`, `sem_R` and `sem_F1` score the bias constraints only, for the delivered row and the snapshot row, as they do now.
  - Accuracy and `exact_equiv` score the delivered theory with its fallback clauses, as now.
  - The unit table keeps `n_fallback_clauses` per fold.
  - A secondary semantic scoring, with the fallback clauses included (and ConGen's retained negative-example constraints on its side), runs once after the last fold, for checking only, in separate columns or files. The full decision is in [plan.md](./plan.md), "Decisions of 2026-12-27".

## Soundness check
- **Script:** new `apps/sosym_r2/quacq_soundness.py`. Its logic is that of `feat/conmin-r1:apps/conmin_r1/quacq_soundness_check.py` (`check()`): every learned clause must be entailed by Cτ ∪ root.
- **Scope:**
  - every delivered theory of every v2y and v2 fold, and every first-collapse snapshot;
  - **both** the learned bias constraints (by name, as in conmin-r1 `quacq_soundness_check.py:66`) **and** every `fallback_clauses` clause. Those clauses are not bias names, and v2y's scope fallback is exactly what adds them. <!-- Red team #11 -->
- **Output:** `data/results_sosym_r2/interactive/soundness.csv`.
- **Acceptance:** 0 unsound constraints on KB1, KB2, KB3 and KB7. On KB4, KB5 and KB6 the bias does not cover the target, so a non-zero count is reported and is not a failure of the run ([why](./reports/findc-soundness-report.md)). Coverage is necessary for the soundness we measured, not a guarantee of it, so the check runs on all seven KBs. Any unsound constraint is reported with its fold, its clause and the query that introduced it.
- **Test that can fail:** `test_soundness_check_flags_unsound` adds to a stored theory one bias constraint and one fallback clause, neither entailed by Cτ. It expects exactly 2 unsound items.

## Run-time estimate (recomputed from per-fold runtimes) <!-- Red team #14 -->
- **R1 baseline:** summing `performance.runtime_ms` over every fold in `data/results_sosym_r1/interactive` gives **61.2 h**. The earlier figure of 30 h summed `total_runtime_ms`, which in resumed files covers only the last fold.

  | KB | example_first | example_only |
  |---|---|---|
  | REAL-FM-4 | 23.2 h | 0.4 h |
  | busybox | 23.2 h | 6.2 h |
  | arcade-game | 6.5 h | 0.0 h |
  | fqa | 1.6 h | 0.0 h |
  | REAL-FM-7 | 0.0 h | 0.0 h |

- **v2y on the five KBs: 60-120 h.** Faithful FindC changes the query trail. The upper end assumes example_first doubles.
- **KB6 and KB7, v2y, max_queries 1,000: about 140-185 h together.** (Superseded on 2026-12-08: the cap is now 5,000, also on busybox. A new projection follows the KB7 timing fold.)
  - Scaled from busybox: 1.93 h per example_first fold and 0.52 h per example_only fold.
  - |B| factor 1.6 (KB6, 10,820) or 2.1 (KB7, 13,732) against busybox's 6,635.
  - 18 folds per mode.
  - KB6: about 56 + 15 h. KB7: about 73 + 19 h.
  - The 6 h per-fold timeout (`timeout_s = 21600`) caps any single fold.
- **v2 re-runs (whole cells): 5-30 h.**
- **Total: about 205-335 h of machine time.**
- **Phase 5 runs exclusively.** It never overlaps an S3 ConGen sweep or any other timing run, so runtime stays a valid column.
  - (Superseded: the S3 ConGen sweeps on KB7 and KB6 finished on 2026-12-07 and need no further sweep time, see [the S3 report](../reports/sosym-r2-s3-congen-kb6-kb7.md). The calendar risk below predates that and the availability of 2026-12-08.)
- **Calendar risk:**
  - 2026-12-07 to 2026-12-31 has 19 weekday night windows (17:30-08:00, 14.5 h each), about 275 h. Today and tomorrow add about 38 h. The total is about 313 h.
  - **P3 + S3 (about 220-390 h) does not fit in that unless weekend days are also available,** or P3 starts by about 2026-12-12.
  - A fold that hits its 6 h timeout late in a window is lost when the window closes. Before each start, the time left in the window is checked against 6 h.

## Acceptance check
- 240 v2y fold results exist, plus a v2 cell (3 folds) for every cell in which a v2y fold collapsed.
- Every fold has `quacq_variant`, `consistent_with_root` and the snapshot fields.
- `soundness.csv` shows 0 unsound on KB1, KB2, KB3 and KB7; the counts on KB4, KB5 and KB6 are reported.
- Per-unit table: KB, strategy, fold, mode, variant, queries, convergence reason, cut off by the cap or the timeout, collapses, |KB|, number of negative examples in the test set (accuracy is not interpretable where it is 0), accuracy, semantic P/R/F1, runtime.
