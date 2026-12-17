# Evidence register

## 0.16.0-preview.1 · Dashboard

See the [local browser results](dashboard.txt), [study definitions and exports](../dashboard/README.md) and [reproduction driver](../dashboard/web.py). Linux metadata was refreshed after the shared renderer changed. Output bytes match the prior distribution.

## 0.15.0-preview.1 · Source-linked arithmetic checks

The [local record](refinement.txt) and [refinement index](../proofs/results/refinement.json) cover both theorems and finite replay. See the [release review](../release/README.md) for platform and publication limits. The native Linux metadata was refreshed against this source tree with identical output bytes.

## 0.14.0-preview.1 · Machine-checked semantics

The [local run](proofs.txt) records the clean Lean replay, cross-language checks and browser tests. Inspect the [theorem index](../proofs/results/theorems.json), [axioms](../proofs/results/axioms.txt), [comparison digests](../proofs/results/bridge.json) and [scope](../proofs/README.md). The release version identifies this distribution. Protocol and crate versions stay independent.

## 0.13.0-preview.1 · Cross-implementation replay

The [local run](conformance.txt) covers three implementations, two Rust execution targets, a synthetic comparison profile and two archived study streams. The [report](../conformance/README.md) documents what the tests establish. See the [machine-readable records](../conformance/results) and [wire profile](../conformance/PROFILE.md) for independent replication.

## 0.12.0-preview.1 · Policy replay

The [local run](policy.txt) compares all 3,212 main replies and 720 additional altered-schedule probes across Rust, Python and Node Wasm. The [report](../policy/README.md) distinguishes historical observations from simulated inputs and repeat tests. The [source register](../policy/sources/README.md) records admission choices and reproduction limits.

## 0.11.0-preview.1 · Validation

The [local run](validation.txt) records fresh solver, implementation, corpus, browser and regression checks. The [report](../validation/README.md) explains the model boundary and describes raw timings from the separate measurement run. The [driver](../validation/run.py) leaves the archived observations untouched.

## 0.1.0-alpha.3

Recorded on 16 December 2026 on x86_64 Linux with Rust 1.100.1 and Python 3.12.16. The [run log](linux.txt) records a clean target build with the dependency cache prepared and Cargo offline. Interpreter, workspace and build paths were normalized. The [driver](../reproduce.py) runs the checks without editing the reference outputs.

| RFC gate | Evidence | Status |
|---|---|---|
| Time selection | 80 fixed cases from 26 ledgers. 43 receipts and 37 expected failures. Tests include one leap day corrected retroactively while adjacent days retain their original amounts. | Passed on Linux |
| Historical view | Same earlier view and receipt before and after adding later revisions. Hidden closure dates excluded. | Passed on Linux |
| Arithmetic | 21 Rust tests across the workspace, including rounding and boundary checks. 128 extra Python rational comparisons against the Rust CLI. | Passed on Linux |
| Explanation | Five comparisons, including cancellation, provenance-only revision and one unsupported mixed multiplication. | Passed on Linux |
| Verification | Both implementations rejected each of 22 malformed or changed receipts and five altered comparisons. Tests include rehashed changes. | Passed on Linux |
| Determinism | Fixed bytes, repeated replay and 20 deterministic order permutations with CRLF. | Passed on Linux |
| Lineage | Two expected failures captured [before the fix](lineage-before.txt). Both regression tests now pass. | Passed on Linux |
| Historical selection | 96 Rust and SQL histories, 2,400 calendar cells, 64 future extensions and ten altered histories per verifier. | Passed on Linux |
| Arithmetic identities | 20,736 ordered endpoint combinations check reconciliation and reversal in the Rust core. | Passed on Linux |
| Backward checks | The Python verifier reproduced 12 alpha.1 artifacts, 16 alpha.2 artifacts and both original 80-case digests. | Passed on Linux |
| Generated histories | 1,024 shuffled ledgers matched the reference scan and the clipped suffix law. | Passed on Linux |
| Arithmetic differential tests | All [65,536 probes](../tests/numeric.json) matched the rational reference, including expected errors. | Passed on Linux |
| Measurement | The separately invoked release benchmark completed 288 pairs across twelve workloads. [Raw data](benchmark/pairs.csv) and [method](../docs/EXPERIMENT.md). | Recorded on Linux |
| Foreign targets | Cargo check for workspace targets and compiled Rust libraries for [Windows x64](x86_64-pc-windows-msvc.txt) and [macOS ARM64](aarch64-apple-darwin.txt). | Build only |
| Native Windows and macOS | The CI matrix runs the same frozen comparison on each platform. | Pending execution |
| Reproduction | Locked inventory of 35 direct and transitive registry packages, source code, expected outputs and commands. | Passed on Linux |

The aggregate digest covers the 80 fixed queries in file order. Append the canonical receipt bytes for each success, or the ASCII string ERROR followed by one space, the specified error code and LF for each expected failure. Take SHA-256 of the concatenation and compare with [the frozen digest](../tests/expected.sha256). No generated probe or wall-clock time enters that digest. A platform run with any discrepant byte fails. The version in the receipt is part of the comparison.

No unexplained failures were observed in the final Linux run. The Windows and macOS gates remain open. A workflow definition is not evidence of a completed run. No external replication, production security review or real-world efficacy test has taken place.

## Platform evidence

The [Linux record](native/linux/platform.json) identifies the compiler, Python and SQLite versions. The raw streams [cases.bin](native/linux/cases.bin) and [examples.bin](native/linux/examples.bin) contain only concatenated CLI text from synthetic fixtures. The first contains the 80 frozen successes or error lines. The second contains two receipts, a diff and a history for each of four example ledgers in filename order. Comparisons include line endings.

Run `python reproduce.py --report native-run` to produce a fresh directory after the tests pass. Each host must use the same source and frozen fixtures. The [matrix workflow](../.github/workflows/check.yml) collects three job artifacts. The [comparison script](../scripts/platforms.py) checks source fingerprints, producer version, compiler release, revision identifier, output hashes and byte equality. With only the supplied Linux directory, `python scripts/platforms.py evidence/native` should return exit code 2 and report two missing systems. These records are unsigned. Trust in the host and the runner logs is still required.

The cross-target logs came from x86_64 Linux using the pinned compiler. The target standard libraries were checked against the XZ checksums in the [Rust distribution manifest](https://static.rust-lang.org/dist/channel-rust-1.100.1.toml) and loaded using a separate sysroot. The logs record the target archive hashes and command output. To reproduce with rustup, install a target using `rustup target add TARGET`, then use the logged Cargo check and library build commands for that target. No foreign CLI was linked or executed.

## Web preview

[Browser results](browser.txt) cover the offline distribution in Linux Chromium. [Reproduction details](../browser/README.md) include the separate workspace, the native corpus checks and the frozen exports. The native source fingerprint covers engine inputs and excludes the web distribution. Use the archive manifest for the web source and bundled assets.

This build used rustc 1.100.1 with the target standard library installed under a separate sysroot. The wasm32-unknown-unknown standard library XZ archive had SHA-256 `8021de8ffd8f11cd1f745fc9ea3cb3f48f6f4de453684aea7fd6e6d75c37a1f1`. The compiler target can also be installed with rustup. The archive digest and emitted module digest describe different files.

## Phase 4

The [typed run](rules.txt) records a Linux run of both implementations and an offline Chromium run. Its Cargo target paths are normalized. See the [compatibility guide](../rules/COMPATIBILITY.md) for the separate format digests and the [workflow](../.github/workflows/rules.yml) for the planned host checks.

## Phases 8 and 9

[Local results](margins.txt) cover the margin search, an independent Python checker, SQL reconciliation and the sensitivity interface, together with selected regressions. See the [margin specification](../margins/README.md), [analysis design](../sensitivity/PROTOCOL.md) and [full results](../sensitivity/README.md). The [CI matrix](../.github/workflows/margins.yml) is provided for future native runs. The local observations here cover Linux only.


## Phase 10

[Observed checks](coalitions.txt) cover the joint analysis, independent verification and browser lab. See the [replication commands](../coalitions/README.md), [study design](../coalitions/PROTOCOL.md) and [workflow definition](../.github/workflows/coalitions.yml).
