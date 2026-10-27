# Corrected QuAcq baselines — v2

Revision data. Numbers go to the revision; only qualitative statements to the rebuttal. Nothing
in `data/results_conmin/`, the submitted tables, Overleaf or the rebuttal note is changed.
Provenance: `PROVENANCE.md` § "Corrected QuAcq baselines v2". v1 (faithful FindC only):
`quacq_fixed_v1.md`, `quacq_fixed_v1/`.

## What changed and why

1. **Faithful FindC (v1).** The submitted FindC tested one direction per candidate pair, so tied
   candidates were untested rather than indistinguishable; it declined and relied on a liveness
   band-aid. A first-survivor pick on that narrowing learns over-strong constraints (KB₁: 27 of 80
   solutions; the `pick-any (rejected)` row). v1 discriminates in both directions with partial
   queries on Y and picks only among truly indistinguishable candidates.
2. **The band-aid destroyed target constructs.** On fqa v1, every "no candidate" exit started as a
   class-A case — FindScope localises a child → parent clause, the target construct is a group
   construct over more variables, so FindC's scope match cannot propose it — and the band-aid then
   dropped the constraint under test, often the target group itself (c41, c3, c4) or an unrelated
   target (c126). Each loss made later clauses unrepresentable: 191 drops, 57 targets lost.
3. **v2** removes the band-aid (all modes), proposes construct-aware candidates (constructs whose
   scope contains Y and that e[Y] alone rejects), and on a genuine collapse (Δ = ∅) keeps the
   state — QuAcq stops there: row `stop at first collapse`, QuAcq verbatim — then continues with
   the negative query's ¬e⁻ as a fallback clause (row `with fallback`; fallbacks are excluded from
   the description, clause and semantic tiers and included in accuracy, exact_equiv and the
   solution-set counts, as ConMin's). Construct-aware candidates and the fallback adapt QuAcq to a
   multi-clause construct bias; they are not QuAcq verbatim.

## Gates and invariants

Switches off: REAL-FM-7 rs_1n fold 0 reproduces the submitted QuAcq-ex (0 constraints / 7
queries) and QuAcq-active (12 / 272 / no_query) — PASS (`quacq_fixed/gate.json`). Suite: on KB₁
and fqa (bias contains every target construct) 0 collapses, 0 band-aid drops, 0 target constructs
dropped, every negative main query adds exactly one constraint. On REAL-FM-4 (1 target construct
missing from the bias) and busybox (9 missing) every collapse must violate a target clause no
original construct contains — checked per run below ("collapses with no uncovered target clause").

## Notes on reading the tables

- **Semantic recall floor.** With the root axiom as premise the empty theory already entails the
  root unit and every child → root clause, so semantic R is never 0 (KB₁ 6/22, busybox 445/994).
  It is not subtracted; the `∅ + root (ref.)` row in each table is that floor.
- **Description tier ceiling.** Target cross-tree constraints written `A | !B` keep a raw flamapy
  string as description and never match the bias's `X requires Y`: fqa 8/102, arcade-game 3/70,
  REAL-FM-4 1/219, busybox 53/905 → description recall is capped at .922 / .957 / .995 / .941 for
  every condition (fqa A's .92 is exactly this ceiling), and the learned counterparts count as
  description FPs. Scoring unchanged.
- QuAcq-active is learned once per KB, unshuffled, at the committed budget, alone on the machine
  (wall-clock bound); its fold SDs are test-fold SDs of one theory. Table-5 view: no 2-COV, fold
  means, non-converged † (make_tables convention).

<!-- BEGIN NO-CANDIDATE -->
## FindC "no candidate" exits — classification (diagnostic)

Re-run of QuAcq-active with faithful FindC on the query rail only (identical trajectory to the reported run, checked); Cτ used for diagnosis only. `python -m apps.conmin_r1.findc_no_candidate_diagnosis`.

| KB | exits (= band-aid) | A | B | C | D | flags A / B / C | queries | stop |
|---|---|---|---|---|---|---|---|---|
| REAL-FM-7 | 0 (0) | 0 | 0 | 0 | 0 | 0 / 0 / 0 | 133 | no_query |
| fqa | 0 (0) | 0 | 0 | 0 | 0 | 0 / 0 / 0 | 2338 | no_query |
| arcade-game | 0 (0) | 0 | 0 | 0 | 0 | 0 / 0 / 0 | 1195 | no_query |

Classes (first match): **A** construct-granularity gap (e[Y] rejects a construct with scope ⊋ Y); **B** multi-violation mislocalisation (|V| ≥ 2, no violated clause has scope Y); **C** bias coverage gap (Y within the scope of exactly one violated clause); **D** other. Flags count every class an exit satisfies.

<!-- END NO-CANDIDATE -->

<!-- BEGIN GENERATED -->
_Generated 2026-10-27 14:24 by `python -m apps.conmin_r1.quacq_fixed_report` from the finished jobs._

Jobs finished: 75 / 95.

### Verdict (draft, qualitative)

Draft: the corrected (v2) QuAcq-active baseline converges on KB₁, KB₂, KB₃ and learns a theory equivalent to the target on KB₁, KB₂, KB₃; on semantic F1 (root as premise, Table-5 folds) it leads ConMin on KB₁, KB₂, KB₃, matches it on none and trails it on none — always with an oracle budget ConMin does not use.

### KB₁ REAL-FM-7

| variant | n | |KB| | desc F1 | clause F1 | sem P_std | sem P_code | sem R | sem F1_std | exact_equiv | accuracy | sol P | sol R | queries | time s | collapses | fallbacks |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| QuAcq submitted | 15/15 | 0.1 | 0.019 | 0.012 | 1.000 | 1.000 | 0.279 | 0.064 | 0.00 | 0.927 ± 0.104 | 0.010 | 1.000 | 19 | 0.1 | — | — |
| QuAcq v1 faithful FindC | 15/15 | 0.9 | 0.076 | 0.106 | 1.000 | 1.000 | 0.355 | 0.435 | 0.00 | 0.940 ± 0.106 | 0.017 | 1.000 | 18 | 0.1 | 0.0 | 0.0 |
| QuAcq v2 stop at first collapse | 15/15 | 0.9 | 0.076 | 0.106 | 1.000 | 1.000 | 0.355 | 0.435 | 0.00 | 0.940 ± 0.106 | 0.017 | 1.000 | 19 | 0.1 | 0.0 | 0.0 |
| QuAcq v2 with fallback | 15/15 | 0.9 | 0.076 | 0.106 | 1.000 | 1.000 | 0.355 | 0.435 | 0.00 | 0.940 ± 0.106 | 0.017 | 1.000 | 19 | 0.1 | 0.0 | 0.0 |
| QuAcq-active submitted | 15/15 | 12.0 | 0.240 | 0.842 | 1.000 | 1.000 | 1.000 | 1.000 | 1.00 | 1.000 | 1.000 | 1.000 | 272 | 1.9 | — | — |
| QuAcq-active pick-any (rejected) | 15/15 | 9.0 | 0.545 | 0.810 | 0.850 | 0.880 | 1.000 | 0.919 | 0.00 | 0.582 ± 0.290 | 1.000 | 0.338 | 136 | 0.9 | — | — |
| QuAcq-active v1 faithful FindC | 15/15 | 9.0 | 0.818 | 0.872 | 1.000 | 1.000 | 1.000 | 1.000 | 1.00 | 1.000 | 1.000 | 1.000 | 141 | 0.9 | 0.0 | 0.0 |
| QuAcq-active v2 stop at first collapse | 15/15 | 9.0 | 0.818 | 0.872 | 1.000 | 1.000 | 1.000 | 1.000 | 1.00 | 1.000 | 1.000 | 1.000 | 133 | 1.0 | 0.0 | 0.0 |
| QuAcq-active v2 with fallback | 15/15 | 9.0 | 0.818 | 0.872 | 1.000 | 1.000 | 1.000 | 1.000 | 1.00 | 1.000 | 1.000 | 1.000 | 133 | 1.0 | 0.0 | 0.0 |
| ConMin k=1 (ref.) | 15/15 | 14.9 | 0.682 | 0.783 | 0.779 | 0.814 | 0.961 | 0.858 | 0.07 | 0.523 ± 0.265 | 0.780 | 0.372 | 0 | 1.2 | — | — |
| ∅ + root (ref.) | 15/15 | 0.0 | 0.000 | 0.000 | — | 1.000 | 0.273 | 0.000 | 0.00 | 0.927 ± 0.104 | 0.010 | 1.000 | 0 | 0.0 | — | — |

- v1 QuAcq-ex (18 runs): converged 18/18 (pool_exhausted 18); mean queries at convergence 20; pick-any 10; band-aid drops 0; target constraints dropped 0; FindC no-candidate exits 0, with a proper-superset rejector 0
- v1 QuAcq-active (1 run): converged 1/1 (no_query 1); mean queries at convergence 141; pick-any 3; band-aid drops 0; target constraints dropped 0; FindC no-candidate exits 0, with a proper-superset rejector 0; stop no_query (submitted: no_query)
- v2 QuAcq-ex (18 runs): converged 18/18 (pool_exhausted 18); mean queries at convergence 21; pick-any 10; band-aid drops 0; target constraints dropped 0; FindC no-candidate exits 0, with a proper-superset rejector 0; collapses 0, fallbacks 0, first collapse at —; target constructs dropped 0; collapses with no uncovered target clause (bugs) 0/0
- v2 QuAcq-active (1 run): converged 1/1 (no_query 1); mean queries at convergence 133; pick-any 5; band-aid drops 0; target constraints dropped 0; FindC no-candidate exits 0, with a proper-superset rejector 0; stop no_query (submitted: no_query); collapses 0, fallbacks 0, first collapse at —; target constructs dropped 0; collapses with no uncovered target clause (bugs) 0/0

### KB₂ fqa

| variant | n | |KB| | desc F1 | clause F1 | sem P_std | sem P_code | sem R | sem F1_std | exact_equiv | accuracy | sol P | sol R | queries | time s | collapses | fallbacks |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| QuAcq submitted | 15/15 | 2.3 | 0.038 | 0.021 | 1.000 | 1.000 | 0.028 | 0.048 | 0.00 | 0.987 ± 0.018 | 0.000 | 1.000 | 69 | 6.5 | — | — |
| QuAcq v1 faithful FindC | 15/15 | 2.5 | 0.043 | 0.023 | 1.000 | 1.000 | 0.029 | 0.050 | 0.00 | 0.994 ± 0.014 | 0.000 | 1.000 | 64 | 6.3 | 0.0 | 0.0 |
| QuAcq v2 stop at first collapse | 15/15 | 2.7 | 0.047 | 0.039 | 1.000 | 1.000 | 0.038 | 0.065 | 0.00 | 0.995 ± 0.012 | 0.000 | 1.000 | 65 | 6.6 | 0.0 | 0.0 |
| QuAcq v2 with fallback | 15/15 | 2.7 | 0.047 | 0.039 | 1.000 | 1.000 | 0.038 | 0.065 | 0.00 | 0.995 ± 0.012 | 0.000 | 1.000 | 65 | 6.6 | 0.0 | 0.0 |
| QuAcq-active submitted | 15/15 | 6.0† | 0.056† | 0.062† | 1.000† | 1.000† | 0.035† | 0.068† | 0.00† | 0.981 ± 0.016† | 0.000† | 1.000† | 5,000† | 245.1† | — | — |
| QuAcq-active v1 faithful FindC | 15/15 | 60.0† | 0.667† | 0.618† | 1.000† | 1.000† | 0.450† | 0.621† | 0.00† | 1.000† | 0.000† | 1.000† | 5,000† | 305.9† | 0.0† | 0.0† |
| QuAcq-active v2 stop at first collapse | 15/15 | 102.0 | 0.922 | 0.999 | 1.000 | 1.000 | 1.000 | 1.000 | 1.00 | 1.000 | 1.000 | 1.000 | 2,338 | 144.0 | 0.0 | 0.0 |
| QuAcq-active v2 with fallback | 15/15 | 102.0 | 0.922 | 0.999 | 1.000 | 1.000 | 1.000 | 1.000 | 1.00 | 1.000 | 1.000 | 1.000 | 2,338 | 144.0 | 0.0 | 0.0 |
| ConMin k=1 (ref.) | 15/15 | 108.5 | 0.696 | 0.781 | 0.894 | 0.895 | 0.751 | 0.783 | 0.00 | 0.836 ± 0.165 | 0.243 | 0.009 | 0 | 28.1 | — | — |
| ∅ + root (ref.) | 15/15 | 0.0 | 0.000 | 0.000 | — | 1.000 | 0.018 | 0.000 | 0.00 | 0.953 ± 0.030 | 0.000 | 1.000 | 0 | 0.0 | — | — |

- v1 QuAcq-ex (18 runs): converged 18/18 (pool_exhausted 18); mean queries at convergence 57; pick-any 0; band-aid drops 0; target constraints dropped 0; FindC no-candidate exits 5, with a proper-superset rejector 5 (operators: alternative 5)
- v1 QuAcq-active (1 run): converged 0/1 (max_queries 1); mean queries at convergence —; pick-any 0; band-aid drops 191; target constraints dropped 57; FindC no-candidate exits 191, with a proper-superset rejector 16 (operators: or 16, alternative 9); stop max_queries (submitted: max_queries)
- v2 QuAcq-ex (18 runs): converged 18/18 (pool_exhausted 18); mean queries at convergence 58; pick-any 0; band-aid drops 0; target constraints dropped 0; FindC no-candidate exits 0, with a proper-superset rejector 0; collapses 0, fallbacks 0, first collapse at —; target constructs dropped 0; collapses with no uncovered target clause (bugs) 0/0
- v2 QuAcq-active (1 run): converged 1/1 (no_query 1); mean queries at convergence 2,338; pick-any 0; band-aid drops 0; target constraints dropped 0; FindC no-candidate exits 0, with a proper-superset rejector 0; stop no_query (submitted: max_queries); collapses 0, fallbacks 0, first collapse at —; target constructs dropped 0; collapses with no uncovered target clause (bugs) 0/0

### KB₃ arcade-game

| variant | n | |KB| | desc F1 | clause F1 | sem P_std | sem P_code | sem R | sem F1_std | exact_equiv | accuracy | sol P | sol R | queries | time s | collapses | fallbacks |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| QuAcq submitted | 15/15 | 1.3 | 0.037 | 0.022 | 1.000 | 1.000 | 0.038 | 0.070 | 0.00 | 0.974 ± 0.046 | 0.000 | 1.000 | 59 | 8.9 | — | — |
| QuAcq v1 faithful FindC | 15/15 | 1.3 | 0.037 | 0.022 | 1.000 | 1.000 | 0.038 | 0.070 | 0.00 | 0.974 ± 0.046 | 0.000 | 1.000 | 59 | 9.3 | 0.0 | 0.0 |
| QuAcq v2 stop at first collapse | 15/15 | 1.7 | 0.048 | 0.048 | 1.000 | 1.000 | 0.052 | 0.095 | 0.00 | 0.978 ± 0.044 | 0.000 | 1.000 | 56 | 9.6 | 0.0 | 0.0 |
| QuAcq v2 with fallback | 15/15 | 1.7 | 0.048 | 0.048 | 1.000 | 1.000 | 0.052 | 0.095 | 0.00 | 0.978 ± 0.044 | 0.000 | 1.000 | 56 | 9.6 | 0.0 | 0.0 |
| QuAcq-active submitted | 15/15 | 27.0† | 0.495† | 0.452† | 1.000† | 1.000† | 0.415† | 0.587† | 0.00† | 1.000† | 0.000† | 1.000† | 5,000† | 5,213.4† | — | — |
| QuAcq-active v1 faithful FindC | 15/15 | 40.0† | 0.655† | 0.785† | 1.000† | 1.000† | 0.692† | 0.818† | 0.00† | 1.000† | 0.001† | 1.000† | 5,000† | 1,929.0† | 0.0† | 0.0† |
| QuAcq-active v2 stop at first collapse | 15/15 | 64.0 | 0.910 | 0.964 | 1.000 | 1.000 | 1.000 | 1.000 | 1.00 | 1.000 | 1.000 | 1.000 | 1,195 | 362.5 | 0.0 | 0.0 |
| QuAcq-active v2 with fallback | 15/15 | 64.0 | 0.910 | 0.964 | 1.000 | 1.000 | 1.000 | 1.000 | 1.00 | 1.000 | 1.000 | 1.000 | 1,195 | 362.5 | 0.0 | 0.0 |
| ConMin k=1 (ref.) | 15/15 | 162.0 | 0.405 | 0.554 | 0.520 | 0.557 | 0.865 | 0.623 | 0.00 | 0.519 ± 0.160 | 0.507 | 0.000 | 0 | 168.9 | — | — |
| ∅ + root (ref.) | 15/15 | 0.0 | 0.000 | 0.000 | — | 1.000 | 0.023 | 0.000 | 0.00 | 0.940 ± 0.057 | 0.000 | 1.000 | 0 | 0.0 | — | — |

- v1 QuAcq-ex (18 runs): converged 18/18 (pool_exhausted 18); mean queries at convergence 55; pick-any 0; band-aid drops 0; target constraints dropped 0; FindC no-candidate exits 10, with a proper-superset rejector 10 (operators: or 10, alternative 5)
- v1 QuAcq-active (1 run): converged 0/1 (max_queries 1); mean queries at convergence —; pick-any 0; band-aid drops 257; target constraints dropped 29; FindC no-candidate exits 257, with a proper-superset rejector 20 (operators: or 20, alternative 19); stop max_queries (submitted: max_queries)
- v2 QuAcq-ex (18 runs): converged 18/18 (pool_exhausted 18); mean queries at convergence 52; pick-any 0; band-aid drops 0; target constraints dropped 0; FindC no-candidate exits 0, with a proper-superset rejector 0; collapses 0, fallbacks 0, first collapse at —; target constructs dropped 0; collapses with no uncovered target clause (bugs) 0/0
- v2 QuAcq-active (1 run): converged 1/1 (no_query 1); mean queries at convergence 1,195; pick-any 0; band-aid drops 0; target constraints dropped 0; FindC no-candidate exits 0, with a proper-superset rejector 0; stop no_query (submitted: max_queries); collapses 0, fallbacks 0, first collapse at —; target constructs dropped 0; collapses with no uncovered target clause (bugs) 0/0

### KB₄ REAL-FM-4

| variant | n | |KB| | desc F1 | clause F1 | sem P_std | sem P_code | sem R | sem F1_std | exact_equiv | accuracy | sol P | sol R | queries | time s | collapses | fallbacks |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| QuAcq submitted | 15/15 | 2.6 | 0.023 | 0.020 | 1.000 | 1.000 | 0.017 | 0.032 | 0.00 | 0.978 ± 0.039 | 0.000 | 1.000 | 117 | 103.6 | — | — |
| QuAcq v1 faithful FindC | 15/15 | 3.1 | 0.028 | 0.025 | 1.000 | 1.000 | 0.019 | 0.037 | 0.00 | 0.981 ± 0.038 | 0.000 | 1.000 | 104 | 134.4 | 0.0 | 0.0 |
| QuAcq v2 stop at first collapse | 15/15 | 3.1 | 0.028 | 0.025 | 1.000 | 1.000 | 0.020 | 0.037 | 0.00 | 0.981 ± 0.038 | 0.000 | 1.000 | 105 | 140.9 | 0.0 | 0.0 |
| QuAcq v2 with fallback | 15/15 | 3.1 | 0.028 | 0.025 | 1.000 | 1.000 | 0.020 | 0.037 | 0.00 | 0.981 ± 0.038 | 0.000 | 1.000 | 105 | 140.9 | 0.0 | 0.0 |
| QuAcq-active submitted | 15/15 | 26.0† | 0.180† | 0.183† | 1.000† | 1.000† | 0.131† | 0.231† | 0.00† | 1.000† | 0.000† | 1.000† | 5,000† | 15,490.7† | — | — |
| QuAcq-active v1 faithful FindC | pending | | | | | | | | | | | | | | | |
| QuAcq-active v2 stop at first collapse | pending | | | | | | | | | | | | | | | |
| QuAcq-active v2 with fallback | pending | | | | | | | | | | | | | | | |
| ConMin k=1 (ref.) | 15/15 | 223.4 | 0.674 | 0.750 | 0.783 | 0.798 | 0.838 | 0.795 | 0.00 | 0.827 ± 0.116 | 0.163 | 0.000 | 0 | 4,729.8 | — | — |
| ∅ + root (ref.) | 15/15 | 0.0 | 0.000 | 0.000 | — | 1.000 | 0.007 | 0.000 | 0.00 | 0.948 ± 0.032 | 0.000 | 1.000 | 0 | 0.0 | — | — |

- v1 QuAcq-ex (18 runs): converged 18/18 (pool_exhausted 18); mean queries at convergence 90; pick-any 0; band-aid drops 0; target constraints dropped 0; FindC no-candidate exits 1, with a proper-superset rejector 1 (operators: alternative 1, or 1)
- v1 QuAcq-active: pending
- v2 QuAcq-ex (18 runs): converged 18/18 (pool_exhausted 18); mean queries at convergence 91; pick-any 0; band-aid drops 0; target constraints dropped 0; FindC no-candidate exits 0, with a proper-superset rejector 0; collapses 0, fallbacks 0, first collapse at —; target constructs dropped 0; collapses with no uncovered target clause (bugs) 0/0
- v2 QuAcq-active: pending

### KB₅ busybox

| variant | n | |KB| | desc F1 | clause F1 | sem P_std | sem P_code | sem R | sem F1_std | exact_equiv | accuracy | sol P | sol R | queries | time s | collapses | fallbacks |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| QuAcq submitted (committed CSV, sem bg = ∅) | 6/15 | 5.0 | 0.011 | 0.010 | — | — | — | — | 0.00 | 0.987 ± 0.010 | — | — | 296 | 3,568.4 | — | — |
| QuAcq v1 faithful FindC | 6/15 | 5.2 | 0.011 | 0.010 | 1.000 | 1.000 | 0.453 | 0.623 | 0.00 | 0.987 ± 0.010 | — | — | 282 | 6,622.0 | 0.0 | 0.0 |
| QuAcq v2 stop at first collapse | pending | | | | | | | | | | | | | | | |
| QuAcq v2 with fallback | pending | | | | | | | | | | | | | | | |
| QuAcq-active submitted (committed CSV, sem bg = ∅) | 6/15 | 11.0† | 0.022† | 0.038† | — | — | — | — | 0.00† | 1.000† | — | — | 1,901† | 36,754.4† | — | — |
| QuAcq-active v1 faithful FindC | pending | | | | | | | | | | | | | | | |
| QuAcq-active v2 stop at first collapse | pending | | | | | | | | | | | | | | | |
| QuAcq-active v2 with fallback | pending | | | | | | | | | | | | | | | |
| ConMin k=1 (ref.) (committed CSV, sem bg = ∅) | 6/15 | 949.2 | 0.760 | 0.810 | — | — | — | — | 0.00 | 0.814 ± 0.063 | — | — | 0 | 59,905.0 | — | — |
| ∅ + root (ref.) | 15/15 | 0.0 | 0.000 | 0.000 | — | 1.000 | 0.448 | 0.000 | 0.00 | 0.959 ± 0.031 | — | — | 0 | 0.0 | — | — |

- v1 QuAcq-ex (9 runs): converged 9/9 (pool_exhausted 9); mean queries at convergence 200; pick-any 0; band-aid drops 0; target constraints dropped 0; FindC no-candidate exits 13, with a proper-superset rejector 13 (operators: alternative 13, or 7)
- v1 QuAcq-active: pending
- v2 QuAcq-ex: pending
- v2 QuAcq-active: pending

<!-- END GENERATED -->
