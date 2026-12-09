"""Replay FF positives; classify each kept positive: full partial honoured, target only, neither."""
import json, sys, collections
from pathlib import Path
from conacq.example_generators import FeatureFrequencyGenerator
from conacq.oracle.fm.oracle import FMOracle

for p in sys.argv[1:]:
    committed = json.loads(Path(p).read_text()); meta = committed['metadata']
    oracle = FMOracle(meta['fm_path'])
    gen = FeatureFrequencyGenerator(oracle)
    first, sizes = {}, []
    orig_cc = oracle.complete_configuration
    in_cov = [False]; cur = {}
    def cc(partial):
        cfg = orig_cc(partial)
        if in_cov[0] and cfg is not None:
            if len(partial) > 1:
                cur['full'] = all(cfg.get(f) is v for f, v in partial.items())
                cur['partial'] = dict(partial)
        return cfg
    oracle.complete_configuration = cc
    orig = gen._generate_valid_config_for_coverage
    def wrapped(features_list, uncovered):
        in_cov[0] = True; cur.clear()
        cfg = orig(features_list, uncovered)
        in_cov[0] = False
        if cfg is not None:
            part = cur.get('partial', {})
            sizes.append(len(part))
            tf, tv = next(iter(part.items())) if part else (None, None)
            kind = ('full' if cur.get('full') else
                    'target' if tf is not None and cfg.get(tf) is tv else 'neither')
            first.setdefault(tuple(sorted(cfg.items())), (kind, len(part)))
        return cfg
    gen._generate_valid_config_for_coverage = wrapped
    es = gen.generate(max_examples=meta['max_examples'], seed=meta['seed'])
    same = [dict(e.assignments) for e in es.positive] == [e['assignments'] for e in committed['positive']]
    kinds = collections.Counter(first[tuple(sorted(e.assignments.items()))][0] for e in es.positive)
    print(f"{Path(p).name}: n={meta['n_features']} partial_size_max={max(sizes)} kept_pos={len(es.positive)} "
          f"{dict(kinds)} replay_equals_committed={same}", flush=True)
