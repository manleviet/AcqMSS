# apps/sosym_r2: candidate feature models for the SoSyM Round-2 evaluation

| Module | Role |
|---|---|
| `candidate_table.py` | One row per `.uvl` file (data/fms, UVLHub, SoftVarE) -> `candidates.csv`, `candidates.md` |
| `model_profile.py` | Profiles one model (run in a subprocess per file, under a timeout) |
| `ctc_forms.py` | Truth-table classification of a CTC; `<=>`/XOR detection; CNF clause estimate |
| `provenance.py` | `collection`, `family`, `origin_kind`, `origin_evidence` |
| `text_bound.py` | Lower bound on \|B\| from the `.uvl` text, for rows flamapy did not finish |
| `shortlist.py` | The probe shortlist rule |
| `ne_probe.py`, `run_probe.py` | GenerateNE cost probe and its projection over 6 strategies x 3 folds |
| `quacq_reproduction_gate.py` | Re-runs 8 Round 1 QuAcq folds (KB1-KB4 x example_only/example_first, each with FindC calls) under the `submitted` variant and compares them exactly with `data/results_sosym_r1/interactive` -> `data/results_sosym_r2/findc_port/gate.json` (`--pass baseline` before the FindC port, `--pass post_port` after) |
| `bias_coverage.py` | Whether a bias covers its target in the sense of QuAcq2's assumption (every target clause except the root is in a bias construct made only of target clauses); the table of the seven KBs |
| `findc_pattern_check.py` | Where a "no" to a FindC query can come from a target clause outside FindC's candidates and leave only wrong ones; the table and the clause pairs of the seven KBs |
| `interactive_units.py` | The cells of the iterative-baseline re-run (KB x strategy x mode x QuAcq variant), their run configs and result files |
| `quacq_sweep.py` | Runs those cells, one fold per process, then scores each KB -> `data/results_sosym_r2/interactive`. Resumes per fold; stops on a flag, on a failure, or when a fold could outlive the machine window |
| `tail_fill.py` | After a sweep that stopped for lack of time: runs example_only folds of KB7, then KB6, in the rest of the window. Discards a fold cut by the deadline; never runs example_first |
| `launch_window.py` | Starts the sweep, then `tail_fill.py`, as one detached process group for a machine window (`office`, `home`), and records the launch in `logs/windows.jsonl` |
| `quacq_soundness.py` | Checks that the target entails every learned constraint and fallback clause of every fold -> `soundness.csv` |
| `quacq_unit_table.py` | One row per fold -> `units.csv`; `window` joined from `logs/windows.jsonl` by fold start time |
| `r1_rescore_check.py` | Checks the Round 1 re-score (`data/results_sosym_r2/r1_rescore`) against the feat/conmin-r1 diagnostics copied to its `expected/` -> `rescore_check.{csv,md}` |

## Columns of `candidates.csv`

| Column | Meaning |
|---|---|
| `role` | `evaluated` (the paper's five), `reference` (ea2468, linux-2.6.33.3), `candidate`; `*_copy` / `candidate_duplicate` when the structural profile equals an earlier row's (`same_profile_as`) |
| `collection` | `data/fms`, `UVLHub` (bulk download 2025-03-23), `SoftVarE` (feature-model benchmark zip) |
| `family` | SoftVarE: `<domain>/<system>`, so version series and re-extractions of one system share it; UVLHub: the uploaded dataset; data/fms: the model |
| `origin_kind` | `real-world` where a source states it; `generated` for families a tool builds from other data (security/CVE: AMADEUS, from vulnerability records), not eligible for the study; else `unknown` |
| `origin_evidence` | The SoftVarE `statistics/Overview.csv` row (origin paper, keywords, publication, source), prefixed by the reason for `generated`; UVLHub rows have none |
| `n_features`, `c_tau`, `bias_size` | #features, \|C_tau\| (one per relationship, a group counting once, plus one per CTC), \|B\| from the paper's generator (`bias_source = generator`) or its closed form 2(h_bin + h_grp) + 3 C(k,2) above 20,000 (`closed_form`) |
| `k`, `n_ctc_features` | Features paired by the cross-tree candidates; features occurring in a CTC |
| `k_text`, `bias_size_lower_bound` | Only for rows not measured: distinct declared features in the constraints section, counted on the text, and 3 C(k_text, 2) <= \|B\|. `k_text` equals flamapy's `n_ctc_features` on all 3,805 measured rows |
| `ctc_requires`, `ctc_excludes`, `ctc_other` | CTC forms, decided by truth table over the CTC's own features |
| `outside_bias`, `outside_bias_share` | Target constraints with no single equivalent candidate in B (CTCs of form `other`, and relationships the generator has no operator for), and their share of \|C_tau\| |
| `outside_bias_conj` | Of those, the ones not even equivalent to a conjunction of candidates |
| `ctc_cnf_clauses_est`, `ctc_equiv_xor`, `exclusion` | See below |
| `satisfiable` | flamapy's answer; empty when SAT was not run (DNF blowup) |
| `error` | Load/SAT error, or `not measured (timeout N s, run under parallel load)` |

## Exclusion rules

A model with a non-empty `exclusion` cannot be run through the ConGen pipeline as it
stands. Both rules come from how flamapy 2.6.0.dev4 turns a CTC into clauses
(`ast.get_clauses()`), which the ConGen oracle (`FmToDiagPysat` in `../explanation`)
uses; both fixes are deferred to the flamapy 2.9 port.

- **DNF blowup**: the CTCs' distributive CNF needs more than 100,000 clauses
  (`ctc_cnf_clauses_est`, counted without building it: AND adds, OR multiplies).
- **`<=>`/XOR mis-encoding**: some CTC has `<=>` or XOR anywhere in its AST
  (`ctc_equiv_xor` counts such CTCs); flamapy encodes `P <=> Q` as `P => Q` and
  `P XOR Q` as `Q`.

## Commands

```bash
PYTHONPATH=. python -m apps.sosym_r2.candidate_table data/fms <uvlhub-dir> <softvare-extract-dir> \
    --out data/results_sosym_r2/candidates --check-evaluated
PYTHONPATH=. python -m apps.sosym_r2.shortlist data/results_sosym_r2/candidates/candidates.csv --size 7
PYTHONPATH=. python -m apps.sosym_r2.run_probe data/results_sosym_r2/candidates/candidates.csv \
    --uvlhub-root ../llm-ao --softvare-root <softvare-extract-dir> --cap 1800 \
    --target database/berkeleydb:Hierons2020 [--target <family>:<model> ...]   # -> data/results_sosym_r2/probe/

# Round 1 re-score: score copies (never data/results_sosym_r1), rebuild tables, check
D=data/results_sosym_r2/r1_rescore
python tools/sosym_r1/make_score_configs.py --cv-dir $D --out $D/configs/
PYTHONPATH=. python -m apps.run_compare $D/configs/score_congen.toml
PYTHONPATH=. python -m apps.run_compare $D/configs/score_interactive.toml
PYTHONPATH=. python apps/sosym_r1/make_paper_tables.py --tree $D       # -> $D/tables/paper
PYTHONPATH=. python apps/sosym_r1/significance_tests.py --tree $D > $D/tables/significance.txt
PYTHONPATH=. python apps/sosym_r1/check_paper_tables.py --tree $D
PYTHONPATH=. python -m apps.sosym_r2.r1_rescore_check
```

The probe's per-strategy |E-| comes from the sampling rules, not from generated sets:
rs_* exactly (max(1, total // 10)); 2cov as twice the minimum pairwise covering array,
all rows negative; rs_m from that; ff as ceil(log2 2n) + 1. Each is >= the committed
count on the five evaluated models (tested).

## QuAcq oracle mode differs from ConMin's for the same KB

On this branch, oracle-mode QuAcq (QuAcq-active, `mode='automated'`) does not reproduce
the ConMin results on `feat/conmin-r1` for the same KB, bias and budget, even with every
variant switch off (`submitted`). The cause is fa9c990: `QueryProvider.generate_from_sat`
skips a candidate whose SAT query was already proposed. That provider also serves oracle
mode, while its commit message only states that example_only is untouched; conmin-r1 does
not contain the commit. On REAL-FM-7 (glucose4, incremental, `max_queries` 5,000):

| Commit | Constraints | Queries | Band-aid drops |
|---|---|---|---|
| fd84762, 317f0dd (conmin-r1), fa9c990~1 | 12 | 272 | 10 |
| fa9c990 and later on this branch | 12 | 296 | 13 |

No SoSyM Round 1 number is affected: Round 1 has no oracle-mode runs, and its
example_first runs (2026-08-26/27) already include fa9c990. Any oracle-mode QuAcq number
produced here must not be compared with, or substituted for, the ConMin one for the same
KB. `tests/test_quacq_faithful_findc.py::test_disabled_findc_reproduces_submitted_run`
pins this branch's value.
