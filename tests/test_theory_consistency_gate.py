"""A delivered theory that contradicts the root axiom is unusable: flagged, never scored.

Such a theory entails every clause, so the semantic tier would score its recall 1.0
while it accepts no configuration at all. The gate checks KB ∪ NE ∪ bg ∪ {root}
(plus QuAcq's fallback clauses where a fold has them), leaves an unusable fold out of
every quality mean, and records the flag in every new fold, through save and resume.
"""
import json
import subprocess
import sys
from pathlib import Path

import pytest

from apps.run_compare import compute_summary, get_strategies, run_config_mode, theory_is_usable
from conacq.bias import BiasIO
from conacq.eval.cv_partials import load_partials, partial_filename
from conacq.eval.theory_consistency import consistent_with_root, is_usable, unusable_evaluation
from tests.resource_paths import DATA_DIR, REPO_ROOT

ENABLED_TESTS = {
    'root_negating_theory': True,
    'unusable_fold_not_scored': True,
    'r1_unusable_folds': True,
    'new_run_records_consistency': True,
    'all_unusable_summary_undefined': True,
}

R1 = DATA_DIR / 'results_sosym_r1'
KB_STEMS = ('REAL-FM-4', 'REAL-FM-7', 'arcade-game', 'busybox-1.18.0', 'fqa')

# The SoSyM-R1 rows of feat/conmin-r1 7a827e6:data/results_conmin_r1/consistency_check.csv
# with consistent_with_root = 0: (kb, method, sampling, fold). All ConGen 2cov, all with
# no positive training example. Without the NE clauses the count would be 6.
R1_UNUSABLE = {
    ('REAL-FM-7', 'congen', '2cov', 0), ('REAL-FM-7', 'congen', '2cov', 1),
    ('REAL-FM-7', 'congen', '2cov', 2), ('arcade-game', 'congen', '2cov', 0),
    ('REAL-FM-4', 'congen', '2cov', 0), ('busybox-1.18.0', 'congen', '2cov', 0),
    ('busybox-1.18.0', 'congen', '2cov', 1), ('busybox-1.18.0', 'congen', '2cov', 2),
}
R1_FOLDS = 252


@pytest.mark.skipif(not ENABLED_TESTS['root_negating_theory'], reason="disabled")
def test_root_negating_theory_is_inconsistent():
    assert consistent_with_root([[-1]]) is False
    assert consistent_with_root([[-2, 3], [1, 2]], bg_clauses=[[1]]) is True
    # A ¬e⁻ clause can be what contradicts the root: the KB alone is fine.
    assert consistent_with_root([[2]], ne_clauses=[[-1, -2]]) is False
    assert consistent_with_root([[2]], ne_clauses=[[-1, -2]], root_var=3) is True


def _stored_fold(name: str, index: int) -> dict:
    return json.loads((R1 / 'congen' / name).read_text())['folds'][index]


@pytest.mark.skipif(not ENABLED_TESTS['unusable_fold_not_scored'], reason="disabled")
def test_unusable_fold_is_not_scored(tmp_path):
    """Config mode on a two-fold file whose fold 0 contradicts the root."""
    bad = _stored_fold('REAL-FM-7_2cov_cv_incremental.json', 0)      # unusable in R1
    good = _stored_fold('REAL-FM-7_rs_1n_cv_incremental.json', 0)
    bad['fold_index'], good['fold_index'] = 0, 1
    cv_file = tmp_path / 'REAL-FM-7_gate_cv_incremental.json'
    cv_file.write_text(json.dumps({'n_folds': 2, 'folds': [bad, good],
                                   'intersected_kb': {}}))
    config = tmp_path / 'compare.toml'
    config.write_text(f"""
[general]
verbose = false

[compare]
strategy = "all"

[[models]]
name = "REAL-FM-7_gate"
oracle = "{DATA_DIR / 'fms' / 'REAL-FM-7.uvl'}"
bias = "{DATA_DIR / 'bias' / 'REAL-FM-7-bias.json'}"
kb_dir = "{cv_file}"
""")
    run_config_mode(str(config), verbose=False)
    out = json.loads(cv_file.read_text())

    ev0, ev1 = out['folds'][0]['evaluation'], out['folds'][1]['evaluation']
    assert ev0['usable'] is False
    assert ev0['unusable_reason'] == 'inconsistent_with_root'
    assert not {'description', 'clause', 'semantic', 'exact_equiv'} & set(ev0)
    assert is_usable(out['folds'][1])

    summary = out['summary']
    assert summary['n_unusable'] == 1
    for tier in ('description', 'clause', 'semantic'):
        for key in ('precision', 'recall', 'f1_score'):
            assert summary[tier][key]['mean'] == round(ev1[tier]['metrics'][key], 6), \
                f'{tier} {key}'
        assert summary[tier]['n_precision_defined'] == 1
    assert summary['exact_equiv']['scored'] == 1


@pytest.mark.skipif(not ENABLED_TESTS['all_unusable_summary_undefined'], reason="disabled")
def test_summary_of_an_all_unusable_cell_is_undefined_not_zero():
    """Every fold unusable: P, R and F1 are all undefined. A 0.0 would read as measured."""
    folds = [{'fold_index': i, 'evaluation': unusable_evaluation('test')} for i in range(3)]
    summary = compute_summary({'folds': folds}, get_strategies('all'))
    assert summary['n_unusable'] == 3
    for tier in ('description', 'clause', 'semantic'):
        for key in ('precision', 'recall', 'f1_score'):
            assert summary[tier][key] == {'mean': None, 'std': None}, f'{tier} {key}'
        assert summary[tier]['n_precision_defined'] == 0
    assert summary['exact_equiv'] == {'attained': 0, 'scored': 0}


def _unit_of(path: Path) -> tuple:
    head, _, mode = path.stem.partition('_cv_incremental')
    stem = next(s for s in KB_STEMS if head.startswith(s + '_'))
    return stem, (mode.lstrip('_') or 'congen'), head[len(stem) + 1:]


@pytest.mark.skipif(not ENABLED_TESTS['r1_unusable_folds'], reason="disabled")
def test_r1_unusable_folds_match_diagnostic():
    """Over the 252 stored R1 folds the gate flags exactly the 8 diagnostic rows."""
    biases = {s: BiasIO.load_from_json(DATA_DIR / 'bias' / f'{s}-bias.json')
              for s in KB_STEMS}
    flagged, n = set(), 0
    for path in sorted((R1 / 'congen').glob('*.json')) + \
            sorted((R1 / 'interactive').glob('*.json')):
        stem, method, sampling = _unit_of(path)
        for fold in json.loads(path.read_text())['folds']:
            n += 1
            if not theory_is_usable(fold, biases[stem]):
                flagged.add((stem, method, sampling, fold['fold_index']))
    assert n == R1_FOLDS
    assert flagged == R1_UNUSABLE


CV_CONFIG = """
[general]
seed = 42
output_dir = "MUST_PASS_-o"
verbose = false

[evaluation]
algorithm = "congen"
n_folds = 3
solver_name = "glucose4"
solver_mode = "incremental"
shuffle_bias = true

[[models]]
name = "REAL-FM-7_2cov"
oracle = "data/fms/REAL-FM-7.uvl"
bias = "data/bias/REAL-FM-7-bias.json"
examples = "data/examples/REAL-FM-7_2cov.json"
folds_path = "data/folds/REAL-FM-7_2cov_folds.json"
"""


def _run_cv(config: Path, out_dir: Path, *extra) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, '-m', 'apps.run_cv', str(config), '-o', str(out_dir), *extra],
        cwd=REPO_ROOT, capture_output=True, text=True)


@pytest.mark.skipif(not ENABLED_TESTS['new_run_records_consistency'], reason="disabled")
@pytest.mark.slow
def test_new_congen_run_records_consistency(tmp_path):
    """REAL-FM-7 2cov fold 0 (no positive example, unusable in R1) records False in its
    partial, in the merged CV file, and after a resume restores it from the partial."""
    config = tmp_path / 'cv.toml'
    config.write_text(CV_CONFIG)
    out = tmp_path / 'out'

    proc = _run_cv(config, out, '--folds', '0')
    assert proc.returncode == 0, proc.stderr
    partials = out / 'congen' / 'partials'
    partial = json.loads(
        (partials / partial_filename('REAL-FM-7_2cov', 'incremental', 0)).read_text())
    assert partial['fold']['consistent_with_root'] is False

    restored = load_partials(partials, 'REAL-FM-7_2cov', 'incremental', 'congen', 3)
    assert restored[0].consistent_with_root is False
    assert restored[0].to_dict()['consistent_with_root'] is False

    # The second window computes folds 1 and 2 and restores fold 0 from its partial.
    proc = _run_cv(config, out, '--folds', '1,2')
    assert proc.returncode == 0, proc.stderr
    merged = json.loads((out / 'congen' / 'REAL-FM-7_2cov_cv_incremental.json').read_text())
    flags = [f.get('consistent_with_root') for f in merged['folds']]
    assert flags[0] is False
    assert all(isinstance(v, bool) for v in flags)
