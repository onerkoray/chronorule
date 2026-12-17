# CR1 decision histories and independent checks

**Technical note 02 · 16 December 2026 · Phase 1**

## A change that two endpoints hide

For the same January 15 decision the earlier and later credits are both 1,000. The intervening state lasted 21 days. A comparison restricted to the endpoints cannot recover its timing.

| Knowledge boundary | Rate version | Basis version | Credit |
|---|---|---|---:|
| 2026-01-01 | r1 | absent | unavailable |
| 2026-01-15 | r1 | f1 | 1,000 |
| 2026-02-10 | r1 | f2 | 800 |
| 2026-03-03 | r2 | f2 | 1,000 |

[Input](../examples/unchanged-result.csv) · [Canonical history](../examples/history/unchanged-result.json) · [Endpoint comparison](../examples/diffs/unchanged-result.json)

## Reproduce independently

After preparing the pinned Rust toolchain and locked crates, run these commands in the project root with a fresh output path. The final command needs only Python 3.11+ with SQLite window functions. Replace `history.json` with `examples/history/unchanged-result.json` to check the bundled output without compiling Rust.

```sh
cargo run --locked --offline --release -- history examples/unchanged-result.csv demo 2026-01-15 2026-01-01 2026-03-03 history.json
cargo run --locked --offline --release -- verify-history examples/unchanged-result.csv demo 2026-01-15 2026-01-01 2026-03-03 history.json
python verifier/history.py examples/unchanged-result.csv demo 2026-01-15 2026-01-01 2026-03-03 history.json
```

## Semantics

A query fixes one effective day and an inclusive window of knowledge days. Start and through may be equal. The first state always represents start. Each further state begins at a change in the pair of active IDs, including either ID becoming absent. Each state runs up to the next state, excluding its start. The last state is valid through the query end. Never extrapolate beyond this end. Same-day changes are evaluated together. A new version ID counts even for an identical amount. Events confined to other effective days create no state.

The CR1 history envelope uses the [same canonical encoding](PROTOCOL.md) with format `cr1-history`, engine, profile, decision, on, start, through, snapshot_sha256 and states. The digest covers the authorized view at through. Each state contains from, rate, basis, status and result. Rate and basis are IDs or JSON null. A successful result is a decimal string. An unavailable result is null. Status priority is missing_rate, missing_basis, overflow, then ok. A structural ledger error such as an overlap invalidates the entire request. A ledger with no admitted versions yields a missing_rate state. There are at most 2,049 states for 1,024 rows. The history verifier reads at most 786,432 bytes plus one sentinel byte for oversize detection.

Rust constructs one catalog at the final cut and processes a sorted map of admissions and withdrawals from effective rows. The SQL implementation separately parses CSV, validates intersections with a self-join and collects boundaries for every admitted version. It joins both active keys by interval and uses lag to identify changed pairs. Decimal arithmetic with precision 90 holds every product of two nonnegative signed i128 inputs before applying the range guard and half-even rounding. No floating-point amount passes through SQLite.

## Two distinct integrity checks

1. **Same history.** A library caller may construct two Replay objects from separate input files. Before comparing, Rust projects the later authorized view to the earlier cut and requires byte equality with the entire earlier authorized view. A correction can close an earlier knowledge interval and admit a new row. Altering payloads already admitted, including unselected source labels, returns history_mismatch. The CLI already reads one ledger for a comparison.
2. **Accurate history.** The independent checker receives the expected ledger, decision, effective day and window separately. It rebuilds the history and compares all bytes. A claim with an omitted middle state is rejected even when the endpoints and snapshot digest are correct.

These tests cannot detect coordinated fabrication of the trusted evidence and every claim. The new lineage check assumes immutable payloads and an explicit admission convention. Histories can reveal version identifiers and amounts. Keep them private when applicable.

## Finite calendar experiment

The deterministic [matrix driver](../tests/history_matrix.py) builds eight ledgers from two axes of rectangular intervals. Each has two keys, five knowledge epochs per key, a changing effective split, selected gaps, same-day transitions, exact ties, zero and extreme values. The grid spans twelve effective days and twenty-five knowledge days per ledger around leap day 2024. Each of the 96 Rust histories must equal the corresponding SQL reconstruction byte for byte.

The generator also labels individual dates directly as it constructs rectangles. It chooses the nearest of the two adjacent integers by distance, preferring even values in ties. Every one of the 2,400 expanded states must match these labels. A separate Python point replay using rational arithmetic checks every successful pair and the error status of every failure. The checker also compares the complete sequence of change dates, ruling out extra states between expected transitions.

| Observed state | Cells |
|---|---:|
| Exact credit | 1,243 |
| Missing rate, including both keys absent | 633 |
| Missing basis with a rate present | 270 |
| Overflow | 254 |
| **Total** | **2,400** |

The counts reflect the synthetic design. They are not estimates of error frequency. The matrix is finite, covers one expression and was developed alongside both implementations. No claim of independent institutional review or formal proof is made.

The matrix digest hashes the concatenated canonical history bytes for seed 0 through 7 and effective offset −1 through 10, in that order. Python SQLite generated the [expected digest](../tests/history.sha256). Rust must reproduce it. Sixty-four extra comparisons check invariance to omitted future rows and open knowledge ends. A separate stress case fills all 1,024 rows and checks 2,049 boundaries before attempting one excess row.

## Compatibility

Each release changes the engine field and hence the envelope digest. The alpha.3 Python checkers accept alpha.2 with an explicit --engine 0.1.0-alpha.2 option. The [previous outputs](../archive/alpha2/examples/) and [digests](../archive/alpha2/tests/) are retained. This release preserves [alpha.1 artifacts](../archive/alpha1/examples/) and the [previous digest](../archive/alpha1/tests/expected.sha256). Python can verify an older receipt when the reviewer explicitly supplies the expected version. No version negotiation is performed from claim contents. Rust verifies the current version only.

```sh
python verifier/check.py examples/retroactive-credit.csv demo 2026-01-15 2026-01-15 archive/alpha1/examples/retroactive-credit.2026-01-15.json --engine 0.1.0-alpha.1
python tests/archive.py
```
