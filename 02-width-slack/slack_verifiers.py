#!/usr/bin/env python3
"""Self-contained verifiers for Paper 02: sorted-gap frontiers, linear 0/1 slack tests, and interval corners."""
from itertools import permutations, product
from scenarios import interval_risk
from linear import all_width_zero_loss_test, all_width_one_slack_test

if not __debug__:
    raise RuntimeError("Run with assertions enabled (do not pass -O).")


def internal_gaps(order, proj):
    req = set(proj)
    indices = [i for i, c in enumerate(order) if c in req]
    if len(indices) <= 1:
        return []
    gaps = []
    for a, b in zip(indices, indices[1:]):
        if b > a + 1:
            gaps.append(frozenset(order[a + 1 : b]))
    return gaps


def min_requests_uncapped(order, proj, widths, budget: int) -> int:
    """Lemma 2.1: without a size cap, bridge shortest internal gaps within B - U."""
    proj = tuple(proj)
    if not proj:
        return 0
    u = sum(widths[c] for c in proj)
    assert budget >= u
    gaps = sorted(sum(widths[c] for c in g) for g in internal_gaps(order, proj))
    runs = 1 + len(gaps)
    rem = budget - u
    bridged = 0
    for gw in gaps:
        if gw <= rem:
            rem -= gw
            bridged += 1
        else:
            break
    return runs - bridged


def exact_delta_for_widths(old_order, new_order, proj, widths) -> int:
    """Exact max_{B >= U} (R_new(B, w) - R_old(B, w)) via Lemma 2.1 prefix sums."""
    proj = tuple(proj)
    if not proj:
        return 0
    old_g = sorted(sum(widths[c] for c in g) for g in internal_gaps(old_order, proj))
    new_g = sorted(sum(widths[c] for c in h) for h in internal_gaps(new_order, proj))
    # Merge old and new prefix sums, paying equal costs before comparing counts.
    paid = used = j = worst = 0
    for i, cost in enumerate([0] + old_g):
        paid += cost
        while j < len(new_g) and used + new_g[j] <= paid:
            used += new_g[j]
            j += 1
        worst = max(worst, (len(new_g) - j) - (len(old_g) - i))
    return worst


def verify_repeated_neighborhood_witness():
    """Verify the {1,2}, {1,2}, {3} witness where additive bound = 2 but exact all-width slack = 1."""
    old_order = ("R0", "a1", "a2", "R1", "b1", "b2", "R2", "c1", "R3")
    new_order = ("R0", "a1", "b1", "R1", "a2", "b2", "R2", "c1", "R3")
    proj = ("R0", "R1", "R2", "R3")
    assert all_width_one_slack_test(old_order, new_order, proj) is True
    assert all_width_zero_loss_test(old_order, new_order, proj) is False
    # Check across all width vectors in {1, 2, 4}^5
    opts = ("a1", "a2", "b1", "b2", "c1")
    worst = 0
    for vals in product((1, 2, 4), repeat=5):
        w = {r: 1 for r in proj}
        w.update(zip(opts, vals))
        worst = max(worst, exact_delta_for_widths(old_order, new_order, proj, w))
    assert worst == 1


def verify_interval_corner_theorem():
    """Verify Theorem 4.1: worst-case slack over [l_i, u_i] equals max over skipped-old-gap corners."""
    old_order = ("R0", "x", "y", "R1", "z", "R2")
    new_order = ("R0", "x", "R1", "y", "z", "R2")
    proj = ("R0", "R1", "R2")
    bounds = {"x": (1, 4), "y": (2, 5), "z": (1, 4)}
    # Brute-force over all integer widths in the box
    grid_max = 0
    for wx in range(1, 5):
        for wy in range(2, 6):
            for wz in range(1, 5):
                w = {"R0": 1, "R1": 1, "R2": 1, "x": wx, "y": wy, "z": wz}
                grid_max = max(grid_max, exact_delta_for_widths(old_order, new_order, proj, w))
    old_g = internal_gaps(old_order, proj)
    new_g = internal_gaps(new_order, proj)
    lo = {x: pair[0] for x, pair in bounds.items()}
    hi = {x: pair[1] for x, pair in bounds.items()}
    assert grid_max == 1 and interval_risk(old_g, new_g, lo, hi) == (1, 1)
    # Only x is exterior in the old order. A low x gives no loss.
    old_g, new_g = [internal_gaps(layout, "AB") for layout in ("xAyB", "AxBy")]
    lo, hi = {"x": 1, "y": 2}, {"x": 3, "y": 2}
    assert interval_risk(old_g, new_g, lo, lo) == (0, 0)
    assert interval_risk(old_g, new_g, lo, hi) == (1, 1)
    assert [exact_delta_for_widths("xAyB", "AxBy", "AB", dict(A=1, B=1, y=2, x=x))
            for x in range(1, 4)] == [0, 0, 1]


def verify_small_permutations():
    """Exhaustive check of Corollary 3.2 and Proposition 3.3 against positive-width grids on d=5."""
    items = ("R0", "R1", "R2", "x", "y")
    proj = ("R0", "R1", "R2")
    checked = 0
    for perm in permutations(items):
        z_pred = all_width_zero_loss_test(items, perm, proj)
        o_pred = all_width_one_slack_test(items, perm, proj)
        worst = 0
        for wx, wy in product((1, 2, 5, 11), repeat=2):
            w = {"R0": 1, "R1": 1, "R2": 1, "x": wx, "y": wy}
            worst = max(worst, exact_delta_for_widths(items, perm, proj, w))
        assert z_pred == (worst == 0)
        assert o_pred == (worst <= 1)
        checked += 1
    return checked


if __name__ == "__main__":
    verify_repeated_neighborhood_witness()
    verify_interval_corner_theorem()
    n_perm = verify_small_permutations()
    print(
        f"[02-width-slack] PASS: {n_perm} permutation frontier checks, "
        f"repeated-neighborhood Proposition 3.3 witness, and Theorem 4.1 interval-corner equivalence."
    )
