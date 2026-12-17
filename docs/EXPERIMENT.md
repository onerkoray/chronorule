# Experiment 03 · When does a chronological sweep help?

16 December 2026 · ChronoRule 0.1.0-alpha.3 · Synthetic paired experiment

## Question

A ledger can be long because many revisions apply to one effective day or because different records cover different days. Only the first situation requires a long change history for a given query. This experiment measures how the two patterns affect the cost of constructing a timeline.

The [alpha.2 reference](../crates/asof/src/comparison.rs) collects change dates and scans the catalog for each key at each date. The [new implementation](../crates/asof/src/lib.rs) indexes admissions and withdrawals in a sorted map for the requested effective day. The sweep closes expired versions before applying new ones at the same boundary. Both keys update before an output state is emitted. Missing intervals, a left boundary inside an active interval and simultaneous swaps are explicit cases.

For n input records, m relevant records and k distinct boundaries, the scan can spend O(nk) on repeated lookups. The new boundary stage uses O(n + m log(k + 1) + k) time and O(k) event storage, with bounded field widths. Both approaches still parse and validate the same ledger. Catalog overlap validation can itself be quadratic. The bound for the boundary stage must not be used as a bound on the full pipeline.

## Design

Both methods execute inside one Rust release test on one Linux x86_64 host. The reference is retained only under cfg(test). Input construction, process startup, file reads, JSON serialization and hashing are outside the timed region. Each measurement includes field parsing, catalog construction, interval validation, state calculations and destruction of the result. The two methods must agree on the complete state sequence and canonical prefix before timing a workload.

Each input size uses equal numbers of rate and basis versions. Queries use the effective date 2010-01-01 and knowledge dates from 1900-01-01 through 3000-01-01.

- **Adjacent.** Both keys are replaced at the start of each successive year. The final expiration produces one more state.
- **Gapped.** Each year of activity is followed by an empty year. The number of states equals the input row count.
- **Sparse.** Each pair covers a distinct effective year. All are admitted at the same time. At most one pair is relevant, and the timeline has one state.

The driver warms up with three batches per method. It then records 24 pairs per workload, alternating which method goes first. Batches contain 36, 9, 3 and 2 calls for 16, 128, 512 and 1,024 rows respectively. Each dot below is a ratio of paired batch durations. Summary times are the medians of batch means. The p95 column uses the 23rd of 24 sorted batch means. The median paired ratio need not equal the ratio of the two medians.

![Scan and sweep timing distributions](../evidence/benchmark/distribution.svg)

## Results and limits

| Workload | Rows | States | Scan median µs | Sweep median µs | Median paired scan / sweep | Faster sweep |
|---|---:|---:|---:|---:|---:|---:|
| Adjacent | 128 | 65 | 335.667 | 351.050 | 0.9249 | 10/24 |
| Adjacent | 1,024 | 513 | 3,554.315 | 3,173.178 | 1.1553 | 19/24 |
| Gapped | 128 | 128 | 377.859 | 389.622 | 0.9692 | 11/24 |
| Gapped | 1,024 | 1,024 | 4,487.474 | 3,487.293 | 1.3074 | 19/24 |
| Sparse | 1,024 | 1 | 2,632.031 | 2,516.023 | 0.9766 | 11/24 |

The clearest benefit in this run occurred with many changes and gaps. The 1,024-row sparse workload had a lower sweep median yet the sweep won fewer than half its pairs. The 128-row adjacent and gapped samples also favored the scan by paired median. These observations argue against a universal speed claim or a portable size threshold. The sweep removes repeated searches on dense histories while retaining one implementation path.

The observations come from one shared machine and one build. The host was not isolated. Batch effects, CPU frequency changes, scheduler interruptions and allocator state may influence timings. The ratios are descriptive. No independence assumption, confidence interval or production latency promise is made. All pairs, including extreme ratios, remain in the published CSV.

[Raw pairs](../evidence/benchmark/pairs.csv) · [All twelve summaries](../evidence/benchmark/summary.csv) · [Build and environment](../evidence/benchmark/environment.json) · [Benchmark driver](../scripts/benchmark.py) · [Figure generator](plot.py)

## Reproduce

With the Rust dependencies already fetched, the first command verifies the published summary without timing anything. The second runs the benchmark in a new directory. The third rebuilds the bundled figure from the published CSV files.

```sh
python scripts/benchmark.py --check evidence/benchmark
python scripts/benchmark.py my-run
python docs/plot.py
```

## Correctness tests distinct from timing

The Rust regression suite generates 1,024 histories with reproducible seeds, permutes row order, compares the entire output against the preserved scan and clips the window at a selected change point. The clipped result must equal the corresponding suffix. Both Rust paths share preparation. The separate [SQL matrix](HISTORY.md) addresses this limitation with a different parser, clock selection and arithmetic implementation.

[The numerical driver](../tests/numeric.py) produces 65,536 indexed cases from SHA-256 of ASCII strings of the form CR3/i/j. Four 128-bit words per index feed sixteen strata. The [test-only Rust example](../crates/core/examples/probe.rs) exercises the actual core functions in one process. The Python reference uses unbounded integers, explicit range guards and rational half-even rounding. Each answer, including every error and mixed cell, must agree. The [locked result inventory](../tests/numeric.json) records input and output digests and status counts.

| Operation | Cases | How to interpret the checks |
|---|---:|---|
| Signed rounding | 24,576 | Includes negative arguments, invalid divisors, exact ties and values one unit from ties. |
| Credit evaluation | 24,576 | Includes signed rejection, decimal ties, the last safe product and the first product above the bound. |
| Two-endpoint comparison | 16,384 | Includes cancellation, overflow in mixed products and endpoint failures. |

Run `python tests/numeric.py target/release/examples/probe --case 140` after the release example build to inspect one case. Append `.exe` on Windows and adjust for a custom Cargo target directory. The sample is deterministic and intentionally boundary-heavy. It is neither a uniform survey nor an exhaustive proof of all i128 inputs.
