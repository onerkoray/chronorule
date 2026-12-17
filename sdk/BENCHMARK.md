# CR-07 · The cost of repeated policy resolution

**Question.** How much time does the local WebAssembly integration save if it keeps an immutable schedule between requests? Unlike the cross-engine experiment, all measured paths here produce the same complete registry receipts.

## Experimental design

The [driver](benchmarks/paired.mjs) uses five separate sequential Node v24.24.0 processes on one Linux x86-64 host. Each loads the frozen registry module from Phase 5 and the new SDK Wasm. Each new process records one initialization time, excluding Wasm module compilation. It then runs three warm-up blocks and six measured blocks. Every permutation of the three paths occurs once per process. Each path in a block receives the same deterministic sample of 64 items drawn from the 982 available Atlas GNI inputs. The ordering rotates by process. Rows can repeat across blocks.

- **Original** passes the complete policy and a query across the legacy Wasm interface on every call. This path recompiles the rules for every query.
- **Prepared** keeps the compiled and indexed package in one new Wasm instance. The client submits one query per request.
- **Batch** uses the same prepared instance and sends 64 queries in one request.

The monotonic timer covers request encoding, transport, computation, complete receipt generation and response decoding. Hash verification is outside the timed interval. For every warm-up and measured block, each ordered receipt must match the archived SHA-256 from [results.csv](../registry/study/results.csv). A mismatch aborts collection. All 90 measured batches are retained. They contain 5,760 timed decisions across the three paths. Warm-up results are excluded.

## Measurements

| Path | Median of process medians, µs per decision | Median paired ratio vs original |
|---|---:|---:|
| Original | 1508.46 | 1.000× |
| Prepared | 422.06 | 3.256× |
| Batch of 64 | 508.45 | 3.300× |

The median one-time initialization cost for a prepared instance was 26.48 ms. A one-off query can lose time to setup. Each per-process estimate is the median of its six batch means. Ratios are calculated within processes and then summarized by their median. This differs from dividing the two aggregate medians. The initial measurement is repeated as metadata on rows from the same process and counted only once in the summary.

The batch path was slower than the prepared single path in two of the five processes. The small difference between the two paired speed ratios does not establish an advantage for batching.

The two prepared modes share a new transport and a policy handle. The improvement combines avoided recompilation, indexed selection, fewer input bytes and different encoding overhead. The experiment does not isolate any one mechanism. There are no native speed claims, no general throughput guarantee and no inference about service traffic. The five processes share a machine. The immutable graph is small and the classification program is simple. The [raw observations](results/paired/samples.csv), [artifact fingerprints](results/paired/host.json) and [summary](results/paired/summary.json) are available for inspection.

## Repeat

Use the repository root with Node 24 and Python 3.11+. The first command recomputes the archived summary and verifies the sample order, digests and balanced design. The second records new timings in a previously unused directory. It will refuse to overwrite an existing run.

```sh
python sdk/benchmarks/run.py
python sdk/benchmarks/run.py local-run
```

The [finite Rust comparison](tests/index.rs) separately checks 16,900 queries over 676 ordered two-edition histories with five effective days and five cuts, including both outer gaps. The two clients additionally replay the 3,018-case registry corpus against the Python reference, including rejected packages, invalid inputs and control reports. Passing this test demonstrates agreement over that corpus. It does not establish formal equivalence for all possible policies.

