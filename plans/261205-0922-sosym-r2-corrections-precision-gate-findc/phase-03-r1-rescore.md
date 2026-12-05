---
phase: 3
title: "Phase 3: Re-score Round 1 from saved theories (P1 + P2 data)"
status: todo
priority: P1
effort: "3h"
dependencies: [1, 2]
---

# Phase 3: Re-score Round 1 from saved theories (P1 + P2 data)

## Goal
Re-score all 252 R1 folds from their stored theories under P1 and P2, without re-learning, and reproduce the 2026-10-25 diagnostics. The committed R1 results do not change.

## Inputs
- **Folds:**
  - `data/results_sosym_r1/congen/*_cv_incremental.json`: 28 files, 84 folds;
  - `data/results_sosym_r1/interactive/*_cv_incremental_{example_first,example_only}.json`: 56 files, 168 folds.
  - These are identical to `feat/sosym-r1`: an empty `git diff --stat feat/sosym-r1 feat/sosym-r2` on both directories.
- **Every fold stores** `kb_constraints`, `ne_clauses` and `bg_clauses = [[1]]`, so the root contract is the submitted contract.
- **Expected values,** committed on `feat/conmin-r1` and **not** present in this working tree (`data/results_conmin_r1/` here holds only logs and `quacq_fixed*`).
  - Read them **pinned at commit 7a827e6**, the last commit that touches all three files, with `git show 7a827e6:<path>`. <!-- Red team #12 -->
  - Copy them into `data/results_sosym_r2/r1_rescore/expected/` with the SHA recorded.
  - `data/results_conmin_r1/sosym_r1_precision_check.csv`: 336 rows (168 printed cells × {bg_empty, bg_root}). Columns used: `P_std`, `R`, `F1_std`, `n_std_defined`, `n_unsat`, `corrected_3dp`, for `contract = bg_root`.
  - `data/results_conmin_r1/sosym_r1_precision_check.md`: Addenda 1-2 give the cell-level and significance figures.
  - `data/results_conmin_r1/consistency_check.csv`: the SoSyM-R1 rows are 252, of which 8 are `consistent_with_root = 0`.

## Steps
1. Copy the 84 fold files to `data/results_sosym_r2/r1_rescore/{congen,interactive}/`, and copy `baselines/` too. <!-- Red team #8 -->
   - `run_compare` config mode writes in place, so the copies are what gets scored (`apps/run_compare.py:1-13`).
   - The table readers need `TREE/baselines/baselines.json` (`make_paper_tables.py:37`, `check_paper_tables.py:371`).
   - Generate the configs with `tools/sosym_r1/make_score_configs.py --cv-dir data/results_sosym_r2/r1_rescore --out data/results_sosym_r2/r1_rescore/configs/`. Never edit them by hand.
   - **Before scoring, assert that no `kb_dir` in the configs resolves under `data/results_sosym_r1`.**
2. Run `PYTHONPATH=. uv run --no-sync python -m apps.run_compare <config>` for both configs, one run at a time. This is minutes of SAT work.
3. Add a `--tree` argument (default unchanged) to the four readers that currently hard-code the input tree to `data/results_sosym_r1`: <!-- Red team #15 -->
   - `apps/sosym_r1/make_paper_tables.py:35`,
   - `apps/sosym_r1/check_paper_tables.py:42`,
   - `apps/sosym_r1/significance_tests.py:40`,
   - `apps/sosym_r1/check_paper_numbers.py:40,474,491`.
   Then regenerate the tables and significance from the re-scored tree into `data/results_sosym_r2/r1_rescore/tables/`.
4. Write a comparison script, `apps/sosym_r2/r1_rescore_check.py`. It compares the re-scored cells with the expected CSVs and writes `data/results_sosym_r2/r1_rescore/rescore_check.{csv,md}`.

## Acceptance check (each can fail)
- **A1 (P1, recall and other tiers fixed):** for the **244 usable** folds (the 8 unusable folds carry no tier metrics by design), <!-- Red team #7 -->
  - semantic R and the description and clause P/R/F1 are identical to the stored R1 values (tolerance 0);
  - accuracy is untouched, since only `evaluation` is rewritten.
- **A2 (P1 values):** for every cell, P_std, R and F1_std equal the `bg_root` rows of `sosym_r1_precision_check.csv` **within 5e-5**, including `n_std_defined`. <!-- Red team #6 -->
  - The CSV is written rounded to 4 dp (`sosym_r1_precision_check.py:148-149`).
  - Six example-only cells have an empty KB in every fold. They give P "—" and F1 0.000:
    - KB_1 RS(2n)/RS(3n)/RS(m),
    - KB_2 RS(m),
    - KB_4 RS(m),
    - KB_5 RS(m).
- **A3 (P2):** the unusable set is exactly the 8 SoSyM-R1 UNSAT rows. Cell annotations match Addendum 2:
  - KB_1 2-COV "— (3 UNSAT)";
  - KB_5 2-COV "— (3 UNSAT)";
  - KB_3 2-COV F1_std .818 (1 UNSAT);
  - KB_4 2-COV .877 (1 UNSAT).
- **A4 (combined):**
  - the ConGen F1_std range over defined cells is 0.552-0.951;
  - significance (ii) is 23 of 26, median 0.352, p 9.8e-7, as in Addendum 2;
  - comparison (i) is 26/26, median 0.777.
- **A5 (no change to R1):**
  - `rtk proxy git status --porcelain -- data/results_sosym_r1` is empty after the phase. This also covers untracked files; plain `git diff` is rewritten by the rtk hook. <!-- Red team #8 -->
  - `apps/sosym_r1/check_paper_tables.py` (default tree) still passes on the submitted tables.
- **Mismatches:** if any expected value is not reproduced, the phase stops and reports the cell, the expected value and the obtained value. Neither side is adjusted.

## Result files that change
- **New:**
  - `data/results_sosym_r2/r1_rescore/**` (copies, configs, tables, `rescore_check.*`);
  - `apps/sosym_r2/r1_rescore_check.py`.
- **Modified (additive flag only):** the three `apps/sosym_r1/*` readers in step 3.
- **Manuscript cells that will change** (input for Cowork, not edited here):
  - `tab:comparison_strategies`: P and F1, 26 of 28 cells each;
  - `tab:iterative_semantic`: F1;
  - the abstract and l.940 ranges;
  - the significance prose ("27 of 28", "all p < 10⁻⁷").
  - `apps/sosym_r1/check_paper_numbers.py:62-70,323-326` pins the published values. It is run on the default tree only. On the re-scored tree it is expected to report exactly the listed cells.
