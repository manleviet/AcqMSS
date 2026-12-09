"""Write every Round 2 fragment (layout A, seven KBs) and its provenance.

    PYTHONPATH=. python -m apps.sosym_r2.paper_tables [--out DIR] [--variant v2y]

While any planned unit is pending, PROVENANCE.json says ``status: provisional`` and lists
the pending units; those cells print ``pending``, never a number.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

from apps.sosym_r2.paper_tables import fragments as fr
from apps.sosym_r2.paper_tables.model_summary import fm_summary, fm_summary_markdown, model_rows
from apps.sosym_r2.paper_tables.tree import DONE, NOT_RUN, R2, REPO, SevenKBTree
from apps.sosym_r2.paper_tables.vocabulary import (
    KNOWLEDGE_BASES, MAIN_VARIANT, MODES, SAMPLINGS,
)

MAIN = ("tab_fm_summary", "tab_accuracy_all", "tab_runtime_comparison", "tab_example_sizes",
        "tab_kb_size", "tab_iterative_accuracy", "tab_iterative_semantic",
        "tab_strategy_summary")
APPENDIX = ("tab_AcqMssruntime", "tab_comparison_strategies", "tab_rule_learners")
SENSITIVITY = ("tab_iterative_sensitivity",)


def build(tree: SevenKBTree) -> dict[str, str]:
    rows = model_rows()
    return {
        "tab_fm_summary": fm_summary(rows),
        "tab_accuracy_all": fr.accuracy_all(tree),
        "tab_runtime_comparison": fr.runtime_comparison(tree),
        "tab_example_sizes": fr.example_sizes(tree),
        "tab_kb_size": fr.kb_size(tree),
        "tab_iterative_accuracy": fr.iterative_accuracy(tree),
        "tab_iterative_semantic": fr.iterative_semantic(tree),
        "tab_strategy_summary": fr.strategy_summary(tree),
        "tab_AcqMssruntime": fr.acqmss_runtime(tree),
        "tab_comparison_strategies": fr.comparison_strategies(tree),
        "tab_rule_learners": fr.rule_learners(tree),
        "tab_iterative_sensitivity": fr.iterative_sensitivity(tree),
    }


def pending_units(tree: SevenKBTree) -> list[str]:
    out = []
    for stem, *_ in KNOWLEDGE_BASES:
        for samp, _ in SAMPLINGS:
            if tree.congen_status(stem, samp) not in (DONE, NOT_RUN):
                out.append(f"congen {stem} {samp}")
            for mode in MODES:
                if tree.iterative_status(stem, samp, mode) not in (DONE, NOT_RUN):
                    out.append(f"{tree.variant} {stem} {samp} {mode}")
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", type=Path, default=R2 / "tables" / "paper")
    ap.add_argument("--variant", default=MAIN_VARIANT)
    args = ap.parse_args(argv)

    tree = SevenKBTree(variant=args.variant)
    fragments = build(tree)
    args.out.mkdir(parents=True, exist_ok=True)
    for name, body in fragments.items():
        (args.out / f"{name}.tex").write_text(body)
    (args.out / "tab_fm_summary.md").write_text(fm_summary_markdown())
    pending = pending_units(tree)
    head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=REPO, capture_output=True,
                          text=True).stdout.strip()
    provenance = {
        "generator": "python -m apps.sosym_r2.paper_tables",
        "head": head,
        "variant": args.variant,
        "status": "provisional" if pending else "complete",
        "note": ("iterative cells are read before the one-pass re-score" if pending else ""),
        "sources": tree.sources() | {
            "model_summary": "data/results_sosym_r2/candidates/candidates.csv, "
                             "checked against data/bias, "
                             "data/results_sosym_r2/inputs/bias and data/fms",
            "sensitivity": "data/results_sosym_r2/interactive/units.csv"},
        "main": list(MAIN), "appendix": list(APPENDIX), "sensitivity": list(SENSITIVITY),
        "pending_units": pending,
    }
    (args.out / "PROVENANCE.json").write_text(json.dumps(provenance, indent=2) + "\n")
    print(f"{len(fragments)} fragments -> {args.out} ({provenance['status']}, "
          f"{len(pending)} pending units)")
    expected = len(MAIN) + len(APPENDIX) + len(SENSITIVITY)
    if len(fragments) != expected:
        print(f"FAIL: wrote {len(fragments)} fragments, expected {expected}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
