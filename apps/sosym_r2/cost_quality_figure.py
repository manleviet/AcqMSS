"""Draw semantic F1 against the number of oracle queries, one point per unit and method.

    PYTHONPATH=. uv run --no-sync --with matplotlib python -m apps.sosym_r2.cost_quality_figure

Options: ``--png FILE`` also writes a preview, ``--out DIR`` changes the output directory.

matplotlib is deliberately not a project dependency, hence ``--with``. No run and no
scoring happens here: the points are the means that ``tab_iterative_semantic`` prints,
from the same loaders. They are first written to ``fig_cost_quality.csv`` and the figure
is drawn from that file, so the provenance sidecar names one data file, whose ``source``
column names the result file behind each point.

``finished`` is empty for ConGen, which selects no query. For the iterative baselines it
is False when at least one fold stopped at the time limit or at the query limit.
"""
from __future__ import annotations

import argparse
import csv
import random
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.ticker import FixedLocator, FuncFormatter, NullLocator  # noqa: E402

from apps.sosym_r2 import figstyle  # noqa: E402
from apps.sosym_r2.interactive_units import MAX_QUERIES  # noqa: E402
from apps.sosym_r2.paper_tables.fragments import method_folds, method_status  # noqa: E402
from apps.sosym_r2.paper_tables.tree import NOT_RUN, PENDING, R2, REPO, SevenKBTree  # noqa: E402
from apps.sosym_r2.paper_tables.vocabulary import KNOWLEDGE_BASES, SAMPLING_STEMS  # noqa: E402

NAME = "fig_cost_quality"
FIELDS = ("kb", "strategy", "method", "f1", "queries", "finished", "source")
METHODS = ("congen", "example_only", "example_first")
CUT_OFF = frozenset({"timeout", "max_queries"})
FINISHED = frozenset({"no_query", "pool_exhausted"})
JITTER_SEED = 1125     # of 0 to 2999, the seed whose ConGen markers overlap least

# method -> (legend label, marker, grey)
STYLE = {
    "congen": ("ConGen", figstyle.MARKERS[1], figstyle.PALETTE[4]),
    "example_only": ("example-only", figstyle.MARKERS[3], figstyle.PALETTE[8]),
    "example_first": ("example-first", figstyle.MARKERS[0], figstyle.PALETTE[0]),
}
# Label offsets in points for the open markers. Four sit beside a labelled marker of
# their own KB and share its label: KB5 rs_m and ff (with rs_1n), KB6 rs_1n and rs_3n
# (with rs_2n).
LABELS = {
    ("KB5", "rs_1n"): (0, 9), ("KB5", "2cov"): (-9, -4),
    ("KB6", "rs_2n"): (9, 2), ("KB6", "rs_m"): (9, -4),
    ("KB6", "2cov"): (-9, -4), ("KB6", "ff"): (-9, -4),
    ("KB7", "rs_m"): (-7, -13), ("KB7", "2cov"): (9, -4),
}


def finished(folds: list[dict]) -> bool:
    reasons = {f["convergence_reason"] for f in folds}
    if unknown := reasons - CUT_OFF - FINISHED:
        raise ValueError(f"unknown stop reason(s): {sorted(unknown)}")
    return not reasons & CUT_OFF


def points(tree: SevenKBTree) -> list[dict]:
    """The table's means, unrounded; units not run or without a usable fold have none."""
    rows = []
    for method in METHODS:
        for i, (stem, *_) in enumerate(KNOWLEDGE_BASES, start=1):
            for strategy in SAMPLING_STEMS:
                status = method_status(tree, stem, strategy, method)
                if status == NOT_RUN:
                    continue
                if status == PENDING:
                    raise ValueError(f"{stem} {strategy} {method} is not finished")
                folds = method_folds(tree, stem, strategy, method)
                f1 = tree.tier_f1(folds, "semantic")
                if f1 is None:
                    continue
                passive = method == "congen"
                path = (tree.congen_path(stem, strategy) if passive
                        else tree.iterative_path(stem, strategy, method))
                rows.append({
                    "kb": f"KB{i}", "strategy": strategy, "method": method, "f1": f1,
                    "queries": "" if passive else tree.queries(folds),
                    "finished": "" if passive else finished(folds),
                    "source": path.relative_to(REPO).as_posix()})
    return rows


def write_points(path: Path, rows: list[dict]) -> None:
    with path.open("w", newline="") as fh:
        writer = csv.DictWriter(fh, FIELDS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def read_points(path: Path) -> list[dict]:
    with path.open(newline="") as fh:
        return [{**r, "f1": float(r["f1"]),
                 "queries": float(r["queries"]) if r["queries"] else None,
                 "finished": {"True": True, "False": False, "": None}[r["finished"]]}
                for r in csv.DictReader(fh)]


def scatter(ax, xs: list[float], ys: list[float], method: str, is_open: bool = False,
            label: str | None = None) -> None:
    _, marker, grey = STYLE[method]
    ax.scatter(xs, ys, s=64, marker=marker, label=label, zorder=4 if is_open else 3,
               facecolor="white" if is_open else grey,
               edgecolor=grey if is_open else "white", linewidth=1.5 if is_open else 0.8,
               clip_on=False)       # a point at F1 = 0 stays whole on the axis


def draw(rows: list[dict]) -> plt.Figure:
    figstyle.apply()
    fig, (left, main) = plt.subplots(
        1, 2, sharey=True, figsize=(7.5, 4.6),
        gridspec_kw={"width_ratios": (1, 4), "wspace": 0.04})
    by_method = {m: [r for r in rows if r["method"] == m] for m in METHODS}

    rng = random.Random(JITTER_SEED)
    congen = by_method["congen"]
    xs = [rng.uniform(-1, 1) for _ in congen]
    scatter(left, xs, [r["f1"] for r in congen], "congen")
    low = [(x, r["f1"]) for x, r in zip(xs, congen)
           if r["kb"] == "KB7" and r["strategy"] in ("rs_1n", "rs_2n", "rs_3n")]
    left.annotate("KB7", (sum(x for x, _ in low) / len(low), min(y for _, y in low)),
                  xytext=(0, -9), textcoords="offset points", fontsize=10,
                  ha="center", va="top")
    left.set_xlim(-1.6, 1.6)
    left.set_xticks([])
    left.set_xlabel("no queries\nselected")
    left.set_ylabel("semantic F1")
    left.set_ylim(0, 1.05)

    for method in ("example_only", "example_first"):
        for done in (True, False):
            sel = [r for r in by_method[method] if r["finished"] is done]
            if sel:
                scatter(main, [r["queries"] for r in sel], [r["f1"] for r in sel], method,
                        is_open=not done)
    for r in by_method["example_first"]:
        offset = LABELS.get((r["kb"], r["strategy"]))
        if r["finished"] is False and offset:
            main.annotate(r["kb"], (r["queries"], r["f1"]), xytext=offset,
                          textcoords="offset points", fontsize=10,
                          ha={-1: "right", 0: "center", 1: "left"}[
                              (offset[0] > 0) - (offset[0] < 0)])
    main.axvline(MAX_QUERIES, color=figstyle.PALETTE[5], linewidth=0.9, zorder=1)
    main.annotate("query limit", (MAX_QUERIES, 0.03), xytext=(-5, 0), fontsize=10,
                  textcoords="offset points", ha="right", va="bottom")
    main.set_xscale("log")
    main.set_xlim(7, 8000)
    main.xaxis.set_major_locator(FixedLocator([10, 100, 1000, MAX_QUERIES]))
    main.xaxis.set_minor_locator(NullLocator())
    main.xaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:,.0f}"))
    main.set_xlabel("oracle queries (log scale)")
    main.tick_params(axis="y", length=0)

    for ax in (left, main):
        ax.grid(True, color="#dddddd", linewidth=0.6)
        ax.set_axisbelow(True)
        for side in ("top", "right"):
            ax.spines[side].set_visible(False)

    # Proxies, since the points sit on two axes. The counts show how many markers coincide.
    for method, done, suffix in (("congen", None, ""), ("example_only", True, ""),
                                 ("example_first", True, ", finished"),
                                 ("example_first", False, ", time or query limit")):
        n = sum(r["finished"] is done for r in by_method[method])
        scatter(main, [], [], method, is_open=done is False,
                label=f"{STYLE[method][0]}{suffix} ({n})")
    fig.legend(*main.get_legend_handles_labels(), loc="lower center", ncol=2,
               bbox_to_anchor=(0.5, 0.9), frameon=False, handletextpad=0.3,
               columnspacing=1.6)
    return fig


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", type=Path, default=R2 / "figures")
    ap.add_argument("--png", type=Path, help="also write a preview, not for the article")
    args = ap.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    data = args.out / f"{NAME}.csv"
    write_points(data, points(SevenKBTree()))
    rows = read_points(data)
    fig = draw(rows)
    figstyle.save(
        fig, str(args.out / f"{NAME}.pdf"), data=[str(data)],
        note="semantic F1 against oracle queries, one point per KB, sampling strategy and "
             "method, means over the usable folds; ConGen selects no queries (jitter in x "
             "only); open = at least one fold reached the time or query limit")
    if args.png:
        fig.savefig(args.png, dpi=150, bbox_inches="tight", pad_inches=0.12)
    print(f"{len(rows)} points -> {args.out / (NAME + '.pdf')}")


if __name__ == "__main__":
    main()
