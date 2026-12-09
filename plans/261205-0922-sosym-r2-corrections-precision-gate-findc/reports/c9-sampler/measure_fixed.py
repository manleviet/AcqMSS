"""Replay ControlledRS positives from committed metadata; count k and SAT fallbacks. No repo change."""
import json, sys, collections
from pathlib import Path
from conacq.example_generators import ControlledRandomSamplingGenerator
from conacq.example_generators import base as B
from conacq.oracle.fm.oracle import FMOracle

def run(ex_path):
    meta = json.loads(Path(ex_path).read_text())['metadata']
    oracle = FMOracle(meta['fm_path'])
    ks, fb, first = [], [0], {}
    orig_cc = oracle.complete_configuration
    def cc(partial):
        cfg = orig_cc(partial)
        ks.append(len(partial))
        bad = cfg is not None and any(cfg.get(f) is not v for f, v in partial.items())
        if bad:
            fb[0] += 1
        if cfg is not None:
            first.setdefault(tuple(sorted(cfg.items())), (bad, len(partial)))
        return cfg
    oracle.complete_configuration = cc
    gen = ControlledRandomSamplingGenerator(oracle)
    es = gen.generate(total=meta['total'], valid_configs=meta.get('valid_configs'), seed=meta['seed'])
    committed = json.loads(Path(ex_path).read_text())
    cpos = [e['assignments'] for e in committed.get('positive', [])] if 'positive' in committed else None
    same = None
    if cpos is not None:
        same = [dict(e.assignments) for e in es.positive] == cpos
    n = meta['n_features']
    kept = [first[tuple(sorted(e.assignments.items()))] for e in es.positive]
    kfb = sum(1 for b, _ in kept if b)
    kk = sorted(k for b, k in kept if not b)
    honoured = f"kept_from_fallback={kfb} kept_honoured={len(kk)} honoured_k_med={kk[len(kk)//2] if kk else None} honoured_k_max={max(kk) if kk else None}"
    print(f"{Path(ex_path).name}: n={n} cap={n//2} calls={len(ks)} kept_pos={len(es.positive)} "
          f"k_min={min(ks)} k_med={sorted(ks)[len(ks)//2]} k_max={max(ks)} fallbacks={fb[0]} "
          f"replay_equals_committed={same} " + honoured, flush=True)

for p in sys.argv[1:]:
    run(p)
