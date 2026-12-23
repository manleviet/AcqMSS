# v2 folds copied from v2y: KB5 2cov example_first folds 0 and 1

Date: 2026-12-21. Commits: data `02ccabe`, at code `f32b663`.

## Outcome

The v2 results of KB5 (busybox-1.18.0) 2cov example_first folds 0 and 1 are the v2y results,
with the variant renamed to v2. They were not run again. The v2 sweep still runs fold 2, which
collapsed once under v2y.

## Why the variants coincide on these folds

- `conacq/runners/quacq_runner.py` `QUACQ_VARIANTS`: v2 = (faithful, construct_aware,
  collapse_fallback) = (T, T, T) with `fallback_on_scope = False`. v2y has the same switches with
  `fallback_on_scope = True`. That is the only difference.
- `QuAcq.fallback_on_scope` is read at one place, `conacq/algorithms/quacq/quacq.py:319`. That
  branch runs when FindC returns no constraint under `collapse_fallback`, which happens after a
  collapse or a depth-limit hit. It picks the negated example: restricted to the scope (v2y) or
  the whole query (v2).
- A fold with no fallback clause never enters that branch, so both variants take the same steps.
  The condition is therefore "no fallback clause", which is stricter than "no collapse".

## Source folds (v2y)

| Fold | Queries | Outcome | Fallback clauses | Collapses | Depth-limit hits | Learned not entailed |
|---|---|---|---|---|---|---|
| 0 | 1938 | 6 h timeout | 0 | 0 | 0 | 1 (c449, kept) |
| 1 | 1998 | 6 h timeout | 0 | 0 | 0 | 0 |

Both folds are timeouts, so the 6 h cut point depends on how fast the machine runs. A v2 re-run
would take the same path and be cut at a point that depends on timing. A v2y re-run has the
same spread. The copy is therefore as good as a re-run.

## Identity probe

KB3 (arcade-game) 2cov example_first fold 1 was run in both variants at `f32b663`, with nothing
else running on the machine (06:17–06:19). This fold converges by itself (`no_query`), so its
result does not depend on timing.

| | v2y | v2 |
|---|---|---|
| Queries | 1117 | 1117 |
| Fallback clauses | 0 | 0 |
| Fields that differ (ignoring performance, profiler_data and quacq_variant) | none | none |

The fresh v2y fold also matches the committed v2y partial on every compared field, so the run
is deterministic.

## Later evidence from the sweep

- **KB6 rs_1n example_only fold 0, v2, run by the tail filler on 22 Dec.** This fold does not
  collapse. It matches its v2y fold on every field except performance: 140 queries,
  accuracy 0.978. This is a second case, after the probe, where the two variants coincide when
  no fallback clause is added.
- **KB5 rs_1n example_first fold 0, v2, run in the office window on 22 Dec.** The two variants
  stay identical up to the first collapse, then part:

| | v2 | v2y |
|---|---|---|
| Wall time | 21854 s, timeout | 21706 s, timeout |
| Queries | 3291 | 3498 |
| Query of the first collapse | 674 | 674 |
| Collapses = fallback clauses | 58 | 6 |
| Depth-limit hits | 0 | 0 |
| \|KB\| | 29 | 115 |
| Accuracy | 1.0 | 1.0 |
| Learned not entailed, unsound items | 0, 0 | 0, 0 |

The first collapse comes at the same query in both variants, as the code predicts: the two
variants take the same steps until the first fallback. After it, v2 negates the whole query,
which gives a weaker clause than v2y's scope-restricted one. v2 then collapses 58 times against
6, and in the same 6 h it learns 29 constraints against 115. All 58 fallback clauses of v2 are
entailed by the target: the sweep's per-fold solver check flagged no unsound item.

Folds 1 and 2 of the same cell (home window, 22-23 Dec) show the same pattern:

| Fold | First collapse (both) | Collapses v2 / v2y | \|KB\| v2 / v2y | Queries v2 / v2y |
|---|---|---|---|---|
| 0 | 674 | 58 / 6 | 29 / 115 | 3291 / 3498 |
| 1 | 618 | 57 / 6 | 21 / 113 | 3137 / 3443 |
| 2 | 1011 | 41 / 6 | 41 / 119 | 3287 / 3603 |

All six folds are 6 h timeouts with accuracy 1.0, and every theory is sound (`soundness.csv`).

## Where the provenance lives

- In the v2 partials (gitignored): `fold.quacq_variant = 'v2'`, `provenance`, `copied_from` and
  `copied_from_sha256`. `load_partials` refuses a fold whose variant differs from the run's, so
  the rename is required for fold 2's merge.
- In `data/results_sosym_r2/interactive/v2/copied_folds.jsonl` (committed): one line per fold,
  with the source, its sha256 and the full probe report. This is the durable record, because the
  merged CV file drops unknown top-level keys.
- The copied folds have no `runs.jsonl` line, so the unit table shows no window for them.

## Script

`v2-identity-and-copy.py.txt`, the script run as `check` and then `copy`.
