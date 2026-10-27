# Corrected QuAcq baselines — faithful FindC (eSpW W5)

Revision data. Numbers here go to the revision; only qualitative statements go to the rebuttal.
Nothing in `data/results_conmin/`, the submitted tables, Overleaf or the rebuttal note is
changed. Provenance: `PROVENANCE.md` § "Corrected QuAcq baselines — faithful FindC".

## What changed and why

QuAcq's FindC (Bessiere et al., IJCAI 2013, Alg. 3) narrows the candidate constraints Δ of a
scope Y with examples e′ ∈ sol(L[Y]) that some but not all of Δ reject, and returns any c ∈ Δ
once no such e′ exists: candidates that no solution of L[Y] can tell apart are equivalent given
L. The submitted code only ever asked for e′ ⊨ c_i, e′ ⊭ c_j with i < j in bias order. When
c_i ⊨ c_j — an alternative group listed before the or-group of the same parent, an equivalence
before its implication — that direction is UNSAT, and the direction that would refute c_i was
never tried. The surviving candidates were therefore *untested*, not indistinguishable. This
one-directional narrowing explains the submitted code's decline (FindC returned nothing,
`quacq_findc_unconfirmed`) and its reliance on the liveness band-aid, which drops the tested
constraint unlearned.

It also explains why the simple fix first specified — return the first survivor in bias order —
was rejected: on KB₁ it learns 9 constraints whose theory has 27 of the target's 80 solutions
(exact_equiv 0, solution-set recall 0.34, mean accuracy 0.65 over all 18 folds, 0.58 over the
15 Table-5 folds). It picks the
alternative group c15 and the equivalences c9, c21 where the target has the or-group c16 and the
implications c165, c291. That variant is kept as the `pick-any` row of KB₁.

The correction (`conacq/algorithms/quacq/findc.py` only; oracle, FindScope, generator and
ConMin untouched): both directions per pair; e′ projected on Y and asked as a partial query
(negative iff a target constraint with scope ⊆ Y is violated); a positive answer removes the
candidates rejecting e′, a negative one keeps only those (Δ ∩ κ_Δ(e′)); only when no pair can
be separated is a candidate picked (`quacq_findc_pick_any`). QuAcq-ex gets the same FindC, so
example-only mode now also has the discriminating generator (its queries are partial queries on
a scope, like FindScope's). The band-aid path is kept and counted; it is no longer reached
through FindC ties, only through FindC's "no candidate with this scope" exit, i.e. a FindScope
localisation. That exit is diagnosed below (logging only); fixing FindScope is for the revision.

## Gate

With the change off, REAL-FM-7 rs_1n fold 0 reproduces the submitted runs exactly: QuAcq-ex 0
constraints / 7 queries / pool_exhausted; QuAcq-active the persisted 12 constraint names / 272
queries / no_query / 10 band-aid drops / 10 declines (`quacq_fixed/gate.json`, **PASS**,
2026-10-27). With it on: QuAcq-active 9 constraints / 141 queries / no_query / 3 pick-any / 0
band-aid, equivalent to the target (80 = 80 models; also asserted in
`tests/test_quacq_faithful_findc.py`).

## Design

QuAcq-ex: per fold (pool = training fold, `shuffle_seed = fold`), 18 folds incl. 2-COV, all KBs.
QuAcq-active: learned **once per KB, unshuffled**, exactly as submitted (fold-independent), at
the committed budget (5,000 queries; 400 / 400 / 7,200 / 20,000 / 36,000 s), scored on each
test fold; its fold SDs are test-fold SDs of one theory. Scoring: the r1 path (all tiers,
semantic with root as premise, P_std and P_code, exact_equiv, accuracy, exact solution-set P/R;
busybox without model counts). Submitted rows are the persisted submitted theories re-scored
on the same path (busybox: committed CSV only). Table-5 view excludes 2-COV; fold means follow
make_tables (non-converged folds excluded unless all are, then †). `ConMin k=1` is C∪S raw
k = 1 from the persisted records, for reference.

Semantic recall floor: with the root axiom as premise the empty theory already entails the root
unit and every child → root clause, so semantic R is never 0 (e.g. KB₁ 6/22, busybox 445/994).
It is **not** subtracted; the row `∅ + root (ref.)` in each table is that floor — read a
condition's semantic R (and F1) against it.

<!-- BEGIN NO-CANDIDATE -->
## FindC "no candidate" exits — classification (diagnostic)

Re-run of QuAcq-active with faithful FindC on the query rail only (identical trajectory to the reported run, checked); Cτ used for diagnosis only. `python -m apps.conmin_r1.findc_no_candidate_diagnosis`.

| KB | exits (= band-aid) | A | B | C | D | flags A / B / C | queries | stop |
|---|---|---|---|---|---|---|---|---|
| REAL-FM-7 | 0 (0) | 0 | 0 | 0 | 0 | 0 / 0 / 0 | 141 | no_query |
| fqa | 191 (191) | 16 | 0 | 175 | 0 | 16 / 0 / 191 | 5000 | max_queries |

Classes (first match): **A** construct-granularity gap (e[Y] rejects a construct with scope ⊋ Y); **B** multi-violation mislocalisation (|V| ≥ 2, no violated clause has scope Y); **C** bias coverage gap (Y within the scope of exactly one violated clause); **D** other. Flags count every class an exit satisfies.

- fqa, class A:
  - Y = {Integrity, Security}; e violates 3 target clause(s): ¬Integrity ∨ Security; ¬Usability ∨ Logging ∨ ContextualHelp ∨ ExecutionControl ∨ Internationalization ∨ Feedback; ¬ContextAwareness ∨ LocationAware ∨ TimeAware ∨ DeviceAware ∨ UserAware ∨ EnvironmentAware; e[Y] alone violates ¬Integrity ∨ Security; superset constructs e[Y] rejects: c3 alternative (Security --alternative--> ['Encryption', 'Authentication', 'Hashing', 'Confidentiality', 'Privacy', 'Integrity', 'Non_Repudiation']), c4 or (Security --or--> ['Encryption', 'Authentication', 'Hashing', 'Confidentiality', 'Privacy', 'Integrity', 'Non_Repudiation'])
  - Y = {Non_Repudiation, Security}; e violates 1 target clause(s): ¬Non_Repudiation ∨ Security; e[Y] alone violates ¬Non_Repudiation ∨ Security; superset constructs e[Y] rejects: c4 or (Security --or--> ['Encryption', 'Authentication', 'Hashing', 'Confidentiality', 'Privacy', 'Integrity', 'Non_Repudiation'])
  - Y = {EncryptionAlgorithms, Symmetric}; e violates 1 target clause(s): ¬Symmetric ∨ EncryptionAlgorithms; e[Y] alone violates ¬Symmetric ∨ EncryptionAlgorithms; superset constructs e[Y] rejects: c7 alternative (EncryptionAlgorithms --alternative--> ['Asymmetric', 'Symmetric']), c8 or (EncryptionAlgorithms --or--> ['Asymmetric', 'Symmetric'])
- fqa, class C:
  - Y = {Authentication, Security}; e violates 7 target clause(s): ¬Authentication ∨ Security; ¬Symmetric ∨ EncryptionAlgorithms; ¬AuthenticationImplementations ∨ JAAS ∨ SpringSecurity …; e[Y] alone violates ¬Authentication ∨ Security; superset constructs e[Y] rejects: —
  - Y = {Authentication, Security}; e violates 3 target clause(s): ¬Authentication ∨ Security; ¬Symmetric ∨ EncryptionAlgorithms; ¬AuthenticationImplementations ∨ JAAS ∨ SpringSecurity; e[Y] alone violates ¬Authentication ∨ Security; superset constructs e[Y] rejects: —
  - Y = {AuthenticationMechanism, MatrixCode}; e violates 4 target clause(s): ¬Symmetric ∨ EncryptionAlgorithms; ¬SpringSecurity ∨ AuthenticationImplementations; ¬MatrixCode ∨ AuthenticationMechanism …; e[Y] alone violates ¬MatrixCode ∨ AuthenticationMechanism; superset constructs e[Y] rejects: —
<!-- END NO-CANDIDATE -->

**Reading (2026-10-27).** The multi-violation hypothesis is not supported: class B is 0 of 191
fqa exits. FindScope localises the violated target clause correctly in every exit: Y always lies
within the scope of exactly one violated clause (flag C on all 191), usually a child → parent
clause.
- **A (16):** a remaining group construct (alternative/or) with scope ⊋ Y rejects e[Y]. FindC's
  exact-or-subset scope match cannot propose it — the case v2 (construct-aware candidates) targets.
- **C (175):** no construct of scope Y exists in the fqa bias, and the group constructs that
  contain the clause have already been refuted. Δ = ∅ is a genuine QuAcq collapse: the violated
  constraint is not in the bias. Only 4 distinct scopes: {Feedback, Alerts} 112×,
  {AuthenticationMechanism, MatrixCode} 59×, {Security, Authentication} 2×, one other 2×. The
  same collapse recurs because the band-aid drops the *tested* bias constraint, which is
  unrelated to Y, and moves on; that is where the 57 dropped target constraints come from.
- **QuAcq on a collapse returns "collapse" and stops.** The band-aid's continue-and-drop is the
  remaining deviation from QuAcq, and on fqa it is the dominant one.

<!-- BEGIN GENERATED -->
_Generated 2026-10-27 11:04 by `python -m apps.conmin_r1.quacq_fixed_report` from the finished jobs._

Jobs finished: 84 / 95.

### Verdict (draft, qualitative)

Draft: the corrected (faithful-FindC) QuAcq-active baseline converges on KB₁; on semantic F1 (root as premise, Table-5 folds) it leads ConMin on KB₁, KB₃, matches it on none and trails it on KB₂ — always with an oracle budget ConMin does not use.

### KB₁ REAL-FM-7

| variant | n | |KB| | desc F1 | clause F1 | sem P_std | sem P_code | sem R | sem F1_std | exact_equiv | accuracy | sol P | sol R | queries | time s |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| QuAcq submitted | 15/15 | 0.1 | 0.019 | 0.012 | 1.000 | 1.000 | 0.279 | 0.064 | 0.00 | 0.927 ± 0.104 | 0.010 | 1.000 | 19 | 0.1 |
| QuAcq faithful | 15/15 | 0.9 | 0.076 | 0.106 | 1.000 | 1.000 | 0.355 | 0.435 | 0.00 | 0.940 ± 0.106 | 0.017 | 1.000 | 18 | 0.1 |
| QuAcq-active submitted | 15/15 | 12.0 | 0.240 | 0.842 | 1.000 | 1.000 | 1.000 | 1.000 | 1.00 | 1.000 | 1.000 | 1.000 | 272 | 1.9 |
| QuAcq-active faithful | 15/15 | 9.0 | 0.818 | 0.872 | 1.000 | 1.000 | 1.000 | 1.000 | 1.00 | 1.000 | 1.000 | 1.000 | 141 | 0.9 |
| QuAcq-active pick-any | 15/15 | 9.0 | 0.545 | 0.810 | 0.850 | 0.880 | 1.000 | 0.919 | 0.00 | 0.582 ± 0.290 | 1.000 | 0.338 | 136 | 0.9 |
| ConMin k=1 (ref.) | 15/15 | 14.9 | 0.682 | 0.783 | 0.779 | 0.814 | 0.961 | 0.858 | 0.07 | 0.523 ± 0.265 | 0.780 | 0.372 | 0 | 1.2 |
| ∅ + root (ref.) | 15/15 | 0.0 | 0.000 | 0.000 | — | 1.000 | 0.273 | 0.000 | 0.00 | 0.927 ± 0.104 | 0.010 | 1.000 | 0 | 0.0 |

- QuAcq-ex (18 runs): converged 18/18 (pool_exhausted 18); mean queries at convergence 20; pick-any 10; band-aid drops 0; target constraints dropped 0; FindC no-candidate exits 0, with a proper-superset rejector 0
- QuAcq-active (1 run): converged 1/1 (no_query 1); mean queries at convergence 141; pick-any 3; band-aid drops 0; target constraints dropped 0; FindC no-candidate exits 0, with a proper-superset rejector 0; stop no_query (submitted: no_query)

### KB₂ fqa

| variant | n | |KB| | desc F1 | clause F1 | sem P_std | sem P_code | sem R | sem F1_std | exact_equiv | accuracy | sol P | sol R | queries | time s |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| QuAcq submitted | 15/15 | 2.3 | 0.038 | 0.021 | 1.000 | 1.000 | 0.028 | 0.048 | 0.00 | 0.987 ± 0.018 | 0.000 | 1.000 | 69 | 6.5 |
| QuAcq faithful | 15/15 | 2.5 | 0.043 | 0.023 | 1.000 | 1.000 | 0.029 | 0.050 | 0.00 | 0.994 ± 0.014 | 0.000 | 1.000 | 64 | 6.3 |
| QuAcq-active submitted | 15/15 | 6.0† | 0.056† | 0.062† | 1.000† | 1.000† | 0.035† | 0.068† | 0.00† | 0.981 ± 0.016† | 0.000† | 1.000† | 5,000† | 245.1† |
| QuAcq-active faithful | 15/15 | 60.0† | 0.667† | 0.618† | 1.000† | 1.000† | 0.450† | 0.621† | 0.00† | 1.000† | 0.000† | 1.000† | 5,000† | 305.9† |
| ConMin k=1 (ref.) | 15/15 | 108.5 | 0.696 | 0.781 | 0.894 | 0.895 | 0.751 | 0.783 | 0.00 | 0.836 ± 0.165 | 0.243 | 0.009 | 0 | 28.1 |
| ∅ + root (ref.) | 15/15 | 0.0 | 0.000 | 0.000 | — | 1.000 | 0.018 | 0.000 | 0.00 | 0.953 ± 0.030 | 0.000 | 1.000 | 0 | 0.0 |

- QuAcq-ex (18 runs): converged 18/18 (pool_exhausted 18); mean queries at convergence 57; pick-any 0; band-aid drops 0; target constraints dropped 0; FindC no-candidate exits 5, with a proper-superset rejector 5 (operators: alternative 5)
- QuAcq-active (1 run): converged 0/1 (max_queries 1); mean queries at convergence —; pick-any 0; band-aid drops 191; target constraints dropped 57; FindC no-candidate exits 191, with a proper-superset rejector 16 (operators: or 16, alternative 9); stop max_queries (submitted: max_queries)

### KB₃ arcade-game

| variant | n | |KB| | desc F1 | clause F1 | sem P_std | sem P_code | sem R | sem F1_std | exact_equiv | accuracy | sol P | sol R | queries | time s |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| QuAcq submitted | 15/15 | 1.3 | 0.037 | 0.022 | 1.000 | 1.000 | 0.038 | 0.070 | 0.00 | 0.974 ± 0.046 | 0.000 | 1.000 | 59 | 8.9 |
| QuAcq faithful | 15/15 | 1.3 | 0.037 | 0.022 | 1.000 | 1.000 | 0.038 | 0.070 | 0.00 | 0.974 ± 0.046 | 0.000 | 1.000 | 59 | 9.3 |
| QuAcq-active submitted | 15/15 | 27.0† | 0.495† | 0.452† | 1.000† | 1.000† | 0.415† | 0.587† | 0.00† | 1.000† | 0.000† | 1.000† | 5,000† | 5,213.4† |
| QuAcq-active faithful | 15/15 | 40.0† | 0.655† | 0.785† | 1.000† | 1.000† | 0.692† | 0.818† | 0.00† | 1.000† | 0.001† | 1.000† | 5,000† | 1,929.0† |
| ConMin k=1 (ref.) | 15/15 | 162.0 | 0.405 | 0.554 | 0.520 | 0.557 | 0.865 | 0.623 | 0.00 | 0.519 ± 0.160 | 0.507 | 0.000 | 0 | 168.9 |
| ∅ + root (ref.) | 15/15 | 0.0 | 0.000 | 0.000 | — | 1.000 | 0.023 | 0.000 | 0.00 | 0.940 ± 0.057 | 0.000 | 1.000 | 0 | 0.0 |

- QuAcq-ex (18 runs): converged 18/18 (pool_exhausted 18); mean queries at convergence 55; pick-any 0; band-aid drops 0; target constraints dropped 0; FindC no-candidate exits 10, with a proper-superset rejector 10 (operators: or 10, alternative 5)
- QuAcq-active (1 run): converged 0/1 (max_queries 1); mean queries at convergence —; pick-any 0; band-aid drops 257; target constraints dropped 29; FindC no-candidate exits 257, with a proper-superset rejector 20 (operators: or 20, alternative 19); stop max_queries (submitted: max_queries)

### KB₄ REAL-FM-4

| variant | n | |KB| | desc F1 | clause F1 | sem P_std | sem P_code | sem R | sem F1_std | exact_equiv | accuracy | sol P | sol R | queries | time s |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| QuAcq submitted | 15/15 | 2.6 | 0.023 | 0.020 | 1.000 | 1.000 | 0.017 | 0.032 | 0.00 | 0.978 ± 0.039 | 0.000 | 1.000 | 117 | 103.6 |
| QuAcq faithful | 15/15 | 3.1 | 0.028 | 0.025 | 1.000 | 1.000 | 0.019 | 0.037 | 0.00 | 0.981 ± 0.038 | 0.000 | 1.000 | 104 | 134.4 |
| QuAcq-active submitted | 15/15 | 26.0† | 0.180† | 0.183† | 1.000† | 1.000† | 0.131† | 0.231† | 0.00† | 1.000† | 0.000† | 1.000† | 5,000† | 15,490.7† |
| QuAcq-active faithful | pending | | | | | | | | | | | | | |
| ConMin k=1 (ref.) | 15/15 | 223.4 | 0.674 | 0.750 | 0.783 | 0.798 | 0.838 | 0.795 | 0.00 | 0.827 ± 0.116 | 0.163 | 0.000 | 0 | 4,729.8 |
| ∅ + root (ref.) | 15/15 | 0.0 | 0.000 | 0.000 | — | 1.000 | 0.007 | 0.000 | 0.00 | 0.948 ± 0.032 | 0.000 | 1.000 | 0 | 0.0 |

- QuAcq-ex (18 runs): converged 18/18 (pool_exhausted 18); mean queries at convergence 90; pick-any 0; band-aid drops 0; target constraints dropped 0; FindC no-candidate exits 1, with a proper-superset rejector 1 (operators: alternative 1, or 1)
- QuAcq-active: pending

### KB₅ busybox

| variant | n | |KB| | desc F1 | clause F1 | sem P_std | sem P_code | sem R | sem F1_std | exact_equiv | accuracy | sol P | sol R | queries | time s |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| QuAcq submitted (committed CSV, sem bg = ∅) | 6/15 | 5.0 | 0.011 | 0.010 | — | — | — | — | 0.00 | 0.987 ± 0.010 | — | — | 296 | 3,568.4 |
| QuAcq faithful | 6/15 | 5.2 | 0.011 | 0.010 | 1.000 | 1.000 | 0.453 | 0.623 | 0.00 | 0.987 ± 0.010 | — | — | 282 | 6,622.0 |
| QuAcq-active submitted (committed CSV, sem bg = ∅) | 6/15 | 11.0† | 0.022† | 0.038† | — | — | — | — | 0.00† | 1.000† | — | — | 1,901† | 36,754.4† |
| QuAcq-active faithful | pending | | | | | | | | | | | | | |
| ConMin k=1 (ref.) (committed CSV, sem bg = ∅) | 6/15 | 949.2 | 0.760 | 0.810 | — | — | — | — | 0.00 | 0.814 ± 0.063 | — | — | 0 | 59,905.0 |
| ∅ + root (ref.) | 15/15 | 0.0 | 0.000 | 0.000 | — | 1.000 | 0.448 | 0.000 | 0.00 | 0.959 ± 0.031 | — | — | 0 | 0.0 |

- QuAcq-ex (9 runs): converged 9/9 (pool_exhausted 9); mean queries at convergence 200; pick-any 0; band-aid drops 0; target constraints dropped 0; FindC no-candidate exits 13, with a proper-superset rejector 13 (operators: alternative 13, or 7)
- QuAcq-active: pending

<!-- END GENERATED -->
