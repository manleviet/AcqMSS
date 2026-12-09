# Phase 6 report: side experiments on KB6 and KB7

**Date:** 2026-12-09. **Code:** `dbec4fb`, `50367ff` (pooling). **Data:** `189a2d4` to `29ea4b2`, one commit per step, and `c2de099` (pooled figures).

## Outcome
- All ten steps ran on 9 December between 10:21 and 11:57. Each ran through `run_untimed.py` under the sweep's lock, with no QuAcq fold running.
- **The reproduction gate passed.** On KB1 to KB5, B and C equal Round 1 in every field except semantic precision. Round 1's rule-learner config gives Round 1's 252 rows exactly. No stop rule applied.
- **On KB6 and KB7 every acceptance check passed:**
  - 18 folds per KB, 15 of them usable.
  - The delivered KB's scores equal the committed evaluation.
  - Both checks that C replays the sweep's Reduce pass on all 36 folds.
- **Main change against the article:** in C, the count of folds above 0.1 stays at 12, but which folds they are changes. The largest movement falls from 0.71 to 0.375. KB6 and KB7 add no fold above 0.1.

## Figures, Round 1 against Round 2
"Round 2" means usable folds and the corrected precision. "KB1-KB5" and "Seven KBs" are computed by `apps/sosym_r2/side_experiment_pool.py` and stored in `data/results_sosym_r2/side_experiments_pooled.json`.

| Figure | Where | Round 1 (84 folds) | KB1-KB5 (76 usable) | KB6-KB7 (30 usable) | Seven KBs (106 usable) |
|---|---|---:|---:|---:|---:|
| C: folds whose semantic F1 moves by more than 0.1 | article | 12 | 12 | 0 | 12 |
| C: largest semantic F1 movement | article | 0.71 | 0.375 | 0.022 | 0.375 |
| C: median movement of the other folds | article | 0.004 | 0.006 | 0.005 | 0.006 |
| C: largest movement of the other folds | article | 0.077 | 0.052 | 0.022 | 0.052 |
| C: largest description F1 movement | article | 0.46 | 0.46 | 0.055 | 0.46 |
| B: KB equivalent to B′, given BG and NE | article | 84 of 84 | 84 of 84 | 36 of 36 | 120 of 120 |
| B: A = B′ on folds with a training positive | article | 73 of 73 | 73 of 73 | 30 of 30 | 103 of 103 |
| B: \|B′\| / \|KB\| | article | 1.4 to about 950 | 1.36 to 18.2 | 1.06 to 58.2 | 1.06 to 58.2 |
| B: semantic F1 difference, median and largest | letter only | 0.221, 0.758 | 0.084, 0.576 | 0.105, 0.694 | 0.086, 0.694 |

- **The B equivalence counts are over every fold.** The stricter form (BG on the left only) gives the same counts. On usable folds both forms hold on 76, 30 and 106 folds.
- **The KB1-KB5 column equals the values converted from Round 1's stored scores before the run** (Phase 6, decision 1). That makes it a check, and `tests/test_side_experiments.py` holds it.
  - One printed value there was wrong: the plan's "0.38" was the converted 0.375 rounded a second time. The value is 0.37497, which is 0.37 at two places.

## Which folds move by more than 0.1 (C)
The count is 12 in both rounds, but three folds left the list and three joined it:

| | Folds |
|---|---|
| In both rounds | REAL-FM-7 FF f1, RS(m) f1 and f2; arcade-game 2-COV f1 and f2, FF f2, RS(m) f0, f1 and f2 |
| Round 1 only (now unusable) | REAL-FM-7 2-COV f1 (0.339) and f2 (0.361); arcade-game 2-COV f0 (0.713, the article's 0.71) |
| Round 2 only (moved above 0.1 by the corrected precision) | REAL-FM-7 FF f0 (0.105) and f2 (0.103), RS(m) f0 (0.167) |

The article's description of the group still holds: all twelve are 2-COV, RS(m) or FF folds of KB1 and KB3. No KB6 or KB7 fold is above 0.1; the largest there is 0.022 (semantic) and 0.055 (description).

## Rule learners on KB6 and KB7 (A)
- **Cells:** 108 in all. 48 are scored, 60 are marked `too_few_instances`, and none are `no_rules_learned`.
- **Unit table:** the means over each unit's scored folds are below. Recall comes first, as in Round 1, because precision is not comparable with the acquisition side.

| Unit | Folds | Learner | Accuracy | Sem. R | Sem. P | Sem. F1 |
|---|---|---|---:|---:|---:|---:|
| KB6 RS(n) | 3 | RIPPER / CN2 / tree | 0.947 / 0.974 / 0.985 | 0.051 / 0.043 / 0.039 | 0.111 / 0.389 / 0.389 | 0.028 / 0.078 / 0.071 |
| KB6 RS(2n) | 3 | RIPPER / CN2 / tree | 0.978 / 0.974 / 0.966 | 0.045 / 0.039 / 0.036 | 0.194 / 0.472 / 0.194 | 0.052 / 0.071 / 0.043 |
| KB6 RS(3n) | 3 | RIPPER / CN2 / tree | 0.974 / 0.975 / 0.975 | 0.048 / 0.039 / 0.036 | 0.150 / 0.333 / 0.056 | 0.053 / 0.069 / 0.020 |
| KB7 RS(n) | **1 of 3 folds** | RIPPER / CN2 / tree | 0.957 / 0.957 / 0.957 | 0.346 / 0.063 / 0.070 | 0.500 / 0.500 / 0.500 | 0.409 / 0.112 / 0.123 |
| KB7 RS(2n) | 3 | RIPPER / CN2 / tree | 0.990 / 0.996 / 0.993 | 0.265 / 0.369 / 0.273 | 1.000 / 1.000 / 1.000 | 0.398 / 0.540 / 0.409 |
| KB7 RS(3n) | 3 | RIPPER / CN2 / tree | 0.988 / 0.998 / 0.998 | 0.269 / 0.181 / 0.091 | 0.917 / 1.000 / 1.000 | 0.403 / 0.285 / 0.167 |

- **KB7 RS(n):** as decided, it is kept out of every pooled figure and of any significance test. `baselines.json` holds `summary_pooled` without it (45 scored cells), beside the script's own `summary`.

## Machine time
The plan estimated about 5 h for KB1 to KB7. The steps actually took 1.6 h in all:

| Step | Estimate | Measured |
|---|---:|---:|
| A, Round 1 config | 0.2 h | 1 min |
| B, KB1-KB4 / KB5 | 0.05 h / 0.1 h | 0.5 min / 1 min |
| C, KB1-KB4 / KB5 | 0.25 h / 1.0 h | 6 min / 15 min |
| A, KB6 and KB7 | 0.3 h | 0.6 min |
| B, KB7 / KB6 | 0.3 h / 0.2 h | 1.3 min / 1.3 min |
| C, KB7 / KB6 | 1.6 h / 1.0 h | 42 min / 25 min |

C was overestimated because the per-pass Reduce times it was based on were measured with tracemalloc on.

## Unresolved questions
1. **Article wording, C.** It is Viet-Man's decision.
   - The sentence "twelve folds move by more than 0.1" stays true, but the folds behind it changed.
   - "0.71" becomes 0.375. "0.004" and "0.077" become 0.006 and 0.052.
   - Should the article say that three of Round 1's twelve folds are now unusable?
2. **Article wording, B.** "1.4 to about 950" becomes 1.06 to 58.2 over seven KBs. The 950 came from KB5 2-COV, whose folds are all unusable. The new maximum is KB7 RS(m).
