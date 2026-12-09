"""Round 2 model summary table: seven rows from committed inputs, cross-checked."""
from __future__ import annotations

import re
import shutil
from pathlib import Path

import pytest

from apps.sosym_r2.paper_tables import model_summary as ms

REPO = Path(__file__).resolve().parents[1]
ROUND1_FM_SUMMARY = (REPO / "data" / "results_sosym_r2" / "r1_rescore" / "tables" / "paper"
                     / "tab_fm_summary.tex")


def _body_rows(tex: str) -> list[list[str]]:
    body = tex.split(r"\midrule", 1)[1].split(r"\bottomrule", 1)[0]
    return [[c.strip() for c in ln.rstrip("\\ ").split("&")]
            for ln in body.strip().splitlines() if ln.strip().endswith(r"\\")]


class TestModelSummary:
    def test_seven_rows_in_the_frozen_order_with_the_decided_values(self):
        rows = ms.model_rows()
        assert [r.stem for r in rows] == ["REAL-FM-7", "fqa", "arcade-game", "REAL-FM-4",
                                          "busybox-1.18.0", "ubuntu-12.04", "decisional"]
        by = {r.stem: (r.features, r.c_tau, r.bias, r.outside_bias) for r in rows}
        assert by["ubuntu-12.04"] == (267, 265, 10820, 19)
        assert by["decisional"] == (142, 114, 13732, 0)
        assert [r.outside_bias for r in rows] == [0, 0, 0, 1, 9, 19, 0]
        assert {r.source for r in rows[:5]} == {"UVLHub"}
        assert {r.source for r in rows[5:]} == {"S.P.L.O.T. (SoftVarE)"}

    def test_kb1_to_kb5_equal_round_one(self):
        r1 = _body_rows(ROUND1_FM_SUMMARY.read_text())
        r2 = _body_rows(ms.fm_summary())
        assert len(r2) == 7
        for old, new in zip(r1, r2[:5]):
            # label, #features, |C_tau|, |B| are Round 1's; domain is kept too.
            assert new[:4] == old[:4]
            assert old[4] in new

    def test_columns_are_features_ctau_bias_outside_domain_source(self):
        header = ms.fm_summary().split(r"\toprule", 1)[1].split(r"\midrule", 1)[0]
        assert re.findall(r"\\#features|\$\|C_\\tau\|\$|\$\|B\|\$|outside|domain|source",
                          header) == [r"\#features", r"$|C_\tau|$", r"$|B|$", "outside",
                                      "domain", "source"]

    def test_a_tampered_bias_count_stops_the_table(self, tmp_path):
        bias = tmp_path / "bias"
        shutil.copytree(REPO / "data" / "bias", bias)
        stats = bias / "fqa-bias-stats.txt"
        stats.write_text(stats.read_text().replace("Total constraints: 459",
                                                   "Total constraints: 460"))
        with pytest.raises(ms.Mismatch, match="fqa"):
            ms.model_rows(round1_bias=bias)
