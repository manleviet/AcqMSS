"""Layout A over seven KBs: the fragments the revised article prints.

- Simple tables gain columns: ``accuracy_all`` and ``runtime_comparison``
  (``fm_summary`` lives in ``model_summary``).
- The four wide tables are TRANSPOSED, KBs as rows and sampling strategies as columns:
  ``example_sizes``, ``kb_size``, ``iterative_accuracy``, ``iterative_semantic``.
- The three long tables go in full to an appendix: ``acqmss_runtime``,
  ``comparison_strategies``, ``rule_learners``.
- ``strategy_summary`` aggregates each strategy over the seven KBs.
- ``iterative_sensitivity`` sets v2 and the first-collapse snapshot beside v2y on KB4,
  KB5 and KB6. No significance claim reads it.

Three absences, never a number: ``n/a`` (not run), ``--`` (ran, undefined here) and
``pending`` (planned, not finished). Cell formats are Round 1's (``latex.py``).
"""
from __future__ import annotations

import csv
import statistics as st
from pathlib import Path

from apps.sosym_r1.paper_tables import latex as tex
from apps.sosym_r1.paper_tables.fragments_congen import (
    COST_COLUMNS, COST_HEADER, _unit_cost, target_constraints,
)
from apps.sosym_r1.paper_tables.frozen import LEARNERS, METHODS, TIERS
from apps.sosym_r1.paper_tables.read_results import usable
from apps.sosym_r2.paper_tables.tree import DONE, NOT_RUN, PENDING, SevenKBTree
from apps.sosym_r2.paper_tables.vocabulary import (
    FOLDS_PER_UNIT, KB_LABELS, KNOWLEDGE_BASES, MODES, NEW_KBS, PENDING as PENDING_TEXT,
    SAMPLINGS, SENSITIVITY_KBS,
)

REPO = Path(__file__).resolve().parents[3]
DATA = REPO / "data"
N_SAMP = len(SAMPLINGS)


def _examples_dir(stem: str) -> Path:
    return (DATA / "results_sosym_r2" / "inputs" / "examples" if stem in NEW_KBS
            else DATA / "examples")


def _fms_dir() -> Path:
    return DATA / "fms"


def method_status(tree: SevenKBTree, stem: str, samp: str, method: str) -> str:
    if method == "congen":
        return tree.congen_status(stem, samp)
    return tree.iterative_status(stem, samp, method)


def method_folds(tree: SevenKBTree, stem: str, samp: str, method: str) -> list[dict]:
    if method == "congen":
        return tree.congen_folds(stem, samp)
    return tree.iterative_folds(stem, samp, method)


def _absent(status: str, span: int = 1) -> str:
    text = tex.NA if status == NOT_RUN else PENDING_TEXT
    return text if span == 1 else tex.multicolumn(span, text)


# ------------------------------------------------------------------ simple tables
def accuracy_all(tree: SevenKBTree) -> str:
    """ConGen accuracy, mean $\\pm$ sd over folds; rows = strategies, columns = KBs."""
    rows = []
    for samp, samp_label in SAMPLINGS:
        cells = [samp_label]
        for stem, *_ in KNOWLEDGE_BASES:
            status = tree.congen_status(stem, samp)
            if status != DONE:
                cells.append(_absent(status))
                continue
            folds = tree.congen_folds(stem, samp)
            mean, sd = tree.accuracy(folds)
            cells.append(tex.unsat(tex.plus_minus(mean, sd), tree.n_unusable(folds)))
        rows.append(cells)
    return tex.tabular("l" + "c" * len(KB_LABELS), [["Strategy", *KB_LABELS]], rows)


def runtime_comparison(tree: SevenKBTree) -> str:
    """Per-fold mean runtime (ms) for the three methods; rows = (strategy, method)."""
    rows = []
    for s, (samp, samp_label) in enumerate(SAMPLINGS):
        if s:
            rows.append([tex.MIDRULE])
        for i, (method, method_label) in enumerate(METHODS):
            row = [tex.multirow(len(METHODS), samp_label) if i == 0 else "", method_label]
            for stem, *_ in KNOWLEDGE_BASES:
                status = method_status(tree, stem, samp, method)
                row.append(tex.millis(tree.runtime_ms(method_folds(tree, stem, samp, method)))
                           if status == DONE else _absent(status))
            rows.append(row)
    return tex.tabular("ll" + "r" * len(KB_LABELS),
                       [["Strategy", "Method", *KB_LABELS]], rows)


# ---------------------------------------------------------- transposed (KBs as rows)
def _strategy_header(sub: tuple[str, str], first_cols: list[str]) -> tuple[list, list]:
    lead = [""] * len(first_cols)
    header = [lead + [tex.multicolumn(2, lb) for _, lb in SAMPLINGS],
              first_cols + [c for _ in SAMPLINGS for c in sub]]
    rules = [tex.cmidrules(N_SAMP, 2, first_col=len(first_cols) + 1), ""]
    return header, rules


def example_sizes(tree: SevenKBTree) -> str:
    """|E+| and |E-| per KB (rows) and strategy (column pairs)."""
    from apps.sosym_r1.paper_tables.read_results import example_sizes as sizes_of
    header, rules = _strategy_header((r"$|E^+|$", r"$|E^-|$"), ["KB"])
    rows = []
    for stem, label, *_ in KNOWLEDGE_BASES:
        cells = [label]
        for samp, _ in SAMPLINGS:
            status = tree.congen_status(stem, samp)
            if status == NOT_RUN:
                cells.append(_absent(status, 2))
                continue
            pos, neg = sizes_of(_examples_dir(stem), stem, samp)
            cells += [tex.count(pos), tex.count(neg)]
        rows.append(cells)
    return tex.tabular("l" + "rr" * N_SAMP, header, rows, rules)


def kb_size(tree: SevenKBTree) -> str:
    """|B'| before Reduce and |KB| after it, per KB (rows) and strategy; |C_tau| beside."""
    header, rules = _strategy_header((r"$|B'|$", r"$|KB|$"), ["KB", r"$|C_\tau|$"])
    rows = []
    for stem, label, *_ in KNOWLEDGE_BASES:
        cells = [label, tex.count(target_constraints(_fms_dir(), stem))]
        for samp, _ in SAMPLINGS:
            status = tree.congen_status(stem, samp)
            if status != DONE:
                cells.append(_absent(status, 2))
                continue
            folds = tree.congen_folds(stem, samp)
            n = tree.n_unusable(folds)
            cells += [tex.unsat(tex.count(tree.statistic(folds, "n_mss")), n),
                      tex.unsat(tex.count(tree.statistic(folds, "n_kb")), n)]
        rows.append(cells)
    return tex.tabular("lr" + "rr" * N_SAMP, header, rows, rules)


def _paired_by_kb(tree: SevenKBTree, cell_fn, sub: tuple[str, str]) -> str:
    """Rows = (KB, method), column pairs = strategies; bold on the left cell per
    (KB, strategy) across the three methods, as Round 1 bolds per (strategy, KB)."""
    header, rules = _strategy_header(sub, ["KB", "Method"])
    rows: list[list[str]] = []
    for k, (stem, label, *_) in enumerate(KNOWLEDGE_BASES):
        if k:
            rows.append([tex.MIDRULE])
        block = []
        for i, (method, method_label) in enumerate(METHODS):
            cells = [tex.multirow(len(METHODS), label) if i == 0 else "", method_label]
            lefts: list[int | None] = []
            values: list[float | None] = []
            for samp, _ in SAMPLINGS:
                status = method_status(tree, stem, samp, method)
                if status != DONE:
                    cells.append(_absent(status, 2))
                    lefts.append(None)
                    values.append(None)
                    continue
                left, right, value = cell_fn(method_folds(tree, stem, samp, method), method)
                lefts.append(len(cells))
                cells += [left, right]
                values.append(value)
            block.append((cells, lefts, values))
        for s in range(N_SAMP):
            present = [b for b in block if b[1][s] is not None]
            marked = tex.bold_max([b[0][b[1][s]] for b in present], [b[2][s] for b in present])
            for b, text in zip(present, marked):
                b[0][b[1][s]] = text
        rows += [b[0] for b in block]
    return tex.tabular("ll" + "rr" * N_SAMP, header, rows, rules)


def iterative_accuracy(tree: SevenKBTree) -> str:
    def cell(folds, _method):
        mean, _sd = tree.accuracy(folds)
        n = tree.n_unusable(folds)
        return (tex.unsat(tex.quality(mean), n),
                tex.unsat(tex.one_decimal(tree.kb_size(folds)), n), mean)
    return _paired_by_kb(tree, cell, ("acc.", "$|KB|$"))


def iterative_semantic(tree: SevenKBTree) -> str:
    def cell(folds, method):
        f1 = tree.tier_f1(folds, "semantic")
        return (tex.unsat(tex.quality(f1), tree.n_unusable(folds)),
                "" if method == "congen" else tex.count(tree.queries(folds)), f1)
    return _paired_by_kb(tree, cell, ("F1", "q"))


# ------------------------------------------------------------------------ appendix
def acqmss_runtime(tree: SevenKBTree) -> str:
    rows = []
    for i, (stem, label, *_) in enumerate(KNOWLEDGE_BASES):
        if i:
            rows.append([tex.MIDRULE])
        for j, (samp, samp_label) in enumerate(SAMPLINGS):
            first = tex.multirow(N_SAMP, label) if j == 0 else ""
            status = tree.congen_status(stem, samp)
            if status != DONE:
                rows.append([first, samp_label, _absent(status, len(COST_COLUMNS))])
                continue
            v = _unit_cost(tree, stem, samp)
            rows.append([first, samp_label] + [
                tex.count(v[c]) if c.endswith("checks") else tex.millis(v[c])
                for c in COST_COLUMNS])
    header = [["KB", "Strategy", r"\textsc{AcqMss}", r"\textsc{Reduce}",
               r"\textsc{GenerateNE}", "total checks", "total runtime"]]
    cost_header = COST_HEADER.replace("data/results_sosym_r1/congen/<unit>.json",
                                      "the ConGen result of each unit (see PROVENANCE.json)")
    return cost_header + tex.tabular("ll" + "r" * len(COST_COLUMNS), header, rows)


def comparison_strategies(tree: SevenKBTree) -> str:
    header = [["", "", tex.multicolumn(3, "F1 by strategy"), tex.multicolumn(2, "semantic")],
              ["KB", "Strategy", "Desc", "Clause", "Sem", "P", "R"]]
    rules = [r"\cmidrule(lr){3-5} \cmidrule(lr){6-7}", ""]
    rows = []
    for i, (stem, label, *_) in enumerate(KNOWLEDGE_BASES):
        if i:
            rows.append([tex.MIDRULE])
        for j, (samp, samp_label) in enumerate(SAMPLINGS):
            first = tex.multirow(N_SAMP, label) if j == 0 else ""
            status = tree.congen_status(stem, samp)
            if status != DONE:
                rows.append([first, samp_label, _absent(status, 5)])
                continue
            folds = tree.congen_folds(stem, samp)
            n = tree.n_unusable(folds)
            rows.append([first, samp_label] + [
                tex.unsat(tex.quality(v), n) for v in
                [tree.tier_f1(folds, t) for t, _ in TIERS]
                + [tree.semantic(folds, "precision"), tree.semantic(folds, "recall")]])
    return tex.tabular("ll" + "rrrrr", header, rows, rules)


def _split_unit(unit: str) -> tuple[str, str]:
    for stem, *_ in KNOWLEDGE_BASES:
        if unit.startswith(stem + "_"):
            return stem, unit[len(stem) + 1:]
    raise ValueError(f"baselines row names an unknown unit: {unit!r}")


def _learner_cells(rows: list[dict]) -> list[str]:
    scored = [r for r in rows if not r.get("degenerate")]
    if not rows:
        return [tex.UNDEFINED] * 4
    if not scored:
        reasons = {r.get("degenerate") for r in rows}
        text = ("too few" if reasons == {"too_few_instances"}
                else "no rules" if reasons == {"no_rules_learned"} else "degenerate")
        return [tex.multicolumn(4, text)]

    def mean(key: str) -> float | None:
        vals = [r[key] for r in scored if r.get(key) is not None]
        return sum(vals) / len(vals) if vals else None
    return [tex.quality(mean("accuracy")), tex.quality(mean("sem_precision")),
            tex.quality(mean("sem_recall")), tex.quality(mean("sem_f1"))]


def rule_learners(tree: SevenKBTree) -> str:
    """Round 1's table over seven KBs. A (KB, strategy) whose learners were scored on
    fewer than three folds is marked "k of 3 folds" (KB7 RS(n): 1 of 3)."""
    by_cell: dict[tuple[str, str, str], list[dict]] = {}
    for row in tree.rule_learner_rows():
        stem, samp = _split_unit(row["kb"])
        by_cell.setdefault((stem, samp, row["learner"]), []).append(row)

    def scored_folds(stem: str, samp: str) -> int:
        return len({r["fold"] for learner, _ in LEARNERS
                    for r in by_cell.get((stem, samp, learner), []) if not r.get("degenerate")})

    by_stem: dict[str, list[str]] = {}
    for stem, *_ in KNOWLEDGE_BASES:
        for samp, _ in SAMPLINGS:
            if scored_folds(stem, samp):
                by_stem.setdefault(stem, []).append(samp)
    label_of = {stem: label for stem, label, *_ in KNOWLEDGE_BASES}
    samp_label_of = dict(SAMPLINGS)
    n_cols = 7
    body: list[list[str]] = []
    for s, (stem, samps) in enumerate(by_stem.items()):
        if s:
            body.append([tex.MIDRULE])
        for b, samp in enumerate(samps):
            if b:
                body.append([tex.cmidrule(2, n_cols)])
            k = scored_folds(stem, samp)
            samp_text = samp_label_of[samp] + (
                "" if k >= FOLDS_PER_UNIT else rf" ({k} of {FOLDS_PER_UNIT} folds)")
            for i, (learner, learner_label) in enumerate(LEARNERS):
                head = [tex.multirow(len(samps) * len(LEARNERS), label_of[stem])
                        if b == 0 and i == 0 else "",
                        tex.multirow(len(LEARNERS), samp_text) if i == 0 else ""]
                body.append(head + [learner_label]
                            + _learner_cells(by_cell.get((stem, samp, learner), [])))
    return tex.tabular("lll" + "rrrr", [["KB", "Strategy", "Learner", "acc.", "P", "R", "F1"]],
                       body)


# ------------------------------------------------------------------ strategy summary
SUMMARY_COLUMNS = (
    ("cg_acc", r"\textsc{ConGen} acc."),
    ("cg_p", "Sem P"), ("cg_r", "Sem R"), ("cg_f1", "Sem F1"),
    ("eo_f1", "example-only F1"), ("ef_f1", "example-first F1"),
    ("ef_q", "example-first q"),
    ("usable", "usable folds"), ("kbs", "KBs"),
)


def _kb_value(tree: SevenKBTree, column: str, folds: list[dict]) -> float | None:
    if column == "cg_acc":
        return tree.accuracy(folds)[0]
    if column in ("cg_p", "cg_r"):
        return tree.semantic(folds, "precision" if column == "cg_p" else "recall")
    if column in ("cg_f1", "eo_f1", "ef_f1"):
        return tree.tier_f1(folds, "semantic")
    if column == "ef_q":
        return tree.queries(folds)
    raise KeyError(column)


_SOURCE = {"cg_acc": "congen", "cg_p": "congen", "cg_r": "congen", "cg_f1": "congen",
           "eo_f1": "example_only", "ef_f1": "example_first", "ef_q": "example_first"}


def strategy_summary_values(tree: SevenKBTree) -> dict[str, dict[str, object]]:
    """Per strategy and column: the mean over KBs of the per-KB fold mean (usable folds).

    A KB whose unit is not run is left out. A KB whose unit is pending makes the cell
    PENDING, so a partial mean never prints as if complete. A KB with no usable fold
    (or no defined value) is left out of that mean; ``kbs`` counts the KBs that gave
    ConGen semantic F1, ``usable`` the usable ConGen folds over the run folds.
    """
    out: dict[str, dict[str, object]] = {}
    for samp, _ in SAMPLINGS:
        row: dict[str, object] = {}
        for column, method in _SOURCE.items():
            values, pending = [], False
            for stem, *_ in KNOWLEDGE_BASES:
                status = method_status(tree, stem, samp, method)
                if status == NOT_RUN:
                    continue
                if status == PENDING:
                    pending = True
                    break
                v = _kb_value(tree, column, method_folds(tree, stem, samp, method))
                if v is not None:
                    values.append(v)
            row[column] = PENDING if pending else (st.mean(values) if values else None)
        run = [tree.congen_folds(stem, samp) for stem, *_ in KNOWLEDGE_BASES
               if tree.congen_status(stem, samp) == DONE]
        row["usable"] = (sum(1 for fs in run for f in fs if usable(f)), sum(len(fs) for fs in run))
        row["kbs"] = (sum(1 for fs in run if tree.tier_f1(fs, "semantic") is not None),
                      sum(1 for stem, *_ in KNOWLEDGE_BASES
                          if tree.congen_status(stem, samp) != NOT_RUN))
        out[samp] = row
    return out


def strategy_summary(tree: SevenKBTree) -> str:
    values = strategy_summary_values(tree)
    rows = []
    for samp, samp_label in SAMPLINGS:
        v = values[samp]
        cells = [samp_label]
        for column, _ in SUMMARY_COLUMNS:
            x = v[column]
            if x == PENDING:
                cells.append(PENDING_TEXT)
            elif column in ("usable", "kbs"):
                cells.append(f"{x[0]}/{x[1]}")
            elif column == "ef_q":
                cells.append(tex.count(x))
            else:
                cells.append(tex.quality(x))
        rows.append(cells)
    return tex.tabular("l" + "r" * len(SUMMARY_COLUMNS),
                       [["Strategy"] + [label for _, label in SUMMARY_COLUMNS]], rows)


# ------------------------------------------------------------- sensitivity (v2, snapshot)
UNITS_CSV = DATA / "results_sosym_r2" / "interactive" / "units.csv"
_KB_LABEL_OF_STEM = {"REAL-FM-4": "KB4", "busybox-1.18.0": "KB5", "ubuntu-12.04": "KB6"}
SENSITIVITY_COLUMNS = (("v2y", "delivered"), ("v2y", "first_collapse"),
                       ("v2", "delivered"), ("v2", "first_collapse"))


def iterative_sensitivity(tree: SevenKBTree, units_csv: Path = UNITS_CSV) -> str:
    """Semantic F1 of v2y and v2, delivered theory and first-collapse snapshot, on KB4,
    KB5 and KB6. Read from the unit table the sweep writes. A cell gives the mean over
    the folds that have that row and, if fewer than three, "(k/3)". v2 runs only where
    v2y collapsed, so a v2 cell is ``--`` when v2y did not collapse there."""
    with units_csv.open(newline="") as fh:
        units = list(csv.DictReader(fh))
    by: dict[tuple, list[float]] = {}
    for u in units:
        if u["sem_F1"] and u["usable"] == "True":
            key = (u["KB"], u["strategy"], u["mode"], u["variant"], u["theory"])
            by.setdefault(key, []).append(float(u["sem_F1"]))
    header = [["KB", "Strategy", "Mode", r"v2y", r"v2y snapshot", r"v2", r"v2 snapshot"]]
    rows: list[list[str]] = []
    for k, stem in enumerate(SENSITIVITY_KBS):
        if k:
            rows.append([tex.MIDRULE])
        label = dict((s, lb) for s, lb, *_ in KNOWLEDGE_BASES)[stem]
        kb = _KB_LABEL_OF_STEM[stem]
        first = True
        for samp, samp_label in SAMPLINGS:
            for mode in MODES:
                status = tree.iterative_status(stem, samp, mode)
                if status == NOT_RUN:
                    continue
                cells = [label if first else "", samp_label, mode.replace("_", "-")]
                first = False
                # A finished unit that the unit table has not scored yet is still
                # pending here: its delivered v2y row is what every fold has.
                if status == PENDING or not by.get((kb, samp, mode, "v2y", "delivered")):
                    cells.append(_absent(PENDING, len(SENSITIVITY_COLUMNS)))
                    rows.append(cells)
                    continue
                for variant, theory in SENSITIVITY_COLUMNS:
                    vals = by.get((kb, samp, mode, variant, theory), [])
                    if not vals:
                        cells.append(tex.UNDEFINED)
                        continue
                    note = "" if len(vals) >= FOLDS_PER_UNIT else f" ({len(vals)}/3)"
                    cells.append(tex.quality(st.mean(vals)) + note)
                rows.append(cells)
    return tex.tabular("lll" + "r" * len(SENSITIVITY_COLUMNS), header, rows)
