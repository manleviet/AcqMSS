# FindC soundness for QuAcq v2 and v2y

Date 2026-12-07. Branch `feat/sosym-r2`. Code and tests `abdcde3`, on top of `7ef42fa` and
`2aa1c2f`. Nothing pushed. No Phase 5 run was started.

## Outcome
We measured no unsound run in which the bias covers the target. Of 2,580 such runs (786 on the 300
random models, 1,794 on models built around the last defect), all are sound and target-equivalent,
with no collapse and no depth-limit hit. The `submitted` path is unchanged.

**Coverage is necessary for this result, not a guarantee of soundness.** The result is a count of
runs, not a proof. The version before this one also had no unsound run in its 524 covered fuzz runs,
yet 10 of 598 v2y runs on the targeted models, all of them covered, were unsound.

When the bias does not cover the target, FindC can still learn a constraint that the target does
not entail. This applies to KB4, KB5 and KB6 (29 clauses in total).

## What "the bias covers the target" means
Every target clause except the root belongs to a bias construct made only of target clauses. This
is the assumption T ⊆ B of QuAcq2's soundness proof (arXiv 2003.06649), applied to our clauses. Our
FindC asks wider queries than the published one, so the proof does not carry over by itself. Coverage
is computed from the target and the bias alone (`apps/sosym_r2/bias_coverage.py`).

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

| A "no" that needed the whole query kept only the candidates rejecting it, although a construct outside the candidates could be behind it. | The candidates are narrowed only if every remaining construct that can explain the "no" is one of them. |
| v2 and v2y went on asking after `max_queries`, inside FindScope and FindC, and did not count those answers. | No oracle call after the cap. A run whose q differs from the number of oracle answers is an error. `submitted` is unchanged. |
| FindC ignored the fallback clauses and could ask what one of them already answers. | Its queries satisfy them, like the learned constraints. |

## The narrowing rule in the published algorithm
QuAcq2, Algorithm 3, after a "no" to e' with violated scope S:

- **Line 14:** if S ⊊ Y, call FindC on S.
- **Line 15:** otherwise Δ ← Δ ⋈ κ_Δ(e'), the narrowing step.

Line 15 is safe there because line 2 puts every remaining constraint on Y into Δ, and the query
assigns only Y. Our query can be wider than Y, so Δ can miss a construct that explains the "no". We
applied line 15 in that case. It now takes the route of line 14.

Example: an `or` group b, c, d under the root, and `b excludes c`. Explaining {b, c, ¬d}, FindC asked
{¬b, ¬c, ¬d}, which the `or` group rejects. It kept `alternative [b, c, d]`, the only candidate that
also rejects it. This is a regression test that fails on `d68859e`.

## Where that defect can occur on the seven KBs
`PYTHONPATH=. python -m apps.sosym_r2.findc_pattern_check` finds no clause pair on KB1, KB2, KB3, KB4,
KB6 and KB7, and two on KB5. FindC explains the first clause of a pair, and the "no" is about the second:

| Explained clause | Clause behind the "no" | Construct that could be learned |
|---|---|---|
| `!INSMOD \| MODPROBE_SMALL` | `!FEATURE_INSMOD_TRY_MMAP \| MODPROBE_SMALL \| INSMOD` | `root --mandatory--> MODPROBE_SMALL` |
| `!FEATURE_SH_STANDALONE \| FEATURE_PREFER_APPLETS` | `!INSTALL_APPLET_DONT \| FEATURE_INSTALLER \| FEATURE_PREFER_APPLETS \| FEATURE_SH_STANDALONE` | `root --mandatory--> FEATURE_PREFER_APPLETS` |

Both clauses behind the "no" are among the nine on KB5 without a construct. The new rule therefore
cannot help there: no construct outside the candidates explains the "no" correctly.

## Fuzz: 300 models, limit 64
298 models are satisfiable; 61 and 158 are not, and are excluded. Each model gets 6 runs: v2 and
v2y, each in automated, example-first and example-only mode. Semantic-only means that the bias does
not cover the target, but the constructs the target entails together imply it.

| Group | Modes | Models | Runs | Unsound runs | Not target-equivalent | Runs with a collapse | Depth-limit hits | Deepest nesting | Total q | Total q before |
|---|---|---|---|---|---|---|---|---|---|---|
| Covered | automated, example-first | 131 | 524 | 0 | 0 | 0 | 0 | 11 | 31,796 | 31,440 |
| Covered | example-only | 131 | 262 | 0 | 0 | 0 | 0 | 10 | 16,230 | |
| Semantic-only | automated, example-first | 147 | 588 | 94 | 110 | 154 | 0 | 9 | 38,331 | 38,000 |
| Semantic-only | example-only | 147 | 294 | 39 | 48 | 80 | 0 | 9 | 18,972 | |
| Not covered | automated, example-first | 20 | 80 | 16 | 55 | 50 | 0 | 5 | 4,853 | 4,871 |
| Not covered | example-only | 20 | 40 | 3 | 18 | 34 | 0 | 6 | 2,666 | |
| All | automated, example-first | 298 | 1,192 | 110 | 165 | 204 | 0 | 11 | 74,980 | 74,311 |
| All | example-only | 298 | 596 | 42 | 66 | 114 | 0 | 10 | 37,868 | |

- "Before" is `7ef42fa`. The change in q over the two old modes is +0.9%.
- Example-only asks nothing outside its pool, so here the pool is all 64 configurations with the
  root. With the fuzz's 40 examples instead, 26 of 262 covered example-only runs on `d68859e` were not
  target-equivalent because the pool ran out; none was unsound.
- Every run ended by itself. The longest took 10.1 s.
- In all 1,788 runs, q equals the number of oracle answers, no query asked what an earlier fallback
  clause already answers, and no chain of nested calls explained one negative twice.
- Reproduce one range with `PYTHONPATH=. python -m tests.findc_fuzz 0 50`.

## Targeted models: an `or` group with an exclusion inside
299 of 300 seeded models are satisfiable (84 is not). All are covered by construction.

| Version | Runs | Unsound runs | Not target-equivalent |
|---|---|---|---|
| `d68859e`, v2y, automated and example-first | 598 | 10 | not recorded |
| `abdcde3`, v2 and v2y, all three modes | 1,794 | 0 | 0 |

Also 0 collapses and 0 depth-limit hits. Reproduce with `python -m tests.findc_fuzz 0 50 --pattern`.

## The query cap and the fallback clauses
- **Cap of 20 on fuzz models 0 to 59:** 0 uncounted oracle calls in 360 runs (v2 and v2y, three modes).
  Before, the median capped automated run made 31 and the worst 61.
- **Top-level FindC failures in a call that re-asked a known negative:** 0 of 488 over the two old modes
  (29 of 503 before), 0 of 752 over all three. Counted on all models that are not covered, semantic-only
  included.

## The no-repeat rule: the narrower form was tried and dropped
FindC never repeats a negative that an enclosing call is explaining. The narrower form applies that
only to queries whose asked features contain the negative entirely. It had to bring the
pick-any events separable without the rule to 0 in covered runs. It did not:

| Rule | Pick-any events, old modes | Separable | Pick-any events, example-only | Separable | Covered q, all modes |
|---|---|---|---|---|---|
| Current (kept) | 2,080 | 966 | 1,022 | 492 | 48,026 |
| Narrower | 2,082 | 978 | 1,030 | 486 | 48,926 |

All runs ended under both rules, and no pick in a covered run was a constraint that the target does not
entail.

## REAL-FM-7 (KB1), seeds 0 to 3 in each mode
| Variant | Target-equivalent | q automated | q example-first | Mean q | Mean q before | Collapses | Depth-limit hits | Deepest nesting | Learned but not entailed |
|---|---|---|---|---|---|---|---|---|---|
| v2 | 8 of 8 | 144, 136, 135, 138 | 134, 125, 132, 129 | 134.1 | 133.0 | 0 | 0 | 2 | 0 |
| v2y | 8 of 8 | 144, 136, 135, 138 | 134, 125, 132, 129 | 134.1 | 133.0 | 0 | 0 | 2 | 0 |

## Two statements
1. **"e' satisfies all of L" for a partial query.** The query is the projection of a full assignment
   that satisfies the root and every clause of every learned construct, so no learned clause whose
   features the query assigns in full is violated.
2. **The no-repeat rule.** Measured on `7ef42fa`: on REAL-FM-7 the rule removed at most one question per run: one in 5 of the
   8 runs of each variant, none in the others.
   - Every removed question contained a negative already answered, so its answer ("no") was known.
   - None is a question that the published algorithm would ask: in each case a candidate reaches
     beyond the nested scope S, and published FindC considers only candidates on S.
   - This is measured, not proven, and not only a caution: elsewhere it happens (table above). The rule constrains the full assignment while the oracle sees only
     a projection, so on another KB it can remove a question whose answer is not yet known. That
     does not endanger soundness, because the target entails the negation of every known negative.
   - q equals the number of oracle answers. Every v2 and v2y run now checks this.

## Why semantic coverage was not enough: 8 traced models
Traced on `7ef42fa`. Seed 20261207, drawn from the 33 semantic-only models with an unsound run. Raw output:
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

## Code breaks and the tests that kill them
Each break was applied alone to a copy of the code. Run against it: `test_findc_soundness`,
`test_findc_root_selected`, `test_findc_refuted_candidates`, `test_findc_outside_candidates` and
`test_quacq_query_budget` (56 tests, all passing without a break).

| # | Break | Before | Failing tests | Killed by (one of them) |
|---|---|---|---|---|
| 1 | Nested calls may repeat a known negative | killed | at least 14, stopped after 900 s | `test_a_covered_target_is_learned_exactly` |
| 2 | Queries satisfy L[Y] instead of L | killed | 13 | `test_a_covered_target_is_learned_exactly` |
| 3 | A candidate learned by a nested call is not returned | killed | 3 | `test_a_learned_candidate_is_not_taken_for_a_refuted_one` |
| 4 | The root is not listed in the queries | killed | 9 | `test_every_findc_query_selects_the_root` |
| 5 | A nested depth-limit hit is not passed up | **survived** | 2 | `test_the_depth_limit_of_a_nested_call_is_not_a_collapse` |
| 6 | A depth-limit hit without candidates left is not a collapse | **survived** | 1 | `test_a_depth_limit_hit_without_candidates_left_is_a_collapse` |
| 7 | The depth limit counts as a collapse | killed | 3 | `test_the_depth_limit_is_not_a_collapse` |
| 8 | Depth limit 8 | **survived** | 1 | `test_findc_may_nest_deeply` |
| 9 | Refuted candidates stay in Δ | killed | 9 | `test_refuted_candidate_is_not_learned` |
| 10 | A construct counts as not entailed only if all its clauses are not | killed | 1 | `test_a_run_records_how_many_learned_constraints_are_not_entailed` |
| 11 | Every "no" narrows | killed | 17 | `test_a_no_about_a_group_that_is_no_candidate` |
| 12 | The root counts in the scope comparison | **survived** | 1 | `test_the_candidates_are_related_to_the_scope_the_root_aside` |
| 13 | A nested call knows only its caller's negative | killed | 12 | `test_the_target_group_learned_by_a_nested_call_is_kept` |

Undoing each fix of this round also fails: the narrowing rule 6 tests, the cap 7, the fallback clauses 2,
the reset of FindC's state 1.

## Checks
| Check | Result |
|---|---|
| Regression tests | 26 new: 9 in `test_findc_soundness.py`, 6 in `test_findc_outside_candidates.py` (all 6 fail on `d68859e`), 11 in `test_quacq_query_budget.py`. |
| Earlier test changed | `test_snapshot_is_the_state_at_the_first_collapse` no longer requires that nested calls learn nothing in the whole run. One now learns an entailed constraint after the collapse. What the test says about the snapshot is still checked. |
| Suite | 847 passed, 12 failed, 1 skipped, against 821 / 12 / 1 before. The 12 failures are the known `test_diagnosis_hsdag` ones. |
| `submitted`, REAL-FM-7 rs_1n example-first | All 3 folds identical to Round 1 (q 980, 264, 2159), and the same oracle calls in the same order as on `d68859e`. |
| Reproduction gate | 8 of 8 units match Round 1, on `abdcde3` (committed in `e6a8b9f`). |
| Paper checks | 1,041 cells with 0 mismatched; all 491 numbers reproduce. |
| Lint (`lint_files`, the 9 changed Python files) | Only the unresolved `profiling` imports, known from before; `test_findc_soundness.py` now has one too. |
