"""Score a supplied candidate pool. This offline reference enumerates old gap subsets."""
from functools import lru_cache
from itertools import combinations
import json
from pathlib import Path
import sys

from linear import accepts_dense
from scenarios import interval_risk
from slack_verifiers import internal_gaps, exact_delta_for_widths

FIELDS = ("runs", "run_increase", "sum_bound", "all", "box", "observed", "binary")


def score(data):
    original, layouts, projections, widths = (data[k] for k in
                                             ("original", "layouts", "projections", "widths"))
    d = len(original)
    if not (d and layouts and projections and widths):
        raise ValueError("supply nonempty input lists")
    if any(len(w) != d or any(type(x) is not int or x < 1 for x in w) for w in widths):
        raise ValueError("each width vector needs d positive integers")
    low = tuple(map(min, zip(*widths)))
    high = tuple(map(max, zip(*widths)))
    baseline = {}
    for q in projections:
        accepts_dense(original, original, q, 0)  # validate before using as keys
        baseline[tuple(q)] = internal_gaps(original, q)

    @lru_cache(maxsize=8192)
    def evaluate(q, h):
        # Gap order does not affect uncapped planning. Reconstruct a representative
        # new order for the observed sweep from the gaps, then append exterior labels.
        if not q:
            return (0, 0, 0, 0, 0, 0, 0), 0
        g = baseline[q]
        inside = set().union(*g)
        residual = [t for t in h if t <= inside]
        a = len(h) - len(residual)
        rows = [{j for j, t in enumerate(residual) if t & row} for row in g]
        bound = min(len(h), a + sum(max(0, len(s) - 1) for s in rows))
        exact = a + max(len(set().union(*subset)) - k
                        for k in range(len(g) + 1) for subset in combinations(rows, k))
        box, check = interval_risk(g, h, low, high)
        binary, check2 = interval_risk(g, h, [1]*d, [2]*d)
        if box != check or binary != check2:
            raise ArithmeticError("corner and threshold scores disagree")
        order = []
        for col, gap in zip(q, h):
            order.append(col)
            order.extend(gap)
        order.extend(q[len(h):])
        remaining = set(original).difference(order)
        order.extend(remaining)
        observed = [exact_delta_for_widths(original, order, q, w) for w in widths]
        return (1+len(h), len(h)-len(g), bound, exact, box, max(observed), binary), sum(
            loss > 0 for loss in observed)

    results = []
    for i, new in enumerate(layouts):
        counts, adverse = [], 0
        for proj in projections:
            q = tuple(proj)
            flags = [accepts_dense(original, new, q, delta) for delta in (0, 1)]
            metrics, events = evaluate(q, frozenset(internal_gaps(new, q)))
            if flags != [metrics[3] <= delta for delta in (0, 1)]:
                raise ArithmeticError(f"disagreement on layout {i}, projection {proj}")
            counts.append(metrics)
            adverse += events
        total, *changes = zip(*counts)
        row = [sum(total)] + [max(0, max(c)) for c in changes]
        results.append(dict(id=i, scores=row, vulnerable_pairs=adverse))
    return dict(fields=list(FIELDS), results=results)


if __name__ == "__main__":
    default = Path(__file__).with_name("synthetic_pool.json")
    source = Path(sys.argv[1]) if len(sys.argv) > 1 else default
    report = score(json.loads(source.read_text(encoding="utf-8")))
    if len(sys.argv) == 1:
        expected = [([3, 0, 0, 0, 0, 0, 0], 0), ([2, 0, 0, 0, 0, 0, 0], 0),
                    ([2, 0, 1, 1, 1, 1, 0], 1)]
        actual = [(row["scores"], row["vulnerable_pairs"]) for row in report["results"]]
        if expected != actual:
            raise AssertionError(actual)
    print(json.dumps(report))
