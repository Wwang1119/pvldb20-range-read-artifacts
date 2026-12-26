"""Independently reconstruct and solve all weighted threshold maxima. Stdlib only."""
from collections import Counter
import json
from pathlib import Path
from random import Random

if not __debug__:
    raise RuntimeError("Run with assertions enabled")


def inputs(rng, m, cycle):
    edges = [(i, (i+1) % m) if cycle else tuple(rng.sample(range(m), 2)) for i in range(m)]
    cols = [tuple(i for i, edge in enumerate(edges) if j in edge) for j in range(m)]
    step = [rng.randrange(1, 6) for _ in cols]
    cost = [2+rng.randrange(4) for _ in edges]
    base = [len(col)+max(int(not col), rng.randrange(3)) for col in cols]
    return cols, step, cost, base


def order(cols, m):
    adj = {i: set() for i in range(m)}
    for scope in cols:
        for i in scope:
            adj[i].update(set(scope)-{i})
    plan = []
    while adj:
        i = min(adj, key=lambda a: (len(adj[a]), a))
        neighbors = adj.pop(i)
        assert len(neighbors) <= 18, 'audit width limit'
        for k in neighbors:
            adj[k] |= neighbors
            adj[k].difference_update((i, k))
        plan.append((i, tuple(sorted(neighbors))))
    return plan


def eliminate(data, plan, z):
    # Old bit 0 pays its lower bound. Bit 1 sacrifices one request worth z.
    cols, step, cost, base = data
    factors = [((i,), (-v, -z)) for i, v in enumerate(cost)]
    for scope, d, a in zip(cols, step, base):
        factors.append((scope, [min(z, a+d*s.bit_count()) for s in range(1 << len(scope))]))
    for i, neighbors in plan:
        joined = []
        keep = []
        pos = {v: k for k, v in enumerate((i, *neighbors))}
        for scope, values in factors:
            if i in scope:
                shift = [(pos[v], k) for k, v in enumerate(scope)]
                joined.append((shift, values))
            else:
                keep.append((scope, values))
        values = []
        for mask in range(1 << len(neighbors)):
            trial = []
            for choice in (0, 1):
                full = 2*mask+choice
                total = 0
                for shift, table in joined:
                    idx = 0
                    for src, dst in shift:
                        idx |= ((full >> src) & 1) << dst
                    total += table[idx]
                trial.append(total)
            values.append(max(trial))
        factors = keep+[(neighbors, values)]
    assert all(not scope and len(vals) == 1 for scope, vals in factors)
    return sum(vals[0] for _, vals in factors)


def validate_weighted(data):
    rng = Random(2026122209)
    totals = Counter()
    for k, item in enumerate(data['items']):
        m = (6, 10, 32, 64, 128)[k//6]
        assert (item['m'], item['cycle']) == (m, k % 2 == 0)
        inp = inputs(rng, m, item['cycle'])
        cols, step, cost, base = inp
        plan = order(cols, m)
        width = max(len(nbrs) for i, nbrs in plan)
        totals['max_neighbors'] = max(totals['max_neighbors'], width)
        candidates = {a+d*t for scope, a, d in zip(cols, base, step) for t in range(len(scope)+1)}
        assert sorted(candidates) == item['thresholds']
        assert max(candidates) == len(item['margins']) == len(item['masks'])
        risks = [0]
        for z, (value, s) in enumerate(zip(item['margins'], item['masks']), 1):
            assert 0 <= s < 1 << m
            witness = sum(min(z, a+d*sum((s >> i) & 1 for i in scope))
                          for scope, a, d in zip(cols, base, step))
            witness -= sum(z if (s >> i) & 1 else v for i, v in enumerate(cost))
            assert value == witness == eliminate(inp, plan, z), (k, z)
            risks.append(-(-value//z))
        assert max(risks) == item['answer']
        totals['instances'] += 1
        totals['positive'] += max(risks) > 0
        totals['max_risk'] = max(totals['max_risk'], max(risks))
        totals['nodes'] += item['nodes']
        totals['thresholds'] += max(candidates)
        totals['retained'] += len(candidates)
        if 'direct' in item:
            assert item['direct'] == max(risks)
            totals['corners'] += 1 << m
        for key, val in item['stats'].items():
            totals[key] = max(totals[key], val) if key.startswith('max_') else totals[key]+val
    assert (totals['instances'], totals['thresholds'], totals['retained']) == (30, 578, 466)
    assert (totals['positive'], totals['max_risk'], totals['corners']) == (28, 19, 6528)
    return totals


if __name__=="__main__":
    print(dict(validate_weighted(json.loads(Path(__file__).with_name("weighted.json").read_text()))))
