# Phase 7 report: daytime untimed work

Plan: [phase 7](../phase-07-daytime-tables-gates-artifact.md). Items are reported in the order they were done (1, 3, 2, 5, 4, 6).

## 1. Rd2-R3-C9: features fixed by the sampler

### The rule in the code

| Strategy | Code path | Features fixed before the oracle completes the configuration |
|---|---|---|
| RS(n), RS(2n), RS(3n), RS(m) | `apps/generate_examples.py:91-93` → `ControlledRandomSamplingGenerator.generate` (`conacq/example_generators/random_sampling.py:243-255`) → `ExampleGenerator._generate_valid_config` (`conacq/example_generators/base.py:62-80`) | k features, k drawn uniformly from 0 to ⌊n/2⌋ (`base.py:77`, `randint(0, len // 2)`), chosen at random and each set to a random value (`base.py:78`). n is the number of features. |
| FF | `apps/generate_examples.py:98-100` → `FeatureFrequencyGenerator._generate_valid_config_for_coverage` (`conacq/example_generators/feature_frequency.py:195-225`) | One target feature, the (feature, value) pair still uncovered, plus min(⌊(n−1)/3⌋, 5) other features at random values (`feature_frequency.py:214-219`). That is 1 to 6 features: 5 on KB1, 6 on every other KB. If no completion exists, it retries with the target alone (`:222-224`). |
| 2-COV | `apps/generate_examples.py:95-96` → `TwoCoverageGenerator` (`conacq/example_generators/nwise_coverage.py:39-66`) | None. The rows come from `AllPairs` over the feature domains, with no oracle completion. |

Negative examples fix nothing: RS draws a random complete assignment and keeps it if the model rejects it (`random_sampling.py:257-275`).

### The fallback, which the article's sentence does not mention
`FMOracle.complete_configuration` (`conacq/oracle/fm/oracle.py:146-185`) solves under the fixed values as assumptions. **If that is unsatisfiable, it solves again without them and returns that model** (`oracle.py:179-181`). The positive example then does not honour the values that were fixed. Because the solver is the one that has just failed, the second model is not a fixed configuration, so different fallbacks give different positives.

Both the rule and the fallback are unchanged since the KB1 to KB5 example sets were generated:
- At `ee28864` (2026-02-12), `acqmss/testcases/generators/base.py:77-104` has the same `randint(0, len // 2)`, the same assumptions and the same fallback.
- `d9cc292` (2026-07-13) only moved the draws from the global `random` stream to a per-instance `random.Random(seed)`.

### Measured on the committed example sets
Every committed example set was replayed with its recorded seed (82) at HEAD, with `complete_configuration` wrapped to count; no repository code was changed. The scripts and their raw output are in [`c9-sampler/`](./c9-sampler/). In all 13 sets replayed, the regenerated positives equal the committed ones exactly, so the committed sets were made by this code.

**RS(n): how many kept positives honour the fixed values** (a "fallback" positive ignores them):

| KB | n | cap ⌊n/2⌋ | kept positives | from the fallback | honouring the fixed values | k of those: median, max |
|---|---:|---:|---:|---:|---:|---|
| KB1 REAL-FM-7 | 14 | 7 | 13 | 8 | 5 | 1, 7 |
| KB2 FQA | 179 | 89 | 162 | 132 | 30 | 9, 29 |
| KB3 Arcade | 65 | 32 | 59 | 50 | 9 | 5, 15 |
| KB4 REAL-FM-4 | 291 | 145 | 262 | 244 | 18 | 5, 35 |
| KB5 BusyBox | 854 | 427 | 769 | 707 | 62 | 16, 124 |
| KB6 Ubuntu | 267 | 133 | 241 | 224 | 17 | 6, 22 |
| KB7 Decisional | 142 | 71 | 128 | 105 | 23 | 8, 45 |

So 62 % (KB1) to 93 % (KB4, KB6) of the RS(n) positives come from the fallback. On those, the positive is the solver's model after an unsatisfiable assumption set, not a completion of the fixed values. Only RS(n) was replayed; RS(2n), RS(3n) and RS(m) use the same code path.

**FF: kept positives by what they honour:**

| KB | kept positives | all fixed values (target + extras) | target only | neither (oracle fallback) |
|---|---:|---:|---:|---:|
| KB1 | 6 | 2 | 4 | 0 |
| KB2 | 63 | 55 | 7 | 1 |
| KB3 | 25 | 6 | 17 | 2 |
| KB4 | 106 | 68 | 31 | 7 |
| KB6 | 76 | 65 | 10 | 1 |
| KB7 | 59 | 41 | 16 | 2 |

KB5 FF was not replayed (10n = 8,540 example budget, too long for this window).

### Answer for the reviewer, as the code supports it
- **RS:** for each positive example, k features are fixed to random values, with k uniform in 0 to ⌊n/2⌋, and the oracle completes the rest. If those values admit no valid configuration, the oracle returns a valid configuration that ignores them. On our models, this is the case for most positives (62-93 % for RS(n)).
- **FF:** 1 target feature plus up to 5 others (at most 6) are fixed. If no completion exists, only the target is kept, and failing that, any valid configuration.
- **2-COV:** no feature is fixed; the pairwise rows are taken as they are.
- **Negative examples:** no feature is fixed; they are random complete assignments rejected by the model.

How the article phrases this is Viet-Man's decision. The current sentence ("fixing a random subset of the features to random values and letting the oracle complete the assignment") is true of the code path, but not of most RS positives.
