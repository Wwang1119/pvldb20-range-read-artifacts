#!/usr/bin/env python3
"""Offline preflight for specified physical layouts, version 1. Python >=3.10."""
import argparse
import json
import sys
from pathlib import Path


def require(test, msg):
    if not test:
        raise ValueError(msg)


def no_duplicates(pairs):
    obj = dict(pairs)
    require(len(pairs) == len(obj), "duplicate key in JSON object")
    return obj


def unique_ids(rows, where):
    require(type(rows) is list and rows, f"empty or invalid {where}")
    ids = set()
    for row in rows:
        require(type(row) is dict and type(row.get('id')) is str and row['id']
                and row['id'] not in ids, f"invalid or duplicate ID in {where}")
        ids.add(row['id'])


def validate(data):
    require(type(data) is dict and set(data) == {'peak', 'extra', 'groups'},
            "expected peak, extra and groups")
    require(type(data['peak']) is int and data['peak'] > 0, "expected peak > 0")
    require(type(data['extra']) is int and data['extra'] >= 0, "expected extra >= 0")
    unique_ids(data['groups'], 'groups')
    names = None
    for g in data['groups']:
        require(set(g) == {'id', 'layouts', 'templates'}, f"unknown group format {g['id']}")
        layouts = g['layouts']
        require(type(layouts) is dict and 'original' in layouts and len(layouts) >= 2
                and all(layouts), "each group needs original and at least one named candidate")
        if names is None:
            names = set(layouts)
        require(names == set(layouts), "inconsistent layout names across groups")
        ref = None
        for name, layout in layouts.items():
            require(type(layout) is dict and layout and all(layout), f"invalid layout {name}")
            spans, lengths = [], {}
            for field, ranges in layout.items():
                require(type(ranges) is list and ranges, f"missing ranges for {field}")
                for r in ranges:
                    require(type(r) is list and len(r) == 2 and all(type(x) is int for x in r)
                            and 0 <= r[0] < r[1], f"bad half-open interval for {field}")
                    spans.append(r)
                lengths[field] = sum(b - a for a, b in ranges)
            spans.sort()
            require(all(x[1] <= y[0] for x, y in zip(spans, spans[1:])),
                    f"overlap in {g['id']}/{name}")
            if ref is None:
                ref = lengths
            require(ref == lengths, f"different logical fields or lengths in {g['id']}/{name}")
        unique_ids(g['templates'], 'templates')
        for t in g['templates']:
            require(set(t) == {'id', 'fields', 'single'} and type(t['single']) is bool,
                    "template requires id, fields and explicit single flag")
            fields = t['fields']
            require(type(fields) is list and fields and all(type(c) is str and c in ref for c in fields)
                    and len(set(fields)) == len(fields), f"invalid field list in {g['id']}/{t['id']}")
            require(not t['single'] or len(fields) >= 2, "single omission must leave a nonempty batch")
    return sorted(names)


def frontier(intervals, peak):
    """Pareto pairs (requests,bytes) ordered by increasing count. Assumes valid spans."""
    runs = []
    for a, b in sorted(intervals):
        if runs and a == runs[-1][1]:
            runs[-1] = runs[-1][0], b
        else:
            runs.append((a, b))
    dp = [[(0, 0)]]
    for end, (_, b) in enumerate(runs):
        best = {}
        for first in range(end + 1):
            width = b - runs[first][0]
            count = (width + peak - 1) // peak
            for k, v in dp[first]:
                key, val = k + count, v + width
                if key not in best or val < best[key]:
                    best[key] = val
        points = []
        for k, v in sorted(best.items()):
            if not points or v < points[-1][1]:
                points.append((k, v))
        dp.append(points)
    return dp[-1]


def at(front, cap):
    return next((k, v) for k, v in front if v <= cap)


def loss(old, new, cap):
    k, _ = at(old, cap)
    current, _ = at(new, cap)
    if current <= k:
        return None
    least = min((v for j, v in new if j <= k), default=None)
    return dict(limit=cap, old_min=k, new_min=current, new_min_bytes_at_old_count=least,
                extra_beyond_limit=None if least is None else least - cap,
                impossible_even_without_total_cap=least is None,
                old_frontier=old, new_frontier=new)


def check(data):
    names = validate(data)
    peak, extra = data['peak'], data['extra']
    reports = {}
    for name in names:
        reports[name] = dict(intact_batches=0, intact_at_zero=0, intact_bad=0,
                             single_batches=0, single_requests=0, fewer_equal_more=[0, 0, 0],
                             single_bad=0, failures=[], passes=True)
    for g in data['groups']:
        for t in g['templates']:
            for omitted in [None] + (t['fields'] if t['single'] else []):
                fields = [c for c in t['fields'] if c != omitted]
                fronts = {name: frontier([span for c in fields for span in layout[c]], peak)
                          for name, layout in g['layouts'].items()}
                old = fronts['original']
                required = old[-1][1]
                for name in names:
                    new = fronts[name]
                    r = reports[name]
                    if omitted is None:
                        r['intact_batches'] += 1
                        r['intact_at_zero'] += at(new, required)[0]
                        # Check old breakpoints in increasing byte order, keep first lost pair.
                        bad = None
                        for k, cap in reversed(old):
                            bad = loss(old, new, cap)
                            if bad:
                                break
                        r['intact_bad'] += int(bool(bad))
                    else:
                        cap = required + extra
                        k, j = at(old, cap)[0], at(new, cap)[0]
                        r['single_batches'] += 1
                        r['single_requests'] += j
                        r['fewer_equal_more'][1 + (j > k) - (j < k)] += 1
                        bad = loss(old, new, cap)
                        r['single_bad'] += int(bool(bad))
                    if bad:
                        r['passes'] = False
                        r['failures'].append(dict(group=g['id'], template=t['id'], omit=omitted,
                                                  required=required, **bad))
    return dict(peak=peak, extra=extra, layouts=reports)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('input', type=Path, help='local JSON as in README.md')
    args = parser.parse_args()
    try:
        data = json.loads(args.input.read_text(encoding='utf-8'), object_pairs_hook=no_duplicates)
        report = check(data)
    except (ValueError, OSError) as exc:
        parser.error(str(exc))
    print(json.dumps(report, indent=2, ensure_ascii=False, sort_keys=True))
    return int(any(not r['passes'] for r in report['layouts'].values()))


if __name__ == '__main__':
    sys.exit(main())
