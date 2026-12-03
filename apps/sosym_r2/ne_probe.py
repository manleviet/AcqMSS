"""GenerateNE cost probe: seconds per negative example, and the protocol's projection.

Sizing only, not a result. For one model it runs the EXISTING preprocessing path,
``ConGenModel.prepare_task(..., minimize=True)`` (the call ConGenRunner makes per fold,
which runs GenerateNE -> one QuickXplain per negative), on ``--negatives`` negatives,
and times each negative from start to finish -- including the non-incremental checker
built per negative, which the profiler's ``shared_preprocessing_runtime`` leaves out.

Workload, chosen to match what a real fold hands GenerateNE:
  * bias: the paper's generator and rule (as in model_profile), written to a temp JSON
    and loaded with ConGenModelBuilder.from_bias, exactly as the runner does;
  * E+ in the KB: the training positives of the LARGEST strategy, rs_3n (2/3 of its
    E+), because GenerateNE's KB carries every encoded positive and so the per-negative
    cost grows with E+. The rate is therefore conservative for the smaller strategies,
    the same assumption the ea2468 probe made;
  * E-: the first ``--negatives`` negatives of that rs_3n set (uniform random
    assignments rejected by the model, seed 82 as in generate_examples_config.toml).

Projection. GenerateNE runs once per TRAINING negative. Over three folds a strategy
with N negatives contributes sum_i (N - |fold_i|) = 2N runs, so

    T_pre = r * sum_s 2 * |E-_s|,   s in {rs_1n, rs_2n, rs_3n, rs_m, 2cov, ff}

with r the mean seconds per negative. |E-_s| is computed from the sampling rules, no
example set is generated for it (see ``negative_counts``).

``--progress FILE`` appends one JSON line per finished stage and per timed negative,
so a caller that stops the probe still knows what was measured.

    python -m apps.sosym_r2.ne_probe <model.uvl> [--negatives 3] [--progress FILE]
"""
from __future__ import annotations

import argparse
import json
import logging
import math
import statistics
import sys
import tempfile
import time
from pathlib import Path

SEED = 82
STRATEGIES = ('rs_1n', 'rs_2n', 'rs_3n', 'rs_m', '2cov', 'ff')


def covering_array_size(n: int) -> int:
    """Rows of a minimum binary strength-2 covering array over n factors (Kleitman-Spencer):
    the smallest N with C(N-1, ceil(N/2)) >= n."""
    rows = 2
    while math.comb(rows - 1, math.ceil(rows / 2)) < n:
        rows += 1
    return rows


def negative_counts(n: int) -> dict:
    """|E-| per strategy from the sampling rules; no example set is generated.

    rs_*: exact, the generator's split max(1, total // 10) with total = n, 2n, 3n, m.
    2cov: every row of the pairwise array counted negative (a random assignment of a
      real model is almost never valid), with m taken as twice the minimum array size
      to cover allpairspy's greedy overhead. rs_m then follows from m.
    ff: a negative assigns each feature uniformly at random, so it covers each of the 2n
      (feature, value) targets with probability 1/2 and about log2(2n) negatives cover
      them all; one more for duplicates and valid draws.
    On the five evaluated models every one of these is >= the committed count.
    """
    m = 2 * covering_array_size(n)
    neg = lambda total: max(1, total // 10)
    return {'rs_1n': neg(n), 'rs_2n': neg(2 * n), 'rs_3n': neg(3 * n), 'rs_m': neg(m),
            '2cov': m, 'ff': math.ceil(math.log2(2 * n)) + 1, 'm': m}


def emit(progress: Path | None, stage: str, **data) -> None:
    if progress is not None:
        with progress.open('a') as fh:
            fh.write(json.dumps({'stage': stage, 't': round(time.time(), 1), **data}) + '\n')


def probe(uvl: Path, n_negatives: int, progress: Path | None = None) -> dict:
    from apps.generate_bias_config import load_feature_model
    from apps.sosym_r2.model_profile import committed_cross_tree_mode, generate_bias, render_bias_yaml
    from conacq.algorithms.acqmss import generate_ne as gne
    from conacq.algorithms.acqmss.congen_model_builder import ConGenModelBuilder
    from conacq.algorithms.acqmss.task_preparation import ConGenTaskInput
    from conacq.bias import BiasIO
    from conacq.example_generators import ControlledRandomSamplingGenerator
    from conacq.oracle import FMOracle
    from profiling import ProfilerPreset, profiler_session

    out: dict = {'model': uvl.stem, 'source_path': str(uvl), 'seed': SEED}
    t0 = time.perf_counter()
    fm = load_feature_model(str(uvl))
    bias = generate_bias(render_bias_yaml(fm, uvl.stem, committed_cross_tree_mode(uvl) or 'extracted'))
    out['bias_size'] = len(bias.constraints)
    with tempfile.TemporaryDirectory() as tmp:
        bias_json = Path(tmp) / f'{uvl.stem}-bias.json'
        BiasIO.save_to_json(bias, str(bias_json))
        oracle = FMOracle(str(uvl))
        model = ConGenModelBuilder.from_bias(str(bias_json)).with_oracle_data(oracle.oracle_data).build()
    n = len(oracle.get_variables())
    out['n_features'] = n
    out['setup_seconds'] = round(time.perf_counter() - t0, 2)
    counts = negative_counts(n)
    runs = sum(2 * counts[s] for s in STRATEGIES)
    out.update(negatives_per_strategy=counts, generatene_runs_full_protocol=runs)
    emit(progress, 'setup', **out)

    t = time.perf_counter()
    rs3 = ControlledRandomSamplingGenerator(oracle).generate(total=3 * n, seed=SEED)
    out['rs_3n_generate_seconds'] = round(time.perf_counter() - t, 2)
    positives = [e.assignments for e in rs3.positive[: (2 * len(rs3.positive)) // 3]]
    negatives = [e.assignments for e in rs3.negative[:n_negatives]]
    out.update(kb_positives=len(positives), negatives_planned=len(negatives))
    emit(progress, 'examples', rs_3n_generate_seconds=out['rs_3n_generate_seconds'],
         kb_positives=len(positives))

    per_negative: list = []
    original = gne.GenerateNE._process_testcase

    def timed(self, *args, **kwargs):
        start = time.perf_counter()
        try:
            return original(self, *args, **kwargs)
        finally:
            per_negative.append(time.perf_counter() - start)
            emit(progress, 'negative', index=len(per_negative), seconds=round(per_negative[-1], 3))

    gne.GenerateNE._process_testcase = timed
    try:
        with profiler_session(ProfilerPreset.BENCHMARK) as profiler:
            t = time.perf_counter()
            model.prepare_task(ConGenTaskInput.from_examples(oracle.oracle_data, positives, negatives),
                               minimize=True, profiler=profiler)
            out['prepare_task_seconds'] = round(time.perf_counter() - t, 2)
            qx_only = profiler.get_metric('shared_preprocessing_runtime', 0) or 0
            qx_only = sum(qx_only) if isinstance(qx_only, (list, tuple)) else qx_only
            checks = profiler.get_metric('shared_preprocessing_quickxplain_checks', 0) or 0
    finally:
        gne.GenerateNE._process_testcase = original

    rate = statistics.mean(per_negative)
    out.update(seconds_per_negative=[round(s, 3) for s in per_negative],
               negatives_timed=len(per_negative),
               rate_s_per_negative=round(rate, 3),
               qx_only_seconds_total=round(float(qx_only), 3),
               consistency_checks_per_negative=round(checks / len(per_negative), 1),
               projected_preprocessing_hours=round(rate * runs / 3600, 2),
               projection_formula='rate_s_per_negative * sum_s 2*|E-_s| / 3600',
               probe_seconds=round(time.perf_counter() - t0, 2))
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('uvl', type=Path)
    ap.add_argument('--negatives', type=int, default=3)
    ap.add_argument('--progress', type=Path, default=None)
    args = ap.parse_args()
    logging.disable(logging.WARNING)
    print(json.dumps(probe(args.uvl, args.negatives, args.progress)))
    return 0


if __name__ == '__main__':
    sys.exit(main())
