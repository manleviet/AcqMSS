# Claims 1a and 1b on both scorings

QuAcq variant v2y. Differences are ConGen minus iterative, semantic F1. Two-sided exact signed-rank test on the non-zero differences (zero_method='wilcox': a zero difference is dropped and named, n is the number left); tied |differences| take mid-ranks and p comes from the exact conditional distribution of the rank sum, so no claim falls back to an approximation or to an exact table that ignores ties.

| claim | scoring | n | n tested | median difference | mean difference | ConGen better | p | p (Holm) | verdict |
|---|---|---|---|---|---|---|---|---|---|
| 1a ConGen vs iterative, no oracle | main | 36 | 36 | +0.6950 | +0.5582 | 34/36 | 2.037e-09 | 4.075e-09 | reject H0 |
| 1a ConGen vs iterative, no oracle | secondary | 36 | 36 | +0.6941 | +0.5605 | 34/36 | 1.601e-09 | 3.201e-09 | reject H0 |
| 1b ConGen vs iterative, with oracle | main | 36 | 36 | -0.1471 | -0.1841 | 5/36 | 8.995e-06 | 8.995e-06 | reject H0 |
| 1b ConGen vs iterative, with oracle | secondary | 36 | 36 | -0.1547 | -0.1846 | 5/36 | 5.422e-06 | 5.422e-06 | reject H0 |

- 1a ConGen vs iterative, no oracle: direction and verdict are the same.
- 1b ConGen vs iterative, with oracle: direction and verdict are the same.

## Added clauses, counted and dropped

| KB | algorithm | variant | folds | n_extra | dropped_repeated | dropped_learned | dropped_background | n_counted |
|---|---|---|---|---|---|---|---|---|
| KB1 | congen |  | 18 | 10 | 0 | 0 | 4 | 6 |
| KB1 | quacq | v2y | 36 | 0 | 0 | 0 | 0 | 0 |
| KB2 | congen |  | 18 | 0 | 0 | 0 | 0 | 0 |
| KB2 | quacq | v2y | 36 | 0 | 0 | 0 | 0 | 0 |
| KB3 | congen |  | 18 | 17 | 0 | 0 | 0 | 17 |
| KB3 | quacq | v2y | 36 | 0 | 0 | 0 | 0 | 0 |
| KB4 | congen |  | 18 | 15 | 0 | 0 | 14 | 1 |
| KB4 | quacq | v2 | 18 | 1515 | 0 | 0 | 0 | 1515 |
| KB4 | quacq | v2y | 36 | 18 | 0 | 0 | 0 | 18 |
| KB5 | congen |  | 12 | 12 | 0 | 0 | 11 | 1 |
| KB5 | quacq | v2 | 12 | 442 | 0 | 0 | 0 | 442 |
| KB5 | quacq | v2y | 24 | 54 | 0 | 0 | 0 | 54 |
| KB6 | congen |  | 18 | 0 | 0 | 0 | 0 | 0 |
| KB6 | quacq | v2 | 33 | 4019 | 0 | 0 | 0 | 4019 |
| KB6 | quacq | v2y | 36 | 265 | 0 | 0 | 0 | 265 |
| KB7 | congen |  | 18 | 15 | 0 | 0 | 0 | 15 |
| KB7 | quacq | v2y | 36 | 0 | 0 | 0 | 0 | 0 |
