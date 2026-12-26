"""Small, deliberately exponential reference paths, separate from linear.py."""
from itertools import combinations, permutations, product
from unittest.mock import patch

import linear
import slack_verifiers as impl

if not __debug__:
    raise RuntimeError("Assertions must be enabled")


def groups(order, required, widths):
    """Enumerate every cut pattern between consecutive required chunks in byte space."""
    pos, spans = 0, []
    for c in order:
        nxt = pos + widths[c]
        if c in required:
            spans.append((pos, nxt))
        pos = nxt
    if not spans:
        return [(0, 0)]
    plans = []
    for cuts in product((False, True), repeat=len(spans) - 1):
        start = spans[0][0]
        size = count = 0
        for i, end_group in enumerate((*cuts, True)):
            if end_group:
                size += spans[i][1] - start
                count += 1
                if i + 1 < len(spans):
                    start = spans[i + 1][0]
        plans.append((size, count))
    return plans


def budgets(old, new, req, w):
    left, right = [groups(s, req, w) for s in (old, new)]
    low = sum(w[c] for c in req)
    high = max(left[0][0], right[0][0])  # first pattern has no cuts
    for b in range(low, high + 1):
        yield (b, min(r for size, r in left if size <= b),
               min(r for size, r in right if size <= b))


def gaps(order, req):
    marks = [i for i in range(len(order)) if order[i] in req]
    return [set(order[i + 1:j]) for i, j in zip(marks, marks[1:]) if j > i + 1]


def equation(old, new, req):
    """Eq. (2), enumerating skipped sets by cardinality. No production helper."""
    g, h = gaps(old, req), gaps(new, req)
    exterior = set(old).difference(req, *g)
    incident = [{i for i, t in enumerate(h) if t & row} for row in g]
    base = {i for i, t in enumerate(h) if t & exterior}
    exact = max(len(base.union(*subset)) - k
                for k in range(len(g) + 1) for subset in combinations(incident, k))
    bound = min(len(h), len(base) + sum(max(0, len(row - base) - 1) for row in incident))
    return exact, bound, len(base), [row - base for row in incident]


def check_widths(old, new, req, w):
    worst, total = 0, 0
    for b, left, right in budgets(old, new, req, w):
        total += 1
        worst = max(worst, right - left)
        for order, count in ((old, left), (new, right)):
            assert count == impl.min_requests_uncapped(order, req, w, b), (old, new, req, w, b)
    assert impl.exact_delta_for_widths(old, new, req, w) == worst, (old, new, req, w)
    return worst, total


def exhaustive():
    for d in range(1, 6):
        old = tuple(range(d))
        cases = vectors = comparisons = extra = 0
        for size in range(1, d + 1):
            for req in combinations(old, size):
                optional = [x for x in old if x not in req]
                for new in permutations(old):
                    exact = equation(old, new, req)[0]
                    worst = 0
                    for values in product((1, d + 1), repeat=len(optional)):
                        w = dict.fromkeys(req, 1)
                        w.update(zip(optional, values))
                        loss, count = check_widths(old, new, req, w)
                        worst = max(worst, loss)
                        vectors += 1
                        comparisons += count
                    w = {x: 2 + (3*x + 2) % 7 for x in old}
                    loss, count = check_widths(old, new, req, w)
                    extra += count
                    result = (impl.all_width_zero_loss_test(old, new, req),
                              impl.all_width_one_slack_test(old, new, req))
                    assert loss <= worst == exact and result == (exact == 0, exact <= 1), (
                        old, new, req, worst, exact, result, loss)
                    cases += 1
        print(f"d={d} layouts*projections={cases} width_vectors={vectors} "
              f"budgets={comparisons} extra_vectors={cases} extra_budgets={extra} failures=0")


def realize(rows):
    """One optional label per incidence, required delimiters shared by both orders."""
    n = 1 + max(j for row in rows for j in row)
    req = tuple(range(max(len(rows), n) + 1))
    cols = [[] for _ in req]
    old, new = [], []
    label = len(req)
    for i in req:
        old.append(i)
        if i < len(rows):
            for j in rows[i]:
                old.append(label)
                cols[j].append(label)
                label += 1
    for i in req:
        new.append(i)
        new.extend(cols[i])
    return old, new, req


def regression():
    tests = [
        ("AxByC", "AxyBC", "ABC", 0, 0), ("AxyBC", "AxByC", "ABC", 1, 0),
        ("xAyBz", "xAyBz", "AB", 0, 0), ("xABC", "AxBC", "ABC", 1, 1),
        ("xABCy", "AxByC", "ABC", 2, 2), ("xyzA", "zAyx", "A", 0, 0),
        ("ABC", "CAB", "ABC", 0, 0), ("ABC", "CAB", "", 0, 0),
        ("xAyzBC", "AyxBzC", "ABC", 1, 1),  # remove mixed gap in its entirety
        ("AyzBCDx", "AyBzCxD", "ABCD", 2, 1),
        ("AxyB", "AyxB", "AB", 0, 0), ("xyABz", "AxzyB", "AB", 1, 1),
    ]
    for old, new, req, expected, a in tests:
        eq = equation(old, new, req)
        assert (eq[0], eq[2]) == (expected, a)
        opts = set(old) - set(req)
        assert max(check_widths(old, new, req, dict(zip(opts, v), **dict.fromkeys(req, 1)))[0]
                   for v in product((1, len(old) + 1), repeat=len(opts))) == expected
        assert impl.all_width_zero_loss_test(old, new, req) == (expected == 0)
        assert impl.all_width_one_slack_test(old, new, req) == (expected <= 1)
    families = [
        ([(0, 1), (0, 1), (2,)], 1, 2), ([(0, 1), (1, 2), (0, 2)], 1, 3),
        ([(0, 1), (0, 2), (0, 3), (0, 4)], 1, 4),
        ([(0, 1), (2, 3)], 2, 2), ([(0, 1), (0, 2), (1, 3)], 2, 3),
        ([(0, 1), (0, 2), (0, 3), (1, 2)], 2, 4),
        ([(0, 1), (1, 2), (1, 3), (0, 2)], 2, 4),
        ([(0, 1, 2)], 2, 2), ([(0, 0), (1,)], 0, 0),
    ]
    for rows, expected, bound in families:
        args = realize(rows)
        assert equation(*args) == (expected, bound, 0, list(map(set, rows))), rows
        assert linear.accepts_dense(*args, 0) == (expected == 0)
        assert linear.accepts_dense(*args, 1) == (expected <= 1)
    invalid = [([0, 0], [0, 1], []), ([0], [], []), ([0, 1], [0, 0], [1]),
               ([1], [1], []), ([0], [0], [-1]), ([0], [0], [0, 0]), ([0], [False], [])]
    for args in invalid:
        try:
            linear.accepts_dense(*args, 0)
        except ValueError:
            continue
        raise AssertionError(args)
    for args in [('AA', 'AB', ''), ('AB', 'AA', 'A'), ('AB', 'AC', 'B'),
                 ('AB', 'BA', 'X'), ('AB', 'BA', 'AA')]:
        try:
            impl.all_width_one_slack_test(*args)
        except ValueError:
            continue
        raise AssertionError(args)
    print(f"regression: {len(tests)} layouts, {len(families)} realized families, "
          f"{len(invalid)+5} invalid inputs; merge=0 split=1 repeated=1 bound=2")


def growth():
    # Fail if a production entry point ever calls these small-instance routines.
    broken = AssertionError("enumeration on the production path")
    with patch(__name__ + ".equation", side_effect=broken), patch(
            __name__ + ".groups", side_effect=broken), patch.object(
            impl, "internal_gaps", side_effect=broken):
        print("family m allowance d old new projection dedup neighbors accepted")
        for m in (16, 256, 4096, 16384):
            for name, rows, delta in (
                    ("same", [(i,) for i in range(m)], 0),
                    ("star", [(0, i) for i in range(1, m+1)], 1),
                    ("late", [(0, i) for i in range(1, m)] + [(1, 2)], 2)):
                args = realize(rows)
                d = len(args[0])
                for allowance, test in enumerate((impl.all_width_zero_loss_test,
                                                   impl.all_width_one_slack_test)):
                    v = linear.Visits()
                    passed = linear.accepts_dense(*args, allowance, visits=v)
                    assert passed == test(*args) == (delta <= allowance)
                    assert v.old <= 3*d and v.new <= 3*d and max(v.projection, v.dedup, v.neighbors) <= d
                    assert v.neighbors == (m if allowance or not delta else 1)
                    print(name, m, allowance, d, v.old, v.new, v.projection, v.dedup, v.neighbors, passed)


if __name__ == "__main__":
    regression()
    exhaustive()
    growth()
