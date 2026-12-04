"""Diff two folds field by field, ignoring timing and memory.

    python fold_diff.py A.json[:fold] B.json[:fold]
A path with ':k' reads folds[k] of a merged CV file; otherwise the fold of a partial.
Timing fields are any key with 'runtime'/'time'/'_ms' in it, timer dicts, and memory_peak_mb.
"""
import json, sys

def load(arg):
    path, _, k = arg.partition(':')
    d = json.load(open(path))
    return d['folds'][int(k)] if k else d.get('fold', d.get('result', d))

def timing(key):
    return any(s in key for s in ('runtime', 'time', '_ms', 'memory_peak_mb'))

def ids(v):
    return [x['id'] if isinstance(x, dict) and 'id' in x and set(x) <= {'id', 'description'} else x for x in v]

def walk(a, b, path, out):
    if isinstance(a, dict) and isinstance(b, dict):
        for k in sorted(set(a) | set(b)):
            if timing(k):
                continue
            if k not in a or k not in b:
                out.append(f'{path}/{k}: only in {"B" if k not in a else "A"}'); continue
            walk(a[k], b[k], f'{path}/{k}', out)
    elif isinstance(a, list) and isinstance(b, list):
        a2, b2 = ids(a), ids(b)
        if a2 != b2:
            out.append(f'{path}: lists differ (len {len(a2)} vs {len(b2)})')
    elif a != b:
        out.append(f'{path}: {a!r} != {b!r}')

A, B = load(sys.argv[1]), load(sys.argv[2])
out = []
walk(A, B, '', out)
ma = A['performance'].get('memory_peak_mb'); mb = B['performance'].get('memory_peak_mb')
print('memory_peak_mb', ma, mb, '| runtime_ms', round(A['performance']['runtime_ms']), round(B['performance']['runtime_ms']))
print('IDENTICAL except timing/memory' if not out else 'DIFF:\n  ' + '\n  '.join(out[:30]))
