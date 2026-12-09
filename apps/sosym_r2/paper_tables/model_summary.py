"""The model summary table: one row per KB, from committed inputs only.

Columns: #features, |C_tau|, |B|, constraints outside the bias, domain, source.

The row values come from ``data/results_sosym_r2/candidates/candidates.csv``, the
committed profile of every candidate model (``apps/sosym_r2/candidate_table.py``). Each
value the paper already prints for KB1 to KB5 is then checked against the files the runs
used: #features and |B| against the committed bias statistics, |C_tau| against the
count from the UVL. A mismatch stops the table; no cell is written from a value that
disagrees with what the runs consumed.
"""
from __future__ import annotations

import csv
from dataclasses import dataclass
from pathlib import Path

from apps.sosym_r1.paper_tables import latex as tex
from apps.sosym_r1.paper_tables.fragments_congen import target_constraints
from apps.sosym_r1.paper_tables.read_results import bias_stats
from apps.sosym_r2.paper_tables.vocabulary import KNOWLEDGE_BASES, NEW_KBS

REPO = Path(__file__).resolve().parents[3]
DATA = REPO / "data"
CANDIDATES = DATA / "results_sosym_r2" / "candidates" / "candidates.csv"
ROUND1_BIAS = DATA / "bias"
ROUND2_BIAS = DATA / "results_sosym_r2" / "inputs" / "bias"
FMS = DATA / "fms"

# Where KB6 and KB7 sit in the SoftVarE benchmark (data/fms/SOURCES.md). The
# benchmark names both files Mendonca2009*, so the path, not the name, identifies them.
BENCHMARK_PATHS = {
    "ubuntu-12.04": "feature_models/uvl/systems_software/ubuntu/Mendonca2009-1204.uvl",
    "decisional": "feature_models/uvl/finance/decisional/Mendonca2009.uvl",
}


class Mismatch(Exception):
    """A committed profile disagrees with the files the runs used."""


@dataclass(frozen=True)
class ModelRow:
    stem: str
    label: str
    short: str
    domain: str
    source: str
    features: int
    c_tau: int
    bias: int
    outside_bias: int


def _candidate(rows: list[dict], stem: str) -> dict:
    if stem in NEW_KBS:
        hits = [r for r in rows if r["role"] == "candidate"
                and r["source_path"].endswith(BENCHMARK_PATHS[stem])]
    else:
        hits = [r for r in rows if r["role"] == "evaluated"
                and r["source_path"] == f"data/fms/{stem}.uvl"]
    if len(hits) != 1:
        raise Mismatch(f"{stem}: {len(hits)} rows in {CANDIDATES.name}, expected 1")
    return hits[0]


def model_rows(candidates: Path = CANDIDATES, round1_bias: Path = ROUND1_BIAS,
               round2_bias: Path = ROUND2_BIAS, fms: Path = FMS) -> list[ModelRow]:
    with candidates.open(newline="") as fh:
        rows = list(csv.DictReader(fh))
    out = []
    for stem, label, short, domain, source in KNOWLEDGE_BASES:
        c = _candidate(rows, stem)
        row = ModelRow(stem, label, short, domain, source,
                       int(c["n_features"]), int(c["c_tau"]), int(c["bias_size"]),
                       int(c["outside_bias"]))
        stats = bias_stats(round2_bias if stem in NEW_KBS else round1_bias, stem)
        counted = target_constraints(fms, stem)
        for name, profiled, used in (("#features", row.features, stats["features"]),
                                     ("|B|", row.bias, stats["bias"]),
                                     ("|C_tau|", row.c_tau, counted)):
            if profiled != used:
                raise Mismatch(f"{stem}: {name} is {profiled} in {candidates.name} "
                               f"but {used} in the inputs the runs used")
        out.append(row)
    return out


def fm_summary(rows: list[ModelRow] | None = None) -> str:
    rows = model_rows() if rows is None else rows
    body = [[f"{r.label} ({r.short})", tex.count(r.features), tex.count(r.c_tau),
             tex.count(r.bias), tex.count(r.outside_bias), r.domain, r.source]
            for r in rows]
    return tex.tabular("lrrrrll", [["", r"\#features", r"$|C_\tau|$", r"$|B|$",
                                    "outside", "domain", "source"]], body)


def fm_summary_markdown(rows: list[ModelRow] | None = None) -> str:
    rows = model_rows() if rows is None else rows
    lines = ["| KB | #features | \\|C_tau\\| | \\|B\\| | outside the bias | domain | source |",
             "|---|---:|---:|---:|---:|---|---|"]
    lines += [f"| {r.label.strip('$').replace('_', '')} ({r.short}) | {r.features:,} | "
              f"{r.c_tau:,} | {r.bias:,} | {r.outside_bias} | {r.domain} | {r.source} |"
              for r in rows]
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    import argparse
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", type=Path,
                    default=DATA / "results_sosym_r2" / "tables" / "paper")
    args = ap.parse_args(argv)
    rows = model_rows()
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "tab_fm_summary.tex").write_text(fm_summary(rows))
    (args.out / "tab_fm_summary.md").write_text(fm_summary_markdown(rows))
    print(f"{len(rows)} rows -> {args.out}/tab_fm_summary.{{tex,md}}")
    return 0 if len(rows) == len(KNOWLEDGE_BASES) else 1


if __name__ == "__main__":
    raise SystemExit(main())
