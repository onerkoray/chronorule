# Verification and replication · Phase 6

Start in [Verification lab](../public/verify.html) after extracting the archive. Select **Future disclosure** to see a changed receipt with an unchanged amount. The page runs the original registry WebAssembly locally, computes the SHA-256 of the response and compares it with the archived baseline. The altered output is a measurement from a separate native build. Model and timing tabs show archived evidence. They can export a query or the complete timing table.

## Scope of the claims

| Question | Test | Result in this release | Boundary |
|---|---|---|---|
| Can the integer model violate these properties? | [SMT-LIB formulas](smt) with two solvers | 19 premise checks and 19 unsatisfiable challenges per solver | A model of selected operations |
| Does native Rust match a direct calendar lookup? | [Exhaustive Rust test](../registry/tests/finite.rs) | 10,140 queries across 676 histories | Two editions, three cells, one rule key |
| Does native rounding satisfy its numeric conditions? | Signed input probes through the typed compiler | 120,159 outcomes | Three divisors, three modes, a finite set of products |
| Can the checks distinguish changed code? | [Nine source mutations](results/mutations.json) | All nine detected | Hand-selected faults with targeted searches |
| Do independent translations agree? | [Classification workload](benchmarks/PROTOCOL.md) | 2,589 matching cases per execution path | Five annual classification schedules |
| How much work does each integration perform? | [96 timed batches](results/timings.csv) | [Distributions and host details](REPORT.md) | One warm process on one Linux host |

The Rust code is tested against these properties. There is no mechanically verified translation from the source code to the formulas. A defect in an omitted operation, shared assumption, solver or toolchain remains possible. The [research report](REPORT.md) defines the population and gives counterexamples.

## Reproduction

Use the extracted repository root as your working directory. With Python 3.11+ the following command checks the archived evidence without network access or third-party Python packages. It regenerates formulas, validates stored outcomes, replays the nine baseline cases through the independent Python evaluator, rebuilds both workload digests from the study, verifies the timing design, recalculates the statistics and checks the dashboard data. Negative controls alter case identities, inputs and measurement records.

```sh
python verification/reproduce.py
```

### Optional execution

Each option reruns an experiment. Flags can be combined. The default evidence audit does not launch the solvers, native compilers, third-party engines or browser.

| Option | Additional requirements |
|---|---|
| `--solvers` | Python bindings pinned in [requirements.txt](requirements.txt) |
| `--native` | Pinned Rust toolchain and cached registry workspace dependencies |
| `--mutations` | Same Rust tools, temporary writable build space and Cargo cache |
| `--engines` | Node 24 with [locked packages](benchmarks/package-lock.json) installed |
| `--browser` | Playwright 1.62.0 and Chromium, or set `CHROMIUM` to a compatible browser executable |
| `--all` | All the above. Uses the bundled WebAssembly and verifies the existing timing run |

Prepare the tools once. Run the following in an isolated Python environment with Rust and Node available. Installation may require internet access. The original run used Python 3.12.16 on Linux x86-64. Availability of binary wheels depends on the platform.

```sh
python -m pip install -r verification/requirements.txt playwright==1.62.0
python -m playwright install chromium
cargo fetch --locked --manifest-path registry/Cargo.toml
npm ci --prefix verification/benchmarks --ignore-scripts --no-audit --no-fund
python verification/reproduce.py --all
```

The mutation runner copies two local Rust crates into a temporary directory. It checks the unmodified build against the Python reference on every candidate before making one edit at a time. It aborts on a failed build, unexpected process exit, surviving mutant or changed counterexample. It never writes to the production sources.

To measure a new host separately, choose a fresh output directory. The previous timing distribution is never an acceptance threshold.

```sh
node verification/benchmarks/compare.cjs --measure local-run
python verification/audit.py --summarize local-run
```

For earlier behavior run `python rules/reproduce.py --native --browser` and `python registry/reproduce.py --native --signatures --browser`. The source data and applicable terms are documented in the [income study](../registry/study/README.md). Raw issuer files are outside this archive.

## Versioning and dependency scope

The distribution is 0.6.0-preview.1. The registry and typed producers retain 0.5.0-preview.1 and 0.4.0-preview.1 respectively. This release adds tests and research tools while preserving their output contracts. The two npm rule engines, Z3, cvc5 and Playwright are optional replication dependencies. Their third-party code, installers and solver binaries are excluded. The npm lock records resolved package versions, integrity hashes and license identifiers. The releases referenced here keep their own terms. No new Rust dependency was added.

Maintainers can regenerate individual artifacts via `formal.py --write`, `mutations.py --write`, `compare.cjs --freeze` and finally `audit.py --write`. These commands replace expected evidence. Review the differences before accepting them. A changed benchmark script, protocol, lock or workload requires a new timing record. Archive the old evidence first. Changes to recipient data or policy definitions also require rerunning Phase 5.

[Methods and findings](REPORT.md) · [Execution log](../evidence/verification.txt) · [Workflow](../.github/workflows/verification.yml)

