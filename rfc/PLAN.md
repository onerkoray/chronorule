# Delivery and acceptance plan

## Phase 0 · Current package

Two synthetic revisions, four cells per revision and a worked example of unchanged output. The Python script checks the arithmetic and a small number of boundary conditions. It is not an independent verifier for a Rust engine.

## Phase 1 · Local replay, target v0.1.0

Ship a Rust workspace with a single service-credit expression, an asof-contract adapter, a CLI, an independent Python checker, a receipt draft and a frozen corpus. Exclude real payroll rules and online services. Proposed commands are replay, diff and verify. An operator supplies all clocks explicitly.

| Gate | Evidence required before moving on |
|---|---|
| Selection | Compare the adapter with direct reference selection on at least 32 published cases, including both ends on both axes, gaps, overlaps, late admission and corrections. |
| No future leakage | Append hidden future rows and replay at the earlier cut. Require identical authorized view and receipt bytes, including the digest. |
| Arithmetic | Check exact ties, incompatible units, zero, bounds, intermediate overflow and invalid divisors. Compare with independent rational arithmetic. |
| Explanation | Reproduce both supplied examples and a rule-only change. Require explicit status for an unsupported mixed cell. |
| Verification | Mutate the cut, rule, fact, unit, graph edges, operand, rounding and result one at a time. Reject every altered receipt against the trusted query and snapshot. |
| Determinism | Require byte equality across repeated runs, permuted input storage order and Linux, macOS and Windows on the pinned toolchain. |
| Reproduction | Publish commands, expected bytes, a dependency inventory and licenses. Test a clean offline build after dependency preparation. |

Exit only when the corpus, logs, checker and all failures are downloadable. Missing evidence keeps the milestone open.

## Later phases

2. Browser replay with WebAssembly. Compare native and browser outputs on the entire corpus. Provide a fully local example that sends no case data off-device.
3. Independent replication study. Freeze the protocol, add a permissively reusable public case with documented source conditions and run the comparison from the README. Document any unsupported features and differences from existing engines.
4. Stabilization. Assess API and receipt compatibility, document migration and establish a release review process. Consider a Python binding only if actual consumers need it.

## OpenSSF evidence map

This is a planning subset of the [passing criteria](https://www.bestpractices.dev/en/criteria/0). No badge is claimed.

| Area | Planned public evidence |
|---|---|
| Basics | English README, interface reference, public project site, chosen FLOSS license and contribution process |
| Change control | Public incremental history, version identifiers, tagged releases and human-readable release notes |
| Reporting | Public issue workflow, documented private security channel and actual response records |
| Quality | Automated build, documented tests, warnings policy, CI, evidence of tests with new features |
| Security and analysis | Threat model, safe parsing limits, reviewed cryptography, dependency checks, static analysis, fuzzing and recorded remediation |

Reassess the full criteria at release time. Some requirements depend on maintenance history and cannot be satisfied by templates alone. No external account creation, publication or certification is part of this design package.
