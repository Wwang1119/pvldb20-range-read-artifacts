"""Exact small-gap reference scores. Exponential in old gaps, never used by linear.py."""
from itertools import product


def interval_risk(old, new, lower, upper):
    """Return both corner and threshold answers on two lists of internal gaps.

    Widths of required labels cancel. Optional labels outside the old
    internal gaps are ALWAYS at their upper endpoints.
    """
    by_count = by_margin = 0
    for skipped in product((False, True), repeat=len(old)):
        paid = set().union(*(g for g, skip in zip(old, skipped) if not skip))
        available = sum(lower[c] for c in paid)
        costs = [sum(lower[c] if c in paid else upper[c] for c in h) for h in new]
        residual = available
        new_skips = len(costs)
        for cost in sorted(costs):
            if cost > residual:
                break
            residual -= cost
            new_skips -= 1
        s = sum(skipped)
        by_count = max(by_count, new_skips - s)
        for z in set(costs):
            margin = sum(min(z, y) for y in costs) - available - s*z
            by_margin = max(by_margin, -(-margin // z))
    return by_count, by_margin
