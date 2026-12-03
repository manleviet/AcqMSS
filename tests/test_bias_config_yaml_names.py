"""Feature names survive the bias-config YAML round trip.

YAML 1.1 reads a plain ``On``/``Off``/``yes``/``no`` as a boolean and ``1.5`` as a
number, so a feature with such a name vanished from the bias and the ConGen pipeline
failed on the first example that mentioned it. Names that YAML would reinterpret are
now quoted; every other name keeps its bytes, so committed configs regenerate unchanged.
"""
from pathlib import Path

import pytest
import yaml

from apps.generate_bias_config import generate_yaml_content, process_model, yaml_name

REPO = Path(__file__).resolve().parents[1]
EVALUATED = ['REAL-FM-7', 'fqa', 'arcade-game', 'REAL-FM-4', 'busybox-1.18.0']


@pytest.mark.parametrize('name', ['Root', 'TurnOffAllUnnecessaryAnimation', 'a_b', 'X86_64',
                                  'Cart-Type', 'Off2'])
def test_plain_names_are_written_unchanged(name):
    assert yaml_name(name) == name


@pytest.mark.parametrize('name', ['Off', 'On', 'yes', 'No', 'y', 'true', 'null', '~', '1.5', '64',
                                  'a, b', 'x: y', '#c', '[z]', 'Grüße'])
def test_every_name_reads_back_as_the_same_string(name):
    text = generate_yaml_content(
        name='m', features=[name, 'B'], leaf_features=[name],
        hierarchical_candidates=[{'parent': name, 'children': [name, 'B'],
                                  'relationship_type': 'binary'},
                                 {'parent': 'B', 'children': [name],
                                  'relationship_type': 'binary'}],
        cross_tree_constraints=[], cross_tree_mode='extracted', cross_tree_features=[name, 'B'])
    data = yaml.safe_load(text)
    assert data['features'] == [name, 'B'] and data['leaf_features'] == [name]
    assert [c['parent'] for c in data['hierarchical_candidates']] == [name, 'B']
    assert [c['children'] for c in data['hierarchical_candidates']] == [[name, 'B'], [name]]
    assert data['cross_tree_candidates']['cross_tree_features'] == [name, 'B']


@pytest.mark.parametrize('stem', EVALUATED)
def test_evaluated_bias_configs_regenerate_byte_identical(stem, tmp_path):
    committed = REPO / 'data' / 'bias-config' / f'{stem}.yaml'
    mode = yaml.safe_load(committed.read_text())['cross_tree_candidates']['cross_tree_mode']
    out = tmp_path / f'{stem}.yaml'
    assert process_model(str(REPO / 'data' / 'fms' / f'{stem}.uvl'), output=str(out),
                         cross_tree_mode=mode)
    assert out.read_bytes() == committed.read_bytes()
