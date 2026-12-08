# Phase 5 report, first stage: KB1, KB2 and KB3

Date 2026-12-08. Branch `feat/sosym-r2`. Nothing pushed. KB4 has not been started.

| Commit | Content |
|---|---|
| `e2a7813` | Sweep, soundness check, unit table, 19 tests |
| `eb5bef1`, `ba8d457`, `7bad755` | Data of KB1, KB2, KB3 |

## Outcome
All 108 v2y folds (36 per KB) finished. None raised a flag: 0 unsound constraints, 0 collapses,
0 depth-limit hits. No cell needed v2.

- **example_first:** all 54 folds learned a theory equivalent to the target. In Round 1 none did.
- **example_only:** no fold did. All 54 ended because the examples ran out.
- **Timeouts and query caps:** none.
- **Time:** 0.68 machine-hours, against 8.1 h in Round 1.

## Results by KB and mode
Means over 18 folds. Round 1 is the corrected re-score (`r1_rescore`).

| KB | Mode | Queries | Queries R1 | Accuracy | Accuracy R1 | Semantic F1 | F1 R1 | Equivalent | Equivalent R1 | Runtime (h) | Runtime R1 (h) |
|---|---|---|---|---|---|---|---|---|---|---|---|
| KB1 | example_first | 137 | 1,313 | 1.000 | 0.958 | 1.000 | 0.631 | 18 | 0 | 0.002 | 0.032 |
| KB2 | example_first | 2,406 | 5,000 | 1.000 | 0.989 | 1.000 | 0.184 | 18 | 0 | 0.289 | 1.598 |
| KB3 | example_first | 1,125 | 5,000 | 1.000 | 0.991 | 1.000 | 0.577 | 18 | 0 | 0.307 | 6.451 |
| KB1 | example_only | 22 | 22 | 0.876 | 0.865 | 0.501 | 0.191 | 0 | 0 | 0.001 | 0.001 |
| KB2 | example_only | 58 | 61 | 0.983 | 0.977 | 0.066 | 0.047 | 0 | 0 | 0.025 | 0.026 |
| KB3 | example_only | 56 | 58 | 0.949 | 0.940 | 0.113 | 0.083 | 0 | 0 | 0.042 | 0.043 |

Semantic precision is 1.0 wherever it is defined. It is undefined in the 6 example_only folds that
learned nothing.

## Checks
| Check | Result |
|---|---|
| Suite | 593 passed, 1 skipped before; 612 passed, 1 skipped after |
| Dry run (v2y, REAL-FM-7 2cov, both modes, 3 folds each) | q equals an independent count of oracle answers in 6 of 6 folds |
| `conacq/`, Round 1 data, reproduction gate file | unchanged since `3163d3f`; the gate was not re-run |
| Lint (`lint_files`, 6 files) | 3 errors, all false positives: names passed as strings to `monkeypatch.setattr` |

## Time and projection
| KB | Plan (Round 1 time, then with example_first doubled) | Measured or projected |
|---|---|---|
| KB1 to KB3 | 8.1 to 16 h | 0.68 h measured |
| KB4 | 24 to 47 h | 3 to 7 h |
| KB5 | 29 to 53 h | 11 to 29 h |

A v2 re-run of every cell would double the KB4 and KB5 figures. Collapses are possible there,
because neither bias covers its target.

How the projection is made:

- **example_only** costs the same per query as in Round 1, so its Round 1 time is used: 0.4 h for KB4
  and 6.2 h for KB5.
- **example_first on KB4:** 6 to 9 queries per target clause, as on KB1 to KB3, gives 2,650 to 3,700
  queries a fold. Time per query is 0.21 to 0.38 of Round 1's, as on KB2 and KB3.
- **example_first on KB5:** 1,000 queries a fold. The lower end uses the same speed-up, the upper end
  none.

**The plan's 205 to 335 h is too high by more than a factor of 2 for KB1 to KB3.** For the total this
is not settled: KB6 and KB7 were scaled from busybox, so it depends on KB5.

## What was unexpected
1. **The cap of 1,000 queries will probably stop KB5, KB6 and KB7 early.** At 6 to 9 queries per
   clause, KB7 (286 clauses) needs about 1,800 to 2,500 queries, KB6 (690) about 4,300 to 6,000 and
   KB5 (989) about 6,100 to 8,600. KB7 is the fourth covered KB, and it would be reported as not
   converging because of the cap.
2. **Accuracy says little about example_only.** On KB2 rs_m, all three folds learned
   nothing and score 1.0. In 9 of the 54 folds the test set has no negative example.
3. **Runtime spreads 2.9-fold across KB3 example_first folds** (41 to 116 s) at almost the same q.
   This is work: solver checks range from 141,000 to 281,000. `findscope_runtime_ms` counts recursive
   calls several times and exceeds the total, so it must not be reported as a time.
4. **Round 1's busybox example_only runs had a cap of 5,000, not 1,000.** The plan says 1,000. Round 1
   never went above 420 queries there.

## Unresolved questions
1. Go-ahead for KB4?
2. Should KB7 (and KB5, KB6) keep the cap of 1,000 queries?

## Per-unit table
Also in `data/results_sosym_r2/interactive/units.csv`.

| KB | strategy | fold | mode | variant | theory | queries | stop | collapses | depth_limit_hits | max_depth | learned_not_entailed | n_kb | n_fallback_clauses | usable | accuracy | sem_P | sem_R | sem_F1 | exact_equiv | runtime_s |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| KB1 | rs_1n | 0 | example_only | v2y | delivered | 8 | pool_exhausted | 0 | 0 | 0 | 0 | 0 | 0 | True | 0.8333 |  | 0.2727 | 0.0000 | False | 0.1 |
| KB1 | rs_1n | 1 | example_only | v2y | delivered | 22 | pool_exhausted | 0 | 0 | 0 | 0 | 1 | 0 | True | 1.0000 | 1.0000 | 0.3182 | 0.4828 | False | 0.1 |
| KB1 | rs_1n | 2 | example_only | v2y | delivered | 21 | pool_exhausted | 0 | 0 | 0 | 0 | 1 | 0 | True | 1.0000 | 1.0000 | 0.3182 | 0.4828 | False | 0.2 |
| KB1 | rs_1n | 0 | example_first | v2y | delivered | 133 | no_query | 0 | 0 | 1 | 0 | 11 | 0 | True | 1.0000 | 1.0000 | 1.0000 | 1.0000 | True | 0.3 |
| KB1 | rs_1n | 1 | example_first | v2y | delivered | 141 | no_query | 0 | 0 | 1 | 0 | 10 | 0 | True | 1.0000 | 1.0000 | 1.0000 | 1.0000 | True | 0.4 |
| KB1 | rs_1n | 2 | example_first | v2y | delivered | 128 | no_query | 0 | 0 | 1 | 0 | 11 | 0 | True | 1.0000 | 1.0000 | 1.0000 | 1.0000 | True | 0.4 |
| KB1 | rs_2n | 0 | example_only | v2y | delivered | 22 | pool_exhausted | 0 | 0 | 0 | 0 | 1 | 0 | True | 1.0000 | 1.0000 | 0.4091 | 0.5806 | False | 0.1 |
| KB1 | rs_2n | 1 | example_only | v2y | delivered | 23 | pool_exhausted | 0 | 0 | 0 | 0 | 1 | 0 | True | 1.0000 | 1.0000 | 0.4091 | 0.5806 | False | 0.1 |
| KB1 | rs_2n | 2 | example_only | v2y | delivered | 23 | pool_exhausted | 0 | 0 | 0 | 0 | 1 | 0 | True | 1.0000 | 1.0000 | 0.4091 | 0.5806 | False | 0.2 |
| KB1 | rs_2n | 0 | example_first | v2y | delivered | 136 | no_query | 0 | 0 | 1 | 0 | 9 | 0 | True | 1.0000 | 1.0000 | 1.0000 | 1.0000 | True | 0.4 |
| KB1 | rs_2n | 1 | example_first | v2y | delivered | 141 | no_query | 0 | 0 | 1 | 0 | 11 | 0 | True | 1.0000 | 1.0000 | 1.0000 | 1.0000 | True | 0.3 |
| KB1 | rs_2n | 2 | example_first | v2y | delivered | 141 | no_query | 0 | 0 | 1 | 0 | 12 | 0 | True | 1.0000 | 1.0000 | 1.0000 | 1.0000 | True | 0.4 |
| KB1 | rs_3n | 0 | example_only | v2y | delivered | 24 | pool_exhausted | 0 | 0 | 0 | 0 | 1 | 0 | True | 0.9333 | 1.0000 | 0.3182 | 0.4828 | False | 0.1 |
| KB1 | rs_3n | 1 | example_only | v2y | delivered | 42 | pool_exhausted | 0 | 0 | 1 | 0 | 2 | 0 | True | 1.0000 | 1.0000 | 0.4091 | 0.5806 | False | 0.2 |
| KB1 | rs_3n | 2 | example_only | v2y | delivered | 30 | pool_exhausted | 0 | 0 | 1 | 0 | 2 | 0 | True | 0.9231 | 1.0000 | 0.3636 | 0.5333 | False | 0.2 |
| KB1 | rs_3n | 0 | example_first | v2y | delivered | 132 | no_query | 0 | 0 | 1 | 0 | 9 | 0 | True | 1.0000 | 1.0000 | 1.0000 | 1.0000 | True | 0.3 |
| KB1 | rs_3n | 1 | example_first | v2y | delivered | 143 | no_query | 0 | 0 | 1 | 0 | 10 | 0 | True | 1.0000 | 1.0000 | 1.0000 | 1.0000 | True | 0.4 |
| KB1 | rs_3n | 2 | example_first | v2y | delivered | 140 | no_query | 0 | 0 | 1 | 0 | 11 | 0 | True | 1.0000 | 1.0000 | 1.0000 | 1.0000 | True | 0.3 |
| KB1 | rs_m | 0 | example_only | v2y | delivered | 4 | pool_exhausted | 0 | 0 | 0 | 0 | 0 | 0 | True | 0.7500 |  | 0.2727 | 0.0000 | False | 0.0 |
| KB1 | rs_m | 1 | example_only | v2y | delivered | 14 | pool_exhausted | 0 | 0 | 0 | 0 | 1 | 0 | True | 1.0000 | 1.0000 | 0.4091 | 0.5806 | False | 0.1 |
| KB1 | rs_m | 2 | example_only | v2y | delivered | 14 | pool_exhausted | 0 | 0 | 0 | 0 | 1 | 0 | True | 1.0000 | 1.0000 | 0.4091 | 0.5806 | False | 0.1 |
| KB1 | rs_m | 0 | example_first | v2y | delivered | 132 | no_query | 0 | 0 | 1 | 0 | 10 | 0 | True | 1.0000 | 1.0000 | 1.0000 | 1.0000 | True | 0.4 |
| KB1 | rs_m | 1 | example_first | v2y | delivered | 132 | no_query | 0 | 0 | 1 | 0 | 10 | 0 | True | 1.0000 | 1.0000 | 1.0000 | 1.0000 | True | 0.5 |
| KB1 | rs_m | 2 | example_first | v2y | delivered | 143 | no_query | 0 | 0 | 1 | 0 | 12 | 0 | True | 1.0000 | 1.0000 | 1.0000 | 1.0000 | True | 0.7 |
| KB1 | 2cov | 0 | example_only | v2y | delivered | 23 | pool_exhausted | 0 | 0 | 1 | 0 | 2 | 0 | True | 0.6667 | 1.0000 | 0.5000 | 0.6667 | False | 0.2 |
| KB1 | 2cov | 1 | example_only | v2y | delivered | 23 | pool_exhausted | 0 | 0 | 0 | 0 | 2 | 0 | True | 0.6667 | 1.0000 | 0.4545 | 0.6250 | False | 0.3 |
| KB1 | 2cov | 2 | example_only | v2y | delivered | 29 | pool_exhausted | 0 | 0 | 1 | 0 | 3 | 0 | True | 0.6667 | 1.0000 | 0.4091 | 0.5806 | False | 0.2 |
| KB1 | 2cov | 0 | example_first | v2y | delivered | 136 | no_query | 0 | 0 | 1 | 0 | 10 | 0 | True | 1.0000 | 1.0000 | 1.0000 | 1.0000 | True | 0.7 |
| KB1 | 2cov | 1 | example_first | v2y | delivered | 141 | no_query | 0 | 0 | 2 | 0 | 12 | 0 | True | 1.0000 | 1.0000 | 1.0000 | 1.0000 | True | 0.7 |
| KB1 | 2cov | 2 | example_first | v2y | delivered | 139 | no_query | 0 | 0 | 1 | 0 | 10 | 0 | True | 1.0000 | 1.0000 | 1.0000 | 1.0000 | True | 0.6 |
| KB1 | ff | 0 | example_only | v2y | delivered | 18 | pool_exhausted | 0 | 0 | 0 | 0 | 1 | 0 | True | 0.6667 | 1.0000 | 0.4091 | 0.5806 | False | 0.2 |
| KB1 | ff | 1 | example_only | v2y | delivered | 37 | pool_exhausted | 0 | 0 | 1 | 0 | 2 | 0 | True | 1.0000 | 1.0000 | 0.4545 | 0.6250 | False | 0.2 |
| KB1 | ff | 2 | example_only | v2y | delivered | 18 | pool_exhausted | 0 | 0 | 0 | 0 | 1 | 0 | True | 0.6667 | 1.0000 | 0.3182 | 0.4828 | False | 0.1 |
| KB1 | ff | 0 | example_first | v2y | delivered | 137 | no_query | 0 | 0 | 1 | 0 | 10 | 0 | True | 1.0000 | 1.0000 | 1.0000 | 1.0000 | True | 0.5 |
| KB1 | ff | 1 | example_first | v2y | delivered | 135 | no_query | 0 | 0 | 2 | 0 | 12 | 0 | True | 1.0000 | 1.0000 | 1.0000 | 1.0000 | True | 0.5 |
| KB1 | ff | 2 | example_first | v2y | delivered | 128 | no_query | 0 | 0 | 2 | 0 | 10 | 0 | True | 1.0000 | 1.0000 | 1.0000 | 1.0000 | True | 0.4 |
| KB2 | rs_1n | 0 | example_only | v2y | delivered | 58 | pool_exhausted | 0 | 0 | 0 | 0 | 2 | 0 | True | 0.9833 | 1.0000 | 0.0556 | 0.1053 | False | 4.2 |
| KB2 | rs_1n | 1 | example_only | v2y | delivered | 108 | pool_exhausted | 0 | 0 | 0 | 0 | 5 | 0 | True | 1.0000 | 1.0000 | 0.0819 | 0.1514 | False | 5.2 |
| KB2 | rs_1n | 2 | example_only | v2y | delivered | 94 | pool_exhausted | 0 | 0 | 0 | 0 | 4 | 0 | True | 1.0000 | 1.0000 | 0.0673 | 0.1260 | False | 5.2 |
| KB2 | rs_1n | 0 | example_first | v2y | delivered | 2373 | no_query | 0 | 0 | 1 | 0 | 102 | 0 | True | 1.0000 | 1.0000 | 1.0000 | 1.0000 | True | 48.9 |
| KB2 | rs_1n | 1 | example_first | v2y | delivered | 2360 | no_query | 0 | 0 | 1 | 0 | 102 | 0 | True | 1.0000 | 1.0000 | 1.0000 | 1.0000 | True | 45.4 |
| KB2 | rs_1n | 2 | example_first | v2y | delivered | 2314 | no_query | 0 | 0 | 1 | 0 | 102 | 0 | True | 1.0000 | 1.0000 | 1.0000 | 1.0000 | True | 47.8 |
| KB2 | rs_2n | 0 | example_only | v2y | delivered | 76 | pool_exhausted | 0 | 0 | 0 | 0 | 3 | 0 | True | 0.9917 | 1.0000 | 0.0322 | 0.0623 | False | 8.5 |
| KB2 | rs_2n | 1 | example_only | v2y | delivered | 77 | pool_exhausted | 0 | 0 | 0 | 0 | 3 | 0 | True | 1.0000 | 1.0000 | 0.0322 | 0.0623 | False | 8.6 |
| KB2 | rs_2n | 2 | example_only | v2y | delivered | 90 | pool_exhausted | 0 | 0 | 0 | 0 | 4 | 0 | True | 1.0000 | 1.0000 | 0.0351 | 0.0678 | False | 10.1 |
| KB2 | rs_2n | 0 | example_first | v2y | delivered | 2381 | no_query | 0 | 0 | 1 | 0 | 102 | 0 | True | 1.0000 | 1.0000 | 1.0000 | 1.0000 | True | 55.4 |
| KB2 | rs_2n | 1 | example_first | v2y | delivered | 2466 | no_query | 0 | 0 | 1 | 0 | 102 | 0 | True | 1.0000 | 1.0000 | 1.0000 | 1.0000 | True | 56.5 |
| KB2 | rs_2n | 2 | example_first | v2y | delivered | 2412 | no_query | 0 | 0 | 1 | 0 | 102 | 0 | True | 1.0000 | 1.0000 | 1.0000 | 1.0000 | True | 57.6 |
| KB2 | rs_3n | 0 | example_only | v2y | delivered | 85 | pool_exhausted | 0 | 0 | 0 | 0 | 3 | 0 | True | 1.0000 | 1.0000 | 0.0322 | 0.0623 | False | 13.4 |
| KB2 | rs_3n | 1 | example_only | v2y | delivered | 95 | pool_exhausted | 0 | 0 | 0 | 0 | 4 | 0 | True | 1.0000 | 1.0000 | 0.0351 | 0.0678 | False | 12.5 |
| KB2 | rs_3n | 2 | example_only | v2y | delivered | 85 | pool_exhausted | 0 | 0 | 0 | 0 | 3 | 0 | True | 0.9944 | 1.0000 | 0.0322 | 0.0623 | False | 13.0 |
| KB2 | rs_3n | 0 | example_first | v2y | delivered | 2399 | no_query | 0 | 0 | 1 | 0 | 102 | 0 | True | 1.0000 | 1.0000 | 1.0000 | 1.0000 | True | 63.0 |
| KB2 | rs_3n | 1 | example_first | v2y | delivered | 2408 | no_query | 0 | 0 | 1 | 0 | 102 | 0 | True | 1.0000 | 1.0000 | 1.0000 | 1.0000 | True | 58.5 |
| KB2 | rs_3n | 2 | example_first | v2y | delivered | 2365 | no_query | 0 | 0 | 1 | 0 | 102 | 0 | True | 1.0000 | 1.0000 | 1.0000 | 1.0000 | True | 59.7 |
| KB2 | rs_m | 0 | example_only | v2y | delivered | 8 | pool_exhausted | 0 | 0 | 0 | 0 | 0 | 0 | True | 1.0000 |  | 0.0175 | 0.0000 | False | 0.4 |
| KB2 | rs_m | 1 | example_only | v2y | delivered | 9 | pool_exhausted | 0 | 0 | 0 | 0 | 0 | 0 | True | 1.0000 |  | 0.0175 | 0.0000 | False | 0.6 |
| KB2 | rs_m | 2 | example_only | v2y | delivered | 9 | pool_exhausted | 0 | 0 | 0 | 0 | 0 | 0 | True | 1.0000 |  | 0.0175 | 0.0000 | False | 0.5 |
| KB2 | rs_m | 0 | example_first | v2y | delivered | 2365 | no_query | 0 | 0 | 1 | 0 | 102 | 0 | True | 1.0000 | 1.0000 | 1.0000 | 1.0000 | True | 61.1 |
| KB2 | rs_m | 1 | example_first | v2y | delivered | 2386 | no_query | 0 | 0 | 1 | 0 | 102 | 0 | True | 1.0000 | 1.0000 | 1.0000 | 1.0000 | True | 60.0 |
| KB2 | rs_m | 2 | example_first | v2y | delivered | 2424 | no_query | 0 | 0 | 1 | 0 | 102 | 0 | True | 1.0000 | 1.0000 | 1.0000 | 1.0000 | True | 59.0 |
| KB2 | 2cov | 0 | example_only | v2y | delivered | 44 | pool_exhausted | 0 | 0 | 0 | 0 | 3 | 0 | True | 1.0000 | 1.0000 | 0.0585 | 0.1105 | False | 0.8 |
| KB2 | 2cov | 1 | example_only | v2y | delivered | 41 | pool_exhausted | 0 | 0 | 0 | 0 | 3 | 0 | True | 1.0000 | 1.0000 | 0.0585 | 0.1105 | False | 0.7 |
| KB2 | 2cov | 2 | example_only | v2y | delivered | 26 | pool_exhausted | 0 | 0 | 0 | 0 | 2 | 0 | True | 0.8000 | 1.0000 | 0.0263 | 0.0513 | False | 0.5 |
| KB2 | 2cov | 0 | example_first | v2y | delivered | 2425 | no_query | 0 | 0 | 1 | 0 | 102 | 0 | True | 1.0000 | 1.0000 | 1.0000 | 1.0000 | True | 79.4 |
| KB2 | 2cov | 1 | example_first | v2y | delivered | 2459 | no_query | 0 | 0 | 1 | 0 | 102 | 0 | True | 1.0000 | 1.0000 | 1.0000 | 1.0000 | True | 80.6 |
| KB2 | 2cov | 2 | example_first | v2y | delivered | 2472 | no_query | 0 | 0 | 1 | 0 | 102 | 0 | True | 1.0000 | 1.0000 | 1.0000 | 1.0000 | True | 68.2 |
| KB2 | ff | 0 | example_only | v2y | delivered | 49 | pool_exhausted | 0 | 0 | 0 | 0 | 2 | 0 | True | 0.9583 | 1.0000 | 0.0234 | 0.0457 | False | 2.2 |
| KB2 | ff | 1 | example_only | v2y | delivered | 27 | pool_exhausted | 0 | 0 | 0 | 0 | 1 | 0 | True | 0.9565 | 1.0000 | 0.0234 | 0.0457 | False | 1.8 |
| KB2 | ff | 2 | example_only | v2y | delivered | 59 | pool_exhausted | 0 | 0 | 0 | 0 | 3 | 0 | True | 1.0000 | 1.0000 | 0.0292 | 0.0568 | False | 2.5 |
| KB2 | ff | 0 | example_first | v2y | delivered | 2356 | no_query | 0 | 0 | 1 | 0 | 102 | 0 | True | 1.0000 | 1.0000 | 1.0000 | 1.0000 | True | 39.5 |
| KB2 | ff | 1 | example_first | v2y | delivered | 2459 | no_query | 0 | 0 | 1 | 0 | 102 | 0 | True | 1.0000 | 1.0000 | 1.0000 | 1.0000 | True | 52.4 |
| KB2 | ff | 2 | example_first | v2y | delivered | 2477 | no_query | 0 | 0 | 1 | 0 | 102 | 0 | True | 1.0000 | 1.0000 | 1.0000 | 1.0000 | True | 45.8 |
| KB3 | rs_1n | 0 | example_only | v2y | delivered | 63 | pool_exhausted | 0 | 0 | 0 | 0 | 3 | 0 | True | 1.0000 | 1.0000 | 0.0692 | 0.1295 | False | 9.0 |
| KB3 | rs_1n | 1 | example_only | v2y | delivered | 53 | pool_exhausted | 0 | 0 | 0 | 0 | 2 | 0 | True | 0.9545 | 1.0000 | 0.0615 | 0.1159 | False | 8.7 |
| KB3 | rs_1n | 2 | example_only | v2y | delivered | 42 | pool_exhausted | 0 | 0 | 0 | 0 | 1 | 0 | True | 0.9524 | 1.0000 | 0.0308 | 0.0597 | False | 7.1 |
| KB3 | rs_1n | 0 | example_first | v2y | delivered | 1151 | no_query | 0 | 0 | 0 | 0 | 64 | 0 | True | 1.0000 | 1.0000 | 1.0000 | 1.0000 | True | 47.4 |
| KB3 | rs_1n | 1 | example_first | v2y | delivered | 1113 | no_query | 0 | 0 | 0 | 0 | 64 | 0 | True | 1.0000 | 1.0000 | 1.0000 | 1.0000 | True | 50.3 |
| KB3 | rs_1n | 2 | example_first | v2y | delivered | 1135 | no_query | 0 | 0 | 0 | 0 | 64 | 0 | True | 1.0000 | 1.0000 | 1.0000 | 1.0000 | True | 53.5 |
| KB3 | rs_2n | 0 | example_only | v2y | delivered | 86 | pool_exhausted | 0 | 0 | 0 | 0 | 3 | 0 | True | 1.0000 | 1.0000 | 0.0692 | 0.1295 | False | 12.7 |
| KB3 | rs_2n | 1 | example_only | v2y | delivered | 79 | pool_exhausted | 0 | 0 | 0 | 0 | 2 | 0 | True | 0.9767 | 1.0000 | 0.0615 | 0.1159 | False | 13.7 |
| KB3 | rs_2n | 2 | example_only | v2y | delivered | 86 | pool_exhausted | 0 | 0 | 0 | 0 | 3 | 0 | True | 1.0000 | 1.0000 | 0.0692 | 0.1295 | False | 12.4 |
| KB3 | rs_2n | 0 | example_first | v2y | delivered | 1180 | no_query | 0 | 0 | 0 | 0 | 64 | 0 | True | 1.0000 | 1.0000 | 1.0000 | 1.0000 | True | 47.5 |
| KB3 | rs_2n | 1 | example_first | v2y | delivered | 1127 | no_query | 0 | 0 | 0 | 0 | 64 | 0 | True | 1.0000 | 1.0000 | 1.0000 | 1.0000 | True | 50.1 |
| KB3 | rs_2n | 2 | example_first | v2y | delivered | 1137 | no_query | 0 | 0 | 0 | 0 | 64 | 0 | True | 1.0000 | 1.0000 | 1.0000 | 1.0000 | True | 45.2 |
| KB3 | rs_3n | 0 | example_only | v2y | delivered | 129 | pool_exhausted | 0 | 0 | 0 | 0 | 4 | 0 | True | 1.0000 | 1.0000 | 0.1154 | 0.2069 | False | 17.2 |
| KB3 | rs_3n | 1 | example_only | v2y | delivered | 112 | pool_exhausted | 0 | 0 | 0 | 0 | 3 | 0 | True | 0.9846 | 1.0000 | 0.0692 | 0.1295 | False | 17.2 |
| KB3 | rs_3n | 2 | example_only | v2y | delivered | 113 | pool_exhausted | 0 | 0 | 0 | 0 | 3 | 0 | True | 1.0000 | 1.0000 | 0.0846 | 0.1560 | False | 16.8 |
| KB3 | rs_3n | 0 | example_first | v2y | delivered | 1142 | no_query | 0 | 0 | 0 | 0 | 64 | 0 | True | 1.0000 | 1.0000 | 1.0000 | 1.0000 | True | 43.7 |
| KB3 | rs_3n | 1 | example_first | v2y | delivered | 1151 | no_query | 0 | 0 | 0 | 0 | 64 | 0 | True | 1.0000 | 1.0000 | 1.0000 | 1.0000 | True | 45.9 |
| KB3 | rs_3n | 2 | example_first | v2y | delivered | 1151 | no_query | 0 | 0 | 0 | 0 | 64 | 0 | True | 1.0000 | 1.0000 | 1.0000 | 1.0000 | True | 40.6 |
| KB3 | rs_m | 0 | example_only | v2y | delivered | 8 | pool_exhausted | 0 | 0 | 0 | 0 | 0 | 0 | True | 0.8333 |  | 0.0231 | 0.0000 | False | 2.1 |
| KB3 | rs_m | 1 | example_only | v2y | delivered | 16 | pool_exhausted | 0 | 0 | 0 | 0 | 1 | 0 | True | 1.0000 | 1.0000 | 0.0308 | 0.0597 | False | 3.0 |
| KB3 | rs_m | 2 | example_only | v2y | delivered | 17 | pool_exhausted | 0 | 0 | 0 | 0 | 1 | 0 | True | 1.0000 | 1.0000 | 0.0308 | 0.0597 | False | 3.3 |
| KB3 | rs_m | 0 | example_first | v2y | delivered | 1102 | no_query | 0 | 0 | 0 | 0 | 64 | 0 | True | 1.0000 | 1.0000 | 1.0000 | 1.0000 | True | 53.1 |
| KB3 | rs_m | 1 | example_first | v2y | delivered | 1100 | no_query | 0 | 0 | 0 | 0 | 64 | 0 | True | 1.0000 | 1.0000 | 1.0000 | 1.0000 | True | 91.9 |
| KB3 | rs_m | 2 | example_first | v2y | delivered | 1111 | no_query | 0 | 0 | 0 | 0 | 64 | 0 | True | 1.0000 | 1.0000 | 1.0000 | 1.0000 | True | 73.7 |
| KB3 | 2cov | 0 | example_only | v2y | delivered | 37 | pool_exhausted | 0 | 0 | 0 | 0 | 3 | 0 | True | 0.8333 | 1.0000 | 0.1077 | 0.1944 | False | 3.9 |
| KB3 | 2cov | 1 | example_only | v2y | delivered | 36 | pool_exhausted | 0 | 0 | 0 | 0 | 3 | 0 | True | 0.7500 | 1.0000 | 0.0846 | 0.1560 | False | 3.7 |
| KB3 | 2cov | 2 | example_only | v2y | delivered | 36 | pool_exhausted | 0 | 0 | 0 | 0 | 3 | 0 | True | 1.0000 | 1.0000 | 0.0538 | 0.1022 | False | 3.5 |
| KB3 | 2cov | 0 | example_first | v2y | delivered | 1077 | no_query | 0 | 0 | 0 | 0 | 64 | 0 | True | 1.0000 | 1.0000 | 1.0000 | 1.0000 | True | 116.0 |
| KB3 | 2cov | 1 | example_first | v2y | delivered | 1117 | no_query | 0 | 0 | 0 | 0 | 64 | 0 | True | 1.0000 | 1.0000 | 1.0000 | 1.0000 | True | 58.6 |
| KB3 | 2cov | 2 | example_first | v2y | delivered | 1091 | no_query | 0 | 0 | 0 | 0 | 64 | 0 | True | 1.0000 | 1.0000 | 1.0000 | 1.0000 | True | 73.8 |
| KB3 | ff | 0 | example_only | v2y | delivered | 28 | pool_exhausted | 0 | 0 | 0 | 0 | 1 | 0 | True | 0.9091 | 1.0000 | 0.0538 | 0.1022 | False | 4.2 |
| KB3 | ff | 1 | example_only | v2y | delivered | 40 | pool_exhausted | 0 | 0 | 0 | 0 | 2 | 0 | True | 1.0000 | 1.0000 | 0.0615 | 0.1159 | False | 6.7 |
| KB3 | ff | 2 | example_only | v2y | delivered | 34 | pool_exhausted | 0 | 0 | 0 | 0 | 2 | 0 | True | 0.8889 | 1.0000 | 0.0385 | 0.0741 | False | 5.9 |
| KB3 | ff | 0 | example_first | v2y | delivered | 1127 | no_query | 0 | 0 | 0 | 0 | 64 | 0 | True | 1.0000 | 1.0000 | 1.0000 | 1.0000 | True | 58.5 |
| KB3 | ff | 1 | example_first | v2y | delivered | 1085 | no_query | 0 | 0 | 0 | 0 | 64 | 0 | True | 1.0000 | 1.0000 | 1.0000 | 1.0000 | True | 64.3 |
| KB3 | ff | 2 | example_first | v2y | delivered | 1160 | no_query | 0 | 0 | 0 | 0 | 64 | 0 | True | 1.0000 | 1.0000 | 1.0000 | 1.0000 | True | 92.3 |
