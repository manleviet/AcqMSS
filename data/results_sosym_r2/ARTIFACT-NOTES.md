# Round 2 artifact notes

Facts a reader of the Round 2 artifact needs and cannot see in a single file.

- Round 1's `data/results_sosym_r1/tables/results_tables.{md,tex}` |KB| column also counts the negative examples retained after Reduce; the article does not. (It prints the stored `performance.kb_size.n_kb_mean`, which since `ff4566b` is the size of Reduce's whole output; the article's |KB| is the fold mean of `len(kb_constraints)`. From Round 2 on, `apps/extract_results.py` prints the latter; Round 1's tables keep the former, via `--kb-size stored`, so they stay byte-identical.)
