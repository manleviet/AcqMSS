# FindC soundness for QuAcq v2 and v2y

Date 2026-12-07. Branch `feat/sosym-r2`. Code and tests `7ef42fa`, on top of `2aa1c2f`. Nothing pushed.
No Phase 5 run was started.

## Outcome
When the bias covers the target, v2 and v2y now learn the target exactly. On 300 seeded random
models, all 524 covered runs are sound, target-equivalent, free of collapses, and below the depth
limit. The `submitted` path is unchanged.

When the bias does not cover the target, FindC can still learn a constraint that the target does
not entail. This applies to KB4, KB5 and KB6 (29 clauses in total).

## What "the bias covers the target" means
Every target clause except the root belongs to a bias construct made only of target clauses. This
is the assumption of QuAcq2's soundness proof (arXiv 2003.06649), applied to our clauses. It is
computed from the target and the bias alone (`apps/sosym_r2/bias_coverage.py`).

## The seven KBs
Reproduce with `PYTHONPATH=. python -m apps.sosym_r2.bias_coverage`.

| KB | Model | Target clauses | Covered | Clauses without a construct |
|---|---|---|---|---|
| KB1 | REAL-FM-7 | 22 | yes | 0 |
| KB2 | fqa | 342 | yes | 0 |
| KB3 | arcade-game | 130 | yes | 0 |
| KB4 | REAL-FM-4 | 428 | no | 1 |
| KB5 | busybox-1.18.0 | 989 | no | 9 |
| KB6 | ubuntu-12.04 | 690 | no | 19 |
| KB7 | decisional | 286 | yes | 0 |

Clauses without a construct:

- KB4: `!Previouslyvisitedpages | Locallyvisitedpages | Externalreferringpages`
- KB5: `FEATURE_INSTALLER | FEATURE_SH_STANDALONE | FEATURE_PREFER_APPLETS | !INSTALL_APPLET_DONT`
- KB5: `INSMOD | RMMOD | LSMOD | !FEATURE_2_4_MODULES`
- KB5: `INSMOD | MODPROBE_SMALL | !FEATURE_INSMOD_TRY_MMAP`
- KB5: `INSMOD | MODPROBE | !FEATURE_INSMOD_VERSION_CHECKING`
- KB5: `INSMOD | MODPROBE | !FEATURE_INSMOD_KSYMOOPS_SYMBOLS`
- KB5: `INSMOD | MODPROBE | !FEATURE_INSMOD_LOADINKMEM`
- KB5: `MOUNT | UMOUNT | !FEATURE_MTAB_SUPPORT`
- KB5: `HUSH | ASH | !FEATURE_SH_STANDALONE`
- KB5: `HUSH | ASH | !FEATURE_SH_NOFORK`
- KB6: `!General | General1 | General2`
- KB6: `!Large | Large1 | Large2`
- KB6: `!Low | Low1 | Low2 | Low3 | Low4`
- KB6: `!Delay | Delay1 | Delay2`
- KB6: `!Acceleration | Acceleration1 | Acceleration2`
- KB6: `!Displays | Displays1 | Displays2`
- KB6: `!Long | Long1 | Long2 | Long3 | Long4 | Long5 | Long6`
- KB6: `!Disabled | Disabled1 | Disabled2 | Disabled3 | Disabled4 | Disabled5 | Disabled6 | Disabled7 | Disabled8 | Disabled9 | Disabled10 | Disabled11`
- KB6: `!Sensitivity | Sensitivity1 | Sensitivity2`
- KB6: `!Slow | Slow1 | Slow2 | Slow3 | Slow4`
- KB6: `!High | High1 | High2 | High3 | High4`
- KB6: `!Speed | Speed1 | Speed2`
- KB6: `!Small | Small1 | Small2`
- KB6: `!AcceptanceDelay | AcceptanceDelay1 | AcceptanceDelay2 | AcceptanceDelay3`
- KB6: `!Normal | Normal1 | Normal2`
- KB6: `!Typing | Typing1 | Typing2 | Typing3`
- KB6: `!UniversalAccess | UniversalAccess1 | UniversalAccess2`
- KB6: `!Short | Short1 | Short2 | Short3 | Short4 | Short5 | Short6`
- KB6: `!Fast | Fast1 | Fast2 | Fast3 | Fast4`

None of the 29 clauses appears in any bias construct.

## The defects and their fixes
| Defect | Fix |
|---|---|
| A FindC query wider than the explained scope Y satisfied only the learned constraints inside Y, so a "no" could be about a constraint that was already learned. | The query is the projection of a full assignment that satisfies the root and all learned constraints. |
| A nested call skipped a query whose scope an enclosing call had already asked, then picked a candidate it had not separated from the others. | That skip is gone. A nested call only avoids repeating a negative that an enclosing call is explaining. |
| A candidate learned by a nested call left the bias, and the enclosing call took it for refuted. | The enclosing call returns the learned candidate. |
| The depth limit of 8 ended some calls and was counted as a collapse. | The limit is 64, a safety net only, and has its own counter. |

## Fuzz: 300 models, limit 64
298 models are satisfiable; 61 and 158 are not, and are excluded. Each model gets 4 runs: v2 and
v2y, each in automated and example-first mode. Semantic-only means that the bias does not cover the
target, but the constructs the target entails together imply it.

| Group | Models | Runs | Unsound runs | Not target-equivalent | Runs with a collapse | Depth-limit hits | Deepest nesting | Total q |
|---|---|---|---|---|---|---|---|---|
| Covered | 131 | 524 | 0 | 0 | 0 | 0 | 11 | 31,440 |
| Semantic-only | 147 | 588 | 94 | 110 | 152 | 0 | 9 | 38,000 |
| Not covered | 20 | 80 | 16 | 52 | 52 | 0 | 4 | 4,871 |
| All | 298 | 1,192 | 110 | 162 | 204 | 0 | 11 | 74,311 |

- Every run ended by itself. The longest took 7.4 s.
- The negatives explained at successive nesting levels of one FindC call were pairwise distinct in
  all 1,192 runs.
- Reproduce one range with `PYTHONPATH=. python -m tests.findc_fuzz 0 50`.

## REAL-FM-7 (KB1), seeds 0 to 3 in each mode
| Variant | Target-equivalent | q automated | q example-first | Mean q | Collapses | Depth-limit hits | Deepest nesting | Learned but not entailed |
|---|---|---|---|---|---|---|---|---|
| v2 | 8 of 8 | 143, 131, 129, 137 | 134, 129, 132, 129 | 133.0 | 0 | 0 | 2 | 0 |
| v2y | 8 of 8 | 143, 131, 129, 137 | 134, 129, 132, 129 | 133.0 | 0 | 0 | 2 | 0 |

## Two statements
1. **"e' satisfies all of L" for a partial query.** The query is the projection of a full assignment
   that satisfies the root and every clause of every learned construct, so no learned clause whose
   features the query assigns in full is violated.
2. **The no-repeat rule.** On REAL-FM-7 the rule removed at most one question per run: one in 5 of the
   8 runs of each variant, none in the others.
   - Every removed question contained a negative already answered, so its answer ("no") was known.
   - None is a question that the published algorithm would ask: in each case a candidate reaches
     beyond the nested scope S, and published FindC considers only candidates on S.
   - This is measured, not proven. The rule constrains the full assignment while the oracle sees only
     a projection, so on another KB it could remove a question whose answer is not yet known. That
     does not endanger soundness, because the target entails the negation of every known negative.
   - q equals the number of recorded oracle answers in all 16 runs.

## Why semantic coverage was not enough: 8 traced models
Seed 20261207, drawn from the 33 semantic-only models with an unsound run. Raw output:
[findc-soundness-traces.txt](./findc-soundness-traces.txt) (from a script that is not tracked).

| Model | Uncovered target clause | Learned instead | Cause |
|---|---|---|---|
| 42 | `!a \| b \| d` | `alternative a [b, d]` | refuted |
| 87 | `!a \| c \| f` | `or a [c, f]` | refuted |
| 100 | `!f \| b \| c` | `or f [b, c]` | refuted |
| 107 | `!f \| e \| b` | `or f [b, e]` | refuted |
| 213 | `!e \| !d` | `alternative b [d, e]` | redundant |
| 221 | `!d \| f \| b` | `or d [b, f]` | refuted |
| 271 | `!f \| a \| c \| b` | `or f [a, b, c]` | refuted |
| 287 | `!d \| b \| f` | `or d [b, f]` | refuted |

- **Refuted:** every implied construct that rejects the negative had been refuted by a "yes". The
  oracle checks single clauses, so it can accept a partial query that no configuration extends.
- **Redundant:** no single implied construct rejects the negative. The clause follows from
  `requires d a` and `excludes a e` together.
- **Common cause:** a target clause has no correct construct in the bias, and FindC learns a wrong
  one that contains the clause.

## Per-run log
`quacq_diagnostics` of every v2 and v2y fold now has `quacq_findc_collapse`,
`quacq_findc_depth_limit`, `quacq_findc_max_depth` and `quacq_learned_not_entailed`. The last one
counts learned constraints before Reduce, after the run's timer has stopped. `submitted` folds keep
their keys.

## Checks
| Check | Result |
|---|---|
| Regression tests | 16 in `tests/test_findc_soundness.py`, 23 s. 14 fail on `2aa1c2f`; without the nested-candidate fix alone, 3 fail. |
| Suite | 821 passed, 12 failed, 1 skipped, against 805 / 12 / 1 before. The 12 failures are the known `test_diagnosis_hsdag` ones. |
| `submitted`, REAL-FM-7 rs_1n example-first | All 3 folds identical to Round 1 (q 980, 264, 2159). |
| Reproduction gate | 8 of 8 units match Round 1, on `7ef42fa` (committed in `f9e38a7`). |
| Paper checks | 1,041 cells with 0 mismatched; all 491 numbers reproduce. |
| Lint (`lint_files`, the 7 changed Python files) | No new error. The `profiling` import errors were there before. |
