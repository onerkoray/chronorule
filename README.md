# ChronoRule

**Replay a decision at a past knowledge cut. Verify what changed, even when the total stayed the same.**

0.16.0-preview.1 · [Interactive revision dashboard](https://chronorule.korayoner.dev/) · CR1 and CR2 preview · English

[Timing and properties](docs/EXPERIMENT.md) · [History audit](docs/HISTORY.md) · [Protocol](docs/PROTOCOL.md) · [Study design](docs/STUDY.md) · [Release evidence](evidence/README.md) · [Original RFC](rfc/README.md) · [Dependency register](docs/dependencies.csv)

A usage correction and a revised rate can cancel out. Comparing only the final credit would miss both changes. ChronoRule reconstructs the calculation from a supplied ledger, identifies the selected versions and evaluates the mixed cases needed to explain the difference. The reviewer supplies the trusted ledger and dates independently of the claim.

## Cite this preview

Öner, K. (2026). *ChronoRule. Bitemporal decision replay and verification* (0.16.0-preview.1) [Software]. Zenodo. [10.5281/zenodo.25318457](https://doi.org/10.5281/zenodo.25318457)

[Download the archived ZIP](https://zenodo.org/records/25318457/files/ChronoRule-0.16.0-preview.1.zip?download=1) · [Release checks](release/README.md)

Software Heritage [`swh:1:rev:877e1fe56bd6b31fe5a4c40a4b41ec850c98bb70`](https://archive.softwareheritage.org/swh:1:rev:877e1fe56bd6b31fe5a4c40a4b41ec850c98bb70/)

For reproducible comparisons, report the record format, producer version, corpus digest and study or example IDs. Cite the underlying data and policy sources separately.

## Phase 16 · Inspect a revision

Download and extract the [source archive](https://github.com/onerkoray/chronorule/archive/refs/heads/main.zip) and open [Dashboard](public/index.html). Compare **2,225 research pairs** across crop estimates and income bands, or switch to **32 illustrative tax scenarios**. Choose a year, an outcome and a record. Change individual factors to inspect a mixed result, pin two decisions for comparison or verify the entire filtered selection locally.

[Dashboard guide](dashboard/README.md) · [Local test evidence](evidence/dashboard.txt) · [Release review](release/README.md)

| Task | Open |
| --- | --- |
| Load a ledger and replay the same day at two cuts | [Replay](public/replay.html) · [Evidence](public/replay.html#evidence) · [Methods](public/replay.html#methods) |
| Follow published estimates or income thresholds | [Study](public/study.html) · [Margins](public/margins.html) |
| Build and run a policy | [Rules](public/rules.html) · [Registry](public/registry.html) · [Batch](public/batch.html) |
| Inspect allocations and machine-checked proofs | [Effects](public/effects.html) · [Verify](public/verify.html#proofs) |

## Phase 15 · Does signed rounding agree with the specification?

A negative half is a useful test. For −25 divided by 10, nearest-even gives −2, while floor and ties away from zero give −3. The [refinement study](proofs/REFINEMENT.md) explains why the translated Rust rounding functions agree with the earlier specification, including the cases where truncation and floor start from different quotients.

Open [Verify → Lean proofs](public/verify.html#proofs) to inspect 46 theorems. Select `signed_round`, `product_refines` or `accepted_total`. The [new report](proofs/results/refinement.json) covers 28,535 comparison rows, including nine checked effect overflows. These comparisons overlap earlier suites. Template translation and compilation remain trusted.

**Research preview.** Start with `python -S release/check.py` from the extracted root for offline checks. For a fresh Rust and Lean run use `python proofs/refinement.py --all` after [setup](proofs/REFINEMENT.md). Read the [release review](release/README.md) before distribution. The package has native Linux evidence. See [private reporting](SECURITY.md) and check the native workflow for platform evidence.

## Phase 14 · What survives a later correction?

Suppose a meter reading is corrected on 3 March. A February replay must still return the earlier reading, and must hide its March closure date. A rate announced in February for April can already appear in a February replay about April. The two clocks answer different questions.

Open [Verify → Lean proofs](public/verify.html#proofs) from the extracted archive. Choose `no_future_effect` to inspect how later facts affect evaluation, or `reconstruct_any` to recover the value of any subset of changes. Each of the 31 theorems has an explanation, source location, proof and assumption report.

The [formal model](proofs/README.md) covers temporal selection, checked expression evaluation and exact allocation of interactions. Lean checks the model. A separate [implementation comparison](proofs/results/bridge.json) tests 4,286 projections against Rust and Python. Nine additional effect overflows lie outside the unbounded attribution model. A proof of the entire Rust engine remains open.

```sh
python proofs/run.py          # Python only, regenerate vectors and verify archives
python proofs/kernel.py       # Rebuild proofs and rejection controls with Lean 4.19.0
python proofs/run.py --all    # Also run Rust, Lean projections and Chromium
```

[Setup and proof boundaries](proofs/README.md) · [Standalone proof kit](public/assets/cr14-proofs.zip) · [Axiom report](proofs/results/axioms.txt) · [Local evidence](evidence/proofs.txt)

## Phase 13 · Can another implementation reproduce the certificate?

Open [Effects](public/effects.html) from the extracted distribution. The page rebuilds every result using the new [JavaScript verifier](public/assets/independent.js) before displaying it. Use **Check a certificate** to compare an external file against the selected query. Save the check, query and matching certificate to repeat the verification outside the browser.

[Profile and commands](conformance/PROFILE.md) · [Portable synthetic kit](public/assets/cr13-kit.zip) · [Methods and limits](conformance/README.md) · [Machine reports](conformance/results) · [Local test record](evidence/conformance.txt)

From the root, Node.js 24 alone can run the 351-case comparison and verify the example.

```sh
node conformance/cli.mjs suite
node conformance/cli.mjs check coalitions/examples/award.query.json coalitions/examples/award.claim.json
```

For research replication, run `python conformance/run.py` with Node 24 and Python 3.11+. Follow the [full build instructions](conformance/README.md#reproduce) for native Rust and offline browser tests.

## Phase 12 · A rate that never took effect

Open [Effects](public/effects.html#policy) after extraction and choose **Policy · VAT and GST**. Set the target to the South African withdrawal example to see two projections for the same day. Choose Canada 2008 and the larger hypothetical base to see how a rate cut can leave the final amount unchanged.

The [study](policy/README.md) links [19 official records](policy/sources/README.md) in six countries to 12 implemented rate transitions and one withdrawn proposal. Review the [protocol](policy/PROTOCOL.md), [16 comparisons](policy/results/panel.csv), [schedule faults](policy/results/faults.json) and [local run](evidence/policy.txt). Values are historical rate parameters and abstract arithmetic examples. No invoices or transaction-level outcomes enter this sample.

Run `python policy/run.py` with Python 3.11+ for the offline evidence audit. Use [the execution guide](policy/README.md#run-and-audit) for `python policy/run.py --all` with Rust, Node and Chromium.

## Phase 11 · How reliable are the contributions?

Extract the release, open [Effects](public/effects.html#validation) and expand **Validation lab**. Explore the safe arithmetic limit by factor count, inspect the two solver results, download formulas and compare request latencies on two graphs. All nine pages retain the shared site kit.

The [validation report](validation/README.md) separates 59 mathematical checks and 11 controls from tests of the Rust kernel on 648 tables. The [portable kit](validation/suite/README.md) lets another implementation compare 78 synthetic replies byte for byte. The [timing protocol](validation/PROTOCOL.md) and [raw data](validation/results/paired/raw.csv) document 1,944 measurements on one host.

Run `python validation/run.py` from the root with Python 3.11+ to audit archived evidence offline. Follow the [execution guide](validation/README.md#replicate) for `python validation/run.py --all` to execute Z3, cvc5, native Rust, the shipped Wasm module, Python and Chromium. [Recorded run](evidence/validation.txt).

## Phase 10 · When simultaneous changes cancel

Open [Joint effects](public/effects.html) from an extracted folder. The example starts with an award of 1,200 and ends at 1,200. Switch the bonus, quantity, upstream rate and downstream cap separately. The sixteen combinations range from 1,100 to 1,400. Inspect which substitutions suffice and how each factor contributes across all orders. You can also open a local query and export a certificate.

The [new Rust and WebAssembly engine](coalitions/README.md) compares two registry decisions over a compatible dependency graph. It accepts up to eight changed facts and rule revisions combined. The [independent Python checker](coalitions/check.py) reconstructs all values and computes exact rational contributions by averaging permutations. No stored attribution is taken as an input to verification.

The [study](coalitions/REPORT.md) analyzes 781 World Bank income comparisons and 1,444 USDA-NASS accounting comparisons. The panels reuse archived sources. They do not measure a common outcome. See the [protocol](coalitions/PROTOCOL.md), [format and equations](coalitions/SPEC.md), [panel](coalitions/results/panel.csv), [claim stream](coalitions/results/claims.jsonl) and [local evidence](evidence/coalitions.txt).

From the root, verify the example or the complete study with Python 3.11+ and the standard library. Node 24 runs the shipped Wasm corpus without installing packages.

```sh
python coalitions/check.py coalitions/examples/award.query.json coalitions/examples/award.claim.json
python coalitions/reproduce.py
node coalitions/tests/wasm.mjs
```

For a source build run `cargo fetch --locked --manifest-path coalitions/Cargo.toml` once and then `python coalitions/reproduce.py --native`. The pinned native and Wasm rebuild commands are in the [replication guide](coalitions/README.md).


## Phase 9 · How close is the next band?

Open [Decision margins](public/margins.html) directly from an extracted folder. Select a year, an income change limit and an economy code. Try the nearest change in either direction, then download the original query and certificate for independent checking. The page runs the prepared SDK WebAssembly module. The margin search is run offline in Rust before distribution.

At a 1% change limit, 9 of 982 observed economy-years can cross a threshold. Of the 21 historical disagreements, one can reach the recorded band at that limit. The 108 missing incomes remain in the panel. These are scenarios using a single later snapshot. See [interpretation and missingness](sensitivity/README.md), [protocol](sensitivity/PROTOCOL.md), [results](sensitivity/results/panel.csv) and [local evidence](evidence/margins.txt).

## Phase 8 · An independently checkable interval

A [Rust library and CLI](margins/README.md) find the nearest change to a selected output in either direction for one input at fixed dates. The Python verifier checks that the entire interval has the claimed output, including when the same value returns after an intervening change. The original producers, receipt formats and archived measurements remain unchanged.

From the repository root, run the three commands below with Python 3.11+ and no installed packages. The first checks a one-point spike. The second checks each ordered query against its claim. The third reconstructs the full study and links each claim to the existing registry evidence.

```sh
python margins/check.py margins/examples/example.query.json margins/examples/example.claim.json
python margins/check.py --stream sensitivity/results/queries.jsonl sensitivity/results/certificates.jsonl
python sensitivity/reproduce.py
```

To regenerate the calculations from source, run `cargo fetch --locked --manifest-path margins/Cargo.toml` once with the pinned toolchain and then `python sensitivity/reproduce.py --native`. The runner compares the generated bytes with the archive. A visit limit produces an explicit inconclusive result. The verifier does not authenticate the inputs or attest to their real-world accuracy.


## Phase 7 · One policy, many decisions

Open [Batch replay](public/batch.html) from the extracted folder. The five annual income schedules compile once. The browser replays 982 decisions and checks each full receipt against the archived reference. Adjust the batch size or year, filter the table and save the complete stream as JSON Lines. The [site integration](docs/SITE.md) uses the common korayoner.dev stylesheet and locally served fonts.

The [Rust, Python and TypeScript SDKs](sdk/README.md) expose the same query fields. They retain the Phase 5 receipt contract. In the [paired experiment](sdk/BENCHMARK.md), the median within-process speed ratio was 3.26× for prepared single calls and 3.30× for batches of 64. Both estimates describe a warm, local Wasm workload on one host. See the [execution log](evidence/sdk.txt).

Run a three-cut example with Node 24 or audit the archive with Python 3.11+. Neither command needs a package install.

```sh
node sdk/examples/replay.mjs
python sdk/reproduce.py
```

## Phase 6 · Verification lab

Open [Verify](public/verify.html) from the extracted folder. The **Future disclosure** example shows how a faulty change can reveal a closure date before the observer could know it. Replay the original Rust engine in WebAssembly and check the receipt digest. Inspect the two-solver queries and download raw timing records on the same page.

The [research note](verification/REPORT.md) separates properties of a mathematical model from finite Rust tests. Nineteen integer obligations, nine injected source faults and a 2,589-case cross-engine comparison are documented. Read the [replication instructions](verification/README.md), [comparison protocol](verification/benchmarks/PROTOCOL.md) and [local evidence](evidence/verification.txt).

Check the archived results offline with Python 3.11 or later. The full experiment requires the optional tools listed in the replication instructions.

```sh
python verification/reproduce.py
```

## Phase 5 · Rule history and independent replay

Open [Registry](public/registry.html) directly after extraction. Compare two knowledge cuts for the same decision, trace an upstream correction through the award cap and export the selected receipt. Choose **Income groups** to inspect 1,090 economy-year records, including missing values and hypothetical comparisons. The [study](registry/study/README.md) explains why 21 disagreements with the recorded groups cannot establish historical error.

[Quick start and signed packages](registry/README.md) · [Registry protocol](registry/SPEC.md) · [Source register](registry/study/sources.json) · [Observed checks](evidence/registry.txt)

Run the independent suite with Python 3.11+ and SQLite from the repository root.

```sh
python registry/reproduce.py
```

The registry resolves complete schedules and runs the Phase 4 compiler for each dependency. A registry receipt binds the admitted history and nests CR2 receipts. Standalone rules and earlier receipt readers remain available. Ed25519 is an optional publication check supplied through OpenSSL. The demonstration key has no institutional authority.

## Phase 4 · Rules with explicit units

Extract the archive. Open [Rule lab](public/rules.html) directly in your browser. Edit a rule and a CSV ledger, run the calculation and inspect the selected input versions and output units. Change a date or a threshold, then check the earlier receipt. The Python verifier runs independently of Rust and WebAssembly.

[Language reference](rules/SPEC.md) · [Build and run](rules/README.md) · [Migration guide](rules/COMPATIBILITY.md) · [Test log](evidence/rules.txt)

Run the offline checks from the project root with Python 3.11+ and SQLite 3.25+.

```sh
python rules/reproduce.py
```

The Study page now defaults to agricultural units and binds the reported total to the calculation. Choose **Legacy v1** to export or check older records. The original Replay and Evidence tabs retain CR1. The new engine uses a separate Rust workspace so the legacy producer and archive fixtures remain unchanged. Rules are explicit caller inputs. For automatic policy selection see the Phase 5 registry.

## Phase 3 · When a revision changes direction

Open [public/study.html](public/study.html) after extraction. The **Study** tab follows 251 complete crop-year and geography series across 21 USDA-NASS editions. Compare changes in published output with a Rust reconstruction from displayed area and yield. In the opening example for 2022 US soybeans, published output fell by 5,742 thousand bushels while the displayed product rose by 598 thousand. The study separates the two quantities and accounts for the difference.

[Read the study](research/nass/README.md) · [Protocol](research/nass/PROTOCOL.md) · [Replication and source terms](research/nass/REPLICATION.md) · [Source files and digests](research/nass/sources/editions.json) · [Test evidence](evidence/study.txt)

Run all offline study checks with Python 3.11+ and SQLite 3.25+. The bundle includes the extracted source cells. Optional original-file, Rust and Chromium checks are documented in the replication guide.

```sh
python research/nass/reproduce.py
```

Source acknowledgment: USDA National Agricultural Statistics Service, Crop Production and annual summaries, 2021–2026. The study uses one producer and two US crops. External replication remains open.

## Open the workbench

Download and extract the [source archive](https://github.com/onerkoray/chronorule/archive/refs/heads/main.zip) and open [Replay](public/replay.html) in a current browser. The bundled Rust engine runs locally through WebAssembly. No installation or server is required to use it. Choose a ledger or load a CSV. Inspect the historical steps and the mixed calculations. Download canonical records, cut-specific snapshots and a state table.

The default synthetic case follows seven recorded states across 90 elapsed days. A credit rises from 1,000 to 1,500. The earlier baseline assigns +200 to the rate change, +250 to the usage change and +50 to their interaction. To check the four exported records independently, run the following from this directory with Python 3.11+ and SQLite 3.25+.

```sh
python browser/check_records.py
```

[Worked example and build instructions](browser/README.md) · [Browser test results](evidence/browser.txt) · [Browser test suite](browser/tests/acceptance.py)

The web distribution has its own version. The Rust producer stays at 0.1.0-alpha.3 to preserve existing canonical artifacts. Native Windows and macOS execution remain pending. The browser preview is an experimental delivery of the second milestone. It preserves the open native evidence requirement.

## Native engine in alpha.3

The Rust timeline now applies admissions and withdrawals in chronological order. A test-only copy of the previous algorithm provides a reference for 1,024 generated histories. The new arithmetic harness checks 65,536 deterministic inputs against Python, including cases where a mixed product overflows.

The [paired timing study](docs/EXPERIMENT.md) includes all 288 measurements. For 1,024 rows with recurring gaps, median time fell from 4.49 to 3.49 ms on the test host. Some smaller workloads favored the earlier implementation. These are local research observations.

## A transient correction

Two equal endpoints can conceal an intervening correction. The history query shows a credit falling from 1,000 to 800 for 21 days and returning to 1,000. A standalone SQLite and Decimal checker verifies all transitions. The Rust comparison API also rejects two ledgers whose overlapping recorded histories disagree.

[Run the example](docs/HISTORY.md#reproduce-independently) · [Check all 2,400 calendar cells](tests/history_matrix.py) · [Release changes](CHANGELOG.md)

## Try it in under a minute

Extract the ZIP. In the project directory run the following with Python 3.11 or newer with SQLite 3.25+. The demonstration reads eight canonical receipts, four histories and four explanations from disk, checks them against the supplied ledgers and prints the results. It uses only the Python standard library. On Windows, `py -3 demo.py` also works when the Python launcher is installed.

```sh
python demo.py
```

| Synthetic case | Earlier | Later | Rule | Fact | Interaction |
|---|---:|---:|---:|---:|---:|
| Retroactive credit | 1,000 | 1,500 | +200 | +250 | +50 |
| Unchanged result | 1,000 | 1,000 | +250 | −200 | −50 |
| Rule only | 1,000 | 1,200 | +200 | 0 | 0 |

In the fourth example one hypothetical multiplication overflows. Both historical results remain available. No allocation is made. These cases were chosen to exercise distinct behaviors. They provide no estimate of how often such changes occur in practice.

## Rebuild and test

Use the pinned Rust toolchain in [rust-toolchain.toml](rust-toolchain.toml), a native linker and Python 3.11+. With rustup installed, run the following from the project root. Initial toolchain installation and dependency retrieval require network access. No account or remote service is needed for computation.

```sh
rustup show active-toolchain
cargo fetch --locked
python reproduce.py
```

After preparation the runner uses offline Cargo commands. It runs the examples, dependency inventory check, formatting check, Rust tests, release build and end-to-end comparisons. The expected aggregate digest is in [tests/expected.sha256](tests/expected.sha256). See [the Linux run](evidence/linux.txt) and the [proposed platform matrix](.github/workflows/check.yml). Windows and macOS execution remain outstanding.

## Replay, explain and verify

Run in a directory where `early.json` and `change.json` do not exist. Use the output argument to preserve exact bytes across shells.

```sh
cargo run --locked --offline --release -- replay examples/retroactive-credit.csv demo 2026-01-15 2026-01-15 early.json
cargo run --locked --offline --release -- verify examples/retroactive-credit.csv demo 2026-01-15 2026-01-15 early.json
python verifier/check.py examples/retroactive-credit.csv demo 2026-01-15 2026-01-15 early.json
cargo run --locked --offline --release -- diff examples/retroactive-credit.csv demo 2026-01-15 2026-01-15 2026-03-03 change.json
cargo run --locked --offline --release -- verify-diff examples/retroactive-credit.csv demo 2026-01-15 2026-01-15 2026-03-03 change.json
python verifier/check.py examples/retroactive-credit.csv demo 2026-01-15 2026-01-15 change.json --later 2026-03-03
```

To see which rows a historical reconstruction can use, replace `replay` with `view` and choose a new output path. A decision ID labels a calculation over one supplied ledger. Use separate ledgers for different subjects. Read [the trust model](SECURITY.md) before working with sensitive data.

## Architecture

| Component | Responsibility |
|---|---|
| [core](crates/core/src/lib.rs) | Dependency-free, no_std Rust. Typed inputs, checked i128 arithmetic, nearest-even rounding and attribution. |
| [asof](crates/asof/src/lib.rs) | Normalize the admitted prefix, hide future closures and resolve both axes through asof-contract 0.4.0. |
| [receipt](crates/receipt/src/lib.rs) | Fixed computation graph, SHA-256 digests, canonical JSON and comparison verification. |
| [cli](crates/cli/src/main.rs) | Bounded file reads, caller-provided dates and local commands. |
| [Python verifier](verifier/check.py) | Independent interval selection, exact rational arithmetic and reconstruction of the expected bytes. |

The legacy profile computes a service credit. CR2 supports typed arithmetic, explicit rounding, bounds and conditional selection. It has no payroll integration, signed publication feed or hosted server. See [the original milestone gates](rfc/PLAN.md). Phase 1 remains open pending evidence from native Windows and macOS runs.

The separate [history checker](verifier/history.py) and its [SQL query](verifier/history.sql) use Python's standard library. Run this command from the project root to check the supplied history with no Rust build or network access.

```sh
python verifier/history.py examples/unchanged-result.csv demo 2026-01-15 2026-01-01 2026-03-03 examples/history/unchanged-result.json
```

## Reuse

See the [policy source and rights register](policy/sources/README.md) for the scope of the CR12 transcriptions. Links to official publications do not extend the software license to their contents.

The original project code, documentation and synthetic examples use the [MIT license](LICENSE). [USDA-NASS attribution and data terms](research/nass/REPLICATION.md#sources-attribution-and-reuse) apply separately to the study data. See the [World Bank and OECD attribution and terms](registry/study/README.md#attribution-and-reuse) for registry data. Dependencies retain their own terms. Refer to the [locked inventory](docs/dependencies.csv) before distributing binaries. The ZIP contains source, fixtures and five WebAssembly modules in the [legacy](public/assets/bundle.js), [typed](public/assets/typed-data.js), [registry](public/assets/registry-data.js) [prepared](public/assets/batch-engine.js) and [joint effects](public/assets/coalition-engine.js) bundles. It includes [registry notices](public/assets/notices.txt), [Rust notices](public/assets/rust-notices.txt) and the [shared site and font notices](docs/SITE.md). Native CLI binaries and Cargo registry archives are excluded. See [CITATION.cff](CITATION.cff) for the software citation. No DOI, registry publication, peer review or security certification is claimed.
