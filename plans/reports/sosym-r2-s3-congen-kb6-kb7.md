# S3: ConGen CV sweeps on KB7 (decisional) and KB6 (ubuntu-12.04)

Branch `feat/sosym-r2`. Inputs `data/results_sosym_r2/inputs/` (commit `1012b59`).
Settings for both models, the same as the five evaluated models:
- glucose4, incremental, `shuffle_bias`, run seed 42;
- tracemalloc at its default (on), `ACQMSS_TRACEMALLOC` unset;
- `verbose = false`, `--phase-log`;
- one `run_cv` process per fold, one at a time, under `caffeinate -i -m -s`.

The Phase 2 gate is active, so every fold records `consistent_with_root`.

## KB7 (decisional): complete

| Commit | Content |
|---|---|
| `537da70` | Configs, merged CV files, phase logs, per-call `run_meta` |
| `6d9dcee` | Scored in place by `run_compare` (`configs/score_congen.toml`) |

Fold partials are not committed: `.gitignore:240` excludes them, and the merged CV files hold
every fold.

### Checks before the long runs
- **Resume** (`run_meta/rs_m_resume_check.json`). The rs_m run was stopped with SIGTERM
  after fold 0 was written.
  - The restart logged `Restored 1/3 folds` and computed folds 2/3 and 3/3 only.
  - The sha256 and mtime of the fold 0 partial were unchanged, and the merged file was
    written.
- **Step-2 probe** (`run_meta/rs_1n_fold0_probe_check.json`). rs_1n fold 0 matched the probe:
  - |KB| 1,464 and accuracy 0.271;
  - KB constraints and NE clauses identical to `step2/Mendonca2009`.

### Per unit
| Strategy | Fold | Train +/− | Test +/− | GenerateNE QX checks | AcqMSS checks | Reduce checks | Runtime (s) | \|KB\| | Accuracy | consistent_with_root |
|---|---:|---|---|---:|---:|---:|---:|---:|---:|---|
| rs_1n | 0 | 85/9 | 43/5 | 97 | 24,760 | 3,526 | 834.6 | 1,464 | 0.271 | True |
| rs_1n | 1 | 85/9 | 43/5 | 118 | 24,927 | 3,335 | 973.6 | 1,543 | 0.312 | True |
| rs_1n | 2 | 86/10 | 42/4 | 113 | 24,835 | 3,479 | 930.4 | 1,600 | 0.370 | True |
| rs_2n | 0 | 170/18 | 86/10 | 215 | 25,719 | 2,509 | 2,236.1 | 1,974 | 0.312 | True |
| rs_2n | 1 | 171/19 | 85/9 | 212 | 25,857 | 2,374 | 2,117.2 | 1,962 | 0.383 | True |
| rs_2n | 2 | 171/19 | 85/9 | 221 | 25,907 | 2,332 | 2,234.6 | 1,884 | 0.404 | True |
| rs_3n | 0 | 256/28 | 128/14 | 302 | 26,184 | 2,020 | 3,957.4 | 1,788 | 0.437 | True |
| rs_3n | 1 | 256/28 | 128/14 | 304 | 26,300 | 1,761 | 4,057.6 | 1,642 | 0.373 | True |
| rs_3n | 2 | 256/28 | 128/14 | 312 | 26,211 | 1,896 | 4,000.8 | 1,696 | 0.380 | True |
| rs_m | 0 | 10/0 | 5/1 | 0 ¹ | 16,049 | 9,616 | 95.3 | 174 | 0.167 | True |
| rs_m | 1 | 10/1 | 5/0 | 13 | 14,626 | 10,245 | 97.3 | 176 | 0.200 | True |
| rs_m | 2 | 10/1 | 5/0 | 13 | 16,325 | 9,501 | 104.9 | 186 | 0.200 | True |
| 2cov | 0 | 0/10 | 0/6 | 102 | 15 | 13,741 | 24.4 | 35 | 1.000 ² | **False** |
| 2cov | 1 | 0/11 | 0/5 | 107 | 15 | 13,742 | 25.7 | 36 | 1.000 ² | **False** |
| 2cov | 2 | 0/11 | 0/5 | 111 | 15 | 13,742 | 25.5 | 40 | 1.000 ² | **False** |
| ff | 0 | 39/4 | 20/3 | 48 | 21,694 | 6,311 | 261.5 | 406 | 0.304 | True |
| ff | 1 | 39/5 | 20/2 | 56 | 22,105 | 5,974 | 255.6 | 368 | 0.091 | True |
| ff | 2 | 40/5 | 19/2 | 48 | 21,287 | 6,594 | 278.2 | 393 | 0.143 | True |

Column sources:
- The check counts come from the partial's `performance`:
  `shared_preprocessing_quickxplain_checks`, `consistency_checks` and
  `redundancy_consistency_checks`.
- Runtime is `performance.runtime_ms`.
- |KB| is `statistics.n_kb`.

¹ rs_m fold 0 has no training negative, so GenerateNE has nothing to explain and the counter
is absent from the partial.
² Not meaningful. The test sets are all negative, and a theory inconsistent with the root
rejects every configuration.

### Scores (`6d9dcee`, P1 and P2 active)
Each value is the mean over the usable folds. Every semantic block records
`precision_formula: std`.

| Strategy | Semantic P | Semantic R | Semantic F1 | Description F1 | Clause F1 | Mean \|KB\| | Unusable |
|---|---:|---:|---:|---:|---:|---:|---:|
| rs_1n | 0.163 | 0.997 | 0.281 | 0.130 | 0.281 | 1,536 | 0/3 |
| rs_2n | 0.135 | 0.999 | 0.237 | 0.110 | 0.238 | 1,940 | 0/3 |
| rs_3n | 0.151 | 0.998 | 0.263 | 0.124 | 0.264 | 1,709 | 0/3 |
| rs_m | 0.595 | 1.000 | 0.746 | 0.253 | 0.657 | 179 | 0/3 |
| 2cov | — | — | — | — | — | 37 | **3/3** |
| ff | 0.426 | 0.997 | 0.597 | 0.267 | 0.565 | 389 | 0/3 |

### Unusable folds
All three 2cov folds are inconsistent with the root. The scorer re-checked each one, and its
verdict agreed with the recorded flag. Each fold carries
`evaluation = {usable: false, unusable_reason: inconsistent_with_root}`.
- Under the Phase 3 printing, the KB7 2-COV cell prints `-- (3 UNSAT)`.
- This is the same pattern as Round 1's REAL-FM-7 and busybox-1.18.0 2cov, where all
  folds were unusable.
- 2cov trains on negatives only: 0 positives and 10–11 negatives per fold. The AcqMSS step
  makes 15 checks per fold, and the KB has 35–40 constraints.

### Machine time and conditions
- **Total machine time:** 22,525.8 s (6 h 15 min). This is the sum of `wall_s` over the 17
  calls, including the stopped rs_m attempt (96.1 s). The run spanned 17:18–23:34 on
  2026-12-05.
- **Other runs:** none. The only Python processes besides `run_cv` were the drivers.
- **Power:**
  - On battery from 17:18 to about 18:30, dropping from 100% to 80%.
  - On AC from before 19:02 (charging), and fully charged from 20:14.
- **Background load** (from the per-call snapshots in `run_meta/`):
  - `mediaanalysisd` used 200–228% CPU from the end of rs_2n fold 1 to the start of rs_3n
    fold 0.
  - `mdwrite` and `suggestd` used about 90–100% CPU each around rs_3n folds 0 and 1.
  - The peak 1-minute load average was 10.7, at 20:14.
  - Otherwise: WindowServer, PyCharm, Warp, and the Claude CLI and app, each at 5–22% CPU.
- **Effect on runtimes:** the rs_2n and rs_3n runtimes may include CPU contention. The three
  rs_2n folds are within 6% of each other.

## KB6 (ubuntu-12.04): complete, not yet scored

| Commit | Content |
|---|---|
| `5b7bf5e` | Configs, merged CV files, phase logs, per-call `run_meta` |

- **Order:** shortest first: 2cov, rs_m, ff, rs_1n, rs_2n, rs_3n.
- **Outputs:** `data/results_sosym_r2/congen/ubuntu-12.04/`.
- **Inputs, checked against the step-2 probe `step2/Mendonca2009-1204`:**
  - The `.uvl` and the bias are byte-identical to the probe's.
  - Examples and folds differ only in metadata (model name, path, creation time).
- **Code commit:** the 2cov folds record `6d9dcee` and every other fold records `67f92ba`.
  The two commits differ only in this report, so every fold ran on the same code.
- **Fold partials** are not committed, as for KB7.

### Checks
- **Step-2 probe** (`run_meta/rs_1n_fold0_probe_check.json`). rs_1n fold 0 matched the probe:
  - |KB| 573 and accuracy 0.511;
  - KB constraints and NE clauses identical to `step2/Mendonca2009-1204`.
- **Pauses.** The sweep stopped between folds twice, by a STOP file the driver checks before
  starting a fold. It never stopped inside a fold.
  - 13:50–19:21 on 2026-12-06, for Phase 4, before rs_3n fold 1.
  - 00:03–01:37 on 2026-12-07, before rs_3n fold 2.
  - Each restart skipped the folds whose partial existed. No fold was run twice: there are 18
    partials, and 18 fold `run_meta` files with return code 0.

### Per unit
| Strategy | Fold | Train +/− | Test +/− | GenerateNE QX checks | AcqMSS checks | Reduce checks | Runtime (s) | \|KB\| | Accuracy | consistent_with_root |
|---|---:|---|---|---:|---:|---:|---:|---:|---:|---|
| 2cov | 0 | 0/12 | 0/6 | 169 | 15 | 10,831 | 15.2 | 202 | 1.000 ² | **False** |
| 2cov | 1 | 0/12 | 0/6 | 169 | 15 | 10,831 | 14.7 | 198 | 1.000 ² | **False** |
| 2cov | 2 | 0/12 | 0/6 | 172 | 15 | 10,831 | 16.0 | 198 | 1.000 ² | **False** |
| rs_m | 0 | 11/0 | 6/1 | 0 ¹ | 14,248 | 6,730 | 66.8 | 256 | 0.143 | True |
| rs_m | 1 | 11/1 | 6/0 | 11 | 14,707 | 6,448 | 68.5 | 250 | 0.333 | True |
| rs_m | 2 | 12/1 | 5/0 | 11 | 13,157 | 7,341 | 71.5 | 254 | 0.200 | True |
| ff | 0 | 50/4 | 26/3 | 56 | 18,140 | 4,038 | 365.3 | 405 | 0.345 | True |
| ff | 1 | 51/5 | 25/2 | 71 | 18,650 | 3,639 | 364.4 | 451 | 0.370 | True |
| ff | 2 | 51/5 | 25/2 | 71 | 18,085 | 4,080 | 379.6 | 399 | 0.333 | True |
| rs_1n | 0 | 160/17 | 81/9 | 219 | 20,208 | 1,975 | 2,299.5 | 573 | 0.511 | True |
| rs_1n | 1 | 161/17 | 80/9 | 229 | 20,342 | 1,796 | 2,436.9 | 615 | 0.539 | True |
| rs_1n | 2 | 161/18 | 80/8 | 236 | 20,362 | 1,796 | 2,402.4 | 565 | 0.670 | True |
| rs_2n | 0 | 320/35 | 161/18 | 453 | 20,656 | 1,453 | 8,022.7 | 550 | 0.687 | True |
| rs_2n | 1 | 321/35 | 160/18 | 468 | 20,679 | 1,385 | 7,990.0 | 554 | 0.646 | True |
| rs_2n | 2 | 321/36 | 160/17 | 465 | 20,719 | 1,410 | 7,905.5 | 540 | 0.712 | True |
| rs_3n | 0 | 480/53 | 241/27 | 684 | 20,835 | 1,217 | 16,350.1 | 482 | 0.754 | True |
| rs_3n | 1 | 481/53 | 240/27 | 670 | 20,865 | 1,201 | 16,872.9 | 478 | 0.783 | True |
| rs_3n | 2 | 481/54 | 240/26 | 696 | 20,829 | 1,238 | 17,071.3 | 490 | 0.774 | True |

Column sources and footnotes ¹ ² are as in the KB7 table.

Mean accuracy per strategy: rs_1n 0.574, rs_2n 0.682, rs_3n 0.770, rs_m 0.225, ff 0.350.
The 2cov mean of 1.000 is not meaningful (footnote ²).

### Unusable folds
All three 2cov folds are inconsistent with the root, as on KB7.
- Under the Phase 3 printing, the KB6 2-COV cell will print `-- (3 UNSAT)` once scored.
- As on KB7, 2cov trains on negatives only: 0 positives and 12 negatives per fold. The AcqMSS
  step makes 15 checks per fold, and the KB has 198–202 constraints.
- KB6 is not scored yet. `run_compare` has not re-checked these folds.

### Machine time and conditions
- **Total machine time:** 82,734.0 s (22 h 59 min), the sum of `wall_s` over the 18 calls.
  - It ran in three spans: 2026-12-06 00:17–13:50, 2026-12-06 19:21 to 2026-12-07 00:03,
    and 2026-12-07 01:37–06:22.
  - rs_3n alone took 50,300.7 s (14 h), 61% of the total.
- **Other runs:** none. No other AcqMSS process ran during the sweep.
- **Power:** on AC and at 100% for the whole sweep (all 36 snapshots).
- **Background load** (from the 36 per-call snapshots in `run_meta/`):
  - The peak 1-minute load average was 14.2, before 2cov fold 0 at 00:17. That was right
    after the KB7 scoring and its commits.
  - `suggestd` was the most frequent background process at or above 20% CPU, in 18 of the 36
    snapshots.
  - `mediaanalysisd` used 83–86% CPU at both ends of rs_3n fold 1, with load about 3.2–3.3.
  - PyCharm used about 50–95% CPU just before rs_3n fold 2 started, with load about 3.1.
    At the end of that fold, load was 1.5.
  - The machine was quiet around rs_2n fold 2 and rs_3n fold 0 (load 1.1–1.75).
- **Effect on runtimes:**
  - The three rs_3n folds span 16,350–17,071 s (4.4%), but their AcqMSS check counts are
    within 0.2% of each other. Folds 1 and 2 ran under more background load than fold 0, so
    part of the spread is probably contention.
  - The three rs_2n folds are within 1.5% of each other.

### KB6 against KB7: cost per check
On KB6, rs_3n makes fewer AcqMSS checks than on KB7 (about 20,850 against 26,200), but each
fold takes about four times as long (16,350–17,071 s against 3,957–4,058 s). The cost is in
each SAT call, not in the number of calls. KB6's rs_3n training sets are about twice KB7's
(480 against 256 positives).

## Findings
- **All-unusable summaries report R and F1 as 0.0, not undefined.**
  - In `apps/run_compare.py`, `compute_summary` gives P `None` when no fold is defined, but R and
    F1 fall back to `_mean_std([])`.
  - The 2cov summary therefore reads recall 0.000 and F1 0.000 with `n_unusable: 3`. Round
    1's REAL-FM-7 2cov in `r1_rescore` reads the same.
  - The Phase 3 tables print `-- (3 UNSAT)` regardless. A reader of the raw summary would see
    a measured zero.
  - Pre-existing (Phase 2). Not changed here.
- **The score config for KB7 was written by hand.** `tools/sosym_r1/make_score_configs.py`
  knows only the five Round 1 stems. The hand-written config keeps the one-block-per-file
  layout and uses the oracle and bias the sweep ran with.

## Unresolved questions
- Should `compute_summary` report R and F1 as `None` when every fold is unusable, to match P?
- Should `make_score_configs.py` learn the Round 2 stems (decisional, ubuntu-12.04), or should
  the per-model score configs stay hand-written?
- Should KB6 be scored in place now, in the same way as KB7 (`run_compare`, P1 and P2 active,
  a hand-written `configs/score_congen.toml`)?
