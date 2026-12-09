"""Where each Round 2 result lives: one resolver per kind of result, all committed.

| Result            | KB1 to KB5                                   | KB6, KB7                                   |
|-------------------|----------------------------------------------|--------------------------------------------|
| ConGen            | data/results_sosym_r2/r1_rescore/congen/     | data/results_sosym_r2/congen/<kb>/congen/  |
| Iterative (QuAcq) | data/results_sosym_r2/interactive/<variant>/ | data/results_sosym_r2/interactive/<variant>/|
| Rule learners     | data/results_sosym_r2/r1_rescore/baselines/  | data/results_sosym_r2/baselines/           |

Round 1's aggregations (``ResultTree``) are reused unchanged; only the paths differ.
A unit is ``done`` when its result file holds three folds and every fold has been scored
(``evaluation`` present: run_compare scores a fold after the run, so a finished but
unscored unit is still pending), ``not_run`` when the vocabulary declares it so, and
``pending`` otherwise.
"""
from __future__ import annotations

import json
from pathlib import Path

from apps.sosym_r1.paper_tables.read_results import ResultTree, _folds
from apps.sosym_r2.paper_tables.vocabulary import (
    FOLDS_PER_UNIT, MAIN_VARIANT, NEW_KBS, is_not_run,
)

REPO = Path(__file__).resolve().parents[3]
R2 = REPO / "data" / "results_sosym_r2"

DONE, PENDING, NOT_RUN = "done", "pending", "not_run"


def _load(path: Path) -> dict | None:
    return json.loads(path.read_text()) if path.exists() else None


class SevenKBTree(ResultTree):
    """``ResultTree`` over the layered Round 2 sources, for one QuAcq variant."""

    def __init__(self, r2: Path = R2, variant: str = MAIN_VARIANT):
        super().__init__(r2 / "r1_rescore")
        self.r2 = r2
        self.variant = variant

    # ------------------------------------------------------------------ paths
    def congen_path(self, stem: str, sampling: str) -> Path:
        name = f"{stem}_{sampling}_cv_incremental.json"
        if stem in NEW_KBS:
            return self.r2 / "congen" / stem / "congen" / name
        return self.r2 / "r1_rescore" / "congen" / name

    def iterative_path(self, stem: str, sampling: str, mode: str,
                       variant: str | None = None) -> Path:
        return (self.r2 / "interactive" / (variant or self.variant)
                / f"{stem}_{sampling}_cv_incremental_{mode}.json")

    def baselines_paths(self) -> tuple[Path, Path]:
        return (self.r2 / "r1_rescore" / "baselines" / "baselines.json",
                self.r2 / "baselines" / "baselines.json")

    def sources(self) -> dict[str, str]:
        rel = lambda p: str(p.relative_to(REPO)) if p.is_relative_to(REPO) else str(p)  # noqa: E731
        return {
            "congen_kb1_kb5": rel(self.r2 / "r1_rescore" / "congen"),
            "congen_kb6_kb7": rel(self.r2 / "congen") + "/<kb>/congen",
            "iterative": rel(self.r2 / "interactive" / self.variant),
            "rule_learners": ", ".join(rel(p) for p in self.baselines_paths()),
        }

    # ------------------------------------------------------------------ reads
    def congen_doc(self, stem: str, sampling: str) -> dict | None:
        return _load(self.congen_path(stem, sampling))

    def iterative_folds(self, stem: str, sampling: str, mode: str,
                        variant: str | None = None) -> list[dict]:
        return _folds(_load(self.iterative_path(stem, sampling, mode, variant)))

    def rule_learner_rows(self) -> list[dict]:
        rows: list[dict] = []
        for path in self.baselines_paths():
            doc = _load(path)
            if doc is None:
                raise FileNotFoundError(path)
            rows += doc["rows"]
        return rows

    # ----------------------------------------------------------------- status
    @staticmethod
    def _complete(folds: list[dict]) -> bool:
        return (len(folds) >= FOLDS_PER_UNIT
                and all(f.get("evaluation") is not None for f in folds))

    def congen_status(self, stem: str, sampling: str) -> str:
        if is_not_run(stem, sampling):
            return NOT_RUN
        return DONE if self._complete(self.congen_folds(stem, sampling)) else PENDING

    def iterative_status(self, stem: str, sampling: str, mode: str,
                         variant: str | None = None) -> str:
        if is_not_run(stem, sampling):
            return NOT_RUN
        return (DONE if self._complete(self.iterative_folds(stem, sampling, mode, variant))
                else PENDING)
