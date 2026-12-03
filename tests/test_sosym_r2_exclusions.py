"""Candidate-table selection: exclusions, provenance, the text-level |B| bound, the shortlist.

Two defects in flamapy's CTC-to-clause conversion, which the ConGen oracle uses, make a
model unusable for the evaluation until the flamapy 2.9 port of FmToDiagPysat:
``<=>``/XOR are mis-encoded, and DNF-shaped CTCs blow up under distribution. The other
columns tested here decide which of the remaining models the cost probe takes.
"""
import csv
import unicodedata
import zipfile
from pathlib import Path

import pytest
from flamapy.core.models.ast import AST, ASTOperation, Node

from apps.generate_bias_config import load_feature_model
from apps.generate_bias_config import extract_cross_tree_features
from apps.sosym_r2.candidate_table import exclusion_counts, read_table
from apps.sosym_r2.provenance import OVERVIEW_MEMBER, SOFTVARE, annotate
from apps.sosym_r2.shortlist import shortlist
from apps.sosym_r2.text_bound import bias_lower_bound, ctc_features_text
from apps.sosym_r2.ctc_forms import has_misencoded_operator
from apps.sosym_r2.model_profile import (EXCLUDE_DNF_BLOWUP, EXCLUDE_EQUIV_XOR, EXCLUSION_SEP,
                                         profile)
from apps.sosym_r2.ne_probe import covering_array_size, negative_counts
from apps.sosym_r2.run_probe import resolve_targets, unfinished

REPO = Path(__file__).resolve().parents[1]
FEATURES = ['a', 'b', 'c'] + [f'v{i}' for i in range(1, 9)]


def write_uvl(tmp_path: Path, constraints: list[str]) -> Path:
    body = ''.join(f'            {f}\n' for f in FEATURES)
    ctcs = ''.join(f'    {c}\n' for c in constraints)
    path = tmp_path / 'model.uvl'
    path.write_text(f'features\n    r\n        optional\n{body}constraints\n{ctcs}')
    return path


def exactly_one_dnf(names: list[str]) -> str:
    """``exactly one of names`` as a DNF: len(names)**len(names) distributive clauses."""
    return ' | '.join('(' + ' & '.join(n if n == t else f'!{n}' for n in names) + ')'
                      for t in names)


def test_nested_equivalence_counts_once_per_ctc(tmp_path):
    row = profile(write_uvl(tmp_path, ['(a <=> b) => c', 'a => b']))
    assert row['ctc_equiv_xor'] == 1
    assert row['exclusion'] == EXCLUDE_EQUIV_XOR


def test_two_equivalences_in_one_ctc_count_as_one_ctc(tmp_path):
    row = profile(write_uvl(tmp_path, ['!((a <=> b) & (b <=> c)) | a']))
    assert row['ctc_equiv_xor'] == 1


def test_plain_operators_are_not_flagged(tmp_path):
    row = profile(write_uvl(tmp_path, ['a => b', '(a & !c) | b', '!(a & b)']))
    assert row['ctc_equiv_xor'] == 0
    assert row['exclusion'] == ''


def test_xor_nested_in_an_ast_is_detected():
    # UVL has no XOR syntax; flamapy builds it only programmatically.
    xor = AST.create_binary_operation(ASTOperation.XOR, Node('a'), Node('b')).root
    ast = AST.create_binary_operation(ASTOperation.OR, Node(ASTOperation.NOT, xor), Node('c'))
    assert has_misencoded_operator(ast)
    assert not has_misencoded_operator(
        AST.create_binary_operation(ASTOperation.IMPLIES, Node('a'), Node('b')))


def test_dnf_blowup_and_equivalence_are_both_recorded(tmp_path):
    dnf = f'a => ({exactly_one_dnf([f"v{i}" for i in range(1, 9)])})'   # 8**8 clauses
    row = profile(write_uvl(tmp_path, [dnf, 'a <=> b']))
    assert row['satisfiable'] is None
    assert row['exclusion'].split(EXCLUSION_SEP) == [EXCLUDE_DNF_BLOWUP, EXCLUDE_EQUIV_XOR]


@pytest.mark.parametrize('stem', ['REAL-FM-7', 'fqa', 'arcade-game', 'REAL-FM-4',
                                  'busybox-1.18.0', 'ea2468', 'linux-2.6.33.3'])
def test_evaluation_models_have_no_equivalence_or_xor(stem):
    fm = load_feature_model(str(REPO / 'data' / 'fms' / f'{stem}.uvl'))
    assert sum(has_misencoded_operator(c.ast) for c in fm.get_constraints()) == 0


def test_counts_split_reasons_and_probe_skips_excluded_rows():
    base = {'role': 'candidate', 'load_ok': 'True', 'satisfiable': 'True', 'bias_size': '20000',
            'origin_kind': 'real-world', 'family': 'x/f'}
    rows = [dict(base, exclusion='', model='ok'),
            dict(base, exclusion=EXCLUDE_DNF_BLOWUP, model='dnf'),
            dict(base, exclusion=EXCLUDE_EQUIV_XOR, model='eqx'),
            dict(base, exclusion=EXCLUSION_SEP.join([EXCLUDE_DNF_BLOWUP, EXCLUDE_EQUIV_XOR]),
                 model='both'),
            dict(base, role='candidate_duplicate', exclusion=EXCLUDE_EQUIV_XOR, model='dup')]
    assert exclusion_counts(rows) == {'dnf_blowup_only': 1, 'equiv_xor_only': 1,
                                      'both': 1, 'rows': 4}
    assert resolve_targets(rows, ['x/f:ok']) == [rows[0]]
    for spec in ('x/f:dnf', 'x/f:eqx', 'x/f:both', 'x/f:dup', 'y/f:ok'):
        with pytest.raises(SystemExit):
            resolve_targets(rows, [spec])


EVALUATION_STEMS = ['REAL-FM-7', 'fqa', 'arcade-game', 'REAL-FM-4', 'busybox-1.18.0', 'ea2468',
                    'linux-2.6.33.3']


@pytest.mark.parametrize('stem', EVALUATION_STEMS)
def test_text_count_of_ctc_features_matches_flamapy(stem):
    uvl = REPO / 'data' / 'fms' / f'{stem}.uvl'
    assert ctc_features_text(uvl) == len(extract_cross_tree_features(load_feature_model(str(uvl))))


def test_text_count_ignores_attributes_numbers_and_undeclared_tokens(tmp_path):
    uvl = tmp_path / 'm.uvl'
    uvl.write_text('features\n    r\n        optional\n            "a b" {cost 3}\n'
                   '            Integer c\n            d cardinality [1..2]\n'
                   'constraints\n    "a b" => d\n    c.cost > 2 | undeclared\n    sum(cost) < 10\n')
    assert ctc_features_text(uvl) == 2
    assert bias_lower_bound(2) == 3 and bias_lower_bound(184) > 50_000 >= bias_lower_bound(183)


def softvare_zip(tmp_path: Path) -> Path:
    header = 'Name;Origin;Year;Keywords;Publication;Source;DescribingPath'
    lines = [header,
             "Linux;Berger2013;2013;['Automatic', 'KConfig'];doi:x;src:x;systems_software/Linux/Berger2013",
             "Linux;Berger2013b;2014;[];doi:y;src:y;systems_software/Linux/Berger2013b",
             "uClibc;Knüppel2017;2017;['Manual'];doi:z;src:z;systems_software/uClibc/Knüppel2017"]
    path = tmp_path / 'sv.zip'
    with zipfile.ZipFile(path, 'w') as zf:
        zf.writestr(OVERVIEW_MEMBER, '\n'.join(lines))
    return path


def test_provenance_matches_the_longest_overview_entry(tmp_path):
    member = f'x.zip!/{SOFTVARE}/feature_models/uvl/systems_software'
    rows = [{'source_path': f'{member}/Linux/Berger2013b-v2.uvl', 'role': 'candidate'},
            {'source_path': f'{member}/Linux/Berger2013-2.6.uvl', 'role': 'candidate'},
            {'source_path': unicodedata.normalize('NFD', f'{member}/uClibc/Knüppel2017.uvl'),
             'role': 'candidate'},
            {'source_path': f'{member}/Linux/Nobody2020.uvl', 'role': 'candidate'},
            {'source_path': 'llm-ao/data/0-feature_models/uvlhub_bulk/dataset_20/uvl/m.uvl',
             'role': 'candidate'},
            {'source_path': 'data/fms/fqa.uvl', 'role': 'evaluated'}]
    annotate(rows, softvare_zip(tmp_path))
    assert [r['origin_evidence'].split(': ')[1].split(' ')[0] for r in rows[:3]] == \
        ['Berger2013b', 'Berger2013', 'Knüppel2017']
    assert {r['family'] for r in rows[:2]} == {'systems_software/Linux'}
    assert [r['origin_kind'] for r in rows] == ['real-world'] * 3 + ['unknown'] * 2 + ['real-world']
    assert rows[4]['collection'] == 'UVLHub' and rows[4]['family'] == 'UVLHub/dataset_20'


def test_reread_table_marks_timeouts_as_not_measured(tmp_path):
    path = tmp_path / 'c.csv'
    with path.open('w', newline='') as fh:
        w = csv.DictWriter(fh, fieldnames=['model', 'bias_size', 'load_ok', 'error'])
        w.writeheader()
        w.writerow({'model': 'big', 'bias_size': '', 'load_ok': 'False',
                    'error': 'timeout after 120s (2.6 MB file)'})
        w.writerow({'model': 'ok', 'bias_size': '14076', 'load_ok': 'True', 'error': ''})
    big, ok = read_table(path)
    assert big['error'] == 'not measured (timeout 120 s, run under parallel load); 2.6 MB file'
    assert big['bias_size'] is None and ok['bias_size'] == 14076 and ok['load_ok'] is True


def test_shortlist_takes_one_model_per_family_and_spreads_over_bias_bands():
    def row(model, family, b, share, origin='real-world', **kw):
        return dict(dict(model=model, family=family, bias_size=str(b), outside_bias_share=str(share),
                         origin_kind=origin, role='candidate', load_ok='True', satisfiable='True',
                         exclusion=''), **kw)
    rows = [row('s1', 'x/soletta', 15_000, 0.2), row('s2', 'x/soletta', 16_000, 0.1),
            row('lo', 'x/a', 11_000, 0.0), row('toy', 'systems_software/ToyBox', 12_000, 0.0),
            row('mid', 'x/b', 20_000, 0.3), row('hi', 'x/c', 40_000, 0.5),
            row('uvl', 'UVLHub/dataset_20', 13_000, 0.0, origin='unknown'),
            row('out', 'x/d', 60_000, 0.0), row('dnf', 'x/e', 14_000, 0.0, exclusion='DNF')]
    assert [r['model'] for r in shortlist(rows, size=4)] == ['lo', 'mid', 'hi', 's2']
    assert [r['model'] for r in shortlist(rows)] == ['lo', 'mid', 'hi', 's2', 'toy']


# Committed per-strategy |E-| of the five evaluated models (data/examples/*.json).
COMMITTED_NEGATIVES = {
    'REAL-FM-7': (14, {'rs_m': 1, '2cov': 9, 'ff': 3}),
    'fqa': (179, {'rs_m': 1, '2cov': 16, 'ff': 7}),
    'arcade-game': (65, {'rs_m': 1, '2cov': 13, 'ff': 5}),
    'REAL-FM-4': (291, {'rs_m': 1, '2cov': 17, 'ff': 7}),
    'busybox-1.18.0': (854, {'rs_m': 2, '2cov': 21, 'ff': 9}),
}


@pytest.mark.parametrize('stem', COMMITTED_NEGATIVES)
def test_rule_based_negative_counts_never_undercount_the_committed_sets(stem):
    import json
    n, small = COMMITTED_NEGATIVES[stem]
    counts = negative_counts(n)
    for strategy, committed in small.items():
        assert counts[strategy] >= committed
    for strategy in ('rs_1n', 'rs_2n', 'rs_3n'):
        data = json.loads((REPO / 'data' / 'examples' / f'{stem}_{strategy}.json').read_text())
        assert counts[strategy] == len(data['negative'])


def test_covering_array_size_matches_known_optima():
    assert [covering_array_size(n) for n in (3, 4, 10, 11, 15, 16, 35, 36)] == \
        [4, 5, 6, 7, 7, 8, 8, 9]


def test_unfinished_probe_reports_what_was_measured(tmp_path):
    log = tmp_path / 'progress.jsonl'
    log.write_text('\n'.join([
        '{"stage": "setup", "t": 1, "n_features": 100, "generatene_runs_full_protocol": 200}',
        '{"stage": "examples", "t": 2, "kb_positives": 180}',
        '{"stage": "negative", "t": 3, "index": 1, "seconds": 30.0}',
        '{"stage": "negative", "t": 4, "index": 2, "seconds": 60.0}']))
    res = unfinished(log, 1800)
    assert res['status'] == 'not finished' and res['stages_reached'] == 'setup > examples'
    assert res['negatives_timed'] == 2 and res['rate_s_per_negative'] == 45.0
    assert res['projected_preprocessing_hours'] == 2.5
    nothing = unfinished(tmp_path / 'missing.jsonl', 1800)
    assert nothing['negatives_timed'] == 0 and 'projected_preprocessing_hours' not in nothing


def test_cve_family_is_kept_but_marked_generated(tmp_path):
    zpath = tmp_path / 'sv.zip'
    with zipfile.ZipFile(zpath, 'w') as zf:
        zf.writestr(OVERVIEW_MEMBER, 'Name;Origin;Year;Keywords;Publication;Source;DescribingPath\n'
                                     'CVE;VarelaVaca2020;2020;[];doi:v;src:v;security/CVE/VarelaVaca2020')
    row = {'source_path': f'x.zip!/{SOFTVARE}/feature_models/uvl/security/CVE/VarelaVaca2020-2015-1.uvl',
           'role': 'candidate'}
    annotate([row], zpath)
    assert row['origin_kind'] == 'generated' and 'VarelaVaca2020' in row['origin_evidence']


DECIDED_PROBE_MODELS = ['finance/decisional:Mendonca2009',
                        'deep_learning/cnn-architecture:Ghamizi2019-light',
                        'database/berkeleydb:Hierons2020',
                        'systems_software/windows:Mendonca2009-7',
                        'systems_software/ubuntu:Mendonca2009-1204',
                        'systems_software/uClibc:Knüppel2017',
                        'systems_software/soletta:Pett2023-2015-06-30_18-40-26']


def test_committed_table_shortlist_is_the_seven_decided_models():
    table = REPO / 'data' / 'results_sosym_r2' / 'candidates' / 'candidates.csv'
    rows = list(csv.DictReader(table.open()))
    picked = [f"{r['family']}:{r['model']}" for r in shortlist(rows, size=7)]
    assert [unicodedata.normalize('NFC', p) for p in picked] == DECIDED_PROBE_MODELS
    assert len(resolve_targets(rows, DECIDED_PROBE_MODELS)) == 7
