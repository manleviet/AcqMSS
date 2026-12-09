# Phase 7 report: daytime untimed work

Plan: [phase 7](../phase-07-daytime-tables-gates-artifact.md). Items are reported in the order they were done (1, 3, 2, 5, 4, 6).

**Outcome.** All six items are done and committed, finishing at 14:05, ahead of the 16:10 stop. No timed fold, `conacq/` change or frozen module was involved. The full suite gives 682 passed and 1 skipped (the known t9 skip), with no red test: the baseline was 643 and 1, and the 39 added tests are all new.

Two results need a decision on wording, not on code:
- **Claim 1b reverses under v2y.** Iterative QuAcq with the oracle beats ConGen on 23 of 23 cells (item 5).
- **Claim 2 cannot exceed n = 3.** The four 2-COV ConGen cells are wholly unusable.

| Item | Commits |
|---|---|
| 1 C9 sampler | `150f939` |
| 3 precision readers | `f5f30ef` |
| 2 model summary | `8d164e2`, `3864cad` |
| 5 significance | `d8d5ebd`, `c78f2c4` |
| 4 layout A | `188ff5d`, `a81da96` |
| 6 keep-list | `2a4772b` |

## 1. Rd2-R3-C9: features fixed by the sampler

### The rule in the code

| Strategy | Code path | Features fixed before the oracle completes the configuration |
|---|---|---|
| RS(n), RS(2n), RS(3n), RS(m) | `apps/generate_examples.py:91-93` → `ControlledRandomSamplingGenerator.generate` (`conacq/example_generators/random_sampling.py:243-255`) → `ExampleGenerator._generate_valid_config` (`conacq/example_generators/base.py:62-80`) | k features, k drawn uniformly from 0 to ⌊n/2⌋ (`base.py:77`, `randint(0, len // 2)`), chosen at random and each set to a random value (`base.py:78`). n is the number of features. |
| FF | `apps/generate_examples.py:98-100` → `FeatureFrequencyGenerator._generate_valid_config_for_coverage` (`conacq/example_generators/feature_frequency.py:195-225`) | One target feature, the (feature, value) pair still uncovered, plus min(⌊(n−1)/3⌋, 5) other features at random values (`feature_frequency.py:214-219`). That is 1 to 6 features: 5 on KB1, 6 on every other KB. If no completion exists, it retries with the target alone (`:222-224`). |
| 2-COV | `apps/generate_examples.py:95-96` → `TwoCoverageGenerator` (`conacq/example_generators/nwise_coverage.py:39-66`) | None. The rows come from `AllPairs` over the feature domains, with no oracle completion. |

Negative examples fix nothing: RS draws a random complete assignment and keeps it if the model rejects it (`random_sampling.py:257-275`).

### The fallback, which the article's sentence does not mention
`FMOracle.complete_configuration` (`conacq/oracle/fm/oracle.py:146-185`) solves under the fixed values as assumptions. **If that is unsatisfiable, it solves again without them and returns that model** (`oracle.py:179-181`). The positive example then does not honour the values that were fixed. Because the solver is the one that has just failed, the second model is not a fixed configuration, so different fallbacks give different positives.

Both the rule and the fallback are unchanged since the KB1 to KB5 example sets were generated:
- At `ee28864` (2026-02-12), `acqmss/testcases/generators/base.py:77-104` has the same `randint(0, len // 2)`, the same assumptions and the same fallback.
- `d9cc292` (2026-07-13) only moved the draws from the global `random` stream to a per-instance `random.Random(seed)`.

### Measured on the committed example sets
Every committed example set was replayed with its recorded seed (82) at HEAD, with `complete_configuration` wrapped to count; no repository code was changed. The scripts and their raw output are in [`c9-sampler/`](./c9-sampler/). In all 13 sets replayed, the regenerated positives equal the committed ones exactly, so the committed sets were made by this code.

**RS(n): how many kept positives honour the fixed values** (a "fallback" positive ignores them):

| KB | n | cap ⌊n/2⌋ | kept positives | from the fallback | honouring the fixed values | k of those: median, max |
|---|---:|---:|---:|---:|---:|---|
| KB1 REAL-FM-7 | 14 | 7 | 13 | 8 | 5 | 1, 7 |
| KB2 FQA | 179 | 89 | 162 | 132 | 30 | 9, 29 |
| KB3 Arcade | 65 | 32 | 59 | 50 | 9 | 5, 15 |
| KB4 REAL-FM-4 | 291 | 145 | 262 | 244 | 18 | 5, 35 |
| KB5 BusyBox | 854 | 427 | 769 | 707 | 62 | 16, 124 |
| KB6 Ubuntu | 267 | 133 | 241 | 224 | 17 | 6, 22 |
| KB7 Decisional | 142 | 71 | 128 | 105 | 23 | 8, 45 |

So 62 % (KB1) to 93 % (KB4, KB6) of the RS(n) positives come from the fallback. On those, the positive is the solver's model after an unsatisfiable assumption set, not a completion of the fixed values. Only RS(n) was replayed; RS(2n), RS(3n) and RS(m) use the same code path.

**FF: kept positives by what they honour:**

| KB | kept positives | all fixed values (target + extras) | target only | neither (oracle fallback) |
|---|---:|---:|---:|---:|
| KB1 | 6 | 2 | 4 | 0 |
| KB2 | 63 | 55 | 7 | 1 |
| KB3 | 25 | 6 | 17 | 2 |
| KB4 | 106 | 68 | 31 | 7 |
| KB6 | 76 | 65 | 10 | 1 |
| KB7 | 59 | 41 | 16 | 2 |

KB5 FF was not replayed (10n = 8,540 example budget, too long for this window).

### Answer for the reviewer, as the code supports it
- **RS:** for each positive example, k features are fixed to random values, with k uniform in 0 to ⌊n/2⌋, and the oracle completes the rest. If those values admit no valid configuration, the oracle returns a valid configuration that ignores them. On our models, this is the case for most positives (62-93 % for RS(n)).
- **FF:** 1 target feature plus up to 5 others (at most 6) are fixed. If no completion exists, only the target is kept, and failing that, any valid configuration.
- **2-COV:** no feature is fixed; the pairwise rows are taken as they are.
- **Negative examples:** no feature is fixed; they are random complete assignments rejected by the model.

How the article phrases this is Viet-Man's decision. The current sentence ("fixing a random subset of the features to random values and letting the oracle complete the assignment") is true of the code path, but not of most RS positives.

## 3. Semantic-precision readers
Commit `f5f30ef`. Five readers were unsafe and three were already safe.

| Script | Before | Now |
|---|---|---|
| `apps/extract_results.py` | an unusable fold entered accuracy and the tier means; None precision crashed a format string | quality means over usable folds only, None left out, both counted, `--` where nothing is left; a table of excluded folds prints only when a count is nonzero |
| `revision_headline_claims.py` | `KeyError: 'semantic'`; `TypeError` in `statistics.mean` | usable folds only, None left out and counted |
| `revision_minimal_review.py` | `KeyError: 'description'`; `TypeError` | cost reads keep every fold, quality reads use usable folds |
| `revision_order_and_working_example.py` | `f1(None, r)` raised `TypeError` | `f1` returns 0.0 (the empty-KB rule); unusable rows and folds left out |
| `revision_cabsc_condition.py` | the \|B'\| and \|KB\| means included an unusable fold; `f1` `TypeError` | same fixes; equivalence still counts every fold |
| `check_paper_tables.py`, `check_paper_numbers.py`, `revision_ne_minimization.py` | already safe for precision | unchanged |

- **Tests:** `tests/test_semantic_precision_readers.py`, 13 tests, each failing on the old code with the error above.
- **Round 1 unchanged, byte for byte:** extract_results on `data/results_sosym_r1` and on `data/results/congen` (the t9 tree), `check_paper_numbers.py` (491 numbers), `check_paper_tables.py`, and the 371-assertion revision mutation gate (62 min a run).
- **`run_compare.py` (read, not changed):** no unsafe reader. Its three precision reads go through `_fmt_rate`, which prints `—` for None (`:63`, used at `:109`, `:420` and in the summary log), and `compute_summary` (`:190-203`) skips unusable folds, leaves None precision out and records `n_precision_defined`. So the planned post-sweep fix is not needed. One nit: `m.get('recall', 0.0)` at `:197` defaults a missing key, never a None.
- **Left as they are (not precision readers):**
  - `revision_ne_minimization._recall` raises on an unusable fold instead of leaving it out; it reads only Round 1 trees, which carry no flag.
  - `check_paper_numbers.py` section 4 would count unusable folds in accuracy if `--tree` pointed at an R2 tree.

## 2. Model summary table
Commits `8d164e2` (code and tests) and `3864cad` (table).

- **Generator:** `apps/sosym_r2/paper_tables/model_summary.py`, run as `python -m apps.sosym_r2.paper_tables.model_summary`. It writes `data/results_sosym_r2/tables/paper/tab_fm_summary.{tex,md}`.
- **Source of each value:** the committed `data/results_sosym_r2/candidates/candidates.csv`. One row per KB:
  - KB1 to KB5: role `evaluated`, `source_path` `data/fms/<stem>.uvl`;
  - KB6 and KB7: role `candidate`, identified by their SoftVarE benchmark path.
- **Cross-checks:** #features and |B| are checked against the bias statistics the runs used (`data/bias`, `data/results_sosym_r2/inputs/bias`), and |C_tau| against the count from the UVL. A mismatch raises `Mismatch` and no cell is written; a test tampers with a copy of `fqa-bias-stats.txt` to prove it.
- **Columns:** #features, |C_tau|, |B|, constraints outside the bias, domain (kept, decision 3), and source. For KB6 and KB7 the domain is the benchmark's own domain folder ("systems software", "finance"). The sources are UVLHub for KB1 to KB5 and S.P.L.O.T. (SoftVarE) for KB6 and KB7, as `data/fms/SOURCES.md` states.

| KB | #features | \|C_tau\| | \|B\| | outside the bias | domain | source |
|---|---:|---:|---:|---:|---|---|
| KB1 (REAL-FM-7) | 14 | 13 | 295 | 0 | IDE plugins | UVLHub |
| KB2 (FQA) | 179 | 102 | 459 | 0 | quality attributes | UVLHub |
| KB3 (Arcade) | 65 | 70 | 1,755 | 0 | arcade game SPL | UVLHub |
| KB4 (REAL-FM-4) | 291 | 219 | 2,079 | 1 | e-shop | UVLHub |
| KB5 (BusyBox) | 854 | 905 | 6,635 | 9 | embedded Unix tool suite | UVLHub |
| KB6 (Ubuntu) | 267 | 265 | 10,820 | 19 | systems software | S.P.L.O.T. (SoftVarE) |
| KB7 (Decisional) | 142 | 114 | 13,732 | 0 | finance | S.P.L.O.T. (SoftVarE) |

KB1 to KB5 equal Round 1's `tab_fm_summary.tex`; KB6 and KB7 match decision D8.

## 5. Significance tests on seven KBs (dry run)
Commits `d8d5ebd` (code, tests and `tree.py`, the resolver it reads) and `c78f2c4` (dry run).

- **Script:** `apps/sosym_r1/significance_tests.py` gains a cell resolver.
  - With none, it reads one tree as before. Round 1's output is byte-identical to `data/results_sosym_r1/tables/significance.md`, and the same holds on `r1_rescore`.
  - `check_paper_numbers.py` (491 numbers) and `check_paper_tables.py` still pass.
- **Seven-KB resolver (`--seven-kb`):**
  - It reads the same files as the tables (`SevenKBTree`, v2y).
  - A cell counts only when its unit is done and scored. Pending and not-run cells are excluded and named per claim.
  - Unusable folds are left out explicitly and counted.
- **Tests:** `tests/test_significance_seven_kbs.py`, 6 tests, all red before the change.
- **Dry run:** `data/results_sosym_r2/tables/significance_dry_run.txt`, headed DRY RUN.

| Claim | n | median Δ | wins | p (floor) | Holm | Note |
|---|---:|---:|---:|---|---|---|
| 1a ConGen > iterative, no oracle | 23 | +0.748 | 23/23 | 2.4e-7 (floor) | reject | |
| **1b ConGen > iterative, with oracle** | 23 | **−0.162** | **0/23** | 2.4e-7 (floor) | reject | **opposite direction** |
| 3 semantic tier > description tier | 36 | +0.311 | 36/36 | 2.9e-11 (floor) | reject | |
| 5 oracle helps the baseline | 24 | +0.906 | 24/24 | 1.2e-7 | reject | one tie: exact test flagged invalid |
| 2 2-COV > random sampling | 3 | +0.043 | 2/3 | 0.75 (floor 0.25) | not tested | untestable at n = 3 |

**Two findings for Viet-Man:**
- **Claim 1b reverses under v2y.**
  - With the faithful FindC, example-first QuAcq beats ConGen on every one of the 23 KB1 to KB4 cells; on KB4, for example, it reaches semantic F1 0.999 with about 4,600 queries.
  - In Round 1 (the submitted QuAcq), ConGen won 27 of 28.
  - The files are read before the one-pass re-score, and the scoring decision (delivered theory with its fallback clauses) applies to them.
  - This changes the article's comparison claim; the wording is Viet-Man's decision.
- **Claim 2 stays at n = 3 after the sweep.** The 2-COV ConGen cells of KB1, KB5, KB6 and KB7 have all three folds unusable. Only the ConGen cells, not the sweep, could raise this n.

## 4. Layout A generator
Commits `188ff5d` (code and tests) and `a81da96` (provisional fragments and `PROVENANCE.json`).

- **Package:** `apps/sosym_r2/paper_tables/`, run as `python -m apps.sosym_r2.paper_tables [--variant v2y]`. Its modules:
  - `vocabulary.py`: the seven KBs, their sources, and the main variant (v2y);
  - `tree.py`: `SevenKBTree`, one resolver per kind of result;
  - `model_summary.py`;
  - `fragments.py`: the layout A builders;
  - `__main__.py`: writes the fragments and `PROVENANCE.json`.
- **Unit status:**
  - A unit is `done` only when its file has three folds and every fold is scored.
  - A finished but unscored unit (BusyBox RS(n) example-only today, flagged by the significance work) is `pending`.
- **Fragments**, written to `data/results_sosym_r2/tables/paper/`:
  - Main text:
    - simple tables: `fm_summary`, `accuracy_all` and `runtime_comparison`, with seven KB columns;
    - transposed tables, with KBs as rows: `example_sizes`, `kb_size`, `iterative_accuracy`, `iterative_semantic`;
    - the new `strategy_summary`.
  - Appendix: `AcqMssruntime`, `comparison_strategies` and `rule_learners`. In `rule_learners`, KB7 RS(n) is printed as "RS($n$) (1 of 3 folds)".
  - Sensitivity: `iterative_sensitivity`, with v2y and v2, each with its delivered theory and its first-collapse snapshot, on KB4, KB5 and KB6. No significance claim reads it.
- **Strategy summary (decision 1):**
  - Columns: ConGen acc., semantic P, R and F1, example-only F1, example-first F1, example-first q, usable folds (summed over the KBs) and the number of contributing KBs.
  - Each value is the mean over KBs of the per-KB fold mean, over usable folds.
  - A pending KB makes the cell `pending`. Today every iterative column is pending, because KB5 to KB7 are not finished.
- **Three absences:** `n/a` (not run), `--` (undefined) and `pending`. None is ever printed as 0.
- **Provenance:** `PROVENANCE.json` gives `status: provisional`, the 32 pending units, every source, and the note "iterative cells are read before the one-pass re-score".
- **Tests:** `tests/test_paper_tables_r2.py`, 10 tests (the 4 model-summary tests live in `tests/test_model_summary_r2.py`, so item 2 commits on its own).
  - KB1 to KB5 of `example_sizes` and `kb_size`, and the ConGen rows of the two iterative tables, equal the re-scored Round 1 fragments, read across the transposition.
  - A pending unit renders `pending` and makes its summary column pending.
  - BusyBox RS(2n) and RS(3n) render `n/a`.
  - A summary value is the mean of the per-KB means, and unusable folds are counted.
  - A finished but unscored unit is pending.
- **Mutation check:** the layout A tests were written after the code. Five mutations were each made by hand and each caught by a failing test:
  - pending rendered as 0.000;
  - the summary taking a partial mean;
  - `kb_size` printing the wrong statistic;
  - unusable folds counted as usable;
  - unscored units counted as done.
- **Cross-check:** the v2y cells of the main tables equal the v2y delivered rows of `units.csv` (KB4: 0.999 and 0.050).

## 6. R2 keep-list
Commit `2a4772b`.

- **`release/check_keep_list.py <target|path>`** runs in `carve.sh` step 1, after the existing directory-prefix check. It fails on:
  - an entry that matches no tracked file;
  - a kept `.py` file that imports a repository module the list does not keep. Imports are read with `ast`; an import that one of the target's own patches removes is not counted, because carve applies the patches.
- **At HEAD, `sosym-r1` now fails,** as planned. Its six dead entries are the four files deleted in `3163d3f`, plus `conacq/config/` and `conacq/fm/`. It also has four missing imports that Round 1 never had: `conacq/eval/theory_consistency.py` (from `run_compare` and `cross_validation`), `apps/phase_log.py` (from `run_cv`), and `apps/sosym_r2/` (from `significance_tests`). `sosym-r1` is re-carved from `101b73b`, where neither problem exists.
- **`release/sosym-r2/keep-list`** is derived from Round 1's, and its header states every difference:
  - the six dead entries are dropped;
  - added: `conacq/eval/theory_consistency.py`, `apps/phase_log.py`, `apps/sosym_r2/` file by file, the `apps/sosym_r2/paper_tables/` package (a justified prefix), `data/results_sosym_r2/` (a justified prefix) and 23 Round 2 test files;
  - not added, with the reason written in the list: `tests/test_quacq_faithful_findc.py`, which imports the ConMin evaluator, and `tests/test_release_keep_list.py`, because `release/` never ships.
- **`release/sosym-r2/patches/`** is a copy of Round 1's 40 patches. The check reads them only for the imports they remove.
  - Five of them no longer apply at the current tree: `drop-conmin-cross-validation`, `drop-conmin-cv-dispatch`, `prose-adr-0017`, `prose-check-paper-numbers` and `repoint-t9-pins-and-drop-unshipped-adr-citation`.
  - They are refreshed when this target is carved (A8). Until then a carve stops at step 3.
- **Not done, as instructed:** no carve and no tag. `carve.sh`'s example/fold filter still reads only `data/results_sosym_r1`, and it must learn `data/results_sosym_r2/inputs` at A8.
- **Tests:** `tests/test_release_keep_list.py`, 6 tests, red before the change.

## Verification
- **Full suite:** `PYTHONPATH=. uv run --no-sync pytest tests/` gives 682 passed and 1 skipped in 6 min 3 s, on `2a4772b`. The environment is the same as the baseline's (643 passed and 1 skipped on `150f939`), and the red set is empty before and after.
- **New tests:** each was red before its change. Items 2 and 4 were tested after the code was written; for them a mutation check stood in for red-first (item 4 above).
- **Round 1 outputs:** byte-identical for `significance.md`, extract_results (two trees), `check_paper_numbers` (491), `check_paper_tables`, and the 371-assertion mutation gate.
- **IDE lint (PyCharm `lint_files`) on every changed file:**
  - It found no error that the change introduced.
  - I fixed the two unused imports it found in new code.
  - Still flagged:
    - unresolved-import errors in tests that put `apps/sosym_r1` or `release/` on `sys.path`, the same pattern the existing Round 1 tests use;
    - type-inference warnings;
    - `import argparse` and `import tomllib` unused in `extract_results.py`, both there before this phase.

## Unresolved questions
1. How should the article word claim 1b, now that v2y reverses it? And does Round 1's "ConGen beats the iterative baseline with oracle access" survive in any form?
2. Should claim 2 be dropped, or reported descriptively at n = 3? The sweep cannot raise its n.
3. Should `revision_ne_minimization._recall` and the accuracy reads of `check_paper_numbers` section 4 also leave out and count unusable folds? Neither reads precision, so both were left as they are.
4. `extract_results` replaces the stored accuracy and |KB| aggregates only when a cell has an unusable fold, which keeps Round 1 byte-identical. Is that acceptable, or should it always recompute?
5. `tests/test_quacq_faithful_findc.py` is out of the R2 artifact because it needs the ConMin evaluator. Should it be moved onto the shipped runner at A8, or stay out?

## Follow-up after acceptance (Viet-Man, 2026-12-09 14:34)
Decisions: Q1 and Q2 (claims 1b and 2) are writing decisions for Viet-Man and the claims gate, so the code and the dry-run labels stay as they are. Q5 is decided at A8.

**Q3: accuracy in `check_paper_numbers` section 4** (commit `f6b4da7`).
- The cell-by-cell comparison with the accept-everything share now leaves unusable folds out of both sides and counts them, as for the three tiers.
- On Round 1 the output is identical (491 numbers).
- A test runs the script on a synthetic tree, where the unusable fold would otherwise pull the cell below the baseline. It fails on the old code.
- `revision_ne_minimization._recall` keeps every fold. A comment now says why: it describes the preprocessing, not a delivered theory.

**Q4: recompute only where a cell has an unusable fold** (`f6b4da7`).
- A test now recomputes every committed cell that has no unusable fold (more than 200 cells in R1 and R2) and requires the stored values exactly. It caught two things:
  - **Accuracy and SD.** `statistics.mean` and `statistics.stdev` differed from the stored values in the last bit on a third of the cells. `fold_aggregates` now uses the run's own formulas (sum/len, numpy's sample SD), and mean, SD and |MSS| are now exact on every cell.
  - **|KB|, not resolved: the stored data disagrees with itself.** On 38 ConGen cells (19 in R1, 19 in R2), `performance.kb_size.n_kb_mean` is not the fold mean of `n_kb`. It is +1 on most cells and +2/3 on a few (REAL-FM-7 RS(3n) and RS(m), arcade RS(m)). The paper's |KB| is the fold mean of `len(kb_constraints)`, which equals `n_kb`. So `extract_results`, which prints the stored aggregate, differs from the paper by +1 on those cells. A cell recomputed because of an unusable fold (REAL-FM-4 2-COV, arcade 2-COV, Decisional 2-COV) is printed on the paper's basis.
  - That half of the test is a strict xfail naming the issue, so the suite stays green and the test goes red once the two values agree. Where the +1 comes from is not traced: the files enter history already re-scored at `9162802`.

**Claim 5: exact test under zero and tied differences** (commits `68243a8`, `8046199`).
- **What the INVALID mark was.** Claim 5 had no zero difference. Two cells tie in |difference|: `fqa_rs_2n` and `fqa_rs_3n`, which have the same fold values in a different order. The old counter lumped "tied/zero" together, and scipy's exact path ignores ties without a warning.
- **The rule, now the same for every claim (`signed_rank_test`):**
  - A zero difference is dropped and named (Wilcoxon's `zero_method='wilcox'`), and the test runs on the n left, stated as `n_test`.
  - Tied |differences| take mid-ranks. p comes from the exact conditional distribution of the positive-rank sum, over all 2^n sign assignments, computed by dynamic programming over doubled ranks.
  - The floor, UNTESTABLE and Holm use `n_test`.
  - The seven-KB report states the method in its header, and per claim it names the zero cells and the tied cells.
- **Checks:**
  - Without ties the new test equals scipy's `method='exact'` bit for bit, on 200 random tie-free samples.
  - With ties and zeros it equals the enumerated distribution.
  - The random test first drew samples that contained ± pairs (tied |d|); on 19 of 200 of them scipy's exact p differed from the true one by 3 to 11 %. That is the silent error the old INVALID mark guarded against.
- **Round 1 is unchanged** (it has neither zeros nor ties): `significance.md` and the `r1_rescore` output are byte-identical, and `check_paper_numbers`, `check_paper_tables` and `r1_rescore_check` pass.
- **Dry run:** claim 5 is unchanged numerically (24/24 one way, so p = 2/2^24 with or without the tie) and is no longer marked INVALID. No claim has a zero difference.
- **Tests:** 9 new in `tests/test_significance_seven_kbs.py`, all failing on the previous script.

**Suite:** 682 passed and 1 skipped, plus the 11 new tests: 693 passed, 1 skipped (t9) and 1 xfailed (the |KB| one) in 5 min 51 s on `8046199`. No red test.

### Open after the follow-up
1. Which |KB| should `extract_results` print, the stored aggregate or the paper's fold mean? And where does the +1 in the stored aggregate come from?

## Second follow-up (Viet-Man, 2026-12-09 15:17)

**1. `extract_results` printing |KB| as the per-fold mean: stopped, as instructed.**
- The paper tables (`tab_kb_size.tex`) use the per-fold mean, but the Round 1 tables `extract_results` writes do not. `data/results_sosym_r1/tables/results_tables.{md,tex}` (from `reproduce_tables_sosym.sh` step 4) print the stored `n_kb_mean`.
- HEAD regenerates both files byte-identical.
- With the per-fold mean, 38 lines of the `.md` and 42 of the `.tex` change: the |KB| and reduction columns of the 19 affected R1 cells. For example, KB1 RS(3n) goes from 13.7 to 13.0, KB1 2-COV from 9.7 to 8.7, KB1 FF from 17.0 to 16.0.
- The change was tried in the working tree and reverted; nothing was committed. The strict xfail stays.
- Waiting on a decision: regenerate the R1 file, or apply the rule from Round 2 on.

**2. The +1 in `n_kb_mean`: the cause is found, read-only.**
- **The two writers:**
  - `performance.kb_size.n_kb_mean` is the fold mean of the run metric `n_kb`. That metric comes from `collect(..., extra={'n_kb': result.n_kb})` at `conacq/runners/congen_runner.py:195-199`, declared at `conacq/runners/metrics.py:99` and aggregated at `cross_validation.py:333`. `result.n_kb` is `len(kb)` of Reduce's output (`conacq/algorithms/acqmss/congen.py:144`). Reduce's output is NE + B′, so it includes the memorized ¬e⁻ facts that survived Reduce.
  - The fold's `statistics.n_kb` is `len(kb_names)` (`congen_runner.py:230`), the learned bias constraints only, with `n_ne = len(ne_names)` beside it (`:231`). `kb_constraints` is written from the same `kb_names`.
- **What differs:** only the surviving NE facts. The root clause, fallback clauses, redundant constraints and duplicates are counted the same way on both sides, and neither side drops unusable folds.
- **Check:** `mean(len(kb_constraints) + len(ne_constraints))` equals the stored `n_kb_mean` in 191 of 191 committed CV files under `data/`, with nothing unexplained.
- **Why a fold is +0 or +1:** since `faa00ef` the training NE are reduced first and discharge each other, so each fold keeps 0 or 1.
  - A fold shows +0 when its NE were all entailed: every fqa and ubuntu-12.04 fold, REAL-FM-7 RS(n) and RS(2n), and RS(m) folds 1 and 2 of REAL-FM-4 and Decisional.
  - Or when it had no training negatives: RS(m) fold 0 on every model. That is why REAL-FM-7 RS(m) and arcade RS(m) show +2/3.
- **Introduced by `ff4566b`** (2026-08-23, "report memorized ¬e⁻ apart from the learned bias constraints"):
  - It split `kb_names` from `ne_names` and made the fold statistics count B′ only.
  - It left the `collect()` extra feeding `len(NE + B′)`, which dates from `20cfae8`, when `kb_constraints` still included NE.
  - The gap is already in the pre-re-score originals (`data/results_sosym/congen`, `52af7c3`). Neither re-score touched `kb_constraints`, `ne_constraints`, `statistics` or `performance`.
- **Paper impact:** none, since every paper reader counts `len(kb_constraints)`. Only the `performance` block (aggregate and per fold) and `extract_results` carry the +1.
- No data was rewritten. The cause goes into the artifact notes when the stored aggregate is fixed at the one-pass re-score.
- **Side finding, closed.** In 29 of the 69 surviving NE facts, the NE's blocking clause equals the root unit clause. Viet-Man confirmed this is the designed consequence of the Round 1 fix to Reduce's background knowledge, `012ce31` (C7, shared ConGen prep, after ConMin's `a8a884f`), and `test_ne_split_out_of_kb_names` states it. Nothing to investigate.

**3. Round 1 significance and the scipy tie issue: not affected.** No Round 1 claim (1a, 1b, 3, 5, 2) has a zero or tied |difference|, in either `data/results_sosym_r1` or `r1_rescore`. So every p-value printed in Round 1 is the exact test's own.

## |KB| from Round 2 on (Viet-Man, 2026-12-09 15:29)
- **`--kb-size`.** `apps/extract_results.py` takes `--kb-size {fold-mean,stored}`.
  - The default, `fold-mean`, prints |KB| as the fold mean of `statistics.n_kb` over usable folds, as the article does.
  - `reproduce_tables_sosym.sh` passes `--kb-size stored`, so Round 1's `results_tables.{md,tex}` regenerate byte-identical. A test checks this.
- **Tests.** They replace the strict xfail and failed on the previous code.
  - One pins Round 1 to the stored aggregate: on all 28 cells it equals the fold mean of kb + retained NE, and 19 of those cells differ from the article's |KB|.
  - One checks that on every Round 2 cell |KB| is the per-fold mean over usable folds. It covers both the cells with retained NE and those with unusable folds.
- **Artifact note.** `data/results_sosym_r2/ARTIFACT-NOTES.md`, which ships under the `data/results_sosym_r2/` keep-list prefix, carries the line on Round 1's |KB| column.
- **Fingerprint.** `reproduce_tables_sosym.sh` is one of the hashed generator files, so its fingerprint changes. Round 1's `PROVENANCE.md` fingerprint stopped matching HEAD at `f5f30ef`, when `extract_results.py` changed, and Round 1 is carved from `101b73b`.
- Commits: `a529869` (code and tests), `9f272e1` (note). Full suite on `9f272e1`: 696 passed, 1 skipped (t9), no xfail, no red test.
