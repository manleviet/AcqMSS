"""Classify a target constraint against the evaluation bias's candidate forms.

A cross-tree constraint is judged by its truth table over the features it mentions,
never by its syntax, so ``A => B``, ``!A | B`` and ``B | !A`` all land in the same
bucket. Equivalence is decided in isolation (without the feature tree): a constraint
the hierarchy happens to make redundant is still classified by its own meaning.

Forms
-----
requires   equivalent to ``a -> b`` for two distinct features
excludes   equivalent to ``!(a & b)`` for two distinct features
other      anything else: n-ary, unit, ``<=>``, arithmetic, tautology ...

``conj_expressible`` answers a weaker question than the form does: is the constraint
equivalent to a CONJUNCTION of requires/excludes candidates over its own features?
``A => B & C`` is ``other`` (no single candidate) but conjunction-expressible, and a
learned KB is a subset of B, so it can still be acquired exactly.
"""
from __future__ import annotations

from itertools import combinations
from typing import Dict, List, Sequence, Tuple

from flamapy.core.models.ast import ASTOperation

MAX_TRUTH_TABLE_VARS = 20


class NonBooleanConstraint(ValueError):
    """The AST uses arithmetic/aggregate operators, so it has no Boolean truth table."""


# A truth table over n variables is an int of 2**n bits: bit i is the value under the
# assignment whose j-th variable is (i >> j) & 1. Every connective is then one big-int
# operation, so a whole table costs O(|AST|) operations rather than O(2**n * |AST|).


def _columns(n: int) -> Tuple[int, List[int]]:
    """The all-true table and, per variable j, the table of the formula ``x_j``."""
    size = 1 << n
    cols = []
    for j in range(n):
        half = 1 << j
        mask, width = ((1 << half) - 1) << half, 2 * half
        while width < size:
            mask |= mask << width
            width *= 2
        cols.append(mask)
    return (1 << size) - 1, cols


def _eval(node, env: Dict[str, int], full: int) -> int:
    if node.is_term():
        name = node.data
        if name not in env:
            raise NonBooleanConstraint(f'non-feature term {name!r}')
        return env[name]
    op = node.data
    if op == ASTOperation.NOT:
        return full & ~_eval(node.left, env, full)
    left = _eval(node.left, env, full)
    right = _eval(node.right, env, full)
    if op == ASTOperation.AND:
        return left & right
    if op == ASTOperation.OR:
        return left | right
    if op in (ASTOperation.IMPLIES, ASTOperation.REQUIRES):
        return (full & ~left) | right
    if op == ASTOperation.EXCLUDES:
        return full & ~(left & right)
    if op == ASTOperation.EQUIVALENCE:
        return full & ~(left ^ right)
    if op == ASTOperation.XOR:
        return left ^ right
    raise NonBooleanConstraint(f'operator {op.name}')


def truth_table(ast_root, features: Sequence[str]) -> Tuple[int, int, Dict[str, int]]:
    """``(table, full, columns)`` for the constraint over ``features`` (bitmask form)."""
    if len(features) > MAX_TRUTH_TABLE_VARS:
        raise NonBooleanConstraint(f'{len(features)} variables exceed the truth-table cap')
    full, cols = _columns(len(features))
    env = dict(zip(features, cols))
    return _eval(ast_root, env, full), full, env


def _candidates(cols: Dict[str, int], full: int) -> List[Tuple[str, int]]:
    """Every requires/excludes candidate the bias generator emits over these features."""
    out = []
    for a, b in combinations(sorted(cols), 2):
        ca, cb = cols[a], cols[b]
        out.append((f'{a} requires {b}', (full & ~ca) | cb))
        out.append((f'{b} requires {a}', (full & ~cb) | ca))
        out.append((f'{a} excludes {b}', full & ~(ca & cb)))
    return out


def classify_ctc(ast_root, features: Sequence[str]) -> Tuple[str, bool, str]:
    """Return ``(form, conj_expressible, note)`` for one cross-tree constraint."""
    feats = sorted(set(features))
    try:
        table, full, cols = truth_table(ast_root, feats)
    except NonBooleanConstraint as exc:
        return 'other', False, str(exc)
    if table == full:
        return 'other', False, 'tautology'
    if not table:
        return 'other', False, 'contradiction'

    candidates = _candidates(cols, full)
    for name, cand in candidates:
        if cand == table:
            return name.split(' ')[1], True, name

    entailed = [(n, cand) for n, cand in candidates if table & ~cand == 0]
    conj = full
    for _, cand in entailed:
        conj &= cand
    if entailed and conj == table:
        return 'other', True, ' & '.join(n for n, _ in entailed)
    return 'other', False, ''


def cnf_clause_estimate(node) -> Tuple[int, int]:
    """Clauses a distributive CNF conversion yields for ``(node, NOT node)``.

    flamapy's ``ast.get_clauses()`` converts by distribution, and both its FmToPysat
    and the ConGen oracle's FmToDiagPysat (``../explanation``) encode CTCs through
    it, so a DNF-shaped constraint costs the product of its terms' sizes there.
    Counted without building anything, one pass: AND adds, OR multiplies, NOT swaps.
    """
    if node.is_term():
        return 1, 1
    op = node.data
    if op == ASTOperation.NOT:
        pos, neg = cnf_clause_estimate(node.left)
        return neg, pos
    lp, ln = cnf_clause_estimate(node.left)
    rp, rn = cnf_clause_estimate(node.right)
    if op == ASTOperation.AND:
        return lp + rp, ln * rn
    if op == ASTOperation.OR:
        return lp * rp, ln + rn
    if op in (ASTOperation.IMPLIES, ASTOperation.REQUIRES):
        return ln * rp, lp + rn
    if op == ASTOperation.EXCLUDES:
        return ln * rn, lp + rp
    same = ln * rp + lp * rn   # (a -> b) & (b -> a)
    diff = lp * rp + ln * rn   # (a | b) & (!a | !b)
    if op == ASTOperation.EQUIVALENCE:
        return same, diff
    if op == ASTOperation.XOR:
        return diff, same
    return 1, 1


MISENCODED_OPERATORS = frozenset({ASTOperation.EQUIVALENCE, ASTOperation.XOR})


def has_misencoded_operator(ast) -> bool:
    """True if ``<=>`` or XOR occurs anywhere in the constraint's AST.

    flamapy 2.6.0.dev4's ``simplify_formula`` reassigns ``left`` before reusing it, so
    ``ast.get_clauses()`` encodes ``P <=> Q`` as ``P => Q`` and ``P XOR Q`` as ``Q``.
    The ConGen oracle (FmToDiagPysat) encodes CTCs through that call, so for such a
    model the oracle KB is weaker than the model, while ``classify_ctc`` (truth table)
    reads the operator correctly. ``get_operators`` walks the whole tree, so a nested
    occurrence counts too.
    """
    return any(op in MISENCODED_OPERATORS for op in ast.get_operators())


def relation_in_bias(relation) -> bool:
    """A tree relationship is expressible iff the generator emits its exact operator.

    The generator emits mandatory/optional per binary relationship and alternative/or
    per group. A mutex group ([0..1]) or a general [a..b] cardinality group falls
    through to the generator's "binary" default, whose candidates are per-child
    mandatory/optional, none of which states the cardinality.
    """
    return bool(relation.is_mandatory() or relation.is_optional()
                or relation.is_or() or relation.is_alternative())
