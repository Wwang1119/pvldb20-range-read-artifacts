#!/usr/bin/env python3
"""Offline checks of fixed-peak planning, Theorem 3.2 and release witnesses."""
from collections import Counter
from itertools import combinations, permutations, product
from math import factorial

from byte_oracle import bitmap, optimal
from release import at, frontier

if not __debug__:
    raise RuntimeError("Run with assertions enabled (do not pass -O).")


def packed_spans(order, widths, subset):
    pos = 0
    spans = []
    for col in order:
        w = widths[col]
        if col in subset:
            spans.append((pos, pos + w))
        pos += w
    return spans


def verify_seven_byte_oracle():
    checked = 0
    for peak in range(1, 9):
        for need in range(1, 128):
            spans = [(i, i + 1) for i in range(7) if need & (1 << i)]
            assert tuple(frontier(spans, peak)) == optimal(7, peak, need), (peak, need)
            checked += 1
    assert checked == 1016
    return checked


def subsets(labels):
    return [s for size in range(1, len(labels) + 1) for s in combinations(labels, size)]


def consecutive_blocks(projection):
    # Consecutive in the projected old order, possibly with physical gaps.
    return [projection[i:j] for i in range(len(projection))
            for j in range(i + 1, len(projection) + 1)]


def verify_dimension(d):
    """Check every old/new frontier, every old breakpoint, and every block.

    The old layout is the identity by relabeling. Cache decisions for T
    once per (widths, new order, peak), then account for every parent S.
    The independent truth path uses only byte masks and optimal(), without
    planner spans, frontier(), at() or the block predicate.
    """
    old = tuple(range(d))
    projections = subsets(old)
    retained = {s: subsets(s) for s in projections}
    blocks = {s: consecutive_blocks(s) for s in projections}
    adjacent = {s: list(zip(s, s[1:])) for s in projections}
    pairs = {s: list(combinations(s, 2)) for s in projections}
    counts = Counter()
    first_miss = None
    for widths in product((1, 2), repeat=d):
        n = sum(widths)
        before = {t: packed_spans(old, widths, t) for t in projections}
        needs = {t: bitmap(old, widths, t) for t in projections}
        for order in permutations(old):
            after = {t: packed_spans(order, widths, t) for t in projections}
            wants = {t: bitmap(order, widths, t) for t in projections}
            for peak in range(1, n + 1):
                truth, tested, block, budgets = {}, {}, {}, {}
                for t in projections:
                    case = (d, widths, order, peak, t)
                    ref = optimal(n, peak, needs[t])
                    alt = optimal(n, peak, wants[t])
                    f = frontier(before[t], peak)
                    g = frontier(after[t], peak)
                    assert tuple(f) == ref and tuple(g) == alt, (case, f, ref, g, alt)
                    counts["frontiers"] += 2
                    # Larger count and byte caps preserve feasibility.
                    # At each true old frontier vertex check both minima.
                    ok = ran_ok = True
                    for k, b in ref:
                        j = min(r for r, v in alt if v <= b)
                        j_run = at(g, b)[0]
                        assert at(f, b) == (k, b) and j_run == j, (case, k, b, j, j_run)
                        ok &= j <= k
                        ran_ok &= j_run <= k
                    truth[t], tested[t], budgets[t] = ok, ran_ok, len(ref)
                    counts["unique_old_breakpoints"] += len(ref)
                    # Test this block's single budget, including singletons.
                    h = before[t][-1][1] - before[t][0][0]
                    block[t] = at(g, h)[0] <= (h + peak - 1) // peak
                    # Independent endpoints via the first and last set bits.
                    mask = needs[t]
                    span = mask.bit_length() - (mask & -mask).bit_length() + 1
                    assert h == span and block[t] == any(
                        r <= (span + peak - 1) // peak and v <= span for r, v in alt
                    ), (case, h, span, block[t], alt)

                for s in projections:
                    exact = all(truth[t] for t in retained[s])
                    brute = all(tested[t] for t in retained[s])
                    theorem = all(block[t] for t in blocks[s])
                    adj = all(tested[t] for t in adjacent[s])
                    pair = all(tested[t] for t in pairs[s])
                    case = (d, widths, order, peak, s)
                    assert brute == exact == theorem, (case, exact, brute, theorem)
                    assert not exact or (adj and pair), case
                    counts["cases"] += 1
                    counts["safe"] += exact
                    counts["retained"] += len(retained[s])
                    counts["breakpoints"] += sum(budgets[t] for t in retained[s])
                    counts["blocks"] += len(blocks[s])
                    counts["nonsingleton"] += len(blocks[s]) - len(s)
                    counts["adjacent_false_accept"] += adj and not exact
                    counts["pairs_false_accept"] += pair and not exact
                    if adj and not exact and first_miss is None:
                        first_miss = case
    peak_rows = factorial(d) * sum(sum(w) for w in product((1, 2), repeat=d))
    assert counts["cases"] == peak_rows * (2**d - 1)
    assert counts["retained"] == peak_rows * (3**d - 2**d)
    if first_miss:
        print("First adjacent-pair false acceptance (d,widths,new,M,S):", first_miss)
    print(f"d={d}", dict(counts), "frontier/subset/block mismatches=0", flush=True)
    return counts


def verify_consecutive_block_theorem():
    totals = Counter()
    for d in range(1, 5):
        totals.update(verify_dimension(d))
    assert totals["cases"] == 36147 and totals["safe"] == 27265
    assert totals["adjacent_false_accept"] == totals["pairs_false_accept"] == 144
    print("d=1..4 cumulative", dict(totals))


if __name__ == "__main__":
    from gate_checks import verify_cli, verify_witnesses

    print("7-byte frontier matches:", verify_seven_byte_oracle())
    verify_consecutive_block_theorem()
    verify_witnesses()
    verify_cli()
    print("[01-projection-cut] PASS")
