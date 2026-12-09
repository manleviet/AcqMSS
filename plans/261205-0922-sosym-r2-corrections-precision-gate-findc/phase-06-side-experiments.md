---
phase: 6
title: "Phase 6: Side experiments on KB6 and KB7"
status: done
priority: P2
effort: "4h code + about 4h machine time (about 5h with decision 1)"
dependencies: [1, 2]
---

# Phase 6: Side experiments on KB6 and KB7

## Goal
Three Round 1 analyses cover KB1 to KB5 only. They are extended to KB6 (ubuntu-12.04) and KB7 (decisional), so that every analysis in the article covers seven KBs:
- **A. Rule learners:** RIPPER, CN2 and a decision tree on the same folds.
- **B. CABSC condition:** B′ (the MSS before Reduce) scored beside the delivered KB.
- **C. Reduce-order sensitivity:** 20 Reduce input orders per fold.

No acquisition is re-run. **Approved by Viet-Man on 2026-12-09, as written at `fb63a5f`, with the three decisions below.**

**Out of scope:**
- The seven-KB tables and the gates on the article's numbers (`make_paper_tables.py`, `check_paper_numbers.py`, `revision_*.py`). They pin Round 1's five KBs and belong to the table work.
- The release keep-list (`release/sosym-r1/keep-list`).

## At a glance

| | A. Rule learners | B. CABSC condition | C. Reduce order |
|---|---|---|---|
| Round 1 size | 28 units, 252 cells, 72 scored | 84 folds | 84 folds × 20 orders |
| KB6 + KB7 size | 12 units, 108 cells, at most 48 scored | 36 folds, 30 usable | 36 folds × 20 orders, 30 usable |
| Code change | none, one config | small | small |
| Machine time, KB6 + KB7 | 0.3 h, plus 0.2 h for a Round 1 check | 0.5 h | 2.6 h |
| Reports a runtime | no | no | no |
| May share the machine | with untimed work only | with untimed work only | with untimed work only |

**Sharing the machine.** None of the three reports a runtime, so load from other work does not affect their results. They still must not run beside a QuAcq or ConGen fold, because that fold's runtime is a reported column.

## Decisions (Viet-Man, 2026-12-09)
1. **B and C are repeated on KB1 to KB5.** The converted values become a check on them.
2. **They run in the idle gap before 08:00 on weekdays, through the launcher.** On a day without a gap they keep the planned place: after v2y on KB6, before v2. Code and tests come first and are committed before any data.
3. **KB7 RS(n) is printed in the rule-learner table, marked "1 of 3 folds".** It is kept out of every pooled figure and of every significance test.

**Stop rules stand.** After the reproduction gate on KB1 to KB4, and before the KB6 and KB7 runs, the result is reported to Viet-Man if anything other than semantic precision differs from Round 1.

## Wording decisions (Viet-Man, 2026-12-09, after the run)
Phase 6 is accepted. The article and the response letter take the results as follows.
1. **Reduce order.** The article states the new figures over usable folds: largest movement 0.37, median of the other folds 0.006, largest of the other folds 0.052, 12 folds above 0.1, description tier 0.46. It adds that no KB6 or KB7 fold exceeds 0.1. Why the twelve changed (three Round 1 folds now unusable, three others above 0.1 under the corrected precision) goes to the response letter, not the article.
2. **CABSC.** The article says "1.06 to 58.2". The explanation of the former 950 (KB5 2-COV, all three folds unusable) goes to the letter.

Paper figures are generated from `data/results_sosym_r2/side_experiments_pooled.json` by the table scripts. No value is typed by hand.

The options as they were put to Viet-Man follow.


### 1. Repeat B and C on KB1 to KB5? Recommended: yes, 1.1 h more
Two Round 2 corrections move Round 1's figures, so KB1 to KB5 as committed cannot be pooled with KB6 and KB7:
- **The usability gate (Phase 2)** removes 8 of the 84 folds. Some of the printed extremes are on those 8.
- **The corrected semantic precision (Phase 1)**: the committed files of B and C use the old one.

| Figure | Where | Round 1 | Usable folds only | Usable folds, corrected precision |
|---|---|---:|---:|---:|
| C: folds whose semantic F1 moves by more than 0.1 | article | 12 of 84 | 9 of 76 | 12 of 76 |
| C: largest movement overall | article | 0.71 | 0.29 | 0.38 |
| C: median movement of the other folds | article | 0.004 | 0.004 | 0.006 |
| C: largest movement of the other folds | article | 0.077 | 0.074 | 0.052 |
| C: largest movement, description tier | article | 0.46 | 0.46 | 0.46 |
| B: \|B′\| / \|KB\| | article | 1.4 to about 950 | the 950 is KB5 2-COV, all of whose folds are unusable | same |
| B: F1 difference, median and largest | letter only | 0.221, 0.758 | 0.188, 0.698 | 0.084, 0.576 |

"Where" is taken from the gate modules that quote the article. The last column is converted from the stored P and R, without a run. On the delivered KBs the conversion gives the re-scored precision on all 76 usable folds; for C's 20 orders it also assumes that no reduced KB repeats a clause.

- **Yes:** the changed scripts run on KB1 to KB5, and the converted values become a check on them. KB1 to KB4 run anyway, as the reproduction gate, so only KB5 is extra (1.1 h).
- **No:** the converted values are used.

### 2. When to run? Recommended: in the idle gap before 08:00
No QuAcq fold starts less than 6 h before an interruption, so the machine usually stands idle between the end of the last fold and 08:00. On 9 December that was from 03:01. The work splits into steps of at most 1.6 h, so it would cost the sweep nothing. The alternative is the place already planned, after v2y on KB6 and before v2.

### 3. KB7 RS(n) in the rule-learner table? Recommended: print it, marked "1 of 3 folds"
Only one of its folds reaches the declared minimum of 10 training examples per class (the folds have 9, 9 and 10 negatives). Every unit printed in Round 1 had three scored folds.

## Rules that hold for all three
- **Inputs** are the ones the ConGen sweep used:

  | | KB6 | KB7 |
  |---|---|---|
  | Target | `data/fms/ubuntu-12.04.uvl` | `data/fms/decisional.uvl` |
  | Bias | `data/results_sosym_r2/inputs/bias/ubuntu-12.04-bias.json` (10,820) | `data/results_sosym_r2/inputs/bias/decisional-bias.json` (13,732) |
  | Features | 267 | 142 |
  | Examples and folds | `data/results_sosym_r2/inputs/{examples,folds}/ubuntu-12.04_*` | `data/results_sosym_r2/inputs/{examples,folds}/decisional_*` |
  | ConGen results (B, C) | `data/results_sosym_r2/congen/ubuntu-12.04/congen/*_cv_incremental.json` | `data/results_sosym_r2/congen/decisional/congen/*_cv_incremental.json` |

- **Unusable folds:** the six 2cov folds of KB6 and KB7 contradict the root. B and C measure them and mark them `usable: false`. No summary counts their P, R or F1.
- **Lock and deadline:** every run goes through a small launcher, `apps/sosym_r2/run_untimed.py` (exit 3: a sweep holds the lock, or the lock's directory is missing; 4: deadline already past; 124: stopped at the deadline). It passes the lock to the command, so an orphaned command still excludes a sweep, and checks the deadline against the wall clock, which keeps counting while the machine sleeps.
  - It takes the sweep's own lock (`logs/sweep.log`) and exits if a sweep holds it, so a timed fold and a side experiment can never overlap.
  - It kills its child at `--until`. Without this, a process that outlives the window would hold the lock and stop the 17:30 sweep from starting.
- **Checks:** `apps/sosym_r2/side_experiment_gate.py` runs the reproduction gate (`--round1`) and the acceptance checks against the committed scores (`--cv-dir`, `--folds`, `--usable`).
- **Release boundary:** B and C are in `release/sosym-r1/keep-list` and `apps/sosym_r2/` is not, so the input helpers (`resolve_cells`, `fold_usable`) live in B's script and C imports them from there.
- **Commits:** code and tests, then data, then report. No change to `conacq/`, and none to the modules the sweep imports (`interactive_units.py`, `quacq_soundness.py`, `quacq_unit_table.py`).
- **Outputs** go to a scratch directory and are copied into `data/results_sosym_r2/` once the acceptance checks pass. `data/results_sosym_r1/` does not change.

## A. Rule learners
**Round 1**
- Script: `apps/run_baselines.py`, with the learners in `conacq/baselines/`.
- Config: `apps/conf/run_baselines_config.toml` (seed 42, glucose4, three learners).
- Output: `data/results_sosym_r1/baselines/baselines.json` (2026-09-18, recorded commit `6f4ae93`), printed as `tab:rule_learners`.
- A fold is scored only when both classes have at least 10 training examples. That held for 8 of 28 units.

**Reused unchanged:** the script, learners, seed, threshold and folds. The installed versions are Round 1's (Python 3.11.14, scikit-learn 1.9.0, wittgenstein 0.3.5, Orange3 3.40.0, numpy 2.3.5, pandas 2.3.3). Round 1's values for KB1 to KB5 stand, because this script has always used the standard precision.

**New:** the config `apps/conf/run_baselines_kb6_kb7.toml`, with the 12 units. Output: `data/results_sosym_r2/baselines/baselines.json`. The script writes `summary` and `rows`; the `provenance` block is added by hand, as in Round 1.

**What will be scored,** from the stored training sizes:

| | RS(n) | RS(2n) | RS(3n) | RS(m), 2-COV, FF |
|---|---|---|---|---|
| KB6 | 3 folds | 3 folds | 3 folds | none |
| KB7 | **1 fold** (fold 2) | 3 folds | 3 folds | none |

That is 16 folds × 3 learners = 48 cells, less any in which a learner finds no rule.

**Acceptance**
- Round 1's config, run once more, gives Round 1's 252 rows exactly.
- KB6 and KB7: 108 rows, 60 of them `too_few_instances`; the other 48 are scored or marked `no_rules_learned`.
- If Round 1's rows do not come back, the differing rows are reported, and A stops. CN2 is the likely cause: it is only deterministic because the code resets the random seeds.

## B. CABSC condition
**Round 1**
- Script: `apps/sosym_r1/measure_mss_as_cabsc_condition.py`, default settings.
- Output: `data/results_sosym_r1/cabsc_condition/cabsc_condition.json` (84 folds, 2026-09-22). Report: `plans/260922-1450-cabsc-condition-mss-scoring/reports/`.
- Findings: KB and B′ are equivalent on 84 of 84 folds. A = B′ on the 73 folds that have a training positive.

**Reused unchanged:** how B′ is recovered (`kb_constraints ∪ redundant_constraints`, which must number `n_mss`; true on all 36 folds), how A is computed, both equivalence checks, and the scoring through `KBComparator`.

**Changes to the script**
1. A new option `--inputs` (default `data`) names the directory of the bias, examples and folds. The KB is read from the file name. Today five KB names are written into the script, and a KB6 file is skipped without a message.
2. A relative `--cv-dir` works. Today the script's own usage example fails after every fold has been measured, before anything is written.
3. `usable` is recorded per fold, and the summary is over usable folds. It is null, not a crash, when there are none.

**Output:** `data/results_sosym_r2/cabsc_condition/{decisional,ubuntu-12.04}.json`.

**Acceptance**
- 18 folds per KB, 15 usable.
- The KB's scores equal the committed `evaluation` (three tiers, P and R, exactly) on the 30 usable folds.
- Reported as results: folds with KB equivalent to B′, and folds with A = B′. On the unusable folds the check with BG and NE on both sides is trivially true, so it is stated on 30 folds. The stricter check is not trivial, and is stated on 36.

## C. Reduce-order sensitivity
**Round 1**
- Script: `apps/sosym_r1/measure_reduce_order_sensitivity.py --cv-dirs data/results_sosym_r1/congen --perms 20`.
- Output: `data/results_sosym_r1/order_sensitivity/order_sensitivity.json` (2026-09-18, recorded commit `1ceee27`, 1,680 reductions).
- The article's figures are computed from it by `revision_order_and_working_example.py` and `revision_headline_claims.py`.

**Reused unchanged:** 20 orders; the seeds (`shuffle_seeds[fold]` for examples and bias, `Random(1000 * fold + p)` for order p); only B′ is permuted, with the memorized ¬e⁻ first; glucose4 incremental.

**Changes to the script**
1. `--inputs`, as in B. Today a run on KB6 would measure nothing, write an empty list and exit 0.
2. It fails when no fold was measured, when a `--cells` name matches no file, or when a fold cannot be measured (today: prints SKIP and continues).
3. The output directory is created before measuring. Today a missing one loses the run at the end.
4. It writes `provenance`, `summary` and `folds`. Round 1's first two were added by hand, and no script in the repository computes that summary. `perms[p][tier]` stays `[P, R]`, which the readers rely on.
5. `usable` per fold, as in B.
6. Per order, the entailment counts behind semantic P and R, under their own key, so that a later change to the scorer needs no new run.
7. The two checks on Reduce below.

**Figures, fixed before the run.** Per fold and tier, the movement is the largest minus the smallest F1 over the 20 orders (`f1_spreads` in `revision_order_and_working_example.py`). Reported, over usable folds:
- the median and the maximum over **all** folds;
- as in Round 1, the folds above 0.1, **each named**, and the median and maximum of the others.

The threshold stays 0.1. Round 1's twelve folds above it are all 2-COV, RS(m) or FF folds of KB1 and KB3. If a KB6 or KB7 fold is above it, it is named, and the article's wording is Viet-Man's decision.

**Output:** `data/results_sosym_r2/order_sensitivity/{decisional,ubuntu-12.04}.json`.

**Acceptance**
- 18 folds per KB × 20 orders, 15 folds usable.
- **The rebuilt task is the sweep's:** on all 36 folds, the ¬e⁻ it prepares are the stored `ne_constraints` and `redundant_ne_constraints`, compared by name. Their number alone would prove nothing: it always equals the number of training negatives.
- **Reduce is the sweep's:** on all 36 folds, one extra reduction, with B′ in the order "stored redundant constraints, then stored KB", returns exactly the stored KB. This replays the sweep's removals in their original order, so it must give the same KB.
- The `shipped` scores equal the committed `evaluation` on the 30 usable folds.

## Reproduction gate for B and C
Before KB6 and KB7, the changed scripts run on KB1 to KB4 (72 folds, about 20 minutes), from `data/results_sosym_r2/r1_rescore/congen`, which carries the usability flags.
- **Must equal the committed Round 1 files exactly:** the folds, |B′|, |A|, the equivalence verdicts, semantic recall, and P and R of the description and clause tiers, for every order.
- **May differ:** semantic precision. On the delivered KBs of the usable folds it must equal the re-scored one.
- Any other difference stops the phase and is reported.

With decision 1 = yes, a second call runs KB5. The Round 2 figures for KB1 to KB5 are then written to `data/results_sosym_r2/r1_rescore/{cabsc_condition,order_sensitivity}/`, one file per call.

## Tests that can fail
New `tests/test_side_experiments.py`, on REAL-FM-7:
- B with a relative `--cv-dir`; C with a missing output directory (both fail today);
- C on an empty directory, and with an unmatched `--cells` name, exits non-zero (both exit 0 today);
- in a directory with one known and one unknown KB, both scripts exit non-zero (today the unknown one is skipped);
- an unusable fold is in the rows and not in the summary; a cell with only unusable folds is written with a null summary;
- C's summary function, on the committed Round 1 rows, gives the committed Round 1 summary, and the article's 12, 0.71, 0.004, 0.077 and 0.46;
- C, on one fold with 2 orders, gives the first 2 orders of the committed file (recall and the two other tiers); with a wrong KB stored in the fold, the replay check fails;
- the launcher exits when the lock is held, and kills a child at the deadline.

## Machine time
**Round 1's wall times were not recorded:** none of the three outputs has one, and I found none in the reports, commits or session logs. The estimates use the per-fold times that were measured, in the committed CV files and phase logs.

| | Basis | KB7 | KB6 | KB1-KB4 (gate) | KB5 (decision 1) |
|---|---|---:|---:|---:|---:|
| C, reductions | measured Reduce time per pass (219 s, 143 s, 18 s, 141 s) × 21: 20 orders and the replay | 1.3 h | 0.8 h | 0.1 h | 0.8 h |
| C, rebuilding the tasks and scoring | measured GenerateNE times; `run_compare` took 16 s for KB6's 18 folds | 0.3 h | 0.2 h | 0.15 h | 0.2 h |
| **C** | | **1.6 h** | **1.0 h** | **0.25 h** | **1.0 h** |
| **B** | Round 1: "minutes" for 84 folds; KB6 and KB7 together need about 3 times its SAT work | 0.3 h | 0.2 h | 0.05 h | 0.1 h |
| **A** | Round 1's plan: under 10 minutes. 48 fits against Round 1's 72 | 0.1 h | 0.2 h | 0.2 h (with KB5) | |
| **Sum** | | **2.0 h** | **1.4 h** | **0.5 h** | **1.1 h** |

**Total: about 4 h, or 5 h with decision 1.** C's Reduce times were measured with tracemalloc on, and the script runs without it, so C is probably overestimated. A and B are the least certain, but small.

## Steps
1. **Code:** the changes to B and C, the launcher, the tests, the config for A. Tests run only while no timed fold does. One commit. **Done: `dbec4fb`**, 642 passed, 1 skipped. An independent review found two launcher defects (an orphaned command lost the lock; the deadline stopped while the machine slept), both fixed and tested before the commit.
**Steps 2 to 7 done on 2026-12-09, 10:21 to 11:57, moved to office hours by Viet-Man ([report](./reports/phase-06-side-experiments-report.md)).**

2. **Reproduction gate** on KB1 to KB4, and A's check on Round 1's config (0.5 h). With decision 1 = yes, then KB5 (1.1 h).
3. **A** on KB6 and KB7 (0.3 h).
4. **B** on KB7, then KB6 (0.5 h).
5. **C** on KB7 (1.6 h), then KB6 (1 h), one process per KB.
6. Acceptance checks, copy into `data/results_sosym_r2/`, data commit.
7. Report `reports/phase-06-side-experiments-report.md`: the seven-KB version of every figure in decision 1, the rule-learner rows, and every difference from what the article now says. The script that pools the KBs is committed with the code. One commit.

A step starts only if its estimate fits before its deadline. A step that is cut off is run again from the start.

## Risks
- **An order takes far longer than one Reduce pass in the sweep.** Both scripts print a line per fold, so the first folds show the rate. The launcher's deadline bounds the loss to one step.
- **The result contradicts the article.** KB and B′ may differ on a fold, or a KB6 or KB7 fold may move by more than 0.1. Both are results and are reported as they are.
- **Rollback:** every output is a new file. Reverting the code commit restores the Round 1 scripts.
