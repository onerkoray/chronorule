# Rule lab and CR2 evidence

**Phase 4 · 0.4.0-preview.1 · Experimental contract**

[Open Rule lab](../public/rules.html) · [Language and record format](SPEC.md) · [Compatibility](COMPATIBILITY.md) · [Observed checks](../evidence/rules.txt)

The rule is now a small text file. Its names, units, rounding instructions and result fields are part of the evidence. Change the rule independently of the runtime. The Rust library compiles a bounded sequence of instructions, checks the units of every branch, selects a historical snapshot and evaluates with checked integers. The browser and CLI run the same Rust source. The separate Python checker uses calendar ordinals, pairwise rectangle checks and rational arithmetic.

## Start offline

Extract the archive first. Open `public/rules.html`. The opening example contains the 2022 US soybean observations from two annual summaries. Change **Knowledge cut** from 2024-01-12 to 2023-01-12 and run again. Keep **Effective day** at 2022-07-01. The replayed amount changes from 4,274,230 to 4,273,632 thousand bushels. The remainder, defined as published minus replayed, changes from −3,849 to +2,491. The example has a shorter ledger than the complete study. Its snapshot hash is specific to these two editions.

Switch to **Energy allowance** to see a corrected meter reading take the balance from +40 to −80 watt-hours across 2026-03-01. **Capped credit** exercises a threshold and a cap. **Service credit** uses the same synthetic input as the original Replay page. The bundled crop data are from USDA-NASS. See the [edition register and source terms](../research/nass/REPLICATION.md#sources-attribution-and-reuse).

Both editors accept plain text. **Open file** and **Save** apply to the active editor. Edits invalidate the displayed receipt until the next run. Export the rule, CSV and receipt if you need them later. Switching examples or reloading discards edits. The page does not send inputs to a server. Use plain-text editors for untrusted CSV. Never treat a receipt as proof of the issuer or the authenticity of a ledger.

## Verify with Python

From the extracted project root, run the following using Python 3.11+ with SQLite 3.25+. The default suite needs no installation beyond Python. It checks historical examples, 413 rule cases, frozen series and the old and new study digests.

```sh
python rules/reproduce.py
python rules/reference/check_rule.py rules/examples/crop.rule rules/examples/crop.csv demo 2022-07-01 2024-01-12 rules/examples/crop.json
python rules/migrate.py --verify soybeans.2022.united_states rules/examples/series.json
```

The first sample uses decision ID `demo`. For your own browser export use the specific command under **Verify independently with Python**. The verifier accepts the decision and dates from the investigator. It rebuilds the expected bytes without reading the query from the supplied claim.

## Native Rust

Use the pinned toolchain in the repository root. Download the locked packages once, then the build and test commands work offline. The new workspace has its own lockfile. All registry package checksums must be present in the earlier browser inventory.

```sh
cargo fetch --manifest-path rules/Cargo.toml --locked
cargo build --manifest-path rules/Cargo.toml --release --locked --offline --bin crule
rules/target/release/crule run rules/examples/crop.rule rules/examples/crop.csv demo 2022-07-01 2024-01-12
rules/target/release/crule verify rules/examples/crop.rule rules/examples/crop.csv demo 2022-07-01 2024-01-12 rules/examples/crop.json
python rules/reproduce.py --native
```

If `CARGO_TARGET_DIR` is set, replace `rules/target` with that directory. The reproduction runner resolves it through Cargo metadata. Append `.exe` to the executable on Windows. The CLI writes canonical record bytes to standard output and reports errors on standard error with exit status 2. Preserve the terminal LF. Avoid shell redirection that changes encoding or line endings.

## Browser rebuild and parity

```sh
rustup target add wasm32-unknown-unknown
python -m pip install playwright==1.62.0
python -m playwright install chromium
python rules/reproduce.py --native --browser
python rules/build.py
python rules/reproduce.py --browser
```

Installing compilers, crates and browser test tools requires network access. The two browser checks exercise the distributed and locally rebuilt pages. Set `CHROMIUM` to a compatible local executable if necessary. The Wasm module has no host imports. The JavaScript bridge supplies bytes in instance-owned memory, then immediately copies the result. Rebuilding may produce a different binary digest in another environment. Record bytes and failure labels are the cross-implementation comparison targets.

## Runtime boundaries

- The application provides the rule, ledger, decision, effective date and knowledge cut. The verifier must trust those inputs independently of the claim.
- The runtime selects input versions bitemporally. A caller chooses the rule itself. Its hash binds the chosen program to the receipt. An external authority would be needed to establish that the rule was in force at a particular time.
- There is no arbitrary code execution, network API, dynamic import in the rule language, implicit currency conversion or user-defined dimensional algebra. The current unit registry and supported operations are fixed.
- The rule language is a research preview. External replication, native Windows and macOS checks, a stable schema commitment and a release review are open. The supplied results measure agreement in this package.

Use [the compatibility guide](COMPATIBILITY.md) before changing an existing archive.
