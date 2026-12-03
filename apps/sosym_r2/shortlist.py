"""The probe shortlist: about ten real-world models, one per family, spread over |B|.

Rule, applied to the candidate table in this order:
  1. eligible: role ``candidate``, loads, satisfiable, no ``exclusion``, 10,000 <= |B| <=
     50,000, and ``origin_kind == real-world`` (a source states it; see provenance.py);
  2. one model per family (version series and re-extractions of one system collapse):
     the one with the lowest outside-bias share, then the lowest |B|, then the name;
  3. |B| band: the window split in three equal parts on a log scale, low / middle / high;
  4. within a band, families outside the evaluated models' domains come first, then the
     lowest outside-bias share; bands are then taken in turn (low, middle, high, low, ...)
     until ``size`` models are picked, so the list spreads over |B| as far as the data allow.

    python -m apps.sosym_r2.shortlist data/results_sosym_r2/candidates/candidates.csv [--size 10]
"""
from __future__ import annotations

import argparse
import csv
import math
import sys
from pathlib import Path
from typing import Dict, List

LO, HI = 10_000, 50_000
BAND_EDGES = [round(10 ** (math.log10(LO) + i * (math.log10(HI) - math.log10(LO)) / 3))
              for i in (1, 2)]                                  # 17,100 and 29,240
BANDS = ('low', 'middle', 'high')

# Domains of the five evaluated models (IDE plugins, quality attributes, arcade game,
# e-shop, embedded Unix tool suite), as they appear in the SoftVarE layout.
EVALUATED_DOMAINS = {
    'games': 'arcade game',
    'e_commerce': 'e-shop',
    'systems_software/BusyBox': 'embedded Unix tool suite',
    'systems_software/ToyBox': 'embedded Unix tool suite (a BusyBox replacement)',
}


def band(bias_size: int) -> str:
    return BANDS[sum(bias_size >= e for e in BAND_EDGES)]


def same_domain_as_evaluated(r: Dict) -> str:
    return EVALUATED_DOMAINS.get(r['family']) or EVALUATED_DOMAINS.get(r['family'].split('/')[0], '')


def eligible(r: Dict) -> bool:
    return (r['role'] == 'candidate' and r['load_ok'] == 'True' and r['satisfiable'] == 'True'
            and not r['exclusion'] and r['origin_kind'] == 'real-world'
            and LO <= int(r['bias_size'] or 0) <= HI)


def shortlist(rows: List[Dict], size: int = 10) -> List[Dict]:
    best: Dict[str, Dict] = {}
    key = lambda r: (float(r['outside_bias_share']), int(r['bias_size']), r['model'])
    for r in filter(eligible, rows):
        if r['family'] not in best or key(r) < key(best[r['family']]):
            best[r['family']] = r
    queues = {b: sorted((r for r in best.values() if band(int(r['bias_size'])) == b),
                        key=lambda r: (bool(same_domain_as_evaluated(r)),
                                       float(r['outside_bias_share']), int(r['bias_size'])))
              for b in BANDS}
    picked: List[Dict] = []
    while len(picked) < size and any(queues.values()):
        for b in BANDS:
            if queues[b] and len(picked) < size:
                picked.append(queues[b].pop(0))
    return picked


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('table', type=Path)
    ap.add_argument('--size', type=int, default=10)
    args = ap.parse_args()
    rows = list(csv.DictReader(args.table.open()))
    picked = shortlist(rows, args.size)
    families = {r['family'] for r in rows if eligible(r)}
    print(f'{len(families)} eligible families; bands at |B| {BAND_EDGES[0]:,} / {BAND_EDGES[1]:,}')
    for i, r in enumerate(picked, 1):
        note = same_domain_as_evaluated(r)
        print(f"{i:2d} {band(int(r['bias_size'])):6s} {r['model']:34s} {r['family']:36s} "
              f"|B| {int(r['bias_size']):>6,}  share {float(r['outside_bias_share']):.4f}  "
              f"#F {r['n_features']:>5}{'  [same domain as evaluated: ' + note + ']' if note else ''}")
        print(f"   {r['origin_evidence']}")
    return 0


if __name__ == '__main__':
    sys.exit(main())
