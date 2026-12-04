"""Per model: valid-configuration count (enumerated up to a cap) and what each sampling
strategy delivers, generated with apps.generate_examples' own dispatch, seed 82."""
import json, logging, sys, time
from pathlib import Path
logging.disable(logging.WARNING)
from apps.generate_examples import generate_examples_for_strategy, get_example_count_for_strategy
from conacq.oracle import FMOracle
from apps.generate_bias_config import load_feature_model
from flamapy.metamodels.pysat_metamodel.transformations import FmToPysat
from pysat.solvers import Glucose3

def count_valid(path, cap):
    sat = FmToPysat(load_feature_model(path)).transform()
    feats = sorted(sat.variables.values())
    k = 0
    with Glucose3(bootstrap_with=sat.get_all_clauses().clauses) as s:
        while k <= cap and s.solve():
            m = s.get_model(); k += 1
            s.add_clause([-l for l in m if abs(l) in set(feats)])
    return k   # == cap+1 means "more than cap"

out = {}
for path in sys.argv[2:]:
    name = Path(path).stem; t0 = time.time()
    oracle = FMOracle(path); n = len(oracle.get_variables())
    cap = 3 * n
    t = time.time(); valid = count_valid(path, cap)
    row = {'n': n, 'valid_configs_enumerated': valid, 'valid_more_than_cap': valid > cap, 'cap': cap,
           'enumerate_seconds': round(time.time() - t, 2), 'strategies': {}}
    vc = None if valid > cap else valid
    m = None
    for s in ('2cov', 'rs_1n', 'rs_2n', 'rs_3n', 'rs_m', 'ff'):
        target = get_example_count_for_strategy(s, n, m)
        t = time.time()
        ex = generate_examples_for_strategy(oracle, s, target, n, 82, vc)
        secs = round(time.time() - t, 2)
        if s == '2cov':
            m = len(ex.positive) + len(ex.negative)
        row['strategies'][s] = {'target_total': target, 'positive': len(ex.positive),
                                'negative': len(ex.negative), 'seconds': secs,
                                'target_positive': ex.metadata.get('target_positive')}
        print(name, s, row['strategies'][s], flush=True)
    row['total_seconds'] = round(time.time() - t0, 1)
    out[name] = row
    Path(sys.argv[1]).write_text(json.dumps(out, indent=1))
