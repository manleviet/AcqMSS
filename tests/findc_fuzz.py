"""Seeded random feature models for QuAcq v2 and v2y, and what a run on one must satisfy.

Model ``i`` is a function of ``i`` alone: seven features (R and a to f) in a random tree, zero
to three cross-tree constraints, and a bias with every pairwise and group construct over
those features. About half the models get a clause that no bias construct states, and about 30%
lose a random 15% of their bias, so a model may or may not be covered (``Fuzz.group``).

``pattern`` models are all covered: an `or` group of three to five features, at least two
of which exclude each other, and the complete bias. FindC explains the exclusion with queries
whose "no" may be about the group instead.

    PYTHONPATH=. python -m tests.findc_fuzz START STOP [OUT.json] [--pattern]   # a range of models
"""
import argparse
import itertools
import json
import logging
import random
import signal
import tempfile
import time
from collections import Counter
from contextlib import contextmanager
from dataclasses import dataclass, field
from pathlib import Path

from pysat.solvers import Solver

from apps.sosym_r2.bias_coverage import uncovered_clauses
from conacq.algorithms.quacq.findc import FindC
from conacq.oracle.ground_truth import GroundTruthData
from conacq.runners import QuAcqRunner
from conacq.runners.quacq_runner import QuAcqRunResult

NAMES = 'abcdef'
VARIANTS = ('v2', 'v2y')
MODES = ('automated', 'example_first', 'example_only')
MAX_QUERIES = 3000


def entails(premises, clauses):
    with Solver(name='glucose4', bootstrap_with=premises) as solver:
        return all(not solver.solve(assumptions=[-lit for lit in c]) for c in clauses)


def _feature_model(rng):
    """The model's UVL text."""
    kids, order = {'R': []}, ['R']
    for name in NAMES:
        kids[rng.choice(order)].append(name)
        kids[name] = []
        order.append(name)

    def block(parent, indent):
        children, kinds, out = kids[parent], {}, []
        rest = children
        if len(children) >= 2 and rng.random() < .65:
            group = rng.sample(children, rng.choice([2, len(children)]))
            kinds[rng.choice(['alternative', 'or'])] = sorted(group)
            rest = [c for c in children if c not in group]
        for child in rest:
            kinds.setdefault(rng.choice(['mandatory', 'optional', 'optional']), []).append(child)
        for kind, members in kinds.items():
            out.append('\t' * (indent + 1) + kind)
            for child in members:
                out += ['\t' * (indent + 2) + child] + block(child, indent + 2)
        return out

    lines, cross_tree = ['features', '\tR'] + block('R', 1), []
    for _ in range(rng.choice([0, 1, 2])):
        x, y = rng.sample(list(NAMES), 2)
        cross_tree.append(rng.choice([f'\t{x} => {y}', f'\t!{x} | !{y}']))
    if rng.random() >= .5:
        x, y, z, w = rng.sample(list(NAMES), 4)
        cross_tree.append(rng.choice([f'\t{x} => {y} | {z} | {w}', f'\t{x} => {y} | {z}',
                                      f'\t!{x} | !{y} | {z}']))
    if cross_tree:
        lines += ['', 'constraints'] + cross_tree
    return '\n'.join(lines) + '\n'


def _pattern_model(rng):
    """The UVL text of a ``pattern`` model."""
    names = list(NAMES)
    rng.shuffle(names)
    size = rng.choice([3, 3, 4, 5])
    group, rest = names[:size], names[size:]
    if rng.random() < .5:                        # the group is under the root
        lines = ['\t\tor'] + [f'\t\t\t{n}' for n in group] + ['\t\toptional']
    else:
        kind, parent = rng.choice(['optional', 'mandatory']), rest.pop(0)
        lines = ([f'\t\t{kind}', f'\t\t\t{parent}', '\t\t\t\tor']
                 + [f'\t\t\t\t\t{n}' for n in group]
                 + ['\t\toptional'] * (kind == 'mandatory' and bool(rest)))
    pairs = list(itertools.combinations(group, 2))
    cross_tree = [f'\t!{x} | !{y}' for x, y in rng.sample(pairs, rng.choice([1, 1, 2]))]
    for _ in range(rng.choice([0, 1, 2])):
        x, y = rng.sample(list(NAMES), 2)
        cross_tree.append(rng.choice([f'\t{x} => {y}', f'\t!{x} | !{y}']))
    return '\n'.join(['features', '\tR', *lines, *(f'\t\t\t{n}' for n in rest),
                      '', 'constraints', *cross_tree]) + '\n'


def _bias(rng, ids, complete=False):
    constructs = []

    def add(operator, parent, children, clauses):
        constructs.append({'id': f'c{len(constructs)}', 'operator': operator, 'parent': parent,
                           'children': children, 'clauses': clauses,
                           'description': f'{operator} {parent} {children}'})

    for parent in ['R', *NAMES]:
        p = ids[parent]
        for child in NAMES:
            if child == parent:
                continue
            c = ids[child]
            add('mandatory', parent, [child], [[-p, c], [-c, p]])
            add('optional', parent, [child], [[-c, p]])
            if parent != 'R':
                add('requires', parent, [child], [[-p, c]])
        for size in (2, 3, 4, 5):
            for group in itertools.combinations([n for n in NAMES if n != parent], size):
                kids = [ids[n] for n in group]
                either = [[-p] + kids] + [[-k, p] for k in kids]
                add('or', parent, list(group), either)
                add('alternative', parent, list(group),
                    either + [[-a, -b] for a, b in itertools.combinations(kids, 2)])
    for x, y in itertools.combinations(NAMES, 2):
        add('excludes', x, [y], [[-ids[x], -ids[y]]])
    if not complete and rng.random() < .3:
        constructs = [c for c in constructs if rng.random() < .85]
    return constructs


@dataclass
class Outcome:
    result: QuAcqRunResult
    unsound: list                # learned constructs the target does not entail
    equivalent: bool             # learned theory + fallback clauses + root ≡ target
    repeated: list               # negatives explained twice on one chain of nested FindC calls
    reasked: list                # queries whose "no" an earlier fallback clause already gives
    n_answers: int               # answers the oracle gave
    cap: int                     # max_queries
    seconds: float
    problems: list = field(init=False)

    def __post_init__(self):
        d = self.result.diagnostics
        found = {'unsound': self.unsound, 'not equivalent': not self.equivalent,
                 'collapse': d['quacq_findc_collapse'], 'repeated negative': self.repeated,
                 'known negative asked again': self.reasked,
                 'uncounted answer': not (self.n_answers == self.result.n_queries
                                          == len(self.result.query_history) <= self.cap),
                 'depth limit': d.get('quacq_findc_depth_limit', 0),
                 'stopped early': self.result.convergence_reason in ('timeout', 'max_queries')}
        self.problems = [k for k, v in found.items() if v]


class Fuzz:
    """Fuzz model ``i`` (or ``pattern`` model ``i``), written to ``directory``."""

    def __init__(self, i, directory, pattern=False):
        rng = random.Random(i)
        self.i, self.uvl = i, Path(directory) / f'm{i}.uvl'
        self.uvl.write_text(_pattern_model(rng) if pattern else _feature_model(rng))
        truth = GroundTruthData.from_uvl(self.uvl)
        self.target, self.ids = [list(c) for c in truth.clauses], truth.feature_map
        bias = _bias(rng, self.ids, complete=pattern)
        self.constructs = {c['id']: c for c in bias}
        self.bias = Path(directory) / f'b{i}.json'
        self.bias.write_text(json.dumps({
            'features': [{'name': n, 'id': v} for n, v in sorted(self.ids.items(), key=lambda t: t[1])],
            'constraints': bias}))

    @property
    def satisfiable(self):
        return not entails(self.target, [[]])

    @property
    def uncovered(self):
        """Target clauses outside the bias; none: the bias covers the target."""
        return uncovered_clauses(self.target, [c['clauses'] for c in self.constructs.values()],
                                 self.ids['R'])

    @property
    def group(self):
        """covered: the target is a subset of the bias. semantic only: it is not, but the
        constructs the target entails imply it together. not covered: neither."""
        if not self.uncovered:
            return 'covered'
        implied = [[self.ids['R']]] + [x for c in self.constructs.values()
                                       if entails(self.target, c['clauses']) for x in c['clauses']]
        return 'semantic only' if entails(implied, self.target) else 'not covered'

    def run(self, variant, mode, max_queries=MAX_QUERIES):
        def valid(e):
            literals = {self.ids[f] if v else -self.ids[f] for f, v in e.items()}
            return all(literals.intersection(c) for c in self.target)

        rng = random.Random(1000 + self.i)
        pool = [{f: (f == 'R' or rng.random() < .5) for f in self.ids} for _ in range(40)]
        if mode == 'example_only':     # it asks nothing outside its pool, so all configurations
            others = [f for f in self.ids if f != 'R']
            pool = [{'R': True, **dict(zip(others, values))}
                    for values in itertools.product([True, False], repeat=len(others))]
        runner = QuAcqRunner(str(self.bias), str(self.uvl), 'glucose4', query_mode=mode,
                             max_queries=max_queries, timeout_s=20, quacq_variant=variant)
        answers, is_valid = [], runner.oracle.is_valid

        def counted(e):
            answers.append(is_valid(e))
            return answers[-1]

        runner.oracle.is_valid = counted
        start = time.monotonic()
        try:
            with repeated_negatives() as repeated:
                res = runner.run([e for e in pool if valid(e)], [e for e in pool if not valid(e)],
                                 shuffle_seed=self.i)
        finally:
            runner.cleanup()
        theory = [list(c) for c in (*res.kb_clauses, *res.fallback_clauses)] + [[self.ids['R']]]
        return Outcome(
            result=res, repeated=repeated, reasked=self._reasked(res),
            n_answers=len(answers), cap=max_queries, seconds=time.monotonic() - start,
            unsound=[self.constructs[c]['description'] for c in res.learned_before_reduce
                     if not entails(self.target, self.constructs[c]['clauses'])],
            equivalent=entails(theory, self.target) and entails(self.target, theory))


    def _reasked(self, res):
        """The queries that falsify a fallback clause after the negative main query that the
        clause comes from (the last main query to falsify it) has been dealt with."""
        sources = [source for *_, source in res.query_history]
        found = []
        for clause in res.fallback_clauses:
            hits = [k for k, (e, *_) in enumerate(res.query_history)
                    if all(e.get(f) is (v not in clause) for f, v in self.ids.items()
                           if v in clause or -v in clause)]
            origin = max(k for k in hits if sources[k] == 'main')
            done = next((k for k in range(origin + 1, len(sources)) if sources[k] == 'main'),
                        len(sources))
            found += [res.query_history[k] for k in hits if k > done]
        return found


@contextmanager
def repeated_negatives():
    """Collects every negative e[Y] that a nested FindC call explains although an enclosing
    call is already explaining it. The nesting is finite only because there is none."""
    chain, repeated, run = [], [], FindC.run

    def spy(self, e, scope, remaining_bias, learned_kb):
        negative = frozenset((f, e[f]) for f in scope if f != 'R')
        if negative in chain:
            repeated.append(dict(negative))
        chain.append(negative)
        try:
            return run(self, e, scope, remaining_bias, learned_kb)
        finally:
            chain.pop()

    FindC.run = spy
    try:
        yield repeated
    finally:
        FindC.run = run


def main(start, stop, out=None, pattern=False):
    logging.disable(logging.CRITICAL)
    groups, rows = {}, []

    def alarm(*_):
        raise TimeoutError

    signal.signal(signal.SIGALRM, alarm)
    with tempfile.TemporaryDirectory() as directory:
        for i in range(start, stop):
            fuzz = Fuzz(i, directory, pattern)
            if not fuzz.satisfiable:
                rows.append({'model': i, 'group': 'unsatisfiable'})
                continue
            group = fuzz.group
            for variant, mode in itertools.product(VARIANTS, MODES):
                row: dict = {'model': i, 'group': group, 'variant': variant, 'mode': mode}
                signal.alarm(60)
                try:
                    o = fuzz.run(variant, mode)
                    d = o.result.diagnostics
                    row.update(problems=o.problems, unsound=o.unsound, q=o.result.n_queries,
                               nesting=d.get('quacq_findc_max_depth', 0), seconds=o.seconds,
                               not_entailed=d.get('quacq_learned_not_entailed'))
                except TimeoutError:
                    row.update(problems=['did not end'], q=0, nesting=0, seconds=60.)
                finally:
                    signal.alarm(0)
                rows.append(row)
    for row in rows:
        if 'variant' in row:
            g = groups.setdefault(f"{row['group']}, {row['mode']}",
                                  {'runs': 0, 'q': 0, 'problems': Counter()})
            g['runs'] += 1
            g['q'] += row['q']
            g['problems'].update(row['problems'])
            for key in ('q', 'nesting', 'seconds'):
                g[f'max {key}'] = max(g.get(f'max {key}', 0), row[key])
    for name, g in sorted(groups.items()):
        print(name, g)
    for row in rows:
        if row['group'] == 'covered' and row['problems']:
            print('COVERED RUN', row)
    if out:
        Path(out).write_text(json.dumps(rows))


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('start', type=int)
    parser.add_argument('stop', type=int)
    parser.add_argument('out', nargs='?')
    parser.add_argument('--pattern', action='store_true')
    main(**vars(parser.parse_args()))
