"""Uncapped all-width tests. The dense path uses only array indices and scalar state."""
from dataclasses import dataclass


@dataclass
class Visits:
    # Includes permutation validation and every indexed layout read.
    old: int = 0
    new: int = 0
    projection: int = 0
    dedup: int = 0
    neighbors: int = 0


def _permutation(order, d):
    if len(order) != d:
        raise ValueError("layout lengths differ")
    seen = [False] * d
    for x in order:
        if type(x) is not int or not 0 <= x < d or seen[x]:
            raise ValueError("expected a permutation of range(d)")
        seen[x] = True


def _incidence(old, new, proj, visits):
    d = len(old)
    _permutation(old, d)
    _permutation(new, d)
    visits.old += d
    visits.new += d
    required = [False] * d
    for x in proj:
        visits.projection += 1
        if type(x) is not int or not 0 <= x < d or required[x]:
            raise ValueError("expected distinct projected labels in range(d)")
        required[x] = True

    # Only label a block once it has required delimiters on BOTH sides.
    owner = [-1] * d
    m = 0
    left = None
    for i, x in enumerate(old):
        visits.old += 1
        if required[x]:
            if left is not None and left < i:
                for k in range(left, i):
                    visits.old += 1
                    owner[old[k]] = m
                m += 1
            left = i + 1

    # Store just the first two neighbors and the true degree of each row.
    degree, first, second, last = ([0] * m, [-1] * m, [-1] * m, [-1] * m)
    a = 0
    left = None
    exterior = False
    for i, x in enumerate(new):
        visits.new += 1
        if not required[x]:
            if owner[x] < 0:
                exterior = True
            continue
        if left is not None and left < i:
            if exterior:
                a += 1  # Remove this WHOLE gap before computing residual degrees.
            else:
                for k in range(left, i):
                    visits.new += 1
                    g = owner[new[k]]
                    visits.dedup += 1
                    if last[g] == i:
                        continue
                    last[g] = i  # right delimiter index uniquely identifies the gap
                    degree[g] += 1
                    if degree[g] == 1:
                        first[g] = i
                    elif degree[g] == 2:
                        second[g] = i
        left = i + 1
        exterior = False
    return a, degree, first, second


def accepts_dense(old, new, proj, allowance, visits=None):
    """Decide delta* <= allowance (0 or 1). Layouts are random-access permutations."""
    if type(allowance) is not int or allowance not in (0, 1):
        raise ValueError("allowance must be 0 or 1")
    if visits is None:
        visits = Visits()
    a, degree, first, second = _incidence(old, new, proj, visits)
    if a > allowance:
        return False
    u = v = None
    outside = [None, None]
    varied = [False, False]
    for g, size in enumerate(degree):
        visits.neighbors += 1
        if size > 1 + allowance - a:
            return False
        if size != 2:
            continue
        x, y = first[g], second[g]
        if u is None:
            u, v = x, y
            continue
        if (x, y) == (u, v):  # endpoints occur in increasing new-order position
            continue
        if u == x or u == y:
            branch, end = 0, y if u == x else x
        elif v == x or v == y:
            branch, end = 1, y if v == x else x
        else:
            return False
        if outside[branch] is None:
            outside[branch] = end
        elif outside[branch] != end:
            varied[branch] = True
        if outside[1 - branch] is not None:
            if varied[0] or varied[1] or outside[0] != outside[1]:
                return False
    return True


def _labels(old, new, proj, allowance):
    # Expected linear for ordinary constant-cost hashable keys. No hashing in the core.
    index = {x: i for i, x in enumerate(old)}
    if len(index) != len(old) or len(new) != len(old):
        raise ValueError("expected permutations of the same distinct labels")
    try:
        return accepts_dense(range(len(old)), [index[x] for x in new],
                             (index[x] for x in proj), allowance)
    except KeyError as exc:
        raise ValueError("label absent from old order") from exc


def all_width_zero_loss_test(old_order, new_order, proj):
    """Corollary 3.2, including the empty projection."""
    return _labels(old_order, new_order, proj, 0)


def all_width_one_slack_test(old_order, new_order, proj):
    """Proposition 3.3, including the empty projection."""
    return _labels(old_order, new_order, proj, 1)
