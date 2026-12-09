# KB4 example-first: the fallback clauses counted and not counted

Date 2026-12-09. No code changed and nothing was re-run. The numbers are computed from the committed
CV files (`data/results_sosym_r2/interactive/{v2y,v2}/REAL-FM-4_*_example_first.json`) by
`kb4-fallback-scoring.py.txt` beside this file. Which scoring the article uses is decided at the
one-pass re-score.

- **(a) Bias constraints only:** what `sem_P`, `sem_R` and `sem_F1` score today.
- **(b) Delivered theory:** bias constraints plus fallback clauses. This is what `exact_equiv` scores today.

## Result

| Variant | Folds | Fallback clauses per fold | P (a) | R (a) | F1 (a) | Equivalent (a) | P (b) | R (b) | F1 (b) | Equivalent (b) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| v2y | 18 | 1 | 1.000 | 0.998 | 0.999 | 0/18 | 1.000 | 1.000 | 1.000 | 18/18 |
| v2 | 18 | 19 to 130 (mean 84.2) | 1.000 | 0.513 | 0.647 | 0/18 | 1.000 | 0.513 | 0.647 | 0/18 |

- **v2y:** the choice changes F1 by 0.001, and decides equivalence: 0 or 18 of 18. The one fallback
  clause is the one target clause that the bias cannot express.
- **v2:** the choice changes nothing. Precision is 1.000 on all 18 folds, with the fallback clauses
  counted and not counted, and recall and F1 are identical. Each fallback clause has all 291
  features in it, so it excludes a single configuration and entails no target clause.

## v2y, per fold
All 18 folds have the same scores: one fallback clause of 3 literals. (a) P 1.0000, R 0.9977 (427 of 428
target clauses), F1 0.9988, not equivalent. (b) P, R and F1 1.0000, equivalent.

## v2, per fold

| Strategy | Fold | Bias constraints | Fallback clauses | P, not counted (a) | P, counted (b) | R (a) | R (b) | F1 (a) | F1 (b) | Equivalent (a) | Equivalent (b) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---|
| RS(n) | 0 | 38 | 123 | 1.000 | 1.000 | 0.248 | 0.248 | 0.397 | 0.397 | no | no |
| RS(n) | 1 | 29 | 130 | 1.000 | 1.000 | 0.157 | 0.157 | 0.271 | 0.271 | no | no |
| RS(n) | 2 | 39 | 121 | 1.000 | 1.000 | 0.210 | 0.210 | 0.347 | 0.347 | no | no |
| RS(2n) | 0 | 30 | 129 | 1.000 | 1.000 | 0.213 | 0.213 | 0.351 | 0.351 | no | no |
| RS(2n) | 1 | 111 | 69 | 1.000 | 1.000 | 0.661 | 0.661 | 0.796 | 0.796 | no | no |
| RS(2n) | 2 | 85 | 88 | 1.000 | 1.000 | 0.474 | 0.474 | 0.643 | 0.643 | no | no |
| RS(3n) | 0 | 65 | 101 | 1.000 | 1.000 | 0.456 | 0.456 | 0.626 | 0.626 | no | no |
| RS(3n) | 1 | 67 | 99 | 1.000 | 1.000 | 0.379 | 0.379 | 0.549 | 0.549 | no | no |
| RS(3n) | 2 | 140 | 42 | 1.000 | 1.000 | 0.832 | 0.832 | 0.908 | 0.908 | no | no |
| RS(m) | 0 | 105 | 76 | 1.000 | 1.000 | 0.563 | 0.563 | 0.720 | 0.720 | no | no |
| RS(m) | 1 | 153 | 35 | 1.000 | 1.000 | 0.874 | 0.874 | 0.933 | 0.933 | no | no |
| RS(m) | 2 | 87 | 87 | 1.000 | 1.000 | 0.549 | 0.549 | 0.709 | 0.709 | no | no |
| 2-COV | 0 | 107 | 71 | 1.000 | 1.000 | 0.570 | 0.570 | 0.726 | 0.726 | no | no |
| 2-COV | 1 | 128 | 55 | 1.000 | 1.000 | 0.752 | 0.752 | 0.859 | 0.859 | no | no |
| 2-COV | 2 | 69 | 104 | 1.000 | 1.000 | 0.315 | 0.315 | 0.480 | 0.480 | no | no |
| FF | 0 | 168 | 19 | 1.000 | 1.000 | 0.963 | 0.963 | 0.981 | 0.981 | no | no |
| FF | 1 | 101 | 76 | 1.000 | 1.000 | 0.547 | 0.547 | 0.707 | 0.707 | no | no |
| FF | 2 | 85 | 90 | 1.000 | 1.000 | 0.481 | 0.481 | 0.650 | 0.650 | no | no |

## Check
On all 36 folds, (a) reproduces the committed `sem_R` and `sem_F1`, and (b) reproduces the committed `exact_equiv`.
