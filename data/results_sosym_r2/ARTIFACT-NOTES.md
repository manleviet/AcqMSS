# Round 2 artifact notes

Facts a reader of the Round 2 artifact needs and cannot see in a single file.

- Round 1's `data/results_sosym_r1/tables/results_tables.{md,tex}` |KB| column also counts the negative examples retained after Reduce; the article does not. (It prints the stored `performance.kb_size.n_kb_mean`, which since `ff4566b` is the size of Reduce's whole output; the article's |KB| is the fold mean of `len(kb_constraints)`. From Round 2 on, `apps/extract_results.py` prints the latter; Round 1's tables keep the former, via `--kb-size stored`, so they stay byte-identical.)
- **Rebuilt Python environment.** The last four folds of the iterative sweep, KB6 (`ubuntu-12.04`) v2 example_first 2cov fold 2 and ff folds 0 to 2, ran on 2026-12-29 and 2026-12-30 in an environment rebuilt on 2026-12-29: Python 3.11.14, python-sat 0.1.8.dev17, flamapy-fw, flamapy-fm and flamapy-sat 2.6.0.dev4. Two repeated cells give the committed results in every field except run time and the commit stamp: KB3 (`arcade-game`) v2y example_first 2cov fold 1, and the three folds of KB6 v2 example_only 2cov.
