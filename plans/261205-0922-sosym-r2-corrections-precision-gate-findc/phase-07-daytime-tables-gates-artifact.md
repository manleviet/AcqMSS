---
phase: 7
title: "Phase 7: Daytime untimed work: C9, model table, precision readers, layout A, significance, R2 keep-list"
status: in-progress
priority: P1
effort: "about 6 h of code; no machine time that reports a runtime"
dependencies: [1, 2, 3, 6]
---

# Phase 7: Daytime untimed work

## Goal
Six pieces of work that need no QuAcq or ConGen fold, and that report no runtime, done on the office-hours machine while the v2y sweep is idle:
1. **Rd2-R3-C9:** how many features the sampler fixes at the start of each configuration, per strategy, from the code. Answer only; no code change.
2. **Model summary table:** seven rows with the columns features, |C_tau|, |B|, constraints outside the bias, and source. A script generates it from committed inputs.
3. **Semantic-precision readers:** every script that reads semantic precision becomes safe for empty values (precision None on an empty KB) and for unusable folds. Each fix has a test that fails on the current code.
4. **Layout A generator (decision D10, 2026-12-05):** the four wide tables are transposed, the three long tables go to an appendix, and a per-strategy summary table is added. It runs on what exists now. Missing KB5 to KB7 baseline cells show as pending, never as zero.
5. **Significance tests on seven KBs:** the script is extended and run as a dry run on what is done now. The official run waits for the sweep and for the one-pass re-score.
6. **R2 artifact keep-list:** a keep-list for a new `sosym-r2` target that drops the four files deleted in `3163d3f`, and `carve.sh` fails on any keep-list entry that matches no tracked file. No carve and no tag.

**Requested by Viet-Man on 2026-12-09, item B of the 12:18 message.** Phase 6 is accepted in the same message; its wording decisions are recorded in [phase 6](./phase-06-side-experiments.md#wording-decisions-viet-man-2026-12-09-after-the-run).

## Rules for this phase
- **Untimed only.** No QuAcq or ConGen fold runs, and nothing that reports a runtime. Tests, table generation and the significance dry run are allowed during office hours.
- **Stop by 16:10.** Nothing of this phase is running at 16:10, so the v2y sweep starts at 16:40 (fallback 17:41) on an idle machine. Nothing of this phase runs while a sweep fold runs. Work left at 16:10 continues in the next office-hours window.
- **Frozen files.** `conacq/` is not touched. Neither are the modules the sweep imports or launches, measured by importing `apps.sosym_r2.quacq_sweep` and `apps.run_cv` and listing what loads from the repository:
  - `apps/__init__.py`, `apps/_harness.py`, `apps/run_cv.py`, `apps/run_compare.py`
  - `apps/sosym_r2/__init__.py`, `interactive_units.py`, `quacq_soundness.py`, `quacq_unit_table.py`, `quacq_sweep.py`

  `apps/run_compare.py` reads semantic precision in three places. If one of them is unsafe, it is recorded in the report and fixed after the sweep, not now.
- **Round 1 outputs stay byte-identical.** Every changed script that runs on `data/results_sosym_r1` gives the same output before and after the change. Round 1's tables, gates and its keep-list (`release/sosym-r1/`) do not change.
- **Commits:** code with its tests, data, and plan/report are separate commits. No push. `data/results_conmin_r1/` and `plans/handoffs/` are never committed. Messages end with the session line.

## Items in order
The order keeps every finished item committed, so stopping at 16:10 leaves no half-done item. Item 4 is the largest and the one most likely to continue tomorrow.

| # | Item | Estimate | Depends on |
|---|---|---|---|
| 1 | C9 answer | 0.3 h | none |
| 3 | Precision readers | 1.2 h | none |
| 2 | Model summary table | 0.6 h | none |
| 5 | Significance on seven KBs | 0.8 h | none |
| 4 | Layout A generator | 2.5 h | 2 (its first table), 5 (the significance fragment) |
| 6 | R2 keep-list | 0.8 h | 2, 4 and 5, which add files the keep-list must list |

Items 3, 5 and 6 own disjoint files and may be given to parallel subagents. Item 6 then finishes last, after the files of items 2, 4 and 5 exist.

---

## 1. Rd2-R3-C9: features fixed by the sampler
**What the reviewer is answered.** The article (p. 17, ll. 29-30) says a positive example is made by "fixing a random subset of the features to random values and letting the oracle complete the assignment". The reviewer asks how many.

**Found while planning, to be confirmed in the report:**

| Strategy | Code path | Features fixed before completion |
|---|---|---|
| RS(n), RS(2n), RS(3n), RS(m) | `apps/generate_examples.py:91-93` → `ControlledRandomSamplingGenerator` → `conacq/example_generators/base.py:62-80` | k drawn uniformly from 0 to ⌊n/2⌋ (`base.py:77`, `randint(0, len // 2)`), each set to a random value; n = number of features |
| FF | `apps/generate_examples.py:98-100` → `conacq/example_generators/feature_frequency.py:195-225` | 1 target feature plus min(⌊(n−1)/3⌋, 5) others (`feature_frequency.py:216-219`), so at most 6; falls back to the target alone if the oracle cannot complete |
| 2-COV | `apps/generate_examples.py:95-96` → `conacq/example_generators/nwise_coverage.py` | none: rows come from `AllPairs` over the feature domains, with no oracle completion |

**Steps:**
1. Confirm that `ControlledRandomSamplingGenerator` builds its positives through `_generate_valid_config`, and its negatives as random complete assignments.
2. Confirm that the committed example sets were generated by this code: compare `git log` of the three generator files with the generation logs (`data/results_sosym_r2/inputs/generate_examples.log` for KB6 and KB7, and the Round 1 example provenance for KB1 to KB5).
3. Record what `complete_configuration` does with a partial that cannot be completed (`feature_frequency.py:158-160` says it falls back to any valid configuration). This decides whether "fixed" holds for every positive.
4. Write the count, the rule and file:line in the phase report. No code change.

**Acceptance:** the report states, per strategy, the count, the rule and file:line, and whether the committed example sets were made by that code.

## 2. Model summary table (seven rows)
**Columns:** KB label, #features, |C_tau|, |B|, constraints outside the bias, source.

**Inputs (all committed):**
- `data/results_sosym_r2/candidates/candidates.csv`, written by `apps/sosym_r2/candidate_table.py`. Rows: role `evaluated` for KB1 to KB5 (`source_path` `data/fms/<stem>.uvl`); `Mendonca2009-1204` (family `systems_software/ubuntu`) for KB6; `Mendonca2009` (family `finance/decisional`) for KB7. Values found while planning: outside the bias 0, 0, 0, 1, 9, 19, 0.
- Cross-checks against the files the runs used:
  - |B| and #features against `data/bias/<stem>-bias-stats.txt` (KB1 to KB5) and `data/results_sosym_r2/inputs/bias/<stem>-bias-stats.txt` (KB6, KB7).
  - |C_tau| against `target_constraints()` (`apps/sosym_r1/paper_tables/fragments_congen.py:29`), counted from `data/fms/<stem>.uvl`.
  - A mismatch stops the script; no cell is written.
- Source: UVLHub for KB1 to KB5 and S.P.L.O.T., via the SoftVarE benchmark, for KB6 and KB7, as `data/fms/SOURCES.md` states. The strings live in the seven-KB vocabulary of item 4, not in the script.

**Output:** the fragment `tab_fm_summary.tex` of item 4's generator, plus a Markdown copy for checking. Item 4 calls this function; there is one implementation.

**Tests (written first):**
- Seven rows in the frozen order, and KB1 to KB5's #features, |C_tau| and |B| equal Round 1's `tab_fm_summary.tex`.
- A tampered |B| in a copy of the bias statistics stops the script.

**Acceptance:** generated from committed inputs; KB6 = 267, 265, 10,820, 19; KB7 = 142, 114, 13,732, 0, matching decision D8.

## 3. Semantic-precision readers
**The rule, the same one the paper-table readers already apply** (`apps/sosym_r1/paper_tables/read_results.py:46-53, 96-100`):
- An unusable fold (`evaluation.usable` is false) is left out of every quality mean and counted.
- A precision of None (empty KB) is left out of the precision mean and counted. It is never read as 0.
- A cell with no value left prints as undefined (`--`), never as 0.000.

**Scripts in scope.** Found while planning by searching for reads of `precision` and of the `semantic` tier:
- **Named by Viet-Man:**
  - `apps/extract_results.py:253, 322, 358-366, 445-449`, where `.get('precision', 0.0)` turns a missing value into 0;
  - `apps/sosym_r1/revision_headline_claims.py:91`, which takes the mean over all folds;
  - `apps/sosym_r1/revision_minimal_review.py:200, 214`, which indexes `['semantic']['metrics']['precision']` and raises on an unusable fold.
- **Gates that quote the article and read the semantic tier:**
  - `apps/sosym_r1/check_paper_numbers.py`
  - `apps/sosym_r1/revision_ne_minimization.py`
  - `apps/sosym_r1/revision_order_and_working_example.py`
  - `apps/sosym_r1/revision_cabsc_condition.py`
  - `apps/sosym_r1/check_paper_tables.py`

  Each is read. Only those that fail the two cases are changed, and each is listed in the report as either changed or "already safe, because …".
- **Out of reach:** `apps/run_compare.py`, which the sweep imports (see the rules above).

**Tests (written first, in a new `tests/test_semantic_precision_readers.py`):**
- For each script in scope, a synthetic result document with one usable fold, one unusable fold (with the R2 shape `{"usable": false, "unusable_reason": ..., "scorer_commit": ...}`), and one usable fold whose precision is None.
- Run on the current code, each test fails: it raises, or it reports a mean that includes a 0. The failing output is recorded in the report.
- After the change, the means cover the usable folds with a value, and the counts of unusable and undefined folds are reported.

**Regression check:** each changed script runs on `data/results_sosym_r1` before and after the change, and the outputs are diffed. They must be identical, because Round 1 has no unusable flag and no None precision. `tests/test_t9_metrics_safety_net.py` (the `extract_results` golden) stays green. The named red-test set of the full suite is the same as before the change.

**Acceptance:** every script in scope either passes the two cases or is listed as out of reach; Round 1 outputs are identical.

## 4. Layout A generator
**Decision D10 (2026-12-05):**
- **Simple tables gain rows:** `fm_summary` (item 2), `accuracy_all`, `runtime_comparison`.
- **Four wide tables are transposed,** with KBs as rows and sampling strategies as columns: `example_sizes`, `kb_size`, `iterative_accuracy`, `iterative_semantic`.
- **Three long tables move in full to an appendix:** `AcqMssruntime`, `comparison_strategies`, `rule_learners`.
- **A new per-strategy summary table,** aggregated over the seven KBs (Rd2-R3-C7).

**Design:**
- **A new package, `apps/sosym_r2/paper_tables/`.** Round 1's generator (`apps/sosym_r1/make_paper_tables.py` and `apps/sosym_r1/paper_tables/`) and its gate stay as they are, so Round 1's fragments stay reproducible. The new package reuses Round 1's LaTeX helpers (`latex.py`) and aggregations (`ResultTree`, `usable`, `mean_sd`); it does not copy them.
- **Seven-KB vocabulary.** KB1 to KB5 keep their labels and order (frozen numbering). KB6 = `ubuntu-12.04` (Ubuntu) and KB7 = `decisional` (Decisional) are appended, each with its source string. The planned units are listed explicitly, never derived from the disk:
  - Not run: BusyBox RS(2n) and RS(3n), as in Round 1.
  - Pending: a planned unit whose file is not there yet. It renders as `pending`, a third marker beside `n/a` (not run) and `--` (undefined), and never as 0.
- **A layered tree.** One resolver per kind of result, each naming its committed source:

  | Result | KB1 to KB5 | KB6, KB7 |
  |---|---|---|
  | ConGen | `data/results_sosym_r2/r1_rescore/congen/` | `data/results_sosym_r2/congen/<kb>/congen/` |
  | Iterative (QuAcq) | `data/results_sosym_r2/interactive/<variant>/` | `data/results_sosym_r2/interactive/<variant>/` |
  | Rule learners | Round 1 baselines as re-scored in phase 3 | `data/results_sosym_r2/baselines/baselines.json` |

  The KB7 RS(n) rule-learner row is printed with the mark "1 of 3 folds" (phase 6, decision 3).
- **The variant read for the iterative tables is a parameter,** `v2y` by default. Until the one-pass re-score (phase 5), the iterative cells come from the files as they stand, and the output's provenance says "before the one-pass re-score". Which variant the article prints is an open question; see the end of this file.
- **Per-strategy summary.** One row per sampling strategy. Per strategy, the columns are:
  - ConGen accuracy and semantic P, R, F1;
  - iterative semantic F1 for both modes;
  - the number of KBs that contribute.

  Each value is the mean over KBs of the per-KB fold mean, over usable folds. A KB whose unit is not run is left out and counted. A KB whose unit is pending makes the cell `pending`, so a partial mean is never printed as if it were complete. The columns are an open question; see the end of this file.
- **CLI:** `python -m apps.sosym_r2.paper_tables --out data/results_sosym_r2/tables/paper [--variant v2y]`. It writes the fragments and a `PROVENANCE.json` with the HEAD commit, the source of each resolver, the variant, the pending units, and `status: provisional` while any unit is pending.

**Tests (written first, `tests/test_paper_tables_r2.py`):**
- A transposed table has 7 rows and 6 strategy columns. Every KB1 to KB5 cell equals the corresponding cell of `data/results_sosym_r2/r1_rescore/tables/paper/`, read across the transposition.
- A pending unit renders `pending` in every table and in the summary row of its strategy; it never renders as 0.000 or 0.
- BusyBox RS(2n) and RS(3n) render `n/a`.
- The summary row of a strategy with all seven KBs present equals the hand-computed mean of the per-KB means on a synthetic tree.
- Unusable folds are counted and left out (reuses item 3's rule).

**Run now:** on what exists, written to `data/results_sosym_r2/tables/paper/`, committed as data marked provisional.

**Acceptance:** all fragments are written; no cell for a pending unit is a number; KB1 to KB5 equal the re-scored Round 1 tables; the provenance lists every pending unit.

## 5. Significance tests on seven KBs
**Today:** `apps/sosym_r1/significance_tests.py:83-146` reads one tree (`<tree>/congen/*.json`, `<tree>/interactive/*_example_{only,first}.json`). `check_paper_numbers.py` and `make_paper_tables.py` call `compute()`.

**Change:**
- `compute()` takes an optional cell resolver. With none, it reads one tree exactly as now, so Round 1's output and its gate are unchanged.
- The seven-KB resolver is item 4's layered tree, so the tables and the tests read the same files.
- `cell_mean` leaves unusable folds out explicitly instead of through a missing tier, and reports per cell how many were left out.
- A pair is formed only when both of its cells are complete. A cell that is pending or not run is left out and listed by name in the output (`excluded: [...]`), so the n of each claim can be checked.
- The KB7 RS(n) rule-learner exclusion does not apply here: no claim uses the rule learners.
- CLI: `--seven-kb [--variant v2y] [--out FILE]`.

**Tests (written first, added to a new `tests/test_significance_seven_kbs.py`):**
- With no resolver, the output equals the committed `data/results_sosym_r1/tables/significance.md` values.
- A pending cell is excluded and named, and n drops by one.
- An unusable fold changes the cell mean only through the usable folds.

**Dry run now:** written to `data/results_sosym_r2/tables/significance_dry_run.txt`, headed "DRY RUN: KB5 to KB7 iterative cells pending; before the one-pass re-score", and committed as data.

**Acceptance:** Round 1's significance is unchanged; the dry run states n, the excluded cells and the floor p of each claim.

## 6. R2 artifact keep-list
**Found while planning:**
- `release/sosym-r1/keep-list` names four files deleted in `3163d3f`: `tests/resources/incomplete_catalog.cnf`, `tests/resources/prod_1_1.cnf`, `tests/resources/smartwatch_inconsistent.fide` and `tests/test_transformations_characterization.py`. All four now live in `../explanation` (`tests/` and `tests/resources/`).
- Two directory prefixes match no tracked file at HEAD: `conacq/config/` and `conacq/fm/`.
- `carve.sh` today matches patterns by prefix and checks only the total count (≥ 100), so a dead entry passes silently.

**Change:**
- **New target `release/sosym-r2/`** with a `keep-list` only. Patches, substitutions and PROVENANCE are written at carve time (A8), not now.
- **The keep-list starts from `release/sosym-r1/keep-list`:**
  - It drops the four deleted files, with a comment naming `3163d3f` and their new home in `../explanation`.
  - It drops `conacq/config/` and `conacq/fm/`.
  - It adds the Round 2 code, tests and data that the article and its gates read: `apps/sosym_r2/` file by file (no bare prefix without a justifying comment, which carve already enforces), the Phase 1 to 7 tests, and the committed R2 result files.
- **Each new entry is justified the way R1's are,** in particular `data/results_sosym_r2/` paths, so that logs, scratch and `interactive/logs` stay out.
- **A new `release/check_keep_list.py <target>`, called by `carve.sh` in step 1:**
  - It fails, naming every keep-list entry that matches no file in `git ls-files`.
  - It runs the existing checks unchanged.
  - It also checks that every repository-local import of a kept `.py` file is itself kept, so a new `conacq` module missing from the list fails here rather than in the carved artifact. This is an import check, not a carve.
- **Consequence:** carving `sosym-r1` from HEAD now fails on its six dead entries. That is correct; `sosym-r1` is re-carved from its source commit `101b73b`, as its PROVENANCE says.

**Tests (written first, `tests/test_release_keep_list.py`):**
- A temporary keep-list with an entry that matches nothing fails, and the entry is named.
- `release/sosym-r2/keep-list` passes.
- `release/sosym-r1/keep-list` fails at HEAD and names exactly the six dead entries.
- A temporary keep-list missing a module that a kept file imports fails, and the module is named.

No `carve.sh` run with an output directory, and no tag.

**Acceptance:** the check passes on `sosym-r2` and fails on a missing entry; no carve has run.

---

## Validation
- The narrowest tests first: each item's new test file, red before the change and green after.
- Then the full suite: `PYTHONPATH=. uv run --no-sync pytest tests/ -q`. The red-test names after the change are the same set as before. The baseline is 593 passed + 1 skipped at the commit before this phase; it is measured at the start and the count and commit are recorded.
- PyCharm `lint_files` on every changed source file, if the IDE is connected.
- Round 1 byte-identity, for every changed script that has a Round 1 run.

## Report
`reports/phase-07-daytime-work-report.md`, containing:
- the C9 answer;
- the precision-reader list, each script either changed or "safe, because";
- the run_compare finding, if any;
- the paths of the provisional tables and of the significance dry run;
- the keep-list diff against R1.

## Risks
| Risk | Mitigation |
|---|---|
| Item 4 does not finish by 16:10 | Items are ordered and committed one by one; item 4 continues in the next office-hours window, never beside a sweep fold |
| A provisional table is mistaken for the final one | `PROVENANCE.json` says `status: provisional` and lists the pending units; the significance file is headed DRY RUN |
| Changing a Round 1 gate changes a Round 1 number | Byte-identity check on `data/results_sosym_r1` for every changed script |
| `run_compare` has an unsafe reader that the sweep uses | Recorded, not fixed, until the sweep has finished |
| The R2 keep-list misses a module | The import check in `check_keep_list.py` |

## Rollback
Each item is its own commit (code, then data), so any item reverts alone. No committed result is modified; the new outputs are new files under `data/results_sosym_r2/tables/`.

## Decisions (Viet-Man, 2026-12-09 12:36)
Approved as written at `420de3e`. Order 1, 3, 2, 5, 4, 6, one commit per item, stop at 16:10.
1. **Per-strategy summary table (C7):** the proposed columns, plus two more: usable folds per strategy, summed over the KBs, and the mean number of queries of example-first. The same rule holds: a strategy with a pending KB prints `pending`.
2. **Variant:** v2y for every cell, in the main tables and in the significance tests. v2 and the first-collapse snapshot go to a separate sensitivity table (KB4, KB5, KB6), generated by the same package and kept out of every significance claim.
3. **Model table:** the domain column is kept, beside the source.
4. **`run_compare.py`:** its precision issue is recorded now and fixed only after the sweep has finished.

The questions as they were put follow.

### Open questions for Viet-Man (answered above)
1. **The per-strategy summary table (Rd2-R3-C7):** are these the columns? ConGen accuracy and semantic P/R/F1, iterative semantic F1 for both modes, and the number of KBs. Each is a mean over KBs of the per-KB fold mean. A strategy with a pending KB prints `pending`, not a partial mean.
2. **Which QuAcq variant the iterative tables and the significance claims read:** v2y everywhere, or v2 for the cells where v2y collapsed (hub A5)? The generator takes it as a parameter. The dry run uses v2y.
3. **The model table:** is the domain column dropped, as your column list suggests, or kept beside source?
