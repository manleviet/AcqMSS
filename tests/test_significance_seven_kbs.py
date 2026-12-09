"""Significance tests over seven KBs: Round 1 unchanged, pending cells named, unusable folds out."""
from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

pytest.importorskip("scipy")

from apps.sosym_r1 import significance_tests as sig  # noqa: E402
from apps.sosym_r2.paper_tables.tree import SevenKBTree  # noqa: E402
from apps.sosym_r2.paper_tables.vocabulary import (  # noqa: E402
    KB_STEMS, MODES, SAMPLING_STEMS, is_not_run,
)

REPO = Path(__file__).resolve().parents[1]
ROUND1_SIGNIFICANCE = REPO / "data" / "results_sosym_r1" / "tables" / "significance.md"

# 7 KBs x 6 samplings, less BusyBox RS(2n) and RS(3n), which were never run.
PLANNED = len(KB_STEMS) * len(SAMPLING_STEMS) - 2


def _committed_round_one() -> dict[str, tuple[int, float, int]]:
    """claim id -> (n, median, wins), parsed from the committed Round 1 table."""
    row = re.compile(r"^(\S+)\s.*?\s(\d+)\s+([+-]\d+\.\d+)\s+(\d+)/(\d+)\s")
    out = {}
    for line in ROUND1_SIGNIFICANCE.read_text().splitlines():
        m = row.match(line)
        if m and not line.startswith("claim"):
            out[m.group(1)] = (int(m.group(2)), float(m.group(3)), int(m.group(4)))
    assert len(out) == 5, out
    return out


def _fold(f1: float, desc: float | None = None, *, usable: bool = True) -> dict:
    ev: dict = {"semantic": {"metrics": {"f1_score": f1}}}
    if desc is not None:
        ev["description"] = {"metrics": {"f1_score": desc}}
    if not usable:
        ev.update({"usable": False, "unusable_reason": "theory contradicts the root",
                   "scorer_commit": "0000000"})
    return {"evaluation": ev}


def _write(path: Path, folds: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"folds": folds}))


def _synthetic_tree(root: Path) -> SevenKBTree:
    """Every planned unit done, three folds each, distinct differences (no ties)."""
    tree = SevenKBTree(root, "v2y")
    for k, stem in enumerate(KB_STEMS):
        for s, sampling in enumerate(SAMPLING_STEMS):
            if is_not_run(stem, sampling):
                continue
            i = k * len(SAMPLING_STEMS) + s
            cg = 0.90 - 0.002 * i
            _write(tree.congen_path(stem, sampling), [_fold(cg, cg - 0.3 - 0.001 * i)] * 3)
            for m, mode in enumerate(MODES):
                _write(tree.iterative_path(stem, sampling, mode),
                       [_fold(cg - 0.4 + (0.1 + 0.0005 * i) * m - 0.0013 * i)] * 3)
    return tree


def _by_claim(results: list[dict]) -> dict[str, dict]:
    return {r["name"].split()[0]: r for r in results}


class TestRoundOneUnchanged:
    def test_no_resolver_reproduces_the_committed_round_one_values(self):
        got = _by_claim(sig.compute(sig.T, resolver=None))
        for claim, (n, median, wins) in _committed_round_one().items():
            assert got[claim]["n"] == n, claim
            assert round(got[claim]["median"], 4) == median, claim
            assert got[claim]["wins"] == wins, claim
            # Round 1 has every cell, so no claim leaves one out.
            assert got[claim]["excluded"] == [], claim


class TestSevenKBResolver:
    def test_complete_tree_pairs_every_planned_cell_and_names_the_not_run_ones(self, tmp_path):
        _synthetic_tree(tmp_path)
        got = _by_claim(sig.compute(resolver=sig.seven_kb_resolver(tmp_path, "v2y")))
        for claim in ("1a", "1b", "3", "5"):
            assert got[claim]["n"] == PLANNED, claim
            assert sorted(e.split()[0] for e in got[claim]["excluded"]) == [
                "busybox-1.18.0_rs_2n", "busybox-1.18.0_rs_3n"], claim
            assert all("not_run" in e for e in got[claim]["excluded"]), claim
        # One observation per model: seven models, so the test can now reach alpha.
        assert got["2"]["n"] == len(KB_STEMS)
        assert sig.floor_p(got["2"]["n"]) <= sig.ALPHA

    def test_a_pending_cell_is_excluded_by_name_and_n_drops_by_one(self, tmp_path):
        tree = _synthetic_tree(tmp_path)
        tree.iterative_path("ubuntu-12.04", "ff", "example_only").unlink()
        got = _by_claim(sig.compute(resolver=sig.seven_kb_resolver(tmp_path, "v2y")))
        assert got["1a"]["n"] == PLANNED - 1
        named = [e for e in got["1a"]["excluded"] if e.startswith("ubuntu-12.04_ff ")]
        assert len(named) == 1 and "example_only pending" in named[0]
        assert got["5"]["n"] == PLANNED - 1          # example_first vs example_only
        assert got["1b"]["n"] == PLANNED             # does not read example_only
        assert got["3"]["n"] == PLANNED

    def test_a_pending_random_sampling_excludes_its_model_from_claim_two(self, tmp_path):
        tree = _synthetic_tree(tmp_path)
        # Two folds of three: the unit is still running.
        doc = json.loads(tree.congen_path("decisional", "rs_m").read_text())
        _write(tree.congen_path("decisional", "rs_m"), doc["folds"][:2])
        got = _by_claim(sig.compute(resolver=sig.seven_kb_resolver(tmp_path, "v2y")))
        assert got["2"]["n"] == len(KB_STEMS) - 1
        assert [e for e in got["2"]["excluded"] if e.startswith("decisional ")] == [
            "decisional (rs_m congen pending)"]
        assert got["1a"]["n"] == PLANNED - 1


class TestUnusableFolds:
    def test_cell_mean_averages_only_the_usable_folds_and_counts_the_rest(self, tmp_path):
        path = tmp_path / "cell.json"
        # The unusable fold carries a tier on purpose: it must be left out because it
        # is unusable, not because its tier happens to be missing.
        _write(path, [_fold(0.2), _fold(0.4), _fold(0.99, usable=False)])
        mean, left_out = sig.cell_mean(path)
        assert mean == pytest.approx(0.3)
        assert left_out == 1

    def test_an_unusable_fold_moves_the_pair_only_through_the_usable_folds(self, tmp_path):
        tree = _synthetic_tree(tmp_path)
        path = tree.congen_path("decisional", "ff")
        base = _by_claim(sig.compute(resolver=sig.seven_kb_resolver(tmp_path, "v2y")))
        folds = json.loads(path.read_text())["folds"]
        _write(path, folds + [_fold(0.0, 0.0, usable=False)])
        got = _by_claim(sig.compute(resolver=sig.seven_kb_resolver(tmp_path, "v2y")))
        for claim in ("1a", "1b", "3"):
            assert got[claim]["n"] == base[claim]["n"], claim
            assert got[claim]["median"] == pytest.approx(base[claim]["median"]), claim
            assert got[claim]["unusable"] == {"decisional_ff congen": 1}, claim
        assert got["5"]["unusable"] == {}


# ------------------------------------------------- zero and tied differences
def _resolver(values: dict[str, dict[str, float]]):
    """A resolver over synthetic cells: cell -> {'cg','cg_desc','eo','ef'} -> value."""
    cells = {c: {k: sig.Cell(v, sig.DONE, 0, k) for k, v in sides.items()}
             for c, sides in values.items()}
    return lambda: cells


def _cells_with_zero(claim_sides: tuple[str, str], zero_cell: int, n: int = 10):
    """n cells where every claim's first side wins by a distinct margin, except that
    claim_sides tie exactly in cell ``zero_cell``."""
    out = {}
    for i in range(n):
        cg, ef, eo = 0.90 - 0.01 * i, 0.80 - 0.013 * i, 0.30 - 0.007 * i
        out[f"c{i}_rs_1n"] = {"cg": cg, "cg_desc": cg - 0.40 - 0.003 * i, "ef": ef, "eo": eo}
    a, b = claim_sides
    out[f"c{zero_cell}_rs_1n"][a] = out[f"c{zero_cell}_rs_1n"][b]
    return out


class TestZeroDifferences:
    def test_a_zero_difference_is_named_dropped_and_the_rest_tested_exactly(self):
        from scipy.stats import wilcoxon
        values = _cells_with_zero(("ef", "eo"), zero_cell=3)
        got = _by_claim(sig.compute(resolver=_resolver(values)))["5"]
        assert got["zeros"] == ["c3_rs_1n"]
        assert (got["n"], got["n_test"]) == (10, 9)
        nz = [v["ef"] - v["eo"] for c, v in values.items() if c != "c3_rs_1n"]
        assert got["p"] == wilcoxon(nz, method="exact").pvalue
        assert "INVALID" not in sig._note(got)
        assert "1 zero difference(s) dropped, tested on n=9" in sig._note(got)

    @pytest.mark.parametrize("claim, sides", [
        ("1a", ("cg", "eo")), ("1b", ("cg", "ef")), ("3", ("cg", "cg_desc")), ("5", ("ef", "eo")),
    ])
    def test_every_claim_follows_the_same_rule(self, claim, sides):
        got = _by_claim(sig.compute(resolver=_resolver(_cells_with_zero(sides, 7))))[claim]
        assert got["zeros"] == ["c7_rs_1n"]
        assert got["n_test"] == got["n"] - 1
        assert got["p"] == sig.floor_p(9)          # the other nine all go one way

    def test_the_seven_kb_report_states_the_method_and_names_the_zero_cell(self):
        results = sig.compute(resolver=_resolver(_cells_with_zero(("ef", "eo"), 3)))
        text = sig.seven_kb_report(results, None, "v2y", {})
        assert "zero_method='wilcox'" in text and "mid-ranks" in text
        assert "zero difference (dropped from the test): c3_rs_1n" in text
        assert "INVALID" not in text


class TestExactSignedRank:
    @staticmethod
    def _enumerated(diff: list[float]) -> float:
        """Two-sided p by listing all 2^n sign assignments: the definition, no shortcut."""
        from itertools import product
        nz = [d for d in diff if d != 0]
        ranks = sig._midranks([abs(d) for d in nz])
        t = sum(r for r, d in zip(ranks, nz) if d > 0)
        sums = [sum(r for r, s in zip(ranks, signs) if s) for signs in product((0, 1),
                                                                               repeat=len(nz))]
        lo = sum(1 for x in sums if x <= t + 1e-9)
        hi = sum(1 for x in sums if x >= t - 1e-9)
        return min(1.0, 2 * min(lo, hi) / len(sums))

    def test_without_ties_it_is_scipys_exact_test_bit_for_bit(self):
        import random
        from scipy.stats import wilcoxon
        rng = random.Random(82)
        for _ in range(200):
            n = rng.randint(1, 25)
            # distinct magnitudes, random signs: no tied |difference|
            diff = [m * rng.choice((-1, 1)) for m in rng.sample(range(1, 500), n)]
            diff = [d / 997 for d in diff]
            assert sig.signed_rank_test(diff)[1] == wilcoxon(diff, method="exact").pvalue

    def test_with_ties_and_zeros_it_is_the_enumerated_distribution(self):
        diff = [0.1, 0.1, -0.2, 0.3, 0.3, 0.3, 0.5, -0.1, 0.0, 0.4, 0.4, -0.5]
        _w, p, n = sig.signed_rank_test(diff)
        assert n == 11
        assert p == pytest.approx(self._enumerated(diff), rel=1e-12)

    def test_tied_cells_are_named_in_the_report(self):
        values = _cells_with_zero(("ef", "eo"), 3)
        values["c5_rs_1n"]["eo"] = values["c5_rs_1n"]["ef"] - (values["c6_rs_1n"]["ef"]
                                                              - values["c6_rs_1n"]["eo"])
        got = _by_claim(sig.compute(resolver=_resolver(values)))["5"]
        assert got["tied_cells"] == ["c5_rs_1n", "c6_rs_1n"]
        text = sig.seven_kb_report([got], None, "v2y", {})
        assert "tied |difference| (mid-rank): c5_rs_1n, c6_rs_1n" in text
