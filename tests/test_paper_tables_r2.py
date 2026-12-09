"""Round 2 paper tables over seven KBs: layout A, pending cells, strategy summary."""
from __future__ import annotations

import re
from pathlib import Path

import pytest

from apps.sosym_r2.paper_tables import fragments as fr
from apps.sosym_r2.paper_tables.tree import PENDING, SevenKBTree
from apps.sosym_r2.paper_tables.vocabulary import KB_STEMS

REPO = Path(__file__).resolve().parents[1]


def _body_rows(tex: str) -> list[list[str]]:
    body = tex.split(r"\midrule", 1)[1].split(r"\bottomrule", 1)[0]
    return [[c.strip() for c in ln.rstrip("\\ ").split("&")]
            for ln in body.strip().splitlines() if ln.strip().endswith(r"\\")]


ROUND1_PAPER = REPO / "data" / "results_sosym_r2" / "r1_rescore" / "tables" / "paper"


def _unbold(cell: str) -> str:
    return re.sub(r"\\textbf\{(.*)\}", r"\1", cell)


def _cells(row: list[str]) -> list[str]:
    """Expand ``\\multicolumn{k}{c}{x}`` into k copies of x, drop multirow labels."""
    out = []
    for c in row:
        m = re.fullmatch(r"\\multicolumn\{(\d+)\}\{\w\}\{(.*)\}", c)
        out += [m.group(2)] * int(m.group(1)) if m else [_unbold(c)]
    return out


@pytest.fixture(scope="module")
def tree():
    return SevenKBTree()


class TestTransposed:
    @pytest.mark.parametrize("name, builder, lead", [
        ("tab_example_sizes", fr.example_sizes, 1),
        ("tab_kb_size", fr.kb_size, 2),
    ])
    def test_kb1_to_kb5_equal_round_one_across_the_transposition(self, tree, name, builder, lead):
        old = [_cells(r) for r in _body_rows((ROUND1_PAPER / f"{name}.tex").read_text())]
        new = [_cells(r) for r in _body_rows(builder(tree))]
        assert len(new) == 7
        for k in range(5):                      # KB k
            for s in range(6):                  # strategy s, two cells each
                assert new[k][lead + 2 * s: lead + 2 * s + 2] == old[s][1 + 2 * k: 3 + 2 * k]

    def test_congen_rows_of_the_iterative_tables_equal_round_one(self, tree):
        for name, builder in (("tab_iterative_accuracy", fr.iterative_accuracy),
                              ("tab_iterative_semantic", fr.iterative_semantic)):
            old = [_cells(r) for r in _body_rows((ROUND1_PAPER / f"{name}.tex").read_text())]
            new = [_cells(r) for r in _body_rows(builder(tree))]
            assert len(new) == 7 * 3
            old_cg = [r for r in old if r[1] == r"\textsc{ConGen}"]   # one per strategy
            new_cg = [r for r in new if r[1] == r"\textsc{ConGen}"]   # one per KB
            for k in range(5):
                for s in range(6):
                    assert new_cg[k][2 + 2 * s: 4 + 2 * s] == old_cg[s][2 + 2 * k: 4 + 2 * k]

    def test_busybox_rs_2n_and_rs_3n_are_not_run(self, tree):
        busybox = _cells(_body_rows(fr.kb_size(tree))[4])
        assert busybox[2 + 2 * 1: 2 + 2 * 3] == ["n/a"] * 4


class TestPending:
    def test_a_pending_unit_renders_pending_and_never_a_number(self, tree, monkeypatch):
        real = SevenKBTree.iterative_status

        def status(self, stem, samp, mode, variant=None):
            if (stem, samp, mode) == ("REAL-FM-7", "rs_1n", "example_first"):
                return PENDING
            return real(self, stem, samp, mode, variant)
        monkeypatch.setattr(SevenKBTree, "iterative_status", status)
        rows = [_cells(r) for r in _body_rows(fr.iterative_semantic(tree))]
        ef = [r for r in rows if r[1] == "example-first"][0]   # KB1's example-first row
        assert ef[2:4] == ["pending", "pending"]
        summary = fr.strategy_summary_values(tree)
        assert summary["rs_1n"]["ef_f1"] == PENDING and summary["rs_1n"]["ef_q"] == PENDING
        assert isinstance(summary["rs_1n"]["cg_f1"], float)
        assert isinstance(summary["rs_1n"]["eo_f1"], float) or summary["rs_1n"]["eo_f1"] == PENDING

    def test_no_pending_cell_in_any_fragment_is_a_zero(self, tree):
        for builder in (fr.iterative_accuracy, fr.iterative_semantic, fr.runtime_comparison,
                        fr.strategy_summary):
            for row in _body_rows(builder(tree)):
                for cell in _cells(row):
                    assert not (cell.startswith("pending") and any(ch.isdigit() for ch in cell))


class TestStrategySummary:
    def test_a_value_is_the_mean_over_kbs_of_the_per_kb_fold_mean(self, tree):
        import statistics as st
        got = fr.strategy_summary_values(tree)["rs_1n"]["cg_f1"]
        per_kb = [tree.tier_f1(tree.congen_folds(stem, "rs_1n"), "semantic") for stem in KB_STEMS]
        assert got == pytest.approx(st.mean(v for v in per_kb if v is not None))

    def test_unusable_folds_are_counted_and_left_out(self, tree):
        usable, run = fr.strategy_summary_values(tree)["2cov"]["usable"]
        n_unusable = sum(tree.n_unusable(tree.congen_folds(s, "2cov")) for s in KB_STEMS)
        assert run == 21 and usable == run - n_unusable and n_unusable > 0

    def test_busybox_not_run_is_left_out_of_rs_2n(self, tree):
        assert fr.strategy_summary_values(tree)["rs_2n"]["kbs"][1] == 6


def test_a_finished_but_unscored_unit_is_pending(tmp_path):
    import json
    from apps.sosym_r2.paper_tables.tree import SevenKBTree as Tree
    d = tmp_path / "interactive" / "v2y"
    d.mkdir(parents=True)
    folds = [{"fold_index": i, "evaluation": None} for i in range(3)]
    (d / "fqa_rs_1n_cv_incremental_example_only.json").write_text(json.dumps({"folds": folds}))
    t = Tree(r2=tmp_path)
    assert t.iterative_status("fqa", "rs_1n", "example_only") == PENDING
    folds[0]["evaluation"] = {"usable": False}
    folds[1]["evaluation"] = folds[2]["evaluation"] = {"semantic": {}}
    (d / "fqa_rs_1n_cv_incremental_example_only.json").write_text(json.dumps({"folds": folds}))
    assert t.iterative_status("fqa", "rs_1n", "example_only") == "done"
