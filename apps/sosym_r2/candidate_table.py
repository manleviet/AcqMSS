"""Candidate feature models for the SoSyM Round-2 evaluation: one row per .uvl file.

Each model is profiled in its own subprocess (``apps.sosym_r2.model_profile``) under a
timeout, so a file that crashes or hangs flamapy becomes a row with its error instead
of taking the run down. Every input file yields exactly one row.

    python -m apps.sosym_r2.candidate_table data/fms [<uvlhub-dir> ...] \
        --out data/results_sosym_r2/candidates [--check-evaluated]
    # re-derive the provenance and bound columns of an existing table, no profiling:
    python -m apps.sosym_r2.candidate_table <same dirs> --from-csv <candidates.csv> --out ...

Outputs: candidates.csv, candidates.md (sorted by |B|), outside_bias.jsonl (the
constraints counted as outside the bias, per model; not written by --from-csv).
Columns are defined in apps/sosym_r2/README.md.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import os
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Dict, List

REPO = Path(__file__).resolve().parents[2]

# Paper, Table "Summary of feature models": (#features, |C_tau|, |B|).
EVALUATED = {
    'REAL-FM-7': (14, 13, 295),
    'fqa': (179, 102, 459),
    'arcade-game': (65, 70, 1755),
    'REAL-FM-4': (291, 219, 2079),
    'busybox-1.18.0': (854, 905, 6635),
}
REFERENCE_ONLY = {'ea2468', 'linux-2.6.33.3'}
TARGET_LO, TARGET_HI = 10_000, 50_000

COLUMNS = ['model', 'role', 'domain', 'collection', 'family', 'origin_kind', 'origin_evidence',
           'source_path', 'load_ok', 'satisfiable',
           'n_features', 'n_relations', 'n_ctc', 'c_tau', 'bias_size', 'bias_source',
           'k_text', 'bias_size_lower_bound',
           'cross_tree_mode', 'h_bin', 'h_grp', 'k', 'n_ctc_features',
           'ctc_requires', 'ctc_excludes', 'ctc_other',
           'outside_bias', 'outside_bias_share', 'outside_bias_conj',
           'ctc_cnf_clauses_est', 'ctc_equiv_xor', 'exclusion',
           'distance_to_target', 'same_profile_as', 'profile_seconds', 'error']


def role_of(uvl: Path) -> str:
    if uvl.stem in EVALUATED:
        return 'evaluated' if uvl.parent.resolve() == (REPO / 'data' / 'fms').resolve() \
            else 'evaluated_copy'
    if uvl.stem in REFERENCE_ONLY:
        return 'reference'
    return 'candidate'


def distance_to_target(bias_size) -> float | None:
    """0 inside [10k, 50k]; otherwise |log10| of the factor to the nearer bound."""
    if not bias_size:
        return None
    if TARGET_LO <= bias_size <= TARGET_HI:
        return 0.0
    bound = TARGET_LO if bias_size < TARGET_LO else TARGET_HI
    return round(abs(math.log10(bias_size / bound)), 4)


def not_measured(limit: int, size_mb: float) -> str:
    """A timeout under the table's parallel run says nothing about the model itself."""
    return f'not measured (timeout {limit} s, run under parallel load); {size_mb:.1f} MB file'


def profile_in_subprocess(uvl: Path, timeout: int) -> Dict:
    env = dict(os.environ, PYTHONPATH=str(REPO))
    try:
        proc = subprocess.run(
            [sys.executable, '-m', 'apps.sosym_r2.model_profile', str(uvl)],
            cwd=REPO, env=env, capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        return {'model': uvl.stem, 'source_path': str(uvl), 'load_ok': False,
                'error': not_measured(timeout, uvl.stat().st_size / 1e6)}
    lines = [ln for ln in proc.stdout.splitlines() if ln.startswith('{')]
    if proc.returncode != 0 or not lines:
        tail = (proc.stderr.strip().splitlines() or ['no output'])[-1]
        return {'model': uvl.stem, 'source_path': str(uvl), 'load_ok': False,
                'error': f'exit {proc.returncode}: {tail}'[:300]}
    return json.loads(lines[-1])


SOFTVARE = 'SoftVarE-Group-feature-model-benchmark'
SOFTVARE_ZIP = f'llm-ao/data/0-feature_models/{SOFTVARE}.zip'
SOFTVARE_ZIP_LOCAL = REPO.parent / SOFTVARE_ZIP
LARGE_FILE_BYTES = 1_000_000


def source_and_domain(f: Path) -> tuple[str, str]:
    """Portable source path, and the domain where the benchmark's layout states it.

    SoftVarE files are profiled from a scratch extraction of the zip, so the path is
    rewritten to the archive member; its layout feature_models/uvl/<domain>/<system>/
    names the domain. UVLHub and data/fms files carry no domain metadata.
    """
    parts = f.parts
    if SOFTVARE in parts:
        inner = '/'.join(parts[parts.index(SOFTVARE):])
        tail = parts[parts.index('uvl') + 1:] if 'uvl' in parts else ()
        return f'{SOFTVARE_ZIP}!/{inner}', (tail[0] if len(tail) > 2 else '')
    rel = os.path.relpath(f, REPO)
    return rel.replace('../llm-ao/', 'llm-ao/', 1), ''


def uvl_files(dirs: List[Path]) -> List[Path]:
    return sorted({p.resolve() for d in dirs for p in d.rglob('*.uvl') if '__MACOSX' not in p.parts})


def collect(dirs: List[Path], workers: int, timeout: int, large_timeout: int) -> List[Dict]:
    files = uvl_files(dirs)
    small = [f for f in files if f.stat().st_size < LARGE_FILE_BYTES]
    large = [f for f in files if f.stat().st_size >= LARGE_FILE_BYTES]
    print(f'{len(files)} .uvl files ({len(large)} >= 1 MB, run 2 at a time)', flush=True)
    by_file: Dict[Path, Dict] = {}
    for batch, n, limit in ((small, workers, timeout), (large, min(2, workers), large_timeout)):
        with ThreadPoolExecutor(max_workers=n) as pool:
            for f, row in zip(batch, pool.map(lambda f: profile_in_subprocess(f, limit), batch)):
                by_file[f] = row
    rows = [by_file[f] for f in files]
    for f, row in zip(files, rows):
        row['source_path'], row['domain'] = source_and_domain(f)
        row['role'] = role_of(f)
        row['distance_to_target'] = distance_to_target(row.get('bias_size'))
    mark_same_profile(rows)
    return rows


_OLD_TIMEOUT = re.compile(r'^timeout after (\d+)s \(([\d.]+) MB file\)$')
INT_COLUMNS = {'n_features', 'n_relations', 'n_ctc', 'c_tau', 'bias_size', 'h_bin', 'h_grp', 'k',
               'n_ctc_features', 'ctc_requires', 'ctc_excludes', 'ctc_other', 'outside_bias',
               'outside_bias_conj', 'ctc_cnf_clauses_est', 'ctc_equiv_xor'}
FLOAT_COLUMNS = {'outside_bias_share', 'distance_to_target', 'profile_seconds'}


def read_table(csv_path: Path) -> List[Dict]:
    """A written candidates.csv back as rows typed like collect()'s."""
    rows = []
    for raw in csv.DictReader(csv_path.open()):
        row: Dict = {}
        for c, v in raw.items():
            if v == '':
                row[c] = None
            elif c in INT_COLUMNS:
                row[c] = int(v)
            elif c in FLOAT_COLUMNS:
                row[c] = float(v)
            elif v in ('True', 'False'):
                row[c] = v == 'True'
            else:
                row[c] = v
        m = _OLD_TIMEOUT.match(row.get('error') or '')
        if m:
            row['error'] = not_measured(int(m.group(1)), float(m.group(2)))
        rows.append(row)
    return rows


def finish(rows: List[Dict], files: List[Path], softvare_zip: Path) -> None:
    """Provenance columns for every row, and the text-level |B| bound where |B| is missing."""
    from apps.sosym_r2.provenance import annotate
    from apps.sosym_r2.text_bound import bias_lower_bound, ctc_features_text
    by_source = {source_and_domain(f)[0]: f for f in files}
    for r in rows:
        if r.get('bias_size') is None and (r.get('error') or '').startswith('not measured'):
            k = ctc_features_text(by_source[r['source_path']])
            r.update(k_text=k, bias_size_lower_bound=bias_lower_bound(k))
    annotate(rows, softvare_zip)


SIGNATURE = ('n_features', 'n_relations', 'n_ctc', 'k', 'bias_size',
             'ctc_requires', 'ctc_excludes', 'ctc_other')


def mark_same_profile(rows: List[Dict]) -> None:
    """Flag rows whose structural profile equals an earlier row's.

    data/fms rows are seen first, so a UVLHub copy of an evaluated or reference model
    (renamed or not) is demoted to that model's role and never counted as a candidate.
    Equal profiles do not prove identical files; the column says "same profile as".
    """
    rank = {'evaluated': 0, 'reference': 0, 'evaluated_copy': 1}
    order = sorted(rows, key=lambda r: (rank.get(r['role'], 2), r['source_path']))
    first: Dict[tuple, Dict] = {}
    for r in order:
        if not r.get('load_ok'):
            continue
        sig = tuple(r.get(c) for c in SIGNATURE)
        if sig in first:
            orig = first[sig]
            r['same_profile_as'] = orig['source_path']
            if orig['role'] in ('evaluated', 'reference') and r['role'] == 'candidate':
                r['role'] = f"{orig['role']}_copy"
            elif r['role'] == 'candidate':
                r['role'] = 'candidate_duplicate'
        else:
            first[sig] = r


def exclusion_counts(rows: List[Dict], role: str = 'candidate') -> Dict[str, int]:
    """How many rows of ``role`` each exclusion reason removes, alone and together."""
    from apps.sosym_r2.model_profile import EXCLUDE_DNF_BLOWUP, EXCLUDE_EQUIV_XOR
    counts = {'dnf_blowup_only': 0, 'equiv_xor_only': 0, 'both': 0, 'rows': 0}
    for r in rows:
        if r.get('role') != role:
            continue
        counts['rows'] += 1
        reasons = r.get('exclusion') or ''
        dnf, eqx = EXCLUDE_DNF_BLOWUP in reasons, EXCLUDE_EQUIV_XOR in reasons
        if dnf and eqx:
            counts['both'] += 1
        elif dnf:
            counts['dnf_blowup_only'] += 1
        elif eqx:
            counts['equiv_xor_only'] += 1
    return counts


def check_evaluated(rows: List[Dict]) -> List[str]:
    """Every mismatch with the paper's table, as a printable finding."""
    seen = {r['model']: r for r in rows if r['role'] == 'evaluated'}
    findings = []
    for name, expected in EVALUATED.items():
        r = seen.get(name)
        got = None if r is None else (r.get('n_features'), r.get('c_tau'), r.get('bias_size'))
        status = 'OK ' if got == expected else 'MISMATCH'
        print(f'  {status} {name:16s} paper {expected}  script {got}')
        if got != expected:
            findings.append(f'{name}: paper {expected}, script {got}')
    return findings


def write_outputs(rows: List[Dict], out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    rows = sorted(rows, key=lambda r: (r.get('bias_size') is None, r.get('bias_size') or 0,
                                       r['model']))
    with (out / 'candidates.csv').open('w', newline='') as fh:
        writer = csv.DictWriter(fh, fieldnames=COLUMNS, extrasaction='ignore', lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)
    if any(r.get('outside_detail') for r in rows):
        with (out / 'outside_bias.jsonl').open('w') as fh:
            for r in rows:
                if r.get('outside_detail'):
                    fh.write(json.dumps({'model': r['model'], 'source_path': r['source_path'],
                                         'outside': r['outside_detail']}) + '\n')
    md_cols = ['model', 'role', 'collection', 'family', 'domain', 'origin_kind',
               'n_features', 'c_tau', 'bias_size', 'bias_size_lower_bound', 'k',
               'ctc_requires', 'ctc_excludes', 'ctc_other', 'outside_bias',
               'outside_bias_share', 'satisfiable', 'ctc_equiv_xor', 'exclusion', 'source_path',
               'same_profile_as', 'error']
    lines = ['# Candidate feature models, sorted by |B|', '',
             'Generated by `apps/sosym_r2/candidate_table.py`; columns are defined in '
             '`apps/sosym_r2/README.md`. Full columns, including `origin_evidence`, '
             'in `candidates.csv`.',
             '', '| ' + ' | '.join(md_cols) + ' |', '|' + '---|' * len(md_cols)]
    for r in rows:
        cells = []
        for c in md_cols:
            v = r.get(c, '')
            if isinstance(v, int) and not isinstance(v, bool) and v >= 1000:
                v = f'{v:,}'
            cells.append(str(v if v is not None else '').replace('|', '\\|'))
        lines.append('| ' + ' | '.join(cells) + ' |')
    (out / 'candidates.md').write_text('\n'.join(lines) + '\n')


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('dirs', nargs='+', type=Path)
    ap.add_argument('--out', type=Path, default=REPO / 'data/results_sosym_r2/candidates')
    ap.add_argument('--workers', type=int, default=6)
    ap.add_argument('--timeout', type=int, default=600, help='seconds per model')
    ap.add_argument('--large-timeout', type=int, default=120,
                    help='seconds per model for files >= 1 MB (Linux-scale models)')
    ap.add_argument('--softvare-zip', type=Path, default=SOFTVARE_ZIP_LOCAL,
                    help='the SoftVarE zip, read for statistics/Overview.csv (provenance)')
    ap.add_argument('--from-csv', type=Path, default=None,
                    help='re-derive provenance/bound columns of this table instead of profiling')
    ap.add_argument('--check-evaluated', action='store_true',
                    help='exit 1 unless the five evaluated models match the paper')
    args = ap.parse_args()

    rows = read_table(args.from_csv) if args.from_csv else \
        collect(args.dirs, args.workers, args.timeout, args.large_timeout)
    finish(rows, uvl_files(args.dirs), args.softvare_zip)
    write_outputs(rows, args.out)
    failed = sum(1 for r in rows if not r.get('load_ok'))
    print(f'{len(rows)} rows ({failed} with a load error) -> {args.out}')
    for role in ('candidate', 'candidate_duplicate'):
        print(f'  exclusions among {role} rows: {exclusion_counts(rows, role)}')
    if args.check_evaluated:
        findings = check_evaluated(rows)
        if findings:
            print('ACCEPTANCE 1 FAILED:\n  ' + '\n  '.join(findings))
            return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
