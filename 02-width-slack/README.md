# Uncapped request slack under width uncertainty

Run the tests from this directory with assertions enabled (CPython 3.12.3,
standard library). Each command below should exit 0.

```sh
python3 -B slack_verifiers.py
python3 -B physical_check.py
python3 -B binary_check.py
python3 -B score_layouts.py
python3 -B weighted_check.py
python3 -B counting_interpolation_check.py
```

## The two linear decisions

`linear.accepts_dense(old, new, proj, allowance)` accepts random-access
permutations of 0 through d−1, distinct projected labels (possibly empty)
and an allowance of 0 or 1. The Boolean result covers **all** common
feasible byte limits and **all** positive integer widths, unchanged by
permutation. The empty projection needs zero reads. For random-access input sequences,
invalid labels, repeated labels and invalid allowances raise ValueError.
Non-sequences such as None can raise TypeError. The compatibility functions
`all_width_zero_loss_test` and `all_width_one_slack_test` in
`slack_verifiers.py` accept ordinary hashable labels.

For a selection X of skipped old gaps, the old grouping makes 1+|X|
requests. A new gap is forced out if it touches an old exterior label or
a skipped gap. The other new gaps can all be paid out of the same optional
bytes. Assign width d+1 to the excluded labels and 1 to everything else,
and give the old grouping its exact byte cost. Neither layout can then
bridge an excluded label. Thus Equation (2) maximizes
`a + |union of residual neighborhoods in X| − |X|`, where a counts the
new gaps touching the old exterior. Remove each such gap **in full**.

* An empty X forces a. If a exceeds the allowance, reject. With no
  allowance left each old gap must touch at most one residual new gap.
  A singleton X proves necessity and the union bound proves sufficiency.
  Several old gaps may meet the same new gap. In particular, with ABC
  required, AxByC to AxyBC has exact slack zero. The reverse needs one.
* With one left, a row of degree three or two disjoint pairs violate
  the bound. Otherwise the first selected pair covers two vertices and
  each further pair or singleton adds at most one. To check intersection,
  keep the first pair {u,v}. Ignore repeated pairs, reject a disjoint
  pair, and record the outside endpoints of the u and v branches.
  Variation within either branch is fine until both occur. At that point
  all outside endpoints must coincide. This accepts a star or triangle
  and detects even a late cross-branch conflict.

In a word RAM with O(1) array access and word-sized indices, validation
reads each order once and visits at most d projected labels. A second old
scan labels internal chunks once their right delimiter is known. A second
new scan classifies entire gaps, then revisits only residual interiors.
Thus at most 3d old and 3d new layout reads suffice including validation.
There are at most d last-seen probes and d degree inspections. Array
initialization uses O(d) words and time. The decision uses scalar indices
and flags per row, with no sort, pairwise loop, subset masks or unbounded
bitset. Worst-case time and space are both O(d) on this model. For the
Python wrappers add expected O(d) dictionary operations, input encoding,
hashing and equality costs (including key lengths and any arbitrary-size
integers). Adversarial hashes can produce quadratic behavior. The sorted
frontier, exponential oracles and pool scorer are separate from both
linear decisions.

## Checks and expected outputs

`slack_verifiers.py` tests 120 legacy permutations, repeated neighborhoods
and interval corners. Paid old labels take lower endpoints, skipped and
old exterior labels take upper endpoints. In xAyB to AxBy with AB required
and y of width 2, varying x from 1 to 3 yields losses 0, 0, 1.

`physical_check.py` uses all cuts between required chunks, charging end
offset minus first offset per request. It compares both minimum counts
at every integer budget from required volume through the larger one-read
span. It also enumerates Equation (2) independently. Relabeling fixes
the old order. All nonempty projections and new permutations are used.
Required widths are 1 and optional widths range independently over
{1,d+1}. One additional vector per pair varies required and optional widths.

| d | Pairs | Width vectors | Common budgets | Additional budgets |
|---|---:|---:|---:|---:|
| 1 | 1 | 1 | 1 | 1 |
| 2 | 6 | 10 | 10 | 6 |
| 3 | 42 | 114 | 164 | 98 |
| 4 | 360 | 1,560 | 3,848 | 1,484 |
| 5 | 3,720 | 25,320 | 106,160 | 22,944 |
| Total | 4,129 | 27,005 | 110,183 | 24,533 |

Expect zero mismatches. Additional controls cover 12 explicit layouts,
nine realized incidence families, 12 invalid inputs and 24 growth rows
with reference functions disabled. The repeated pairs {1,2}, {1,2}, {3}
have slack 1 and clipped additive bound 2. At 16,384 old gaps, the star
passes one slack and the late conflict fails at row 16,384. Visit counts
describe these paths, not elapsed time.

`binary_check.py` independently segments physical spans at every old
grouping budget for binary optional widths through d=6. It compares with
the corner and threshold expressions in `scenarios.py`. Expect 49,489
pairs, 505,805 vectors, binary risks 0/1/2 on 29,769/18,244/1,476 pairs
and 984 pairs with larger unrestricted risk. These grids overlap.

## Replaying a supplied pool

`score_layouts.py` defaults to `synthetic_pool.json`. Pass a JSON path as
the single argument to score your own data. Use the original order and
each proposed layout as full permutations of 0…d−1, one list of distinct
labels per statement (keep duplicates between statements), and one
positive integer width array indexed by label per observed row group.
The reported fields are total runs and worst per-statement run increase,
clipped sum bound, all-width, coordinate-extrema box, observed and binary
slack. A vulnerable pair is a statement and width row with some common
budget at which optimal count increases. For the three synthetic layouts
expect run totals 3, 2, 2 and vulnerable counts 0, 0, 1. The last
alternative replaces two internal gaps by one old exterior label. That
label can exceed both old widths together at width 3 but cannot do so
on the binary grid. This is an exponential small-old-gap reference scorer.

For an analogous workload, start with the [pinned DuckDB schema and queries](../README.md).
Resolve referenced base columns including predicates in schema order,
keep empty and full scans, and extract compressed chunk lengths from
authorized Parquet footers, packing without padding. Historical inputs
used 43 statements (42 nonempty), 105 labels, 25 active in proper
projections, and 28 width vectors from ten shards. For each of four
active-first seeds (stable, nonincreasing runs per statement, preserved
runs, unrestricted minimum runs), move each active column in turn to every
active position. Deduplicate in insertion order starting with identity
and the four seeds. Seven earlier designs were added retrospectively.
Filter by each slack column at 0, 1 or 2, minimize total runs and use first
occurrence for ties. A generic reconstruction can give different candidates.
The original width rows, projections, optimized seed orders and additions
are not distributed. **The default command cannot regenerate Table 1 or
the 75/0 counts for historical orders 1421 and 2310.**

## Saved arithmetic and boundaries

* `weighted_check.py` reconstructs the seeded instances (2026122209),
  checks saved masks and independently optimizes by variable elimination.
  Expect 30 instances, 578 integer thresholds (466 retained breakpoints),
  28 positive answers and maximum risk 19. The 6,528 corner count is the
  size of the saved direct-control grids. The script checks their saved
  answers and does not run the original graph matching or MIP code.
* `counting_interpolation_check.py` uses rational arithmetic on saved
  answers. Theorem 7.1 recovers 3 (parallel-edge arithmetic control),
  6 and 9 perfect matchings from 4, 12 and 16 queries. Theorem 7.3
  recovers [1,9,18,6] and [1,12,42,44,9]. This does not generate the
  large oracle answers or implement the path/cycle algorithm of Corollary 7.2.
* These checks establish agreement on finite domains. They cannot validate
  production latency, workload representativeness or the general proofs.
