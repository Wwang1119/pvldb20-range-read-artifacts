# Range-Read Budget Certification and Request-Slack Artifacts (PVLDB Volume 20)

Standalone, zero-dependency Python (>= 3.10, tested on CPython 3.12/3.13 standard library) verification algorithms and mathematical/synthetic proof checks accompanying two companion studies on range-read coalescing after columnar layout reordering:

1. **`01-projection-cut/` — *Certifying Range-Read Budgets Under Column Reordering and Projection Changes***
   - `release.py`: Offline pre-release layout gate (`check(data)` and CLI) certifying all intact `(requests, bytes)` Pareto breakpoints and single-field omissions at specified byte headroom under a fixed per-request size cap `M`.
   - `planner_and_blocks.py`: Self-contained verification of the fixed-peak run frontier planner, exhaustive 7-byte (1,016-case) byte-mask oracle equivalence, Theorem 3.2 consecutive-block zero-loss characterization against exhaustive byte-level dynamic programming on `{1, 2}^d`, the three-chunk cap-sensitivity witness (`ABXC -> AXBC`), and an incomparable pair separating one-spare arbitrary proper deletions from zero-spare fixed-headroom single omissions.
   - `synthetic_example.json`: Self-contained synthetic layout-gate input illustrating pass/fail failure witnesses.

2. **`02-width-slack/` — *Request Slack Under Width Uncertainty After Column Reordering in Remote Scans***
   - `slack_verifiers.py`: Self-contained implementations and exhaustive finite-grid checks for Lemma 2.1 (sorted-gap frontier sweep), Corollary 3.2 and Proposition 3.3 (linear-time `O(d)` zero- and one-request all-width tests, including the `{1,2}, {1,2}, {3}` repeated-neighborhood witness separating exact slack `1` from additive bound `2`), and Theorem 4.1 (independent interval corner reduction verified against interior integer width grids).
   - `weighted_check.py` and `weighted.json`: Exact variable-elimination cross-check across all 578 candidate thresholds on 30 deterministic synthetic instances (`seed = 2026122209`).
   - `counting_interpolation_check.py`, `count2.json`, and `count2-promise.json`: Exact rational Gaussian elimination and polynomial interpolation checks for the `#P`-completeness reductions (Corollary 7.2 and Theorem 7.3).

## Quick Verification

Run all offline checks (requires only Python >= 3.10 standard library, assertions enabled, no network access):

```sh
python3 -B verify_all.py
```

## Upstream Benchmark Sources

To respect upstream third-party dataset licenses, this repository distributes only self-authored algorithms and synthetic/mathematical verification inputs. Upstream benchmark queries, schemas, and Parquet objects referenced in the papers are publicly available from their official distributions:

- **ClickBench** (DuckDB schema and 43 analytical queries, commit `ad7464a8be49eaf60d5dab8df46ad62b2463941d`, CC BY-NC-SA 4.0): https://github.com/ClickHouse/ClickBench/tree/ad7464a8be49eaf60d5dab8df46ad62b2463941d/duckdb
- **Public BI Benchmark** (commit `cf9909083bf9ed185cd7f5121a2881e1fea0e7a9`): https://github.com/cwida/public_bi_benchmark/tree/cf9909083bf9ed185cd7f5121a2881e1fea0e7a9
- **Overture Maps Foundation** (`buildings` theme, release `2026-12-16.0`, ODbL 1.0): https://docs.overturemaps.org/guides/buildings/
- **NYC TLC Green Taxi Dataset** (June 2018 Parquet distribution on Azure Open Datasets): https://learn.microsoft.com/en-us/azure/open-datasets/dataset-taxi-green
