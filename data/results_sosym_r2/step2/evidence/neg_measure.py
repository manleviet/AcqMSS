"""Per-negative GenerateNE cost, broken down: QuickXplain checks, CNF size the checker
loads, negative size before (assignments) and after (literals of the minimized NE),
seconds. Negatives come from apps.generate_examples' own dispatch, seed 82, per strategy.

    python neg_measure.py OUT.json MAX_PER_STRATEGY STRATEGIES MODEL.uvl [...]

STRATEGIES is comma-separated (e.g. rs_3n,2cov,ff). The KB positives do not enter
GenerateNE (it sees the oracle KB plus the NE clauses built so far), so negatives are
run with no positives, in generation order, as prepare_task runs them.
"""
import json, logging, os, statistics, sys, tempfile, time
from pathlib import Path
logging.disable(logging.WARNING)

from apps.generate_examples import generate_examples_for_strategy, get_example_count_for_strategy
from apps.generate_bias_config import load_feature_model
from apps.sosym_r2.model_profile import committed_cross_tree_mode, generate_bias, render_bias_yaml
from conacq.algorithms.acqmss import generate_ne as gne
from conacq.algorithms.acqmss.congen_model_builder import ConGenModelBuilder
from conacq.algorithms.acqmss.task_preparation import ConGenTaskInput
from conacq.bias import BiasIO
from conacq.examples import ExampleIO
from conacq.oracle import FMOracle
from profiling import ProfilerPreset, profiler_session

REPO = Path('/Users/manleviet/Development/GitHub/AcqMSS')
out_path, cap, strategies = Path(sys.argv[1]), int(sys.argv[2]), sys.argv[3].split(',')
out = json.loads(out_path.read_text()) if out_path.exists() else {}

for path in sys.argv[4:]:
    uvl = Path(path)
    fm = load_feature_model(str(uvl))
    bias = generate_bias(render_bias_yaml(fm, uvl.stem, committed_cross_tree_mode(uvl) or 'extracted'))
    with tempfile.TemporaryDirectory() as tmp:
        bj = Path(tmp) / 'b.json'
        BiasIO.save_to_json(bias, str(bj))
        oracle = FMOracle(str(uvl))
        model = ConGenModelBuilder.from_bias(str(bj)).with_oracle_data(oracle.oracle_data).build()
    n = len(oracle.get_variables())
    fm_cnf = oracle.oracle_data.get_kb()
    row = {'n_features': n, 'fm_cnf_clauses': len(fm_cnf),
           'fm_cnf_literals': sum(len(c) for c in fm_cnf), 'strategies': {}}
    m = None
    for s in strategies:
        committed = REPO / 'data' / 'examples' / f'{uvl.stem}_{s}.json'
        t = time.perf_counter()
        if committed.exists():   # the evaluated models: the sets the paper used
            ex = ExampleIO.load_json(str(committed))
        else:
            ex = generate_examples_for_strategy(oracle, s, get_example_count_for_strategy(s, n, m),
                                                n, 82, None)
        gen_s = round(time.perf_counter() - t, 2)
        if s == '2cov':
            m = len(ex.positive) + len(ex.negative)
        negs = [e.assignments for e in ex.negative][:cap]
        per = []
        original = gne.GenerateNE._process_testcase

        def timed(self, testcase, variables, result_set_kb, *a, **k):
            prof = k.get('profiler', a[-1] if a else None)
            before = prof.get_metric('is_consistent_calls', 0) or 0
            loaded = len(fm_cnf) + len(result_set_kb) + len(testcase.assignments)
            t0 = time.perf_counter()
            r = original(self, testcase, variables, result_set_kb, *a, **k)
            sec = time.perf_counter() - t0
            checks = (prof.get_metric('is_consistent_calls', 0) or 0) - before
            per.append({'assignments': len(testcase.assignments), 'ne_literals': len(r.ne_clause) - 1,
                        'checks': checks, 'cnf_clauses_loaded': loaded, 'task_kb_clauses': len(result_set_kb), 'seconds': round(sec, 4),
                        's_per_check': round(sec / checks, 5) if checks else None})
            return r

        gne.GenerateNE._process_testcase = timed
        try:
            with profiler_session(ProfilerPreset.BENCHMARK) as prof:
                pos = [e.assignments for e in ex.positive][: 2 * len(ex.positive) // 3] if os.environ.get('KB_POS') else []
                model.prepare_task(ConGenTaskInput.from_examples(oracle.oracle_data, pos, negs),
                                   minimize=True, profiler=prof)
        finally:
            gne.GenerateNE._process_testcase = original

        def stat(key):
            v = [p[key] for p in per if p[key] is not None]
            return {'mean': round(statistics.mean(v), 4), 'min': min(v), 'max': max(v),
                    'sd': round(statistics.pstdev(v), 4)} if v else None

        row['strategies'][s] = {'kb_positives': len(pos), 'negatives_total': len(ex.negative), 'negatives_measured': len(per),
                                'generate_seconds': gen_s, 'per_negative': per,
                                **{k: stat(k) for k in ('assignments', 'ne_literals', 'checks',
                                                        'seconds', 's_per_check', 'cnf_clauses_loaded')}}
        sm = row['strategies'][s]
        print(uvl.stem, s, len(per), 'checks', sm['checks'], 'lits', sm['ne_literals'], 'sec', sm['seconds'],
              flush=True)
    out[uvl.stem] = row
    out_path.write_text(json.dumps(out, indent=1))
