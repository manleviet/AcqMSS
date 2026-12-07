# Phase 4 report: faithful FindC ported, reproduction gate 8 of 8 (P3 code)

Date 2026-12-07. Branch `feat/sosym-r2`. Parent commit `68a18c7`. Code `3fcf720`, data
`1be8066`. Nothing pushed.

## Outcome
The faithful FindC from `feat/conmin-r1` is ported as code only. With the class defaults
(`submitted`, all four switches off), the iterative baselines reproduce Round 1 exactly.
The reproduction gate matched 8 of 8 units before the port (`68a18c7`) and 8 of 8 after it
(`3fcf720`, variant `submitted`), on every compared field. The red set is unchanged:
12 `test_diagnosis_hsdag` failures and 1 skip, before and after.

## What was done
1. **Port source.** `git log fd84762..feat/conmin-r1` shows exactly the six named commits
   on the four files, so 317f0dd is their final state. The per-file diff
   `fd84762..317f0dd` was applied with `git apply`; no commit was cherry-picked.
   - `findc.py` and `sat_utils.py` are byte-equal to 317f0dd, apart from the defaults below.
   - `quacq.py` equals 317f0dd except for this branch's own deadline docstring and comment.
   - `quacq_runner.py`: all hunks applied with line offsets only. The conflict the plan
     expected did not occur textually. e1bb5ac's `start_memory_trace`/`stop_memory_trace`
     and the example-mode `_deadline()` are intact, next to the ten counters, the
     `mode == 'example_first' or FindC.faithful` condition and the collapse-snapshot fields.
2. **Defaults.** `FindC.faithful`, `FindC.construct_aware` and `QuAcq.collapse_fallback`
   are now False; `QuAcq.fallback_on_scope` was already False.
3. **Variant selection.** `QuAcqRunner(quacq_variant=None|submitted|v2|v2y)`.
   - A named variant is set on the four class switches at the start of `run()` and the
     previous values are restored in `finally`.
   - `effective_quacq_variant()` reads the switches back during the run. A combination
     outside the table is recorded as `custom:<bits>`, never under a variant name.
   - `QUACQ_VARIANTS` is the table of `apps/conmin_r1/quacq_fixed_learn.py:32-39`.
     v1 is named for read-back but not selectable, as the plan specifies.
4. **Fold fields.** `CrossValidationFoldResult` gains `quacq_variant`,
   `first_collapse_kb`, `first_collapse_n_queries`, `fallback_clauses` and
   `quacq_diagnostics`.
   - They are written only when `quacq_variant` is set, so ConGen and ConMin folds are
     unchanged.
   - `fold_result_from_dict` reads them with `.get`. `PARTIAL_SCHEMA` stays `/1`.
5. **Delivered theory.** `_compute_fold` now builds
   `kb_clauses + ne_clauses + fallback_clauses + bg_clauses`, so the Phase 2 gate and the
   accuracy see one theory. For `submitted` the fallback list is empty.
6. **Resume.** `load_partials(..., quacq_variant=)` refuses a partial whose fold variant
   differs. A QuAcq partial without the key counts as `submitted`.
   - `run_cv` passes the run's effective variant, which is the config key or, when the key
     is absent, the class state.
7. **Config.** `apps/run_cv.py` reads `evaluation.interactive.quacq_variant`. An unknown
   value exits with code 2.
8. **Gate.** The new `apps/sosym_r2/quacq_reproduction_gate.py` re-runs each unit
   through `n_fold_cross_validation_interactive`, the entry point `run_cv` uses, with
   `fold_indices=[f]`.
   - It uses the cell's own R1 config: seed 42, folds, examples, `max_queries` 5,000,
     `timeout_s` 21,600, glucose4 incremental and `shuffle_bias`.
   - It passes `quacq_variant` only when the entry point accepts it. The pre-port library
     has no such parameter.
   - The baseline pass ran in a detached worktree at `68a18c7`, so the port being edited
     in the main tree could not leak into it. `library_dirty_paths` is empty in both passes.

## Reproduction gate
Compared exactly: the set of `kb_constraints`, `ne_constraints`, `n_queries`,
`convergence_reason`, `accuracy`, TP/TN/FP/FN, `performance.consistency_checks` and
`performance.findc_calls`. After the port, the effective variant must also equal
`submitted`. Runtime and memory are recorded, not compared. The expected files are pinned
by last commit and sha256 in `gate.json`.

| Unit | FindC calls | Queries | Stop | \|KB\| | Baseline | Post-port | R1 runtime | Baseline wall | Post-port wall |
|---|---|---|---|---|---|---|---|---|---|
| KB1 REAL-FM-7 2cov eo f0 | 4 | 40 | pool_exhausted | 0 | match | match | 0.3 s | 0.3 s | 0.3 s |
| KB1 REAL-FM-7 rs_1n ef f1 | 25 | 264 | no_query | 2 | match | match | 0.8 s | 0.8 s | 0.8 s |
| KB2 fqa rs_1n eo f2 | 6 | 117 | pool_exhausted | 2 | match | match | 5.5 s | 5.4 s | 5.5 s |
| KB2 fqa rs_1n ef f1 | 319 | 5,000 | max_queries | 18 | match | match | 188.0 s | 198.0 s | 187.2 s |
| KB3 arcade-game rs_2n eo f2 | 5 | 109 | pool_exhausted | 2 | match | match | 13.4 s | 13.3 s | 13.6 s |
| KB3 arcade-game rs_3n ef f2 | 329 | 5,000 | max_queries | 45 | match | match | 132.0 s | 141.2 s | 140.6 s |
| KB4 REAL-FM-4 rs_3n eo f0 | 8 | 228 | pool_exhausted | 4 | match | match | 257.3 s | 263.4 s | 254.7 s |
| KB4 REAL-FM-4 rs_3n ef f1 | 295 | 5,000 | max_queries | 17 | match | match | 1,282.5 s | 1,406.5 s | 1,399.7 s |
| **Total** | | | | | **8/8** | **8/8** | | **33.8 min** | **33.4 min** |

Wall time is measured by the gate around the CV call. Tracemalloc was left on, as in R1.
The baseline pass overlapped short single-process test runs on other cores. KB4
example_first is about 9 % slower than R1 in both passes, so the difference is the machine,
not the port.

## Tests
| Test | Parent `68a18c7` | Post-port | Variant flipped |
|---|---|---|---|
| `test_faithful_findc_learns_target_equivalent_theory` (v2) | ImportError | pass | fails (13 band-aid drops) |
| `test_disabled_findc_reproduces_submitted_run` (submitted) | ImportError | pass | fails (v2 gives 9 / 133, not 12 / 296) |
| `test_corrected_quacq_invariants_kb1` (v2) | ImportError | pass | fails (13 drops) |
| `test_corrected_quacq_invariants_fqa` (v2, slow) | ImportError | pass | fails (an invariant: 306 vs 0) |
| `test_scope_fallback_variant_equals_v2_without_collapse` | ImportError | pass | fails (v2y ≠ submitted theory) |
| `test_conmin_quacq_active` DIAG set (15 counters) | fails | pass | — |
| new `test_quacq_fold_fields_round_trip` | ImportError | pass | — |
| new `test_quacq_variant_recorded_and_restored` (incl. exception) | ImportError | pass | — |
| new `test_class_defaults_are_submitted`, `test_runner_without_variant_records_the_switches`, `test_unknown_variant_refused`, `test_pre_variant_partial_counts_as_submitted` | ImportError | pass | — |
| `test_t11_e2e_learned_kb::test_quacq_learned_kb_identical` (golden unchanged, no monkeypatch) | pass | pass | — |
| `test_tracemalloc_switch` (QuAcq example_only) | pass | pass | — |

The "variant flipped" column comes from a scratch copy that swaps `v2` and `submitted` and
drops the variant-name assertions, so each failure is behavioural.

**Full suite.** Parent: 764 passed, 12 failed, 1 skipped. Post-port: 775 passed,
12 failed, 1 skipped. The failures have the same 12 names (`test_diagnosis_hsdag`), and the
skip is `test_t9_metrics_safety_net.py:37`. The 11 extra tests are the 5 ported and the
6 new ones.

**IDE check** (`lint_files`, PyCharm, on the 11 changed files). The only ERRORs are
unresolved `profiling` imports, which come from the IDE's interpreter view of the editable
package and are present in untouched lines. Three warnings introduced by this change were
fixed. Warnings remaining in ported code (`findc.py:196` "`keys` might be referenced before
assignment", type hints) are identical to 317f0dd and were left as ported.

## Deviation from the plan (approved 2026-12-07)
The plan quotes the ported `test_disabled_findc_reproduces_submitted_run` as
12 constraints, 272 queries and 10 band-aid drops. On this branch the pre-port parent gives
**12 / 296 / 13**.
- Bisected: `fa9c990~1` gives 272/10 and `fa9c990` gives 296/13. `317f0dd` and `fd84762`
  give 272/10 under today's environment, so this is code on sosym-r2, not environment drift.
- Cause: `fa9c990` added the repeat-skip to `QueryProvider.generate_from_sat`, which also
  serves oracle mode. Its message claims only that example_only is untouched.
- SoSyM R1 has no oracle-mode runs, so no submitted number moves. The R1 example_first runs
  (2026-08-26/27) already include `fa9c990`, and the gate matches them.
- The test is pinned to the parent's value, with the bisect in its docstring.

## Not done (out of scope)
- Phase 5 runs.
- `apps/sosym_r2/quacq_soundness.py`, the Phase 5 soundness check that replaces the
  unported `test_every_persisted_quacq_theory_is_sound`.
- `conacq/eval/kb_comparator.py` (bf4bde2) and `apps/conmin_r1/*`.

## Unresolved questions
- `fa9c990` also changes the oracle-mode (QuAcq-active) runs on this branch. ConMin is out
  of scope, but any future sosym-side QuAcq-active number will differ from the ConMin
  number for the same KB. Should that be noted wherever QuAcq-active is cited?
