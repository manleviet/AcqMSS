# SoSyM R2: candidate-model table and probe shortlist

Branch `feat/sosym-r2`. The table run was made on 2026-12-03 between 16:01 and 19:47, with about two hours of laptop sleep. The provenance and bound columns were then derived from that run with `--from-csv`, without profiling again.

Machine: Apple M1 Pro, 16 GB, macOS 27.0.1, Python 3.11.14, flamapy 2.6.0.dev4.

## Outcome

- The table has 3,910 rows: 7 from data/fms, all 1,501 UVLHub files and 2,402 SoftVarE files. It is written to `data/results_sosym_r2/candidates/candidates.{csv,md}`.
- The table (commit 1, `ac18de9`) has since been re-rendered with the CVE family marked `generated` (commit 2).
- After the selection rules and decisions, seven real-world families inside 10,000 <= |B| <= 50,000 are probed for GenerateNE cost.
- Step 2, one full ConGen fold for three or four of them, has not been started; it waits for approval.

## Acceptance criterion 1: the five evaluated models

| Model | #features (paper / script) | \|C_tau\| (paper / script) | \|B\| (paper / script) | `ctc_equiv_xor` | DNF estimate (clauses) | #CTC |
|---|---|---|---|---|---|---|
| REAL-FM-7 | 14 / 14 | 13 / 13 | 295 / 295 | 0 | 2 | 2 |
| fqa | 179 / 179 | 102 / 102 | 459 / 459 | 0 | 9 | 9 |
| arcade-game | 65 / 65 | 70 / 70 | 1,755 / 1,755 | 0 | 34 | 34 |
| REAL-FM-4 | 291 / 291 | 219 / 219 | 2,079 / 2,079 | 0 | 21 | 21 |
| busybox-1.18.0 | 854 / 854 | 905 / 905 | 6,635 / 6,635 | 0 | 67 | 67 |

- All five match the paper. Each \|B\| comes from the generator, not from the closed form.
- No evaluated model has `<=>` or XOR.
- In every evaluated model the DNF estimate equals the number of CTCs. Each CTC is therefore a single clause, and the estimate is far below the 100,000-clause cap.
- The two reference models (ea2468, linux-2.6.33.3) also have `ctc_equiv_xor = 0` and no exclusion.

## Outside the bias

**Definition.** A target constraint is *outside the bias* when no single candidate in B is logically equivalent to it. This covers two kinds of constraint:
- a CTC whose truth table over its own features matches no `requires`/`excludes` candidate;
- a tree relationship for which the generator emits no operator (mutex or general cardinality groups).

**Example: REAL-FM-4.** One of 219 constraints (share 0.0046) is outside the bias: `(NOT Previouslyvisitedpages OR Locallyvisitedpages) OR Externalreferringpages`. It is a three-feature clause. No pairwise candidate is equivalent to it, and neither is any conjunction of candidates (`conj_expressible = false`).

## The two exclusion rules (proposed selection criteria for the paper)

Both rules come from flamapy 2.6.0.dev4's `ast.get_clauses()`, which the ConGen oracle (`FmToDiagPysat`) uses to turn CTCs into clauses. Both fixes are deferred to the flamapy 2.9 port.

- **DNF blowup.** The CTCs' distributive CNF needs more than 100,000 clauses. The count is taken from the AST without building the CNF: AND adds, OR multiplies, NOT swaps. When the rule fires, SAT is not run.
- **`<=>`/XOR mis-encoding.** At least one CTC has `<=>` or XOR anywhere in its AST. flamapy encodes `P <=> Q` as `P => Q`, and `P XOR Q` as `Q`.

| Among 2,419 `candidate` rows | Count |
|---|---|
| DNF blowup only | 510 |
| `<=>`/XOR only | 4 |
| both | 0 |

- **`candidate_duplicate` rows (1,469):** 584 are excluded for DNF blowup only, and none for `<=>`/XOR.
- **The four `<=>` models:** all are `automotive/automotive2/Knüppel2017-2_1..2_4`. They have 82 to 101 such CTCs and \|B\| between 0.98M and 3.4M, so they are far outside the window.
- **Inside the window:** of 211 candidates, 78 are excluded, all for DNF blowup and all in security/CVE. None is excluded for `<=>`/XOR.

## Rows not measured (85)

- **What happened.** 85 files of at least 2.6 MB hit the 120 s timeout while the table ran two large files in parallel.
- **New label.** These rows now read `not measured (timeout 120 s, run under parallel load)`. They do not mean "cannot be processed".
- **Evidence that the timeout is not the model.** Buildroot, the smallest of them, profiles alone in 80.7 s: \|B\| = 332,933,079, no exclusion, satisfiable.

**The size claim is now a measurement.**
- `k_text` is the number of distinct declared features in each file's constraints section, counted on the text. It equals flamapy's `n_ctc_features` on all 3,805 measured rows.
- Since \|B\| >= 3 C(k_text, 2), the smallest lower bound among the 85 is **2,278,584** (excalibur_arm9/Berger2013, k_text = 1,233). The largest is 9.66e9.
- A file could reach 50,000 only with k_text <= 183, and none comes close. So no file needed a solo profile.

## Probe selection (decided 2026-12-03)

- **CVE models (security/CVE, VarelaVaca2020) are not eligible.** AMADEUS generates them from vulnerability records. They stay in the table with `origin_kind = generated` and the reason in `origin_evidence`: 1,463 rows.
- **ToyBox (Oh2020) is dropped.** It is an embedded Unix tool suite, the same domain as the evaluated BusyBox model.
- **Rule.** With CVE excluded, 8 real-world families remain in the window. `shortlist.py --size 7` drops ToyBox by the rule itself, because within a band it orders same-domain families last. It then returns exactly the seven decided models. A test holds the committed table to this.

| # | Band | Family | Model | \|B\| | Outside share | #features | Evidence that it is real-world |
|---|---|---|---|---|---|---|---|
| 1 | low | finance/decisional | Mendonca2009 | 13,732 | 0.0000 | 142 | SoftVarE: Mendonca2009, keyword Manual, SPLOT |
| 2 | middle | deep_learning/cnn-architecture | Ghamizi2019-light | 17,381 | 0.0000 | 3,296 | SoftVarE: Ghamizi2019, keyword Manual, doi 10.1145/3336294.3336306 |
| 3 | low | database/berkeleydb | Hierons2020 | 14,076 | 0.0000 | 117 | SoftVarE: Hierons2020, doi 10.1145/3361146 |
| 4 | middle | systems_software/windows | Mendonca2009-7 | 18,136 | 0.0807 | 335 | SoftVarE: Mendonca2009, keyword Manual, SPLOT |
| 5 | low | systems_software/ubuntu | Mendonca2009-1204 | 10,820 | 0.0717 | 267 | SoftVarE: Mendonca2009, keyword Manual, SPLOT |
| 6 | middle | systems_software/uClibc | Knüppel2017 | 27,968 | 0.1000 | 313 | SoftVarE: Knüppel2017, keywords Automatic, KConfig |
| 7 | low | systems_software/soletta | Pett2023-2015-06-30_18-40-26 | 14,751 | 0.2158 | 100 | SoftVarE: Pett2023, keywords KConfig, Automatic |

The four UVLHub models in the window (dataset_20) have obfuscated feature names (`_r0`, `_r1`, ...) and no metadata, so their origin is `unknown` and they are left out.

**Upper \|B\| range (left empty, as decided).**
- **27,968 < \|B\| <= 50,000.** 90 models load in this range: 88 are CVE (53 `candidate`, 35 `candidate_duplicate`).
- **The other two are not CVE:**
  - `systems_software/windows:Mendonca2009-8` (\|B\| 28,913). It is in the same family as the selected Mendonca2009-7, which has the lower outside-bias share (0.0807 against 0.0867).
  - `UVLHub/dataset_20:model_20170328_1485540940` (\|B\| 28,893). Its origin is unknown.
- **29,240 < \|B\| <= 50,000 (the high band).** Every model that loads is CVE. The shortlist therefore spans 10,820 to 27,968.

## GenerateNE probe

**Projection rule.** Per-strategy \|E-\| is computed from the sampling rules, and no example set is generated for it:
- rs_1n, rs_2n, rs_3n: exact, max(1, total // 10);
- 2cov: twice the minimum binary pairwise covering array (Kleitman–Spencer), counting every row as negative;
- rs_m: follows from that m;
- ff: ceil(log2 2n) + 1.

On the five evaluated models each value is >= the committed count, and the rs counts are equal to it (tested).

**Workload.** The rs_3n examples are still generated, but only as the workload being timed: the KB positives and the negatives that are timed.

**Limits.** Each probe is capped at 30 minutes. A probe that hits the cap is reported as `not finished`, together with what its progress log recorded.

**Run.** 2026-12-03, 21:22–21:28, on the machine above: busybox calibration first, then the seven, one at a time. Three negatives were timed per model. Outputs are in `data/results_sosym_r2/probe/probe.{csv,json}`.

| Family | Model | Status | #F | \|B\| (probe = table) | KB E+ | s per negative (3 timed) | QX checks / neg | GenerateNE runs, full protocol | Projected preprocessing (rate without tracemalloc) |
|---|---|---|---|---|---|---|---|---|---|
| data/fms (calibration) | busybox-1.18.0 | finished | 854 | 6,635 | 1,537 | 3.72, 3.68, 4.91 (mean 4.10) | 16.7 | 1,106 | 1.26 h |
| systems_software/soletta | Pett2023-2015-06-30_18-40-26 | finished | 100 | 14,751 | 180 | 0.12, 0.11, 0.12 (0.115) | 8.0 | 182 | 21 s |
| database/berkeleydb | Hierons2020 | finished | 117 | 14,076 | 15 | 0.13, 0.12, 0.12 (0.123) | 9.3 | 200 | 25 s |
| finance/decisional | Mendonca2009 | finished | 142 | 13,732 | 256 | 0.21, 0.26, 0.18 (0.220) | 10.7 | 236 | 52 s |
| systems_software/ubuntu | Mendonca2009-1204 | finished | 267 | 10,820 | 480 | 0.43, 0.41, 0.35 (0.396) | 12.3 | 392 | 2.6 min |
| systems_software/uClibc | Knüppel2017 | finished | 313 | 27,968 | 564 | 0.68, 0.69, 0.68 (0.682) | 10.0 | 446 | 5.1 min |
| deep_learning/cnn-architecture | Ghamizi2019-light | finished | 3,296 | 17,381 | 5,933 | 72.3, 75.7, 65.9 (71.3) | 14.0 | 4,050 | 80.2 h |
| systems_software/windows | Mendonca2009-7 | **failed** | 335 | (18,136) | – | – | – | – | – |

**The projection is a rate without tracemalloc. It ranks the models but does not bound the pipeline's cost** (corrected 2026-12-04, superseding the "upper bound" wording of the same day). "Projected preprocessing" multiplies the rs_3n rate per negative by every GenerateNE run of the full protocol. The probe measured that rate without tracemalloc. `ConGenRunner.run` starts tracemalloc (for `memory_peak_mb`) before GenerateNE, so every pipeline run, committed or new, carries its overhead.
- **The measured factor.** On the same four busybox rs_1n negatives, with the same checks, tracemalloc raises GenerateNE from 1.25 s to 6.36 s per negative: **5.1x**. The evidence is in `data/results_sosym_r2/step2/evidence/busybox-rs1n-preprocessing-gap/`.
- **Decisional.** The step-2 fold took 0.52 s per negative in the pipeline (rs_1n), against the probe's 0.22 s (rs_3n).
- **What the column still does.** rs_3n holds the most positives of the six samplings, and the per-negative cost grows with the task KB (table below), so within the probe's own condition the other samplings are cheaper. For example, the committed busybox seconds per negative are 0.26 for 2cov, 0.31–0.45 for rs_m, 2.1 for ff and 4.0 for rs_1n. The column therefore orders the models. It is not an upper bound on what the pipeline spends.

**Where the per-negative cost comes from** (measured 2026-12-04, same machine, `GenerateNE._process_testcase` timed per negative).
- Each QuickXplain check builds a non-incremental checker that loads the oracle CNF plus the whole task KB: the bias clauses, about n guard clauses per positive, and the NE clauses built so far.
- The number of checks per negative barely moves (10 to 16). The time per check follows the task-KB size.
- Before minimization a negative is always n assignments; after it, 1 to 2 literals.

| Model | n | Sampling | KB E+ | Task KB (clauses, mean) | Negatives timed | QX checks / neg | s / check | s / neg (min–max) |
|---|---|---|---|---|---|---|---|---|
| busybox-1.18.0 | 854 | rs_3n | 1,537 | 1,339,366 | 10 | 16.4 | 0.241 | 3.94 (2.68–5.09) |
| busybox-1.18.0 | 854 | rs_1n | 512 | 462,990 | 10 | 14.4 | 0.086 | 1.24 (0.94–1.45) |
| soletta (Pett2023-2015-06-30_18-40-26) | 100 | rs_3n | 180 | 63,044 | 30 | 10.1 | 0.015 | 0.149 (0.114–0.218) |
| decisional (Mendonca2009) | 142 | rs_3n | 256 | 93,786 | 42 | 10.9 | 0.021 | 0.225 (0.178–0.387) |
| berkeleydb (Hierons2020) | 117 | rs_3n | 15 | 52,308 | 35 | 9.7 | 0.013 | 0.130 (0.114–0.164) |
| ubuntu (Mendonca2009-1204) | 267 | rs_3n | 480 | 164,238 | 80 | 12.8 | 0.034 | 0.430 (0.351–0.556) |
| uClibc (Knüppel2017) | 313 | rs_3n | 564 | 266,153 | 93 | 10.4 | 0.071 | 0.736 (0.684–1.096) |
| windows (Mendonca2009-7) | 335 | rs_3n | 603 | 261,404 | 100 | 13.0 | 0.054 | 0.696 (0.576–0.999) |
| Ghamizi2019-light | 3,296 | rs_3n | 5,933 | 19,657,162 | 2 | 14.5 | 4.99 | 72.4 (70.0–74.8) |

KB E+ is two thirds of the sampling's positives, the share a training fold holds. With no positives in the task KB the same busybox negatives take 0.09–0.11 s each, and Ghamizi's 0.49 s.

**Calibration (corrected 2026-12-04).** The committed ConGen run of busybox-1.18.0 (`data/results_sosym_r1/congen/busybox-1.18.0_rs_1n_cv_incremental.json`, fold 0) recorded 4.17 s mean `shared_preprocessing_runtime` over 56 negatives, with 14.3 QuickXplain checks per negative. The probe's 4.10 s is **not** a calibration against it, because the two were measured under different conditions:
- 4.10 s was measured with the rs_3n positives in the task KB (1,537);
- 4.17 s is the committed rs_1n fold (512 positives).

Their closeness is a coincidence of two different workloads. Under the committed run's own condition (rs_1n, 512 positives) the per-negative time measured today is 1.24 s, with the same number of checks. The gap is tracemalloc: the pipeline runs GenerateNE under it, and the 1.24 s harness did not. A pipeline re-run of the committed fold today, stopped after GenerateNE, reproduces the 800 checks in 383 s (6.84 s per negative, including positive setup).

**Unexplained, not traced further.** The August runs of the same fold took less: 233.5 s (`data/results_sosym_r1`) and 302.7 s (`data/results_sosym`, sequential sweep), against today's 383 s on the same machine and the same 800 checks. The cause is not established.

The same committed fold also shows the limit of this projection. Preprocessing took 234 s of the fold's 14,769 s; AcqMss and Reduce took the rest. **Projected preprocessing therefore orders the models, but it does not predict the cost of a full run.** Step 2 measures that cost.

**windows / Mendonca2009-7 failed in an existing app, not in the probe.**
- **What fails.** `apps/generate_bias_config.py` writes feature names into the bias YAML unquoted. YAML 1.1 reads `Off` and `On` as the booleans `False` and `True`. The bias then names no feature `Off`, and `prepare_testsuite_with_negation` raises `KeyError: 'Feature Off is not in the model.'`.
- **What is affected.** The same happens to Mendonca2009-8, the other windows model in the window. Across the whole table, 85 models declare a feature name YAML would coerce. Inside the window only these two are affected, and the five evaluated models are not.
- **What is not affected.** The table's \|B\| for these models is still the right count, because the generator counts candidates the same way whatever the names are. It is the candidates' content that is wrong.
- **What is needed.** The fix is to quote the names in `generate_bias_config`. That is outside this task's authority, so it was not made.

**Hierons2020 (berkeleydb) has a tiny configuration space.** SoftVarE records log10(#valid configurations) = 2. rs_3n with seed 82 found 23 distinct valid configurations against a target of 316, so its KB holds 15 positives. Every rs strategy on this model is capped by the configuration space, not by n.

## Proposal for step 2 (not started; waiting for approval)

**The rule as stated** (lowest projected preprocessing) picks soletta (21 s), berkeleydb (25 s), decisional (52 s) and ubuntu (2.6 min).

**Proposed instead: soletta, decisional, ubuntu and uClibc.** uClibc replaces berkeleydb, for two reasons:
- **The \|B\| spread.** The rule's four all sit in the low band (10,820 to 14,751). uClibc, at 27,968, is the only finished model in the middle band other than Ghamizi. Its projected preprocessing is still only 5.1 min.
- **berkeleydb's \|E+\| is capped by its roughly 100 valid configurations.** Its RS(n) fold would test a different regime from the evaluated models.

**Excluded from step 2:**
- **Ghamizi2019-light.** Preprocessing alone projects to 80 h. One RS(n) fold, about 219 training negatives at 71 s each, would take about 4.3 h before AcqMss even starts, on 3,296 variables.
- **windows.** Blocked by the YAML defect above.

**How step 2 would run.**
- **Inputs.** Each model's bias, RS(n) examples and folds would be generated with the pipeline's own apps (`generate_bias_files`, `generate_examples`, `generate_cv_folds`) into `data/results_sosym_r2/step2/`.
- **The run.** `apps.run_cv --folds 0`, with the evaluated models' ConGen configuration, wrapped with an 8 h wall-clock cap.
- **Measurements.** run_cv writes a partial result per fold. A run stopped inside the fold keeps only what its profiler log has written by then.

## Step-2 selection rule (decided 2026-12-04)

The two models added to the paper are chosen by criteria fixed **before any accuracy is looked at**:
- time feasibility of the full protocol;
- domain;
- \|B\|;
- outside-bias share.

Accuracy, F1 and \|KB\| of a step-2 run are reported for every model, but they play no part in the choice.

## Open questions

1. **windows.** Should `apps/generate_bias_config.py` quote feature names, so that windows (and any `On`/`Off`/`yes`/`no` model) can run? It is a change to an existing app, and it also touches the five evaluated models' bias files only if they are regenerated. Their names are unaffected.
2. **Step 2 selection.** Should step 2 use the proposed four (soletta, decisional, ubuntu, uClibc), or follow the rule strictly (with berkeleydb instead of uClibc)?
3. **Mid-fold stops.** For the step-2 cap, should a run stopped inside its single fold report the per-phase checks read from a streamed log? run_cv's partials are per fold, so a stopped single-fold run would otherwise report nothing.
4. **The machine (settled 2026-12-04).** Every run of this project, published and new, was made on the same Apple M1 Pro, 16 GB. The manuscript's "Apple M4 Pro, 48 GB, macOS 15" is an error and will be corrected in the paper to "Apple M1 Pro, 16 GB", with no operating-system version.
