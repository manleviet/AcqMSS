"""Scoring the same knowledge base twice must serialise to the same bytes.

The description tier compares sets of description strings, and Python randomises string
hashes per process (PYTHONHASHSEED). A list taken straight from such a set comes out in a
different order in every process, so a re-scored file differed byte for byte while every
metric stayed the same. Each run below is its own process with its own hash seed.
"""
import json
import os
import subprocess
import sys

import pytest

from tests.resource_paths import REPO_ROOT

ENABLED_TESTS = {
    'reproducible_across_hash_seeds': True,
}

# A few REAL-FM-7 constraints: most of the ground truth is missed, so every tier's fn
# list has many entries whose order can vary.
KB = ['c23', 'c4', 'c162']

SCRIPT = """
import json, sys
from conacq.eval.kb_comparator import ComparationStrategy, KBComparator
from conacq.eval.result_loader import ConGenResultData
from tests.resource_paths import BIAS_PATH, FM_PATH
comparator = KBComparator.from_files(FM_PATH, BIAS_PATH)
kb = sys.argv[1].split(',')
data = ConGenResultData(kb_constraints=kb, n_bias=295, n_kb=len(kb), bg_clauses=[[1]])
tiers = [ComparationStrategy.DESCRIPTION, ComparationStrategy.CLAUSE,
         ComparationStrategy.SEMANTIC]
# to_enriched_dict is what run_compare writes into a fold's evaluation block.
print(json.dumps({t.value: comparator.compare(data, t).to_enriched_dict(comparator.bias)
                  for t in tiers}))
"""


def _score_in_process(hash_seed: str) -> str:
    env = dict(os.environ, PYTHONHASHSEED=hash_seed, PYTHONPATH=str(REPO_ROOT))
    return subprocess.run([sys.executable, '-c', SCRIPT, ','.join(KB)], cwd=REPO_ROOT,
                          env=env, capture_output=True, text=True, check=True).stdout


@pytest.mark.skipif(not ENABLED_TESTS['reproducible_across_hash_seeds'], reason="disabled")
def test_scoring_is_byte_identical_across_hash_seeds():
    outputs = {seed: _score_in_process(seed) for seed in ('1', '2', '3')}
    assert outputs['1'] == outputs['2'] == outputs['3']

    scored = json.loads(outputs['1'])
    descriptions = [e['description'] for e in scored['description']['fn']]
    assert len(descriptions) > 10, 'too few misses for the order to be at risk'
    assert descriptions == sorted(descriptions)
    clauses = [json.loads(e['description']) for e in scored['clause']['fn']]
    assert len(clauses) > 1
    assert clauses == sorted(clauses)
