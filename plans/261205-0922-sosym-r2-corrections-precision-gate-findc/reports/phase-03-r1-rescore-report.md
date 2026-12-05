# Phase 3 report: Round 1 re-scored from the saved theories (P1 + P2 data)

Date 2026-12-05. Branch `feat/sosym-r2`. Scored at `466ce58` (Phases 1 and 2 committed, code
tree clean), which every re-scored semantic block records as `scorer_commit`.

## Outcome
All 252 R1 folds were re-scored on copies, with no re-learning. A1 to A5 all pass, and no
expected value failed to reproduce. `data/results_sosym_r1` is unchanged. The check is
`apps/sosym_r2/r1_rescore_check.py`, which writes
`data/results_sosym_r2/r1_rescore/rescore_check.{csv,md}`: 3,005 compared items, 0
mismatched.

## What was done
1. Copied the 28 ConGen and 56 interactive CV files and `baselines/baselines.json` into
   `data/results_sosym_r2/r1_rescore/`, and checked them byte-identical to R1 (sha256).
   - The configs were generated with
     `make_score_configs.py --cv-dir data/results_sosym_r2/r1_rescore` and never edited.
   - Before scoring, all 84 `kb_dir` values were asserted to resolve inside `r1_rescore/`
     and none under `data/results_sosym_r1`.
2. Copied the expected files with `git show 7a827e6:data/results_conmin_r1/<f>` into
   `expected/`. `expected/SOURCE.txt` records the commit and the three blob SHAs.
   `git log -1 feat/conmin-r1 -- <f>` gives 7a827e6 for all three.
3. Ran `run_compare` on `score_congen.toml` (20 s) and then on `score_interactive.toml`
   (15 s). Both exited 0; the only warnings in the logs are flamapy's namespace notices.
4. Added `--tree` to the four readers. With no flag, behaviour is unchanged.
   - `make_paper_tables.py`: `--out` now defaults to `<tree>/tables/paper`, so a copy
     never writes into the submitted tables by default.
   - `check_paper_tables.py`: the tree is carried on `Audit`; `--tables` defaults to
     `<tree>/tables/paper`.
   - `significance_tests.py`: `compute(tree=T)`.
   - `check_paper_numbers.py`: `--tree` covers `congen/`, `interactive/`, the significance
     tests, and the "new" side of the passive-vs-active block, which is the same tree. The
     tree-path assertion now uses `os.path.relpath`, so a copy reports a FAIL there instead
     of aborting the run.
5. Built the tables and the significance output from the copy into
   `r1_rescore/tables/{paper/,significance.txt,check_paper_tables.txt}`.

## Acceptance
| | Result | Numbers |
|---|---|---|
| A1 | pass | 244 usable folds × 7 values (semantic R; description and clause P/R/F1), all `==`. Every fold key outside `evaluation`, including `accuracy`, and every top-level key outside `folds`/`summary`/`intersected_kb` is identical to R1. 8 folds are unusable. Every semantic block carries `precision_formula: std` and `scorer_commit: 466ce58…`. |
| A2 | pass | 168 cells × (P_std, R, F1_std within 5e-5; `n_std_defined`; `n_unsat`; the printed fragment cell equal to `corrected_3dp` plus its note) = 1,008 items. Per fold, P_std equals `consistency_check.csv` within 1e-12 on all 244 usable folds. The six cells whose KB is empty in every fold have P undefined (`0/3`) and print F1 0.000: REAL-FM-7 RS(2n)/RS(3n)/RS(m), fqa RS(m), REAL-FM-4 RS(m), busybox RS(m), all example-only. |
| A3 | pass | The unusable set equals the 8 SoSyM-R1 rows with `consistent_with_root = 0`: REAL-FM-7 2cov folds 0–2, busybox-1.18.0 2cov folds 0–2, arcade-game 2cov fold 0, REAL-FM-4 2cov fold 0. In the printed cells, KB_1 2-COV is `-- (3 UNSAT)`, KB_5 2-COV is `-- (3 UNSAT)`, KB_3 2-COV F1 is `0.818 (1 UNSAT)` and KB_4 2-COV F1 is `0.877 (1 UNSAT)`. |
| A4 | pass | ConGen F1_std range over the 26 defined cells: 0.552–0.951. (i) 26/26, median 0.777, p 2.98e-8. (ii) 23/26, median 0.352, p 9.8e-7, losses KB_3 RS(n)/RS(2n)/RS(3n). (iii) 28/28, median 0.188. (iv) 26/26, median 0.311. 2-COV vs random: n 3, not testable. |
| A5 | pass | `git status --porcelain -- data/results_sosym_r1` is empty. `check_paper_tables.py` on the default tree: 1,041 cells, 0 mismatched. `make_paper_tables.py` on the default tree is byte-identical to `data/results_sosym_r1/tables/paper`. `check_paper_tables.py --tree r1_rescore` on the re-scored fragments: 1,041 cells, 0 mismatched. |

The check can fail. Pointed in memory at the unscored R1 tree, it reports 501 of the 1,252
A2 items and A3 as mismatched; for example KB_1 RS(n) P is 0.778 against the expected 0.742.

## significance_tests.py and check_paper_numbers.py: did they need the filter?
- **`significance_tests.py`: no.** It reads only per-fold tier metrics
  (`evaluation.<tier>.metrics.f1_score`). An unusable fold has none, so the gate already
  keeps it out. A cell with every fold unusable becomes None and its pair is dropped.
- **`check_paper_numbers.py`: partly.**
  - Its semantic, exact-equivalence and significance reads are filtered for the same reason.
  - One quality read is not: the "ConGen below the accept-everything baseline" count
    averages fold `accuracy` directly.
    - Without the filter it gives 20 of 28.
    - With the filter it gives 20 of 26: the two all-UNSAT cells become undefined, and
      neither of them was below the baseline.
    - The pinned 20 holds either way; the denominator is what differs.
  - Its other fold-level reads are not quality: test sizes, 2-COV training counts, fold
    agreement on `kb_constraints`, and runtime spread. Cost keeps all folds, as in Phase 2.
  - Not changed here: the phase allows the additive flag only.
- **A4 with and without the gate.** "Without" means the 8 unusable folds scored anyway,
  rebuilt by `r1_rescore_check` in a temporary copy, and checked against Addendum 1:

  | | with the gate (Addendum 2) | without (Addendum 1) |
  |---|---|---|
  | ConGen F1_std range | 0.552–0.951 (26 cells) | 0.492–0.951 (28) |
  | (i) vs example-only | 26/26, 0.777, p 2.98e-8 | 28/28, 0.767, p 7.45e-9 |
  | (ii) vs example-first | 23/26, 0.352, p 9.8e-7 | 24/28, 0.263, p 3.33e-6 |
  | (iii) oracle access | 28/28, 0.188 | 28/28, 0.188 |
  | (iv) semantic vs description | 26/26, 0.311, p 2.98e-8 | 28/28, 0.311, p 7.45e-9 |
  | 2-COV vs random | n 3, not testable | n 5, median −0.104, 1 of 5 |

  The ungated per-fold P_std of the 8 folds equals `consistency_check.csv` within 1e-12.

- **`check_paper_numbers.py` against the published pins** (sections 1–10):

  | Tree | ok | FAIL |
  |---|---:|---:|
  | default (R1) | 118 | 0 |
  | re-scored, with the gate | 95 | 23 |
  | without the gate | 105 | 13 |

  Every FAIL is a moved number. Beyond the cells the phase lists
  (`tab:comparison_strategies` and `tab:iterative_semantic`, the ranges, the significance
  prose), the gated run also moves these counts:
  - cells scored, 28 → 26;
  - exact-equivalence folds scored, 84 → 76;
  - passive-vs-active cells, 28 → 26, and of those published, 18 → 17;
  - cells where example-first beats ConGen, 1 → 3;
  - example-only cells below 0.06, 12 → 16 (empty KB gives F1 0);
  - claim 2, n 5 → 3 (floor p 0.25).

  These are inputs for Cowork. Without the gate, the 76 is an artifact of the rebuild:
  `exact_equiv` is not recomputed there.

## The five scripts that read semantic precision directly (left unchanged)
Needed by the Round 2 tables or checks:
- **`apps/sosym_r1/revision_headline_claims.py:91`** and
  **`apps/sosym_r1/revision_minimal_review.py:200,214`**.
  - Both run inside `check_paper_numbers.py`'s revision block. They average semantic
    precision over `data/results_sosym_r1/congen`, a path they hard-code, so `--tree` does
    not reach them.
  - On a gated tree, `revision_minimal_review` indexes `evaluation['semantic']` directly
    and would raise `KeyError` on an unusable fold.
  - A `None` P would break both means.
- **`apps/extract_results.py`.**
  - `reproduce_tables_sosym.sh:183` runs it, and it is in that script's generator
    fingerprint (l. 57).
  - Needed if Round 2 reproduces through the same script.

Not needed: `compare_ne_raw_vs_reduced.py:64` and `summarize_ne_raw_vs_reduced.py:79`. They
belong to the NE raw-vs-reduced study; `revision_ne_minimization` reads their JSON output,
not the scripts.

## Findings
- **Pre-existing: `check_paper_numbers.py` aborts in section 11 on this branch, on the
  default tree, before and after this phase.** Verified by running HEAD's copy from the
  scratchpad: sections 1–10 give the same output.
  - Cause: `git ls-files '*.toml'` C-quotes the non-ASCII path
    `data/results_sosym_r2/step2/Knüppel2017/conf/generate_bias_files.toml`, added in
    `997888c`. The script then reads the quoted string as a file name.
  - Consequences: the revision block after section 11, which runs eleven modules including
    the two above, has not run on `feat/sosym-r2` since `997888c`; and
    `reproduce_tables_sosym.sh:124` would stop there.
  - Not fixed: it is outside this phase. Candidate fix: `git -c core.quotePath=false
    ls-files`, or `-z`.
- `check_paper_tables.py` defines `check_significance` twice (l. 291 and l. 407); the second
  shadows the first. Both now read the tree passed in. Pre-existing and harmless; not
  removed.
- `tab_AcqMssruntime.tex` carries a fixed comment naming `data/results_sosym_r1/congen` as
  its source, including in the re-scored copy. The cost table does not change under the
  re-score, but the comment is wrong there. It lives in the generator
  (`fragments_congen.py:87`), which this phase does not edit.
- Bold in `tab_iterative_semantic`, 2-COV: when the ConGen cell is `-- (3 UNSAT)`, the
  generator bolds the better baseline (KB_1 example-first 0.680, KB_5 0.419). How to print
  that is a manuscript decision. The `(n UNSAT)` note stays per cell in the generated data,
  as decided.

## Suite
`PYTHONPATH=. uv run --no-sync pytest tests/`: 12 failed, 762 passed, 1 skipped. The red
set is identical to the baseline at `1012b59`. No test was added: the phase's checks are
`r1_rescore_check.py`, and the readers' default paths are covered by the
default-tree runs above.

## Unresolved questions
- Should the section-11 crash in `check_paper_numbers.py` be fixed in the table work, or
  as its own fix now, given that it silently disables the revision block?
- Should the accept-everything count in `check_paper_numbers.py` read usable folds only
  (20 of 26), so it matches the gated accuracy table?
