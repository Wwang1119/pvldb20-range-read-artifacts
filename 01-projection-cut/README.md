# Fixed-peak range reads under projection changes

Run these commands in this directory with assertions on. The checks use
only the Python standard library (tested here on CPython 3.12.3).
They make no network calls. The CLI tests use a temporary directory.

```sh
python3 -B planner_and_blocks.py
```

Expected exit 0 and a final `[01-projection-cut] PASS`. A failed assertion,
missing fixture or unexpected CLI result fails the suite. The checks cover
the direct run-frontier planner in `release.py`, the consecutive-block
criterion of Theorem 3.2, two synthetic separation examples and a peak
sensitivity example. The direct planner enumerates last run groups and
prunes dominated prefix costs. This package does not implement the
faster price-query algorithm or the layout search.

## Independent reference and denominators

`byte_oracle.py` expands physical bytes and enumerates all nonempty reads
of length at most the peak. Its dynamic program stores the minimum charged
bytes for each exact request count and union of fetched addresses. It
allows overlaps, repeats and reads wholly outside the required bytes.
Minimizing over supersets gives the required-mask frontier. No more than
the file length in singleton reads can be needed at zero overread. Results
are cached by length, peak and mask. The oracle imports no planner code.

The first test checks 127 nonempty masks on seven bytes at peaks 1 through
8 (1,016 frontier matches). Separately, fix the old order to the identity
by relabeling. Enumerate every new permutation, every width vector in
`{1,2}^d`, each integer peak from 1 to the file length, each nonempty
projection S and every nonempty retained subset T of S. Check both
frontiers, compare minima at every old Pareto point, and compare universal
subset safety with the block test. Each block gets its old physical span H
as byte cap and ceil(H/peak) as count cap. Singletons are included.

| d | Cases (order, widths, peak, S) | Safe | T within S | Old vertices with T multiplicity | Adjacent / all pairs falsely accepted |
|---|---:|---:|---:|---:|---:|
| 1 | 3 | 3 | 3 | 3 | 0 / 0 |
| 2 | 72 | 72 | 120 | 120 | 0 / 0 |
| 3 | 1,512 | 1,352 | 4,104 | 4,200 | 0 / 0 |
| 4 | 34,560 | 25,838 | 149,760 | 160,608 | 144 / 144 |
| **Default total** | **36,147** | **27,265** | **153,987** | **164,931** | **144 / 144** |

Expected zero frontier, subset and block mismatches. Reusing T decisions
across parents gives 72,294 side-specific frontier checks and 39,315 old
breakpoints before parent multiplicity. The 133,035 block occurrences
include 56,616 nonsingletons. Pair-only false acceptances are intentional
negative controls. For example, with widths (1,1,2,1), moving 0123 to
1023 at peak 2 preserves every pair in 123 but loses its two-read,
four-byte budget.

The default run stops at eight physical bytes. To add the remaining
synthetic dimension of the paper's finite test, run this separately.

```sh
python3 -B -c 'from planner_and_blocks import verify_dimension; verify_dimension(5)'
```

Expected 892,800 further cases, 539,024 safe and 5,728 false acceptances
by each pair shortcut. Across d=1 through 5, that gives 928,947 cases,
566,289 safe and 5,872 missed failures for all pairs. This checks the
unpruned block criterion. It does not measure pruning performance.

## Synthetic witnesses

`gate_checks.py` compares the planner against every cut of the retained
fields for the two small layouts below. Their full spans fit in one
4 MiB request, so each group needs just one read. The checks cover every
old Pareto point and each single omission at 65,536 bytes of total extra
volume. X is present in the file and excluded from the initial projection.
These examples do not use the paper's workload representatives.

* `ACBX -> ABCX`, B of length 65,537 and all others of length 1. All seven
  nonempty subsets fit with at most one extra request. Omitting B leaves
  AC with a budget of 65,538 bytes. The new single read would cost 65,539,
  so the minimum changes from one to two.
* `ABCDEX -> ADBECX`, all lengths 1. All five single omissions pass.
  Omitting D and E with a three-byte budget changes one read to three.
  The suite checks all 31 nonempty subsets.
* Both orders in each example protect the intact projection. Separately,
  `ABXC -> AXBC` with A, B, C, X of lengths 1, 2, 3, 1 has equal uncapped
  frontiers. Peak 3 and a six-byte budget increase two reads to three.

## Running the offline gate

```sh
python3 -B release.py synthetic_example.json
```

This command **intentionally exits 1** and prints JSON. The original and
safe candidate pass. The fragile candidate fails on `synthetic_group_0`,
template `q_trio`. With all three fields, the old 13-byte read becomes
two reads. No total volume permits one under peak 16. Omitting `c2`
leaves 8 required bytes and a limit of 10. One old read suffices, while
the candidate requires two unless the limit increases to 12. The suite
checks the entire report, a passing variant (exit 0) and eight malformed
or missing inputs (exit 2). A failed gate means at least one layout loses
a protected budget. No data or configuration is changed.

### Building an input from authorized files

1. Use UTF-8 JSON with unique keys as in `synthetic_example.json`. Set
   `peak` to a positive integer per-read byte cap and `extra` to a
   nonnegative integer headroom for the whole omitted batch.
2. Make each independent batch domain (e.g. a row group) one entry in
   `groups`, with a unique string `id`. Its `layouts` map includes
   `original` and the same named candidates across groups. Map each field
   to one or more disjoint half-open byte intervals [start,end). Preserve
   padding and offsets. For a contiguous Parquet column chunk with pages
   in one file, use the earliest positive dictionary/data page offset and
   add the total compressed size. Verify these assumptions against the
   writer and footer. Collect all selected physical leaves under each
   logical field, without overlaps. Check payload identity separately.
   The gate validates equal field sets and total per-field sizes across
   layouts, not content or the correctness of the offsets.
3. List `templates` with unique string IDs within each group, nonempty
   distinct `fields` and an explicit Boolean `single`. Every intact
   template is protected at all old breakpoints. Set `single` true for
   templates of two or more fields that also need every one-field omission
   checked at remaining required bytes plus `extra`. Omitted bytes stay
   in place. No budgets are pooled across templates or groups.
4. Replace the input argument with your file. Inspect `passes`,
   `fewer_equal_more` and each failure's `group`, `template`, `omit`
   (null for intact), `required`, `limit`, both minima and frontiers.
   Null `new_min_bytes_at_old_count` means the old count is unattainable
   even without a total cap. Otherwise `extra_beyond_limit` gives the
   smallest extra volume needed. These are feasible plans for a client
   that can split reads at any byte. They do not predict SDK choices,
   network requests or elapsed time.

## Scope of the workload and timing results

The historical gate used separate workload inputs and expected results
for seven locally rewritten building row groups
(42 intact batches and 126 single omissions per layout). Reconstructing
similar inputs requires your own authorized files, writer settings,
physical orders and template definitions. Original object offsets do not
describe the rewrites. The historical inputs, log data and rewritten
objects are outside this release's redistribution scope. The synthetic
fixture cannot reproduce Table 8 or the ClickBench optimum search.

The reported 1.94 ms for parsed `check(data)` and 27.90 ms for the full
CLI are historical wall-clock medians on an Apple M3 with CPython 3.13.18,
five warm-ups and 51 measured runs on the workload input. Neither command
above benchmarks this machine. The gate source is unchanged (SHA-256
`27095904e6e7ca487368ef9a42e6cc64ddedb0ea8373aabb58c69adb9b886615`).
See the [upstream sources](../README.md) and follow their terms before
accessing or redistributing data.
