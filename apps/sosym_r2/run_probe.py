"""Run the GenerateNE cost probe over named candidate models.

Targets are given as ``family:model`` (a model name alone is not unique: Mendonca2009
names models in three families), resolved against the candidate table, and must pass
the shortlist's eligibility (see shortlist.py). busybox-1.18.0 is probed first as
calibration against the per-negative preprocessing time its committed ConGen run
recorded. Probes run one at a time so their timings do not compete for the CPU.

Each probe has a wall-clock cap. A probe that hits it is reported ``not finished``
with what its progress log recorded: the stages reached, the negatives timed so far,
and, if at least one negative finished, the rate and projection from those.

    python -m apps.sosym_r2.run_probe data/results_sosym_r2/candidates/candidates.csv \
        --uvlhub-root ../llm-ao --softvare-root <extracted zip dir> \
        --target database/berkeleydb:Hierons2020 [--target ...] [--negatives 3] [--cap 1800]
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import platform
import statistics
import subprocess
import sys
import tempfile
import time
import unicodedata
from pathlib import Path
from typing import Dict, List

REPO = Path(__file__).resolve().parents[2]
CALIBRATION = 'data/fms/busybox-1.18.0.uvl'
PROJECTION_FORMULA = ('T_pre = r * sum_s 2*|E-_s|, s in rs_1n, rs_2n, rs_3n, rs_m, 2cov, ff; '
                      'r = mean wall seconds per negative; |E-_s| from the sampling rules')


def resolve_targets(rows: List[Dict], specs: List[str]) -> List[Dict]:
    """The table row of each ``family:model``; refuses unknown, ambiguous or ineligible ones."""
    from apps.sosym_r2.shortlist import eligible
    nfc = lambda s: unicodedata.normalize('NFC', s)   # macOS file names are NFD (Knüppel)
    picked = []
    for spec in specs:
        family, _, model = nfc(spec).rpartition(':')
        hits = [r for r in rows if nfc(r['family']) == family and nfc(r['model']) == model]
        if len(hits) != 1:
            raise SystemExit(f'{spec}: {len(hits)} rows in the table, expected 1')
        if not eligible(hits[0]):
            raise SystemExit(f'{spec}: not eligible (role, exclusion, origin or |B| window)')
        picked.append(hits[0])
    return picked


def local_path(source: str, uvlhub_root: Path, softvare_root: Path) -> Path:
    if '!/' in source:
        return softvare_root.parent / source.split('!/', 1)[1]
    if source.startswith('llm-ao/'):
        return uvlhub_root / source[len('llm-ao/'):]
    return REPO / source


def machine() -> str:
    cpu = subprocess.run(['sysctl', '-n', 'machdep.cpu.brand_string'],
                         capture_output=True, text=True).stdout.strip()
    mem = int(subprocess.run(['sysctl', '-n', 'hw.memsize'],
                             capture_output=True, text=True).stdout.strip() or 0) / 2**30
    return f'{cpu}, {mem:.0f} GB, macOS {platform.mac_ver()[0]}, Python {platform.python_version()}'


def unfinished(progress: Path, cap: int) -> Dict:
    """What a probe stopped at the cap had measured, from its progress log."""
    events = [json.loads(ln) for ln in progress.read_text().splitlines()] if progress.exists() else []
    res: Dict = {'status': 'not finished', 'error': f'stopped at the {cap} s cap',
                 'stages_reached': ' > '.join(e['stage'] for e in events if e['stage'] != 'negative')}
    for e in events:
        if e['stage'] in ('setup', 'examples'):
            res.update({k: v for k, v in e.items() if k not in ('stage', 't')})
    times = [e['seconds'] for e in events if e['stage'] == 'negative']
    res.update(negatives_timed=len(times), seconds_per_negative=times)
    if times and 'generatene_runs_full_protocol' in res:
        rate = statistics.mean(times)
        res.update(rate_s_per_negative=round(rate, 3),
                   projected_preprocessing_hours=round(rate * res['generatene_runs_full_protocol'] / 3600, 2))
    return res


def probe_one(path: Path, negatives: int, cap: int) -> Dict:
    with tempfile.TemporaryDirectory() as tmp:
        progress = Path(tmp) / 'progress.jsonl'
        start = time.monotonic()
        try:
            proc = subprocess.run([sys.executable, '-m', 'apps.sosym_r2.ne_probe', str(path),
                                   '--negatives', str(negatives), '--progress', str(progress)],
                                  cwd=REPO, env=dict(os.environ, PYTHONPATH=str(REPO)),
                                  capture_output=True, text=True, timeout=cap)
        except subprocess.TimeoutExpired:
            return unfinished(progress, cap)
        lines = [ln for ln in proc.stdout.splitlines() if ln.startswith('{')]
        if proc.returncode == 0 and lines:
            return dict(json.loads(lines[-1]), status='finished',
                        wall_seconds=round(time.monotonic() - start, 1))
        return {'status': 'failed',
                'error': (proc.stderr.strip().splitlines() or ['no output'])[-1][:300]}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('table', type=Path)
    ap.add_argument('--uvlhub-root', type=Path, required=True)
    ap.add_argument('--softvare-root', type=Path, required=True)
    ap.add_argument('--target', action='append', required=True, help='family:model, repeatable')
    ap.add_argument('--negatives', type=int, default=3)
    ap.add_argument('--cap', type=int, default=1800, help='wall-clock seconds per probe')
    ap.add_argument('--out', type=Path, default=None)
    args = ap.parse_args()
    out = args.out or args.table.parent.parent / 'probe'
    out.mkdir(parents=True, exist_ok=True)

    rows = list(csv.DictReader(args.table.open()))
    picked = resolve_targets(rows, args.target)
    targets = [(CALIBRATION, 'data/fms', REPO / CALIBRATION, 'calibration', '')] + [
        (r['source_path'], r['family'], local_path(r['source_path'], args.uvlhub_root, args.softvare_root),
         'candidate', r['bias_size']) for r in picked]

    results = []
    for source, family, path, kind, table_b in targets:
        print(f'  probing {family}:{Path(source).stem}', flush=True)
        res = probe_one(path, args.negatives, args.cap)
        res.update(source_path=source, family=family, kind=kind, model=Path(source).stem,
                   table_bias_size=table_b)
        results.append(res)
        print(f"    -> {res['status']}: {res.get('rate_s_per_negative')} s/neg, "
              f"{res.get('projected_preprocessing_hours')} h projected", flush=True)
        (out / 'probe.json').write_text(json.dumps({'results': results}, indent=1))

    meta = {'machine': machine(), 'negatives_per_model': args.negatives, 'cap_seconds': args.cap,
            'projection_formula': PROJECTION_FORMULA}
    (out / 'probe.json').write_text(json.dumps({'meta': meta, 'results': results}, indent=1))
    cols = ['family', 'model', 'kind', 'status', 'source_path', 'bias_size', 'table_bias_size',
            'n_features', 'kb_positives', 'negatives_timed', 'rate_s_per_negative',
            'consistency_checks_per_negative', 'generatene_runs_full_protocol',
            'projected_preprocessing_hours', 'setup_seconds', 'rs_3n_generate_seconds',
            'stages_reached', 'error']
    with (out / 'probe.csv').open('w', newline='') as fh:
        w = csv.DictWriter(fh, fieldnames=cols, extrasaction='ignore', lineterminator='\n')
        w.writeheader()
        w.writerows(results)
    print(json.dumps(meta, indent=1))
    return 0


if __name__ == '__main__':
    sys.exit(main())
