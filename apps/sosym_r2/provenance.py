"""Where a model comes from: collection, family, and whether it is a real-world model.

* ``collection``: ``data/fms``, ``UVLHub`` or ``SoftVarE``.
* ``family``: the unit near-duplicates and version series share. For SoftVarE it is
  ``<domain>/<system>`` from the benchmark layout, so every version of a history and
  every extraction of one system (e.g. Linux by Berger2013, Nieke2022, Pett2019) is one
  family. For UVLHub it is the uploaded dataset, the only grouping the bulk download keeps.
* ``origin_kind`` / ``origin_evidence``: ``real-world`` only where a source says so.
  SoftVarE describes itself as a collection of real-world feature models and records
  per family its origin paper, keywords (``Manual``, ``KConfig``, ``Automatic``...),
  publication and source in ``statistics/Overview.csv``; that row is the evidence.
  Families listed in ``GENERATED_FAMILIES`` are ``generated``: built by a tool from other
  data rather than modelled from a configurable system, which the study does not
  count as a real-world model. The UVLHub bulk download carries no dataset metadata,
  so its models are ``unknown``.
"""
from __future__ import annotations

import csv
import io
import unicodedata
import zipfile
from pathlib import Path
from typing import Dict, List, Optional

SOFTVARE = 'SoftVarE-Group-feature-model-benchmark'
OVERVIEW_MEMBER = f'{SOFTVARE}/statistics/Overview.csv'
UVL_ROOT = f'{SOFTVARE}/feature_models/uvl/'

GENERATED_FAMILIES = {
    'security/CVE': 'generated per CVE from vulnerability data by AMADEUS (VarelaVaca2020)',
}

FMS_EVIDENCE = {'evaluated': "one of the paper's five evaluated models",
                'reference': "reference model of the paper's evaluation"}


def _nfc(s: str) -> str:
    return unicodedata.normalize('NFC', s)   # zip members on macOS may be NFD (Knüppel)


def load_softvare_overview(zip_path: Path) -> Dict[str, Dict[str, str]]:
    """Overview.csv rows keyed by DescribingPath (``<domain>/<system>/<Origin>``)."""
    with zipfile.ZipFile(zip_path) as zf:
        text = zf.read(OVERVIEW_MEMBER).decode('utf-8')
    return {_nfc(r['DescribingPath']): r for r in csv.DictReader(io.StringIO(text), delimiter=';')}


def softvare_entry(member: str, overview: Dict[str, Dict[str, str]]) -> Optional[Dict[str, str]]:
    """The Overview row describing a uvl member path (longest DescribingPath prefix)."""
    rel = _nfc(member.split(UVL_ROOT, 1)[1].rsplit('.uvl', 1)[0])
    hits = [p for p in overview if rel == p or rel.startswith(p + '-')]
    return overview[max(hits, key=len)] if hits else None


def describe(row: Dict, overview: Dict[str, Dict[str, str]]) -> Dict[str, str]:
    source = row['source_path']
    if '!/' in source:
        member = source.split('!/', 1)[1]
        domain, system = _nfc(member.split(UVL_ROOT, 1)[1]).split('/')[:2]
        entry = softvare_entry(member, overview)
        if entry is None:
            return dict(collection='SoftVarE', family=f'{domain}/{system}', origin_kind='unknown',
                        origin_evidence='no Overview.csv row for this file')
        keywords = entry['Keywords'].strip('[]').replace("'", '') or 'none'
        family = f'{domain}/{system}'
        evidence = (f"SoftVarE Overview.csv: {entry['Origin']} ({entry['Year']}), "
                    f"keywords {keywords}, {entry['Publication']}, {entry['Source']}")
        generated = GENERATED_FAMILIES.get(family)
        return dict(collection='SoftVarE', family=family,
                    origin_kind='generated' if generated else 'real-world',
                    origin_evidence=f'{generated}; {evidence}' if generated else evidence)
    if source.startswith('llm-ao/') and 'uvlhub' in source:
        dataset = next((p for p in source.split('/') if p.startswith('dataset_')), 'unknown')
        return dict(collection='UVLHub', family=f'UVLHub/{dataset}', origin_kind='unknown',
                    origin_evidence='UVLHub bulk download keeps no dataset metadata')
    stem = Path(source).stem
    role = row.get('role', '').replace('_copy', '')
    return dict(collection='data/fms', family=stem,
                origin_kind='real-world' if role in FMS_EVIDENCE else 'unknown',
                origin_evidence=FMS_EVIDENCE.get(role, ''))


def annotate(rows: List[Dict], softvare_zip: Path) -> None:
    overview = load_softvare_overview(softvare_zip)
    for r in rows:
        r.update(describe(r, overview))
