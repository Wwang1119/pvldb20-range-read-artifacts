# Range-read verification artifacts · PVLDB Volume 20

This repository contains two independent offline checks. Use a clean checkout
and CPython with assertions enabled. The verification run was tested on
CPython 3.12.3 on Linux. It uses the standard library, a writable temporary
directory and no network, database, solver, GPU, third-party package or
workload download.

```sh
python3 -B verify_all.py
```

Expect exit 0 and the last line `ALL STANDALONE VERIFICATION CHECKS PASSED.`
Each child must succeed. Missing inputs, wrong witnesses and disabled
assertions fail verification. The first suite invokes a negative CLI example
and checks its exit code and complete report internally.

| Study and instructions | What this checkout checks | What it does not reproduce |
|---|---|---|
| [Certifying Range-Read Budgets Under Column Reordering and Projection Changes](01-projection-cut/README.md) | Fixed-peak frontier and block test against independent byte DP (1,016 masks/peaks and 36,147 cases through four chunks), two separations, cap sensitivity and release gate | Forest optimization, reader traces, Table 8 offsets and historical M3 timings |
| [Request Slack Under Width Uncertainty After Column Reordering in Remote Scans](02-width-slack/README.md) | Linear all-width tests, physical partitions, corners, thresholds, supplied-pool replay, exact elimination and interpolation | Original candidate generation, workload inputs, production matching solver and large counting runs |

The studies share a packed model, a cap example and one ClickBench development
setup. All 2,316 orders evaluated in the second study occur in the first
study's 27,385-order heuristic pool. The second study appended seven orders
to an initial 2,309. Neither the candidate pools nor the workload are
independent replications. The first study changes projected columns at a
fixed peak and measured widths. The second fixes each projection and varies
widths without a peak. The synthetic fixtures are separate examples.

## Sources and permissions

Only verification code and mathematical or synthetic fixtures are included.
Upstream workloads, rewritten files, query text, traces and derived workload
extracts are omitted. Obtain any inputs separately under the applicable
terms. Source availability alone does not specify the authors' exact
historical file snapshots, layout choices or writer settings. No new
license or redistribution rights are conferred by these instructions.

- **ClickBench** (DuckDB schema and 43 analytical queries, commit `ad7464a8be49eaf60d5dab8df46ad62b2463941d`, CC BY-NC-SA 4.0): https://github.com/ClickHouse/ClickBench/tree/ad7464a8be49eaf60d5dab8df46ad62b2463941d/duckdb
- **Public BI Benchmark** (repository MIT license, review underlying data separately, commit `cf9909083bf9ed185cd7f5121a2881e1fea0e7a9`): https://github.com/cwida/public_bi_benchmark/tree/cf9909083bf9ed185cd7f5121a2881e1fea0e7a9
- **Overture Maps Foundation** (`buildings` theme, release `2026-12-16.0`, ODbL 1.0): https://docs.overturemaps.org/guides/buildings/
- **NYC TLC Green Taxi Dataset** (June 2018 Parquet distribution on Azure Open Datasets): https://learn.microsoft.com/en-us/azure/open-datasets/dataset-taxi-green
