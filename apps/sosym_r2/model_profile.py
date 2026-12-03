"""One feature model -> one candidate-table row (plus the constraints outside the bias).

|C_tau| is counted as the paper's "Summary of feature models" table counts it: one per
flamapy relationship (a group is ONE relationship) plus one per cross-tree constraint.

|B| is produced by the paper's own pipeline, not by a re-derivation of it: the YAML is
rendered by ``apps.generate_bias_config`` and the candidates by
``conacq.bias.BiasGenerator``. Cross-tree pairs are taken among the features occurring
in at least one CTC (mode ``extracted``), except where the committed evaluation config
of a ``data/fms`` model says otherwise (REAL-FM-7 pairs all 14 features). Above
``MATERIALIZE_CAP`` the bias is not materialized and the closed form
2(h_bin + h_grp) + 3 C(k,2) is reported instead, flagged in ``bias_source``: the
generator needs ~10 min and ~1 GB at |B| ~ 100k, which over ~1,500 such models is
days. The closed form equals the generator's count on every materialized model, and
the cost probe re-materializes the bias of every model it selects, so each probed
|B| is still the generator's (``run_probe`` reports both).

``exclusion`` lists why the ConGen pipeline cannot take the model as it stands, both
from flamapy 2.6.0.dev4's CTC-to-clause conversion that the oracle uses: a DNF-shaped
CTC whose distributive CNF exceeds ``CNF_CLAUSE_CAP`` clauses (``ctc_cnf_clauses_est``;
SAT is then not run), and any CTC with ``<=>``/XOR anywhere in its AST
(``ctc_equiv_xor``), which flamapy mis-encodes. With ``ctc_equiv_xor > 0`` the
``satisfiable`` column is flamapy's answer for that weaker encoding.

    python -m apps.sosym_r2.model_profile data/fms/fqa.uvl     # prints the row as JSON
"""
from __future__ import annotations

import json
import math
import sys
import tempfile
import time
from pathlib import Path
from typing import Any, Dict, Optional

import yaml

REPO = Path(__file__).resolve().parents[2]
EVAL_FMS_DIR = REPO / 'data' / 'fms'
EVAL_BIAS_CONFIG_DIR = REPO / 'data' / 'bias-config'
MATERIALIZE_CAP = 20_000
# Above this many (estimated) CTC clauses flamapy's CNF conversion does not finish in
# minutes, and neither would the ConGen oracle, which encodes CTCs the same way.
CNF_CLAUSE_CAP = 100_000

# Reasons a model cannot be selected (``exclusion`` column, joined by EXCLUSION_SEP). Both defects
# are in how flamapy 2.6.0.dev4 turns CTCs into clauses, which the ConGen oracle uses;
# both fixes are deferred to the flamapy 2.9 port of ../explanation's FmToDiagPysat.
EXCLUDE_DNF_BLOWUP = (f'DNF blowup: CTCs need > {CNF_CLAUSE_CAP:,} clauses in flamapy CNF; '
                      'deferred to the 2.9 port')
EXCLUDE_EQUIV_XOR = 'flamapy 2.6.0.dev4 mis-encodes <=>/XOR; deferred to the 2.9 port'
EXCLUSION_SEP = ' | '   # the reasons themselves contain '; '


def committed_cross_tree_mode(uvl: Path) -> Optional[str]:
    """The cross_tree_mode of the committed evaluation config, for data/fms models only."""
    if uvl.resolve().parent != EVAL_FMS_DIR.resolve():
        return None
    cfg = EVAL_BIAS_CONFIG_DIR / f'{uvl.stem}.yaml'
    if not cfg.exists():
        return None
    data = yaml.safe_load(cfg.read_text())
    return data.get('cross_tree_candidates', {}).get('cross_tree_mode')


def render_bias_yaml(fm, name: str, mode: str) -> str:
    """The exact YAML apps/generate_bias_config.py writes for this model."""
    from apps import generate_bias_config as gbc
    return gbc.generate_yaml_content(
        name=name,
        features=[f.name for f in fm.get_features()],
        leaf_features=gbc.extract_leaf_features(fm),
        hierarchical_candidates=gbc.extract_hierarchical_candidates(fm),
        cross_tree_constraints=gbc.extract_cross_tree_constraints(fm),
        cross_tree_mode=mode,
        cross_tree_features=gbc.extract_cross_tree_features(fm) if mode == 'extracted' else None,
    )


def generate_bias(yaml_text: str):
    """Run the generator on the rendered YAML; returns the Bias object."""
    from conacq.bias import BiasConfigLoader, BiasGenerator
    with tempfile.NamedTemporaryFile('w', suffix='.yaml', delete=False) as fh:
        fh.write(yaml_text)
        path = fh.name
    try:
        return BiasGenerator(BiasConfigLoader.load(path)).generate_bias()
    finally:
        Path(path).unlink(missing_ok=True)


def is_satisfiable(fm) -> bool:
    from flamapy.metamodels.pysat_metamodel.operations import PySATSatisfiable
    from flamapy.metamodels.pysat_metamodel.transformations import FmToPysat
    sat_model = FmToPysat(fm).transform()
    return bool(PySATSatisfiable().execute(sat_model).get_result())


def profile(uvl: Path) -> Dict[str, Any]:
    from apps.generate_bias_config import load_feature_model, extract_cross_tree_features
    from apps.sosym_r2.ctc_forms import (classify_ctc, cnf_clause_estimate,
                                         has_misencoded_operator, relation_in_bias)

    row: Dict[str, Any] = {'model': uvl.stem, 'source_path': str(uvl)}
    t0 = time.perf_counter()
    try:
        fm = load_feature_model(str(uvl))
    except Exception as exc:  # flamapy raises bare Exceptions on malformed UVL
        row.update(load_ok=False, error=f'load: {type(exc).__name__}: {exc}'[:300])
        return row
    row['load_ok'] = True

    relations = [r for r in fm.get_relations() if r.children]
    ctcs = fm.get_constraints()
    ctc_features = extract_cross_tree_features(fm)
    row.update(n_features=len(fm.get_features()), n_relations=len(relations),
               n_ctc=len(ctcs), c_tau=len(relations) + len(ctcs),
               n_ctc_features=len(ctc_features))

    forms = {'requires': 0, 'excludes': 0, 'other': 0}
    outside: list = []
    ctc_outside_conj = 0
    for ctc in ctcs:
        form, conj_ok, note = classify_ctc(ctc.ast.root, ctc.get_features())
        forms[form] += 1
        if form == 'other':
            outside.append({'kind': 'ctc', 'constraint': ctc.ast.pretty_str(),
                            'conj_expressible': conj_ok, 'note': note})
            ctc_outside_conj += not conj_ok
    rel_outside = [r for r in relations if not relation_in_bias(r)]
    for r in rel_outside:
        outside.append({'kind': 'relationship',
                        'constraint': f'{r.parent.name} -> [{r.card_min}..{r.card_max}] '
                                      f'{[c.name for c in r.children]}',
                        'conj_expressible': False, 'note': 'cardinality/mutex group'})
    row.update(ctc_requires=forms['requires'], ctc_excludes=forms['excludes'],
               ctc_other=forms['other'],
               outside_bias=len(outside),
               outside_bias_share=round(len(outside) / row['c_tau'], 4) if row['c_tau'] else 0.0,
               outside_bias_conj=len(rel_outside) + ctc_outside_conj)

    mode = committed_cross_tree_mode(uvl) or 'extracted'
    h_bin = sum(1 for r in relations if not (r.is_or() or r.is_alternative()))
    h_grp = len(relations) - h_bin
    k = len(fm.get_features()) if mode == 'all' else len(ctc_features)
    # Generator rule: 2 candidates per group, 2 per child of any other relationship
    # (mutex/cardinal fall through to "binary"), 3 per unordered pair of the k features.
    hierarchical = sum(2 if (r.is_or() or r.is_alternative()) else 2 * len(r.children)
                       for r in relations)
    closed_form = hierarchical + 3 * math.comb(k, 2)
    row.update(cross_tree_mode=mode, h_bin=h_bin, h_grp=h_grp, k=k,
               bias_closed_form=closed_form)
    if closed_form <= MATERIALIZE_CAP:
        bias = generate_bias(render_bias_yaml(fm, uvl.stem, mode))
        row.update(bias_size=len(bias.constraints), bias_source='generator')
    else:
        row.update(bias_size=closed_form, bias_source='closed_form')

    cnf_est = sum(cnf_clause_estimate(c.ast.root)[0] for c in ctcs)
    equiv_xor = sum(1 for c in ctcs if has_misencoded_operator(c.ast))
    exclusion = ([EXCLUDE_DNF_BLOWUP] if cnf_est > CNF_CLAUSE_CAP else []) \
        + ([EXCLUDE_EQUIV_XOR] if equiv_xor else [])
    row.update(ctc_cnf_clauses_est=cnf_est, ctc_equiv_xor=equiv_xor,
               exclusion=EXCLUSION_SEP.join(exclusion))
    # With <=>/XOR present the SAT answer below is for flamapy's weaker encoding.
    if cnf_est > CNF_CLAUSE_CAP:
        row['satisfiable'] = None
        row['error'] = (f'sat: not run, CTCs need ~{cnf_est:.2e} clauses in flamapy CNF '
                        f'(> {CNF_CLAUSE_CAP:,}); the ConGen oracle encodes CTCs the same way')
    else:
        try:
            row['satisfiable'] = is_satisfiable(fm)
        except Exception as exc:
            row['satisfiable'] = None
            row['error'] = f'sat: {type(exc).__name__}: {exc}'[:300]
    row['profile_seconds'] = round(time.perf_counter() - t0, 2)
    row['outside_detail'] = outside
    return row


def main(argv: list[str]) -> int:
    import logging
    logging.disable(logging.WARNING)
    print(json.dumps(profile(Path(argv[0])), default=str))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
