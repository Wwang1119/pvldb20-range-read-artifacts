"""Independent small-file oracle. No run, block or planner imports."""
from functools import cache


def bitmap(order, widths, selected):
    """Expand physical bytes, without constructing runs or intervals."""
    owners = [col for col in order for _ in range(widths[col])]
    return sum(1 << i for i, col in enumerate(owners) if col in selected)


@cache
def _tables(n, peak):
    """Index by exact number of reads and then required byte mask.

    The rolling row is keyed by the exact union of bytes fetched. Every
    legal read is possible from every state, even a repeated, overlapping
    or wholly unnecessary read. Costs add regardless of overlap. A copy
    propagates minima down to all requirements covered by that union.
    n singleton reads already suffice without overread, so no point with
    > n requests can improve any frontier.
    """
    reads = [(end - start, (1 << end) - (1 << start))
             for start in range(n)
             for end in range(start + 1, min(n, start + peak) + 1)]
    exact = {0: 0}
    tables = []
    for _ in range(n):
        nxt = {}
        for fetched, cost in exact.items():
            for length, mask in reads:
                union, paid = fetched | mask, cost + length
                if union not in nxt or paid < nxt[union]:
                    nxt[union] = paid
        exact = nxt
        row = [exact.get(mask, float("inf")) for mask in range(1 << n)]
        for i in range(n):
            bit = 1 << i
            for mask in range(1 << n):
                if not mask & bit and row[mask | bit] < row[mask]:
                    row[mask] = row[mask | bit]
        tables.append(row)
    return tables


@cache
def optimal(n, peak, need):
    """All Pareto (reads, volume) points in increasing read count."""
    if not need:
        return ((0, 0),)
    best = float("inf")
    result = []
    for k, row in enumerate(_tables(n, peak), start=1):
        if row[need] < best:
            best = row[need]
            result.append((k, best))
    return tuple(result)
