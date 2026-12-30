# Final scoring, claims 1a and 1b on both scorings, and the final tables

Date: 2026-12-30. Branch `feat/sosym-r2`, not pushed.

## Result

The sweep is complete, every main score was computed again at one commit without a change, and
the final tables have no pending cell. Claims 1a and 1b have the same direction and the same
verdict on both scorings.

## Claims 1a and 1b

ConGen minus iterative (v2y), semantic F1, one pair per KB and sampling strategy. Exact
two-sided signed-rank test; Holm over four testable claims, where claims 3 and 5 keep their
main p-values in the secondary family.

| Claim | Scoring | n | Median difference | Mean difference | ConGen better | Raw p | Holm p | Verdict |
|---|---|---|---|---|---|---|---|---|
| 1a, no oracle | main | 36 | +0.6950 | +0.5582 | 34/36 | 2.037e-09 | 4.075e-09 | reject H0 |
| 1a, no oracle | secondary | 36 | +0.6941 | +0.5605 | 34/36 | 1.601e-09 | 3.201e-09 | reject H0 |
| 1b, with oracle | main | 36 | -0.1471 | -0.1841 | 5/36 | 8.995e-06 | 8.995e-06 | reject H0 |
| 1b, with oracle | secondary | 36 | -0.1547 | -0.1846 | 5/36 | 5.422e-06 | 5.422e-06 | reject H0 |

- **1b goes against ConGen.** With an oracle the iterative baseline has the higher F1. ConGen is
  better in 5 of the 36 pairs: KB5 RS(n), RS(m) and FF, and KB6 RS(m) and FF.
- **1a has two exceptions:** KB7 RS(2n) and RS(3n).
- **Six of the 42 pairs are left out.** KB5 RS(2n) and RS(3n) were never run. For 2-COV on KB1,
  KB5, KB6 and KB7 all three ConGen folds contradict the root, so ConGen has no score there. The
  iterative baseline does have scores in those four cells.
- The other claims (main scoring): claim 3 median +0.3110, n=36, Holm p 8.7e-11; claim 5 median
  +0.8304, n=40, Holm p 7.3e-12; claim 2 has n=3 and cannot be tested.

## Added clauses, counted and dropped

An added clause is a retained negative example (ConGen) or a fallback clause (QuAcq). The counts
include unusable folds, which have no score.

| KB | Algorithm | Folds | Added | Dropped | Counted |
|---|---|---|---|---|---|
| KB1 | ConGen | 18 | 10 | 4 | 6 |
| KB2 | ConGen | 18 | 0 | 0 | 0 |
| KB3 | ConGen | 18 | 17 | 0 | 17 |
| KB4 | ConGen | 18 | 15 | 14 | 1 |
| KB5 | ConGen | 12 | 12 | 11 | 1 |
| KB6 | ConGen | 18 | 0 | 0 | 0 |
| KB7 | ConGen | 18 | 15 | 0 | 15 |
| KB1, KB2, KB3, KB7 | QuAcq v2y | 36 each | 0 | 0 | 0 |
| KB4 | QuAcq v2y | 36 | 18 | 0 | 18 |
| KB5 | QuAcq v2y | 24 | 54 | 0 | 54 |
| KB6 | QuAcq v2y | 36 | 265 | 0 | 265 |
| KB4 | QuAcq v2 | 18 | 1515 | 0 | 1515 |
| KB5 | QuAcq v2 | 12 | 442 | 0 | 442 |
| KB6 | QuAcq v2 | 33 | 4019 | 0 | 4019 |

All 29 dropped clauses are already in the background. No clause is repeated within a fold and
none equals a clause of a learned constraint.

## Checks

- **Identity probe.** KB3 2cov example_first fold 1 (v2y), run again in the rebuilt Python
  environment, equals the committed fold in every field except `performance` and the commit stamp.
- **Main re-score at `8d29102`.** 141 files, 423 folds: every score is identical and `units.csv`
  is unchanged. In 38 of the 40 ConGen files the lists of missed target constraints differ, because
  `e045dd8` sorts them before a clause list is cut to 20 items. The committed files hold the new lists.
- **Side experiments.** `git diff 189a2d4..8d29102 -- conacq apps/run_compare.py` is empty and
  `explanation` is at `8750e17`, so they share the scorer of the main scores. Recorded in
  `ARTIFACT-NOTES.md`; they were not run again.
- **Secondary scoring at `5a796ee`.** It recomputes each main score and stops if one differs from
  the stored value; none did. The expected cases hold: v2y is unchanged on KB1, KB2, KB3 and KB7,
  KB4 v2y goes from R .9977, F1 .9988 to 1.000 and 1.000, and KB4 v2 is unchanged.
- **Tables.** F1, accuracy, KB size, queries and run time of all 80 iterative cells were computed again
  directly from the result files and compared with the printed tables; they agree.
- **Tests.** Full suite: 741 passed, 1 skipped (the known one), one process per file.
- **IDE inspection.** Not run: the `pycharm` server refused the connection.

## v2 against v2y

- v2's fallback clauses add nothing to the semantic scores: none of the 63 scored v2 folds changes
  when its fallback clauses are counted (5976 clauses in total).
- Keeping on learning after the first collapse helps v2 a little and v2y a lot. KB6 example_first F1,
  from the first collapse to the end: RS(n) .083 to .109 (v2) and .930 (v2y), RS(3n) .074 to .225
  and .919, FF .052 to .131 and .665.
- Nothing is unsound on KB6 v2. The only learned constraint that the target does not entail remains
  KB5 2cov example_first fold 0, c449, in v2y and in its v2 copy.

## Last cell and discarded run

KB6 v2 `ff` example_first: all three folds stopped at the 6 h limit, as in v2y. A first run of
fold 0 (2026-12-29, 17:26) was killed after 3 h 10 min when its Terminal was closed; it left no
result and the fold was run again from the start.

## Files

- Main scores: `data/results_sosym_r2/interactive/units.csv` and the result files.
- Secondary scores: `data/results_sosym_r2/secondary_scoring.csv`.
- Significance: `data/results_sosym_r2/tables/significance.txt` (all claims, main scoring) and
  `significance_both_scorings.md`.
- Tables: `data/results_sosym_r2/tables/paper/`.

## Left for later

`uv.lock` and the install instructions in `README.md` and `docs/codebase-summary.md`, in a commit
of their own.
