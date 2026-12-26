"""Optional larger check of Section 8.2, including the d=6 binary grid."""
from collections import Counter
from itertools import combinations, permutations, product

from physical_check import equation, gaps, groups
from linear import accepts_dense
from scenarios import interval_risk


def check():
    risks = Counter()
    vectors = larger = 0
    for d in range(1, 7):
        old = tuple(range(d))
        for size in range(1, d+1):
            for req in combinations(old, size):
                optional = tuple(x for x in old if x not in req)
                scenarios = []
                for vals in product((1, 2), repeat=len(optional)):
                    w = dict.fromkeys(req, 1)
                    w.update(zip(optional, vals))
                    scenarios.append((w, groups(old, req, w)))
                for new in permutations(old):
                    worst = 0
                    for w, before in scenarios:
                        after = groups(new, req, w)
                        # Tighten to every old grouping cost, including dominated plans.
                        for cost, k in before:
                            worst = max(worst, min(t for b, t in after if b <= cost) - k)
                        vectors += 1
                    pair = interval_risk(gaps(old, req), gaps(new, req), [1]*d, [2]*d)
                    assert pair == (worst, worst), (old, new, req, worst, pair)
                    exact = equation(old, new, req)[0]
                    assert exact >= worst
                    for delta in (0, 1):
                        assert accepts_dense(old, new, req, delta) == (exact <= delta)
                    larger += exact > worst
                    risks[worst] += 1
        print(f"d<={d} cases={sum(risks.values())} vectors={vectors} "
              f"binary={dict(risks)} unrestricted_larger={larger}")
    assert vectors == 505805 and larger == 984 and risks == {0: 29769, 1: 18244, 2: 1476}


if __name__ == "__main__":
    check()
