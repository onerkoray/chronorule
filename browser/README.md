# Decision replay in the browser

This document covers the CR1 workbench. The separate [Rule lab](../rules/README.md) uses the typed engine.

**Web preview 0.2.0-preview.1 · Rust producer 0.1.0-alpha.3 · service-credit/1**

Open [public/replay.html](../public/replay.html) from an extracted copy. Keep the assets folder beside the page. JavaScript, WebAssembly, BigInt and a modern browser are required. The distribution includes the compiled Rust module. Viewing the page requires no installation, local server, browser extension, account or network. The complete interface is in English.

## Reproduce a result

The default ledger models a service provided on 15 January 2026. The inquiry asks how the credit for that **same day** evolved between 15 January and 15 April, 90 days apart. The window includes both endpoints. The credit changes six times. The final rule arrives on 2 April and remains visible on 15 April. Select a row, a step or the arrow buttons to inspect the version pair. The summary always compares the two cuts in the controls.

| Known from | Rate | Basis | Credit | Change |
|---|---:|---:|---:|---:|
| 15 Jan | 10% | 10,000 | 1,000 | Opening |
| 28 Jan | 10% | 11,400 | 1,140 | +140 |
| 08 Feb | 9% | 11,400 | 1,026 | −114 |
| 20 Feb | 9% | 13,000 | 1,170 | +144 |
| 07 Mar | 11% | 13,000 | 1,430 | +260 |
| 20 Mar | 11% | 12,500 | 1,375 | −55 |
| 02 Apr | 12% | 12,500 | 1,500 | +125 |

Inspect calculation evaluates the original basis at the revised rate (1,200) and the revised basis at the original rate (1,250). Relative to 1,000 these contribute +200 and +250. The remaining +50 is the interaction. These are differences under a chosen baseline. They do not identify causes. The three bars divide each absolute amount by the sum of absolute amounts. Signs are shown numerically. Headline percentages truncate toward zero at two decimal places. A zero baseline suppresses the percentage. The chart uses approximate display coordinates and labels. The records preserve exact integer strings.

Try the **Unchanged result** ledger next. Both endpoints are 1,000 but usage changes the credit to 800 for 21 days. The **Mixed overflow** example demonstrates why a valid endpoint difference can coexist with an unavailable attribution. Equal cuts support a single-day history. Comparisons require strictly increasing cuts.

## Verify independently

The four files under [records](records/) were downloaded from the offline page with the default settings. From the project root use Python 3.11+ with SQLite 3.25+.

```sh
python browser/check_records.py
```

The [receipt checker](../verifier/check.py) and the [history checker](../verifier/history.py) read the original [ledger](quarter.csv) and fixed query. The checkers use no browser, Rust executable, Wasm or third-party Python packages. This establishes independent implementation agreement on supplied inputs. It does not establish the reliability of the issuer, chronology or ledger.

For another case, open **Evidence**, choose the expected record and save the JSON. Use **Select file** to check the exact bytes in the page. For an independent check run the displayed Python command from the project root. Reformatting the JSON, including removing its final LF, breaks canonical byte equality. The browser uses the same Rust verifier as the CLI. The Python implementation provides the separate verification path.

## Data handling

- Use **Open ledger** to edit the local copy or load an ASCII [CR1 ledger](../docs/PROTOCOL.md). Use one ledger per decision, with a separately chosen ID. The text editor normalizes line endings to LF. Keep originals separately. The current dates apply to a new ledger. Adjust them for its time range.
- The engine validates the queried prefix. Future rows undergo structural and admission-date checks before being skipped. Changing the cut can expose errors in newly admitted records. A successful history can contain missing values or overflows. The interface leaves those gaps visible.
- An earlier or later snapshot includes admitted versions and redacts future knowledge closures. The corresponding receipt binds the exact CSV bytes by SHA-256. A snapshot may still include sensitive fields or superseded versions. Check disclosure permissions before sharing.
- The entire ledger export includes future rows. Treat untrusted sources as text. The analysis CSV prefixes leading hyphens in version IDs with an apostrophe to reduce accidental spreadsheet interpretation. It is a derivative table. Use the canonical artifacts for verification.
- The page keeps inputs in memory, initiates no network connections and writes no application storage. Browser history, autofill, extensions, clipboard and downloaded files remain under local control. The content policy permits local scripts and Wasm compilation. No remote assets are needed. The bundle digest identifies the module in this distribution. Obtain a trusted archive digest separately for authenticity.

## Rebuild and test

Run from the project root. Install the pinned native Rust toolchain, native linker and Python before preparation. Downloading build and test tools requires network access.

```sh
rustup target add wasm32-unknown-unknown
cargo fetch --locked
cargo fetch --locked --manifest-path browser/wasm/Cargo.toml
python -m pip install playwright==1.62.0
python -m playwright install chromium
```

For the native reference, the distributed page and the rebuilt page, run these commands in order. Linux hosts may need Playwright system dependencies. Use a virtual environment outside the source tree. Set `CHROMIUM` to use a preinstalled Chromium executable. On Windows append `.exe` to the CLI path. Substitute your target directory if Cargo is configured to use another location.

```sh
python reproduce.py
python browser/check_records.py
python browser/tests/acceptance.py target/release/chronorule
cargo fmt --manifest-path browser/wasm/Cargo.toml --check
python browser/build.py
python browser/tests/acceptance.py target/release/chronorule
```

[Build script](build.py) checks the locked dependency names, versions and registry checksums against the native inventory. It embeds Wasm as base64, embeds the five ledgers and rebuilds the registry notices. Cargo uses offline locked mode. Distribute the entire public folder, including the [package notices](../public/assets/notices.txt), [Rust notices](../public/assets/rust-notices.txt) and [Inter license](../public/assets/Inter-LICENSE.txt). Browser tests compare record bytes across builds. Compiler, target and link environment changes may alter the module digest.

## Boundary design

The [Wasm crate](wasm/src/lib.rs) is a separate Cargo workspace with path dependencies on the original as-of and receipt crates. The ABI uses one synchronous caller per instance. Rust owns both buffers. The host reserves input with `cr_reserve`, writes a frame, calls `cr_invoke` once and immediately copies `cr_output` and `cr_length` bytes. Pointers expire when memory changes or another request starts. Zero status means success. Status 2 carries an ASCII error code. The host rejects any module import.

Six LF-delimited fields precede the payload, in order of operation, decision ID, effective day, first cut, optional second cut and decimal ledger byte count. The payload is the ledger followed by opaque claim bytes for verification. The limit is 524,288 ledger bytes and 1,024 rows. Claims permit 16,384 bytes for single and paired receipts and 786,432 for history. All replay, difference, interval, rounding, canonical encoding and verification operations run in Rust. JavaScript presents states, derives display percentages and consecutive table deltas, and manages the files. No general-purpose policy language is exposed.

## Evidence and limits

The [recorded Linux run](../evidence/browser.txt) covers the offline page on Chromium. [Tests](tests/acceptance.py) compare 80 replay outcomes with native bytes, including canonical errors. They also compare a digest of 96 histories with the frozen corpus independently checked against 2,400 cells in the native study. The 20 direct comparisons cover view, replay, diff and history for each built-in ledger. Fifteen single-byte changes test the three claim types across all five ledgers. The maximum-row fixture checks 2,049 states and rejects one excess row. These are selected tests on synthetic inputs. They are neither exhaustive nor a third-party replication.

The [browser workflow](../.github/workflows/browser.yml) is supplied for future runs. Native Windows and macOS evidence, other browser engines, external review and a documented public replication case remain open.

