# Phase 5 report, second stage: KB4 and the KB7 timing fold

Date 2026-12-08. Branch `feat/sosym-r2`. Nothing pushed. KB5 has not been started.

| Commit | Content |
|---|---|
| `29b71d4`, `9fc92e6` | Cap of 5,000 queries, new table columns, timing fold; plan update |
| `ff3c235` | Data of KB4 |
| `2c8ad4b` | Data of the KB7 timing fold |

## Outcome
KB4 is complete: 36 v2y folds and 18 v2 folds, 19.2 machine-hours. The KB7 timing fold is done too.
Nothing unsound was found, and no stop condition was met.

- **v2y example_first:** all 18 KB4 folds learned a theory equivalent to the target.
- **v2 example_first:** none did. All 18 folds were cut off by the cap of 5,000 queries.
- **KB7 timing fold:** 3,014 queries in 1.54 h, ended on its own.
- **Remaining work:** about 130 h for v2y on KB5, KB7 and KB6, and about 145 h more if v2 is run on
  KB5 and KB6.

## KB4 by mode and variant
Means over 18 folds. Round 1 is the corrected re-score (`r1_rescore`).

| Mode | Version | Queries | Stop | Collapses per fold | Accuracy | Semantic F1 | Equivalent | Runtime (h) |
|---|---|---|---|---|---|---|---|---|
| example_first | Round 1 | 5,000 | cap, 18 of 18 | not recorded | 0.990 | 0.136 | 0 | 23.16 |
| example_first | v2y | 4,608 | no query left, 18 of 18 | 1 | 1.000 | 0.999 | 18 | 6.79 |
| example_first | v2 | 5,000 | cap, 18 of 18 | 84 (19 to 130) | 1.000 | 0.647 | 0 | 12.01 |
| example_first | first-collapse snapshot | 1,318 | | | 1.000 | 0.420 | not scored | |
| example_only | Round 1 | 100 | pool exhausted, 18 of 18 | not recorded | 0.974 | 0.029 | 0 | 0.45 |
| example_only | v2y | 94 | pool exhausted, 18 of 18 | 0 | 0.977 | 0.040 | 0 | 0.43 |

- **The v2y F1 of 0.999 goes with 18 equivalent theories by design.** The semantic scores count only
  constraints learned from the bias. Equivalence also counts the fallback clause.
- **Timeouts:** none. **Query cap:** the 18 v2 folds only.
- **The snapshot is the same for v2y and v2,** because the two differ only after the first collapse.

## Soundness
| Check | KB4 | KB7 timing fold |
|---|---|---|
| Theories checked (delivered and snapshots) | 90 | 1 |
| Unsound constraints | 0 of 6,809 | 0 of 114 |
| Unsound fallback clauses | 0 of 1,533 | none present |
| Learned constraints not entailed by the target, before Reduce | 0 | 0 |
| Depth-limit hits | 0 | 0 |

There is no learned-not-entailed constraint, so there is nothing to trace.

## Cells that needed v2
All six KB4 example_first cells (rs_1n, rs_2n, rs_3n, rs_m, 2cov, ff). No example_only cell did.

- **Cause:** each v2y fold collapsed exactly once. In all 18 folds the fallback clause is the one KB4
  target clause that the bias does not contain:
  `!Previouslyvisitedpages | Locallyvisitedpages | Externalreferringpages`.
- **Why v2 does not finish:** its fallback clause covers all 291 features, so it excludes one
  configuration. The same missing target clause then causes the next collapse.

## KB7 timing fold
KB7 rs_1n example_first fold 0, v2y.

| Queries | Stop | Runtime | Collapses | Constraints learned | Accuracy | Negatives in the test set |
|---|---|---|---|---|---|---|
| 3,014 | no query left | 5,538 s (1.54 h) | 0 | 114 | 1.0 | 5 |

The old cap of 1,000 would have cut it off. Its semantic scores come when the cell's three folds are done.

## Projection at a cap of 5,000
Remaining machine-hours: expected, with the range in brackets.

| KB | Folds per mode | v2y example_first | v2y example_only | v2 example_first | Total |
|---|---|---|---|---|---|
| KB5 | 12 | 37 (20 to 72) | 6 | 65 (35 to 72) | 108 (61 to 150) |
| KB7 | 18 (1 done) | 33 (26 to 50) | 3 (2 to 4) | 0, if no fold collapses | 36 (28 to 54) |
| KB6 | 18 | 45 (41 to 108) | 6 (4 to 8) | 80 (73 to 108) | 131 (118 to 224) |
| **Sum** | | **115 (87 to 230)** | **15 (12 to 18)** | **145 (108 to 180)** | **275 (207 to 428)** |

**These are rough for KB5 and KB6:** neither has a v2y fold yet. With the 21.5 h already used, the total
of about 300 h is inside the plan's 205 to 335 h.

How the projection is made:

- **Queries:** KB4 needed 10.8 per target clause and KB7 10.5. KB5 (989 clauses) and KB6 (690) would need
  about 10,500 and 7,300, so **their example_first folds will probably all be cut off by the cap.**
- **KB7:** the timing fold times 1.24, because the other strategies take longer on average on KB3 and KB4.
- **KB6:** the KB7 time per query, scaled by bias size (10,820 against 13,732).
- **KB5:** Round 1's 6.96 s per query times 0.32, the v2y ratio measured on KB4.
- **Ranges for KB5 and KB6:** the spread of consistency checks over KB4 and KB7, at about 3 ms each. The
  upper end is 6 h per fold, the timeout.
- **example_only:** Round 1 times for KB5; scaled by pool size for KB6 and KB7.
- **v2:** 1.77 times v2y, as on KB4, and at most 6 h per fold.

**Correction, 2026-12-08, 23:30.** The paragraph below is out of date on two points. S3 needs no more
sweep time: its ConGen sweeps on KB7 and KB6 finished on 7 December. Weekends are free too, which
gives about 376 h until 31 December, at least 280 h of them usable. So v2 may fit as well.

**Calendar.** After Wednesday 08:00 there are 16 weekday nights before 31 December, 232 h at most. A fold
may not start after 02:00, so about 170 h are usable. S3 needs 16 to 55 h of that. The v2y runs fit if
they come out as expected. v2 on KB5 and KB6 does not fit as well.

## What was unexpected
1. **v2 cost 1.8 times as much as v2y and produced worse theories.** KB5 lacks 9 target clauses and KB6
   lacks 19, so v2 will most likely be cut off there in the same way.
2. **Accuracy does not separate the theories.** It is 1.0 in all 18 folds for v2y (F1 0.999), for v2
   (F1 0.647) and for the snapshot (F1 0.420). Two of the three rs_m test sets have no negative example.
3. **Runtime is not proportional to queries.** KB4 2cov fold 0 took 3,117 s, twice its sibling folds, at
   almost the same number of queries. This is work, not noise: it made 1.67 million consistency checks
   against 1.14 million, and the same fold was the slowest in Round 1.

## Checks
| Check | Result |
|---|---|
| Suite | 616 passed, 1 skipped |
| Lint (`lint_files`, 6 files) | 4 errors, all false positives: names passed as strings to `monkeypatch.setattr` |
| `conacq/` | not changed during the runs |

## Unresolved questions
1. Go-ahead for KB5?
2. Should v2 be run on KB5 and KB6? Recommendation: no, or on rs_1n only. KB4 already shows how v2 differs
   from v2y, and KB5 would not reach v2 before about 26 h of v2y, so this need not delay the start.

## Per-unit table
KB4 and the KB7 timing fold. All KBs are in `data/results_sosym_r2/interactive/units.csv`. Accuracy is not
interpretable where `test_neg` is 0.

| KB | strategy | fold | mode | variant | theory | queries | stop | cut_off | collapses | depth_limit_hits | max_depth | learned_not_entailed | n_kb | n_fallback_clauses | usable | test_neg | accuracy | sem_P | sem_R | sem_F1 | exact_equiv | runtime_s |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| KB4 | rs_1n | 0 | example_only | v2y | delivered | 145 | pool_exhausted |  | 0 | 0 | 0 | 0 | 5 | 0 | True | 10 | 0.9898 | 1.0000 | 0.0304 | 0.0590 | False | 81.5 |
| KB4 | rs_1n | 1 | example_only | v2y | delivered | 123 | pool_exhausted |  | 0 | 0 | 0 | 0 | 4 | 0 | True | 10 | 1.0000 | 1.0000 | 0.0210 | 0.0412 | False | 78.4 |
| KB4 | rs_1n | 2 | example_only | v2y | delivered | 123 | pool_exhausted |  | 0 | 0 | 0 | 0 | 4 | 0 | True | 9 | 0.9896 | 1.0000 | 0.0257 | 0.0501 | False | 83.1 |
| KB4 | rs_1n | 0 | example_first | v2y | delivered | 4588 | no_query |  | 1 | 0 | 1 | 0 | 182 | 1 | True | 10 | 1.0000 | 1.0000 | 0.9977 | 0.9988 | True | 1013.5 |
| KB4 | rs_1n | 0 | example_first | v2y | first_collapse | 423 |  |  |  |  |  |  | 15 | 0 | True | 10 | 1.0000 | 1.0000 | 0.0864 | 0.1591 |  |  |
| KB4 | rs_1n | 1 | example_first | v2y | delivered | 4670 | no_query |  | 1 | 0 | 1 | 0 | 182 | 1 | True | 10 | 1.0000 | 1.0000 | 0.9977 | 0.9988 | True | 1086.5 |
| KB4 | rs_1n | 1 | example_first | v2y | first_collapse | 350 |  |  |  |  |  |  | 13 | 0 | True | 10 | 1.0000 | 1.0000 | 0.0561 | 0.1062 |  |  |
| KB4 | rs_1n | 2 | example_first | v2y | delivered | 4577 | no_query |  | 1 | 0 | 1 | 0 | 183 | 1 | True | 9 | 1.0000 | 1.0000 | 0.9977 | 0.9988 | True | 1123.3 |
| KB4 | rs_1n | 2 | example_first | v2y | first_collapse | 750 |  |  |  |  |  |  | 28 | 0 | True | 9 | 1.0000 | 1.0000 | 0.1519 | 0.2637 |  |  |
| KB4 | rs_2n | 0 | example_only | v2y | delivered | 182 | pool_exhausted |  | 0 | 0 | 0 | 0 | 6 | 0 | True | 20 | 1.0000 | 1.0000 | 0.0327 | 0.0633 | False | 155.2 |
| KB4 | rs_2n | 1 | example_only | v2y | delivered | 121 | pool_exhausted |  | 0 | 0 | 0 | 0 | 2 | 0 | True | 19 | 0.9691 | 1.0000 | 0.0164 | 0.0322 | False | 155.8 |
| KB4 | rs_2n | 2 | example_only | v2y | delivered | 149 | pool_exhausted |  | 0 | 0 | 0 | 0 | 4 | 0 | True | 19 | 1.0000 | 1.0000 | 0.0257 | 0.0501 | False | 149.0 |
| KB4 | rs_2n | 0 | example_first | v2y | delivered | 4670 | no_query |  | 1 | 0 | 1 | 0 | 183 | 1 | True | 20 | 1.0000 | 1.0000 | 0.9977 | 0.9988 | True | 1025.6 |
| KB4 | rs_2n | 0 | example_first | v2y | first_collapse | 390 |  |  |  |  |  |  | 13 | 0 | True | 20 | 1.0000 | 1.0000 | 0.0678 | 0.1269 |  |  |
| KB4 | rs_2n | 1 | example_first | v2y | delivered | 4540 | no_query |  | 1 | 0 | 1 | 0 | 181 | 1 | True | 19 | 1.0000 | 1.0000 | 0.9977 | 0.9988 | True | 1071.4 |
| KB4 | rs_2n | 1 | example_first | v2y | first_collapse | 343 |  |  |  |  |  |  | 11 | 0 | True | 19 | 1.0000 | 1.0000 | 0.1308 | 0.2314 |  |  |
| KB4 | rs_2n | 2 | example_first | v2y | delivered | 4511 | no_query |  | 1 | 0 | 1 | 0 | 183 | 1 | True | 19 | 1.0000 | 1.0000 | 0.9977 | 0.9988 | True | 989.8 |
| KB4 | rs_2n | 2 | example_first | v2y | first_collapse | 855 |  |  |  |  |  |  | 34 | 0 | True | 19 | 1.0000 | 1.0000 | 0.1986 | 0.3314 |  |  |
| KB4 | rs_3n | 0 | example_only | v2y | delivered | 206 | pool_exhausted |  | 0 | 0 | 0 | 0 | 6 | 0 | True | 29 | 1.0000 | 1.0000 | 0.0304 | 0.0590 | False | 247.6 |
| KB4 | rs_3n | 1 | example_only | v2y | delivered | 182 | pool_exhausted |  | 0 | 0 | 1 | 0 | 5 | 0 | True | 29 | 1.0000 | 1.0000 | 0.0444 | 0.0850 | False | 210.6 |
| KB4 | rs_3n | 2 | example_only | v2y | delivered | 175 | pool_exhausted |  | 0 | 0 | 0 | 0 | 5 | 0 | True | 29 | 0.9966 | 1.0000 | 0.0257 | 0.0501 | False | 247.2 |
| KB4 | rs_3n | 0 | example_first | v2y | delivered | 4564 | no_query |  | 1 | 0 | 1 | 0 | 181 | 1 | True | 29 | 1.0000 | 1.0000 | 0.9977 | 0.9988 | True | 1165.1 |
| KB4 | rs_3n | 0 | example_first | v2y | first_collapse | 939 |  |  |  |  |  |  | 34 | 0 | True | 29 | 1.0000 | 1.0000 | 0.2827 | 0.4408 |  |  |
| KB4 | rs_3n | 1 | example_first | v2y | delivered | 4644 | no_query |  | 1 | 0 | 1 | 0 | 182 | 1 | True | 29 | 1.0000 | 1.0000 | 0.9977 | 0.9988 | True | 1049.2 |
| KB4 | rs_3n | 1 | example_first | v2y | first_collapse | 1640 |  |  |  |  |  |  | 63 | 0 | True | 29 | 1.0000 | 1.0000 | 0.3458 | 0.5139 |  |  |
| KB4 | rs_3n | 2 | example_first | v2y | delivered | 4560 | no_query |  | 1 | 0 | 1 | 0 | 182 | 1 | True | 29 | 1.0000 | 1.0000 | 0.9977 | 0.9988 | True | 1214.1 |
| KB4 | rs_3n | 2 | example_first | v2y | first_collapse | 730 |  |  |  |  |  |  | 29 | 0 | True | 29 | 1.0000 | 1.0000 | 0.1893 | 0.3183 |  |  |
| KB4 | rs_m | 0 | example_only | v2y | delivered | 7 | pool_exhausted |  | 0 | 0 | 0 | 0 | 0 | 0 | True | 1 | 0.8571 |  | 0.0070 | 0.0000 | False | 4.6 |
| KB4 | rs_m | 1 | example_only | v2y | delivered | 21 | pool_exhausted |  | 0 | 0 | 0 | 0 | 1 | 0 | True | 0 | 1.0000 | 1.0000 | 0.0093 | 0.0185 | False | 5.8 |
| KB4 | rs_m | 2 | example_only | v2y | delivered | 23 | pool_exhausted |  | 0 | 0 | 0 | 0 | 1 | 0 | True | 0 | 1.0000 | 1.0000 | 0.0093 | 0.0185 | False | 7.8 |
| KB4 | rs_m | 0 | example_first | v2y | delivered | 4569 | no_query |  | 1 | 0 | 1 | 0 | 182 | 1 | True | 1 | 1.0000 | 1.0000 | 0.9977 | 0.9988 | True | 1672.7 |
| KB4 | rs_m | 0 | example_first | v2y | first_collapse | 2252 |  |  |  |  |  |  | 93 | 0 | True | 1 | 1.0000 | 1.0000 | 0.4743 | 0.6434 |  |  |
| KB4 | rs_m | 1 | example_first | v2y | delivered | 4572 | no_query |  | 1 | 0 | 1 | 0 | 183 | 1 | True | 0 | 1.0000 | 1.0000 | 0.9977 | 0.9988 | True | 1838.5 |
| KB4 | rs_m | 1 | example_first | v2y | first_collapse | 3752 |  |  |  |  |  |  | 148 | 0 | True | 0 | 1.0000 | 1.0000 | 0.8388 | 0.9123 |  |  |
| KB4 | rs_m | 2 | example_first | v2y | delivered | 4561 | no_query |  | 1 | 0 | 1 | 0 | 183 | 1 | True | 0 | 1.0000 | 1.0000 | 0.9977 | 0.9988 | True | 1833.2 |
| KB4 | rs_m | 2 | example_first | v2y | first_collapse | 1860 |  |  |  |  |  |  | 75 | 0 | True | 0 | 1.0000 | 1.0000 | 0.4860 | 0.6541 |  |  |
| KB4 | 2cov | 0 | example_only | v2y | delivered | 28 | pool_exhausted |  | 0 | 0 | 0 | 0 | 1 | 0 | True | 6 | 1.0000 | 1.0000 | 0.0280 | 0.0545 | False | 7.0 |
| KB4 | 2cov | 1 | example_only | v2y | delivered | 1 | pool_exhausted |  | 0 | 0 | 0 | 0 | 0 | 0 | True | 6 | 0.8333 |  | 0.0070 | 0.0000 | False | 0.5 |
| KB4 | 2cov | 2 | example_only | v2y | delivered | 29 | pool_exhausted |  | 0 | 0 | 0 | 0 | 1 | 0 | True | 5 | 1.0000 | 1.0000 | 0.0280 | 0.0545 | False | 7.7 |
| KB4 | 2cov | 0 | example_first | v2y | delivered | 4759 | no_query |  | 1 | 0 | 1 | 0 | 182 | 1 | True | 6 | 1.0000 | 1.0000 | 0.9977 | 0.9988 | True | 3117.5 |
| KB4 | 2cov | 0 | example_first | v2y | first_collapse | 2467 |  |  |  |  |  |  | 98 | 0 | True | 6 | 1.0000 | 1.0000 | 0.5234 | 0.6871 |  |  |
| KB4 | 2cov | 1 | example_first | v2y | delivered | 4575 | no_query |  | 1 | 0 | 1 | 0 | 183 | 1 | True | 6 | 1.0000 | 1.0000 | 0.9977 | 0.9988 | True | 1553.9 |
| KB4 | 2cov | 1 | example_first | v2y | first_collapse | 3050 |  |  |  |  |  |  | 121 | 0 | True | 6 | 1.0000 | 1.0000 | 0.7079 | 0.8290 |  |  |
| KB4 | 2cov | 2 | example_first | v2y | delivered | 4711 | no_query |  | 1 | 0 | 1 | 0 | 183 | 1 | True | 5 | 1.0000 | 1.0000 | 0.9977 | 0.9988 | True | 1538.2 |
| KB4 | 2cov | 2 | example_first | v2y | first_collapse | 1368 |  |  |  |  |  |  | 60 | 0 | True | 5 | 1.0000 | 1.0000 | 0.2780 | 0.4351 |  |  |
| KB4 | ff | 0 | example_only | v2y | delivered | 66 | pool_exhausted |  | 0 | 0 | 0 | 0 | 2 | 0 | True | 3 | 1.0000 | 1.0000 | 0.0164 | 0.0322 | False | 29.9 |
| KB4 | ff | 1 | example_only | v2y | delivered | 50 | pool_exhausted |  | 0 | 0 | 0 | 0 | 1 | 0 | True | 2 | 0.9730 | 1.0000 | 0.0117 | 0.0231 | False | 30.5 |
| KB4 | ff | 2 | example_only | v2y | delivered | 55 | pool_exhausted |  | 0 | 0 | 0 | 0 | 2 | 0 | True | 2 | 0.9730 | 1.0000 | 0.0140 | 0.0276 | False | 33.0 |
| KB4 | ff | 0 | example_first | v2y | delivered | 4626 | no_query |  | 1 | 0 | 1 | 0 | 182 | 1 | True | 3 | 1.0000 | 1.0000 | 0.9977 | 0.9988 | True | 872.4 |
| KB4 | ff | 0 | example_first | v2y | first_collapse | 1139 |  |  |  |  |  |  | 46 | 0 | True | 3 | 1.0000 | 1.0000 | 0.2150 | 0.3538 |  |  |
| KB4 | ff | 1 | example_first | v2y | delivered | 4557 | no_query |  | 1 | 0 | 1 | 0 | 181 | 1 | True | 2 | 1.0000 | 1.0000 | 0.9977 | 0.9988 | True | 1091.1 |
| KB4 | ff | 1 | example_first | v2y | first_collapse | 906 |  |  |  |  |  |  | 35 | 0 | True | 2 | 1.0000 | 1.0000 | 0.2009 | 0.3346 |  |  |
| KB4 | ff | 2 | example_first | v2y | delivered | 4686 | no_query |  | 1 | 0 | 1 | 0 | 182 | 1 | True | 2 | 1.0000 | 1.0000 | 0.9977 | 0.9988 | True | 1184.6 |
| KB4 | ff | 2 | example_first | v2y | first_collapse | 501 |  |  |  |  |  |  | 20 | 0 | True | 2 | 1.0000 | 1.0000 | 0.1238 | 0.2204 |  |  |
| KB4 | rs_1n | 0 | example_first | v2 | delivered | 5000 | max_queries | cap | 123 | 0 | 1 | 0 | 38 | 123 | True | 10 | 1.0000 | 1.0000 | 0.2477 | 0.3970 | False | 2458.5 |
| KB4 | rs_1n | 0 | example_first | v2 | first_collapse | 423 |  |  |  |  |  |  | 15 | 0 | True | 10 | 1.0000 | 1.0000 | 0.0864 | 0.1591 |  |  |
| KB4 | rs_1n | 1 | example_first | v2 | delivered | 5000 | max_queries | cap | 130 | 0 | 1 | 0 | 29 | 130 | True | 10 | 1.0000 | 1.0000 | 0.1565 | 0.2707 | False | 2455.0 |
| KB4 | rs_1n | 1 | example_first | v2 | first_collapse | 350 |  |  |  |  |  |  | 13 | 0 | True | 10 | 1.0000 | 1.0000 | 0.0561 | 0.1062 |  |  |
| KB4 | rs_1n | 2 | example_first | v2 | delivered | 5000 | max_queries | cap | 121 | 0 | 1 | 0 | 39 | 121 | True | 9 | 1.0000 | 1.0000 | 0.2103 | 0.3475 | False | 2689.7 |
| KB4 | rs_1n | 2 | example_first | v2 | first_collapse | 750 |  |  |  |  |  |  | 28 | 0 | True | 9 | 1.0000 | 1.0000 | 0.1519 | 0.2637 |  |  |
| KB4 | rs_2n | 0 | example_first | v2 | delivered | 5000 | max_queries | cap | 129 | 0 | 1 | 0 | 30 | 129 | True | 20 | 1.0000 | 1.0000 | 0.2126 | 0.3507 | False | 2036.8 |
| KB4 | rs_2n | 0 | example_first | v2 | first_collapse | 390 |  |  |  |  |  |  | 13 | 0 | True | 20 | 1.0000 | 1.0000 | 0.0678 | 0.1269 |  |  |
| KB4 | rs_2n | 1 | example_first | v2 | delivered | 5000 | max_queries | cap | 69 | 0 | 1 | 0 | 111 | 69 | True | 19 | 1.0000 | 1.0000 | 0.6612 | 0.7961 | False | 1280.8 |
| KB4 | rs_2n | 1 | example_first | v2 | first_collapse | 343 |  |  |  |  |  |  | 11 | 0 | True | 19 | 1.0000 | 1.0000 | 0.1308 | 0.2314 |  |  |
| KB4 | rs_2n | 2 | example_first | v2 | delivered | 5000 | max_queries | cap | 88 | 0 | 1 | 0 | 85 | 88 | True | 19 | 1.0000 | 1.0000 | 0.4743 | 0.6434 | False | 1505.1 |
| KB4 | rs_2n | 2 | example_first | v2 | first_collapse | 855 |  |  |  |  |  |  | 34 | 0 | True | 19 | 1.0000 | 1.0000 | 0.1986 | 0.3314 |  |  |
| KB4 | rs_3n | 0 | example_first | v2 | delivered | 5000 | max_queries | cap | 101 | 0 | 1 | 0 | 65 | 101 | True | 29 | 1.0000 | 1.0000 | 0.4556 | 0.6260 | False | 1958.4 |
| KB4 | rs_3n | 0 | example_first | v2 | first_collapse | 939 |  |  |  |  |  |  | 34 | 0 | True | 29 | 1.0000 | 1.0000 | 0.2827 | 0.4408 |  |  |
| KB4 | rs_3n | 1 | example_first | v2 | delivered | 5000 | max_queries | cap | 99 | 0 | 1 | 0 | 67 | 99 | True | 29 | 1.0000 | 1.0000 | 0.3785 | 0.5492 | False | 1684.8 |
| KB4 | rs_3n | 1 | example_first | v2 | first_collapse | 1640 |  |  |  |  |  |  | 63 | 0 | True | 29 | 1.0000 | 1.0000 | 0.3458 | 0.5139 |  |  |
| KB4 | rs_3n | 2 | example_first | v2 | delivered | 5000 | max_queries | cap | 42 | 0 | 1 | 0 | 140 | 42 | True | 29 | 1.0000 | 1.0000 | 0.8318 | 0.9082 | False | 1427.4 |
| KB4 | rs_3n | 2 | example_first | v2 | first_collapse | 730 |  |  |  |  |  |  | 29 | 0 | True | 29 | 1.0000 | 1.0000 | 0.1893 | 0.3183 |  |  |
| KB4 | rs_m | 0 | example_first | v2 | delivered | 5000 | max_queries | cap | 76 | 0 | 1 | 0 | 105 | 76 | True | 1 | 1.0000 | 1.0000 | 0.5631 | 0.7205 | False | 2718.7 |
| KB4 | rs_m | 0 | example_first | v2 | first_collapse | 2252 |  |  |  |  |  |  | 93 | 0 | True | 1 | 1.0000 | 1.0000 | 0.4743 | 0.6434 |  |  |
| KB4 | rs_m | 1 | example_first | v2 | delivered | 5000 | max_queries | cap | 35 | 0 | 1 | 0 | 153 | 35 | True | 0 | 1.0000 | 1.0000 | 0.8738 | 0.9327 | False | 1984.0 |
| KB4 | rs_m | 1 | example_first | v2 | first_collapse | 3752 |  |  |  |  |  |  | 148 | 0 | True | 0 | 1.0000 | 1.0000 | 0.8388 | 0.9123 |  |  |
| KB4 | rs_m | 2 | example_first | v2 | delivered | 5000 | max_queries | cap | 87 | 0 | 1 | 0 | 87 | 87 | True | 0 | 1.0000 | 1.0000 | 0.5491 | 0.7089 | False | 4259.2 |
| KB4 | rs_m | 2 | example_first | v2 | first_collapse | 1860 |  |  |  |  |  |  | 75 | 0 | True | 0 | 1.0000 | 1.0000 | 0.4860 | 0.6541 |  |  |
| KB4 | 2cov | 0 | example_first | v2 | delivered | 5000 | max_queries | cap | 71 | 0 | 1 | 0 | 107 | 71 | True | 6 | 1.0000 | 1.0000 | 0.5701 | 0.7262 | False | 4736.9 |
| KB4 | 2cov | 0 | example_first | v2 | first_collapse | 2467 |  |  |  |  |  |  | 98 | 0 | True | 6 | 1.0000 | 1.0000 | 0.5234 | 0.6871 |  |  |
| KB4 | 2cov | 1 | example_first | v2 | delivered | 5000 | max_queries | cap | 55 | 0 | 1 | 0 | 128 | 55 | True | 6 | 1.0000 | 1.0000 | 0.7523 | 0.8587 | False | 2325.3 |
| KB4 | 2cov | 1 | example_first | v2 | first_collapse | 3050 |  |  |  |  |  |  | 121 | 0 | True | 6 | 1.0000 | 1.0000 | 0.7079 | 0.8290 |  |  |
| KB4 | 2cov | 2 | example_first | v2 | delivered | 5000 | max_queries | cap | 104 | 0 | 1 | 0 | 69 | 104 | True | 5 | 1.0000 | 1.0000 | 0.3154 | 0.4796 | False | 3065.8 |
| KB4 | 2cov | 2 | example_first | v2 | first_collapse | 1368 |  |  |  |  |  |  | 60 | 0 | True | 5 | 1.0000 | 1.0000 | 0.2780 | 0.4351 |  |  |
| KB4 | ff | 0 | example_first | v2 | delivered | 5000 | max_queries | cap | 19 | 0 | 1 | 0 | 168 | 19 | True | 3 | 1.0000 | 1.0000 | 0.9626 | 0.9810 | False | 1159.4 |
| KB4 | ff | 0 | example_first | v2 | first_collapse | 1139 |  |  |  |  |  |  | 46 | 0 | True | 3 | 1.0000 | 1.0000 | 0.2150 | 0.3538 |  |  |
| KB4 | ff | 1 | example_first | v2 | delivered | 5000 | max_queries | cap | 76 | 0 | 1 | 0 | 101 | 76 | True | 2 | 1.0000 | 1.0000 | 0.5467 | 0.7069 | False | 2107.7 |
| KB4 | ff | 1 | example_first | v2 | first_collapse | 906 |  |  |  |  |  |  | 35 | 0 | True | 2 | 1.0000 | 1.0000 | 0.2009 | 0.3346 |  |  |
| KB4 | ff | 2 | example_first | v2 | delivered | 5000 | max_queries | cap | 90 | 0 | 1 | 0 | 85 | 90 | True | 2 | 1.0000 | 1.0000 | 0.4813 | 0.6498 | False | 3391.7 |
| KB4 | ff | 2 | example_first | v2 | first_collapse | 501 |  |  |  |  |  |  | 20 | 0 | True | 2 | 1.0000 | 1.0000 | 0.1238 | 0.2204 |  |  |
| KB7 | rs_1n | 0 | example_first | v2y | delivered | 3014 | no_query |  | 0 | 0 | 1 | 0 | 114 | 0 | True | 5 | 1.0000 |  |  |  |  | 5537.7 |
