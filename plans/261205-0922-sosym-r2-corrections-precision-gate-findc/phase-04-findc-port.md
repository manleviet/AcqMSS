---
phase: 4
title: "Phase 4: Port faithful FindC + reproduction gate (P3 code)"
status: todo
priority: P1
effort: "6h"
dependencies: []
---

# Phase 4: Port faithful FindC + reproduction gate (P3 code)

## Goal
Port the corrected QuAcq FindC from `feat/conmin-r1` as **code files only**. With every new switch off, the iterative baselines reproduce the submitted Round 1 runs exactly.

## Source and conflicts
- **Base:** `rtk proxy git diff fd84762 317f0dd -- <file>` for each file below. **Pinned:** `git log fd84762..feat/conmin-r1` shows that exactly the six named commits touch these four files, so 317f0dd is their final state. <!-- Red team #12 -->
  - This covers the commits 98443f2, 1d09fb1, 47bace2, c9b3699, 38517cf and 317f0dd.
  - `gate.json` and every fold record the port source SHA (317f0dd) and the HEAD SHA.
  - The diff is applied **only** to these files. No commit is cherry-picked; the commits also carry ConMin data and apps.
- **Files changed on both branches since fd84762**, and what each side changed:

  | File | conmin-r1 | sosym-r2 | Expected |
  |---|---|---|---|
  | `conacq/algorithms/quacq/findc.py` | +164 | none | clean |
  | `conacq/algorithms/quacq/sat_utils.py` | +25 | none | clean |
  | `conacq/algorithms/quacq/quacq.py` | +58: `fallback_sels`, collapse branch, about l.174-336 | +8: `learn()` docstring and deadline check, about l.129-135 and 169-175 | adjacent hunks, conflict |
  | `conacq/runners/quacq_runner.py` | +36: diagnostic counters, about l.243-249; `discrim_gen` condition `mode == 'example_first' or FindC.faithful`, about l.337; collapse-snapshot result fields, about l.47-52 and 271-277 | +40: `start_memory_trace`/`stop_memory_trace` from e1bb5ac; `_deadline()` in example modes | same tail of `_run_example_mode`, conflict |

- **Merge rule:**
  - Keep e1bb5ac's memory-trace calls and sosym's `_deadline()` as they are.
  - Add conmin-r1's counters, its discrim_gen condition and its result fields.
  - Verification: `tests/test_tracemalloc_switch.py` (QuAcq example_only case) still passes.
- **Not ported:**
  - `conacq/eval/kb_comparator.py` (bf4bde2): P1 has its own design.
  - all of `apps/conmin_r1/*` and data.
  - New imports resolve against modules that already exist on sosym-r2: `example_generators`, `findscope`, `discriminating_generator` and `acqmss.reduce`.

## Switches and variant selection
- The switches are class attributes. Their defaults on conmin-r1 are:

  | Switch | Location | Default |
  |---|---|---|
  | `FindC.faithful` | `findc.py:38` | True |
  | `FindC.construct_aware` | `findc.py:43` | True |
  | `QuAcq.collapse_fallback` | `quacq.py:74` | True |
  | `QuAcq.fallback_on_scope` | `quacq.py:78` | False |

- The variants are defined by `apps/conmin_r1/quacq_fixed_learn.py:32-39`, as (faithful, construct_aware, collapse_fallback, fallback_on_scope):
  - submitted = (F,F,F,F);
  - v1 = (T,F,F,F);
  - v2 = (T,T,T,F);
  - v2y = (T,T,T,T).
- **Design** <!-- Red team #3 -->
  - **Class defaults are ported as the submitted values (F,F,F,F),** not conmin-r1's (T,T,T,F). Every caller that builds `QuAcq` directly therefore keeps R1 behaviour:
    - `conmin_cv_evaluator._learn_quacq_active`;
    - `apps/run_quacq.py`;
    - `apps/run_conmin_eval.py`;
    - `progressive_evaluation.py`;
    - the t11 harness.
  - `QuAcqRunner` takes an optional `quacq_variant ∈ {None, submitted, v2, v2y}`.
    - `None` leaves the class attributes alone, so tests that set switches with `monkeypatch` keep control.
    - A named variant is applied at the start of `run()` and restored in `finally`.
    - Each fold result records the effective variant, read back from the four switches during the run.
  - The variant reaches the runner through `conacq/eval/cross_validation.py:612` and `apps/run_cv.py:154-160` as the config key `evaluation.interactive.quacq_variant`. Leaving the key out means `None`, which with the ported defaults is `submitted`.
  - The new fold fields go into `CrossValidationFoldResult`, its `to_dict` and `fold_result_from_dict` as optional keys. `PARTIAL_SCHEMA` stays `/1`. <!-- Red team #4 -->
    - Fields: `quacq_variant`, `first_collapse_kb`, `first_collapse_n_queries`, `fallback_clauses`, and the diagnostic counters.
  - `load_partials` refuses to resume when the partial's `quacq_variant` differs from the run's, as it already does for `neg_mode` (`cv_partials.py:163`). <!-- Red team #5 -->

## Tests that can fail
1. **Ported from `feat/conmin-r1:tests/test_quacq_faithful_findc.py`** (general QuAcq tests only):
   - `test_faithful_findc_learns_target_equivalent_theory` (l.32);
   - `test_disabled_findc_reproduces_submitted_run` (l.43: 12 constraints, 272 queries, 10 drops);
   - `test_corrected_quacq_invariants_kb1` (l.100);
   - `test_corrected_quacq_invariants_fqa` (l.107, marked slow);
   - `test_scope_fallback_variant_equals_v2_without_collapse` (l.125);
   - helpers l.58-98.
   - **Not ported:** `test_every_persisted_quacq_theory_is_sound` (l.115), which imports `apps.conmin_r1`. Phase 5's soundness check replaces it.
   - **Adaptation:** tests that relied on conmin-r1's default `faithful=True` now set their variant explicitly, through `monkeypatch` or `quacq_variant`. Each ported test is run once with its variant switch flipped, to show it can fail. <!-- Red team #3 -->
2. **`tests/test_t11_e2e_learned_kb.py:48` `test_quacq_learned_kb_identical`:** the conmin-r1 monkeypatch hunk is **not** ported. The class defaults are now the submitted values, so the unchanged golden is what guards them. <!-- Red team #3 -->
3. **`tests/test_conmin_quacq_active.py:175-180`:** the DIAG set takes conmin-r1's full counter list, **10 counters** including `quacq_learned_additions`, `quacq_collapse_fallbacks`, `quacq_findc_collapse` and `quacq_findc_inner_*`. The test fails if any counter was not ported. <!-- Red team #15 -->
4. **New `test_quacq_fold_fields_round_trip`:** a QuAcq fold with v2y, a collapse snapshot and counters is written as a partial, restored and merged. Every new field survives. A v2 run pointed at a v2y partial is refused. <!-- Red team #4, #5 -->
5. **New `test_quacq_variant_recorded_and_restored`:**
   - a run with `v2y` records `quacq_variant = "v2y"` in the result;
   - after the run, all four class attributes are back at their prior values, including after an exception.
6. **Red set unchanged:** 12 hsdag failures plus 1 skip. The `-k quacq` subset is run first, then the full suite.

## Reproduction gate (acceptance)
- **Script:** new `apps/sosym_r2/quacq_reproduction_gate.py`. It writes `data/results_sosym_r2/findc_port/gate.json`.
- **Setup:**
  - variant `submitted`;
  - seed 42, `shuffle_bias`, glucose4 incremental;
  - `max_queries` and `timeout_s` taken from the R1 config of that cell (`data/results_sosym/configs/interactive_<mode>_<KB>_<strategy>.toml`);
  - the R1 examples and folds.
- **One fold per KB for KB1-KB4,** in both modes. **Every unit has `findc_calls > 0` in R1**, so each one actually exercises FindC. Among the folds that qualify, these are the cheapest (example_first) or the ones with the most FindC calls under 10 min (example_only). <!-- Red team #9 -->

  | KB | example_only | FindC calls | Time | example_first | FindC calls | Time |
  |---|---|---|---|---|---|---|
  | KB1 REAL-FM-7 | 2cov fold 0 | 4 | 0.3 s | rs_1n fold 1 | 25 | 0.8 s |
  | KB2 fqa | rs_1n fold 2 | 6 | 5.5 s | rs_1n fold 1 | 319 | 188 s |
  | KB3 arcade-game | rs_2n fold 2 | 5 | 13 s | rs_3n fold 2 | 329 | 132 s |
  | KB4 REAL-FM-4 | rs_3n fold 0 | 8 | 257 s | rs_3n fold 1 | 295 | 1,283 s |

  The gate takes about 31 min per pass.
- **Two passes:** <!-- Red team #10 -->
  - **Baseline pass** on the parent commit, before the port. It proves that today's sosym-r2 still reproduces R1. R1 dates from 2026-08-26/27, and faa00ef and e1bb5ac touch code since then.
  - **Post-port pass** with variant `submitted`.
  - Both must give 8 of 8.
- **Compared exactly** against the fold in `data/results_sosym_r1/interactive/<KB>_<strategy>_cv_incremental_<mode>.json`:
  - the set of `kb_constraints`;
  - `ne_constraints`;
  - `n_queries`;
  - `convergence_reason`;
  - `accuracy` and the four confusion counts;
  - `performance.consistency_checks`;
  - `performance.findc_calls`. <!-- Red team #9 -->
- **Not compared:** runtime and memory.
- **Result:** the gate passes only if 8 of 8 units match in both passes.
  - A mismatch in the baseline pass is drift that predates the port. It is reported, and the port does not start.
  - A mismatch in the post-port pass only is the port's fault.
  - Either way, mismatches are reported field by field.
- **Why sosym R1 and not ConMin:** the conmin-r1 gate (`apps/conmin_r1/quacq_fixed_gate.py`) compared against ConMin files. sosym's runner differs (deadline in example modes, memory trace), so the all-off path is re-proved against sosym's own R1 files.

## Result files that change
- **Code:** the four conacq files, `cross_validation.py`, `apps/run_cv.py` (one config key) and the tests above.
- **Data:** `data/results_sosym_r2/findc_port/gate.json` (new).
