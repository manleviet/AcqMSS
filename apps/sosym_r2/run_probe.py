"""Run the GenerateNE cost probe over the candidates the table selects.

Selection: role == candidate (not an evaluated/reference model or a copy of one), loads,
satisfiable, no ``exclusion`` reason (see model_profile), and 10,000 <= |B| <= 50,000.
If that leaves fewer than six, the window is widened to 6,635 < |B| <= 100,000 and the
output says so. busybox-1.18.0 is probed too, as calibration against the per-negative
preprocessing time its committed ConGen run recorded. Probes run one at a time so
their timings do not compete for the CPU.

    python -m apps.sosym_r2.run_probe data/results_sosym_r2/candidates/candidates.csv \
        --uvlhub-root ../llm-ao --softvare-root <extracted zip dir> [--negatives 3]
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import platform
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
CALIBRATION = 'data/fms/busybox-1.18.0.uvl'


def select(rows: list) -> tuple[list, str]:
    def ok(r, lo, hi, lo_inclusive=True):
        b = int(r['bias_size'] or 0)
        return (r['role'] == 'candidate' and r['load_ok'] == 'True' and r['satisfiable'] == 'True'
                and not r.get('exclusion')
                and (lo <= b if lo_inclusive else lo < b) and b <= hi)
    picked = [r for r in rows if ok(r, 10_000, 50_000)]
    if len(picked) >= 6:
        return picked, '10,000 <= |B| <= 50,000'
    return [r for r in rows if ok(r, 6_635, 100_000, lo_inclusive=False)], \
        f'widened to 6,635 < |B| <= 100,000 (only {len(picked)} in 10,000-50,000)'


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


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('table', type=Path)
    ap.add_argument('--uvlhub-root', type=Path, required=True)
    ap.add_argument('--softvare-root', type=Path, required=True)
    ap.add_argument('--negatives', type=int, default=3)
    ap.add_argument('--timeout', type=int, default=3600)
    ap.add_argument('--out', type=Path, default=None)
    args = ap.parse_args()
    out = args.out or args.table.parent

    rows = list(csv.DictReader(args.table.open()))
    picked, window = select(rows)
    table_b = {r['source_path']: r['bias_size'] for r in rows}
    print(f'{len(picked)} candidates, window {window}', flush=True)
    targets = [(CALIBRATION, REPO / CALIBRATION, 'calibration')] + [
        (r['source_path'], local_path(r['source_path'], args.uvlhub_root, args.softvare_root), 'candidate')
        for r in sorted(picked, key=lambda r: int(r['bias_size']))]

    results = []
    for source, path, kind in targets:
        print(f'  probing {source}', flush=True)
        try:
            proc = subprocess.run([sys.executable, '-m', 'apps.sosym_r2.ne_probe', str(path),
                                   '--negatives', str(args.negatives)],
                                  cwd=REPO, env=dict(os.environ, PYTHONPATH=str(REPO)),
                                  capture_output=True, text=True, timeout=args.timeout)
            lines = [ln for ln in proc.stdout.splitlines() if ln.startswith('{')]
            res = json.loads(lines[-1]) if proc.returncode == 0 and lines else \
                {'error': (proc.stderr.strip().splitlines() or ['no output'])[-1][:300]}
        except subprocess.TimeoutExpired:
            res = {'error': f'timeout after {args.timeout}s'}
        res.update(source_path=source, kind=kind, model=Path(source).stem,
                   table_bias_size=table_b.get(source, ''))
        results.append(res)
        print(f'    -> {res.get("rate_s_per_negative", res.get("error"))} s/neg, '
              f'{res.get("projected_preprocessing_hours")} h', flush=True)

    meta = {'machine': machine(), 'negatives_per_model': args.negatives, 'window': window,
            'projection_formula': 'T_pre = r * sum_s 2*|E-_s|, s in rs_1n, rs_2n, rs_3n, rs_m, '
                                  '2cov, ff; r = mean wall seconds per negative'}
    (out / 'probe.json').write_text(json.dumps({'meta': meta, 'results': results}, indent=1))
    cols = ['model', 'kind', 'source_path', 'bias_size', 'table_bias_size', 'n_features', 'kb_positives',
            'negatives_timed', 'rate_s_per_negative', 'qx_only_seconds_total',
            'consistency_checks_per_negative', 'generatene_runs_full_protocol',
            'projected_preprocessing_hours', 'error']
    with (out / 'probe.csv').open('w', newline='') as fh:
        w = csv.DictWriter(fh, fieldnames=cols, extrasaction='ignore')
        w.writeheader()
        w.writerows(results)
    print(json.dumps(meta, indent=1))
    return 0


if __name__ == '__main__':
    sys.exit(main())
