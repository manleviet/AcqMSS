"""Regenerate busybox-1.18.0 2-COV through the committed code path and compare it with the
committed set row by row (same rows, same order, same labels).

    python f4_busybox_2cov.py OUT.json
"""
import json, logging, sys, time
from pathlib import Path
logging.disable(logging.WARNING)

from apps.generate_examples import generate_examples_for_strategy
from conacq.examples import ExampleIO
from conacq.oracle import FMOracle

out = Path(sys.argv[1])
committed = ExampleIO.load_json('data/examples/busybox-1.18.0_2cov.json')
oracle = FMOracle('data/fms/busybox-1.18.0.uvl')
n = len(oracle.get_variables())
t = time.perf_counter()
regen = generate_examples_for_strategy(oracle, '2cov', None, n, 82, None)
secs = round(time.perf_counter() - t, 1)

def rows(ex):
    return [dict(e.assignments) for e in ex.positive], [dict(e.assignments) for e in ex.negative]


cp, cn = rows(committed)
rp, rn = rows(regen)
per_row = [{'label': 'negative', 'index': i, 'identical': a == b,
            'n_differing_features': sum(a.get(k) != b.get(k) for k in set(a) | set(b))}
           for i, (a, b) in enumerate(zip(cn, rn))]
result = {'n_features': n, 'generate_seconds': secs,
          'committed': {'positive': len(cp), 'negative': len(cn)},
          'regenerated': {'positive': len(rp), 'negative': len(rn)},
          'positives_identical': cp == rp, 'negatives_identical_in_order': cn == rn,
          'negatives_identical_as_set': sorted(map(lambda d: sorted(d.items()), cn)) ==
                                        sorted(map(lambda d: sorted(d.items()), rn)),
          'rows': per_row}
out.write_text(json.dumps(result, indent=1))
print(json.dumps({k: v for k, v in result.items() if k != 'rows'}))
