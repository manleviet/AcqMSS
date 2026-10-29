"""desc_norm: the raw flamapy form of a 2-literal cross-tree constraint written `A | !B` is read as
`B requires A`; every other description is unchanged, and with identity normalisation the
computation equals the shipped description tier."""
from pathlib import Path

import pytest

from apps.conmin_r1.description_tier_normalized import normalize, prf


def test_normalize_two_literal_raw_requires():
    assert normalize('(Constraint 0) OR[TimeAware][NOT[BatteryStatus][]]') == \
        'BatteryStatus requires TimeAware'


@pytest.mark.parametrize('desc', [
    'BatteryStatus requires TimeAware', 'a excludes b', 'jplug --mandatory--> interface',
    '(Constraint 3) OR[OR[NOT[Previouslyvisitedpages][]][Locallyvisitedpages]][Externalreferringpages]'])
def test_normalize_leaves_other_descriptions(desc):
    assert normalize(desc) == desc


def test_fqa_target_constructs_reach_full_normalised_recall():
    if not Path('data/fms/fqa.uvl').exists():
        pytest.skip('missing test data')
    import json
    bias = json.loads(Path('data/bias/fqa-bias.json').read_text())['constraints']
    every = [c['id'] for c in bias]
    assert prf(every, 'fqa', normalise=False)[1] == pytest.approx(94 / 102)
    assert prf(every, 'fqa')[1] == 1.0
