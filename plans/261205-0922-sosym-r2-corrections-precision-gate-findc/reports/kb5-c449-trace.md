# KB5 learned-not-entailed trace: c449, 2cov example_first fold 0 (v2y)

**Verdict: explained by the not-covered cause: yes.** Static check only, while a timed fold ran:
target, bias, the fold's result file and the example files. No SAT solver. Entailment was shown
by syntax or by unit propagation on the target. Non-entailment was shown by a witness: a
positive example from `data/examples/busybox-1.18.0_*.json` that satisfies every target clause
and falsifies the clause. Script: [kb5-c449-static-check.py.txt](./kb5-c449-static-check.py.txt).

| Item | Value |
|---|---|
| Fold | KB5 busybox-1.18.0, 2cov, example_first, fold 0, v2y (commit `4d6698f`) |
| Clause | `c449` = `root --mandatory--> FEATURE_INSTALLER`, a bias construct, not a fallback clause (fold 0 has none) |
| Query | not recorded: a fold records a query number only for its first collapse, and fold 0 did not collapse |
| Unit table | `learned_not_entailed` = 1 for this fold, kept as is |

## 1. The uncovered clause
`c449` has the clauses `!root | FEATURE_INSTALLER` and `!FEATURE_INSTALLER | root`. The root is
always selected, so the first clause reduces to `FEATURE_INSTALLER`. That subsumes
**K = `!INSTALL_APPLET_DONT | FEATURE_INSTALLER | FEATURE_PREFER_APPLETS | FEATURE_SH_STANDALONE`**,
one of the nine KB5 target clauses that no bias construct covers.

## 2. Constructs that can reject ¬K
A construct rejects ¬K when one of its clauses, apart from `!root`, lies inside K. Six constructs
do. The target entails **none of them**: each has a witness configuration.

| Construct | Learned in fold | Witness from |
|---|---|---|
| `root --mandatory--> FEATURE_INSTALLER` (c449) | 0 | `_ff.json` |
| `root --mandatory--> FEATURE_PREFER_APPLETS` (c991) | none | `_ff.json` |
| `root --mandatory--> FEATURE_SH_STANDALONE` (c1081) | none | `_ff.json` |
| `INSTALL_APPLET_DONT requires FEATURE_INSTALLER` (c4099) | none | `_rs_2n.json` |
| `INSTALL_APPLET_DONT requires FEATURE_PREFER_APPLETS` (c4336) | none | `_ff.json` |
| `INSTALL_APPLET_DONT requires FEATURE_SH_STANDALONE` (c4975) | none | `_ff.json` |

So FindC, explaining a negative whose violated clause is K, can only learn a construct that the
target does not entail. Fold 0's training set contains such a negative: `2cov_16` violates K.

### The other clause c449 explains
`c449` also subsumes **X = `!INSTALL_NO_USR | FEATURE_INSTALLER`**, which *is* covered, by
`FEATURE_INSTALLER --optional--> INSTALL_NO_USR` (c452, entailed; fold 1 learned it). Fold 0's
training negatives `2cov_6`, `2cov_16` and `2cov_21` violate X. Learning c449 while explaining X
would point to a defect, not to coverage. Three arguments exclude that route:

- **c452 cannot be refuted.** Any query that c452 rejects contains all of X and violates it, so
  the oracle answers "no".
- **c449 and c452 cannot be a pick-any pair.** Fold 0's only non-entailed constraint is c449, so
  before c449 was learned, L was entailed by the target. A valid configuration with
  `FEATURE_INSTALLER` false (the `_ff.json` witness) satisfies L, the known negatives and c452,
  and violates c449. The discriminating generator is SAT-based
  (`DiscriminatingGenerator.generate`), so it finds a separating query whenever one exists.
- **No wrong narrowing on X.** `findc_pattern_check` finds two such pairs on KB5. Neither has
  X as the explained clause.

## 3. The three pick-any events
Fold 0's diagnostics record only the count, `quacq_findc_pick_any` = 3. FindC logs the chosen
candidate at debug level (`conacq/algorithms/quacq/findc.py:204-207`), and the run did not keep
debug logs. Nothing ties any of the three events to c449.

## 4. Timeout and refutation
The timeout plays no part. QuAcq never removes a learned constraint (no code removes from
`learned_kb`). Every later query satisfies L, so no query after c449 has the root selected and
`FEATURE_INSTALLER` false, and no "yes" can refute c449. The 2cov sample has no positive training
example, so the training data cannot refute c449 either. Before c449 was learned, a "yes" to such
a query would have removed it from the bias. That did not happen.

No traced replay is proposed.
