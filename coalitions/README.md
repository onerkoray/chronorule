# CR-10 · Joint effects

When several facts and rules change together, a decision can remain unchanged for different reasons. In the [worked example](examples/award.query.json) the old and new awards both equal 1,200. Updating only the bonus lowers the award to 1,100. Updating only the quantity raises it to 1,400. The later cap is irrelevant at the baseline but binding in other combinations.

[Interactive lab](../public/effects.html) · [Wire format and method](SPEC.md) · [Research protocol](PROTOCOL.md) · [Paired studies](REPORT.md) · [Local tests](../evidence/coalitions.txt)

## Start with a verified example

Extract the distribution and open `public/effects.html`. The page executes the Rust engine locally through WebAssembly. Check or clear any combination of factors. The selected value follows the switches. Contributions always refer to the complete change from A to B. An archived comparison must reproduce its certificate digest. Opening a local query runs a fresh calculation without an archive match.

From the project root, verify the example and both studies with Python 3.11+ and the standard library. No account, service or Rust install is required for these checks.

```sh
python coalitions/check.py coalitions/examples/award.query.json coalitions/examples/award.claim.json
python coalitions/reproduce.py
```

**Try a different case.** Open the example query as JSON. The first string is the complete registry, the second is the CSV ledger. Change the later quantity from `12000` to `8500` and save a new JSON file. Choose **Open query**. Use **Save certificate** and **Save query** to obtain an exact pair. Run `python coalitions/check.py joint.query.json joint.claim.json` in the directory containing the project and downloaded pair. The checker requires a trusted query. An attacker supplying both artifacts could substitute a different history.

## Native and browser reproduction

Use the pinned toolchain in the parent project. Cargo fetch needs network access once unless all crates are already cached. The new crate uses the locked third-party dependency set of the registry.

```sh
cargo fetch --locked --manifest-path coalitions/Cargo.toml
python coalitions/tests/conformance.py
python coalitions/reproduce.py --native --export local-run
python coalitions/check.py --stream local-run/queries.jsonl local-run/claims.jsonl
node coalitions/tests/wasm.mjs
```

The export requires an unused directory. It includes the 2,225 research pairs in panel order. The example is kept separately. The default audit rebuilds those queries from earlier tables, checks the evidence using independent calculations and compares the browser input payload. The native option also executes the complete Rust stream. The Node 24 test runs the shipped module on all research pairs and the example.

```sh
rustup target add wasm32-unknown-unknown
python coalitions/build.py
python -m pip install playwright==1.62.0
python -m playwright install chromium
python coalitions/tests/web.py
```

The build script compares fresh module bytes with the shipped asset. It stages the three Rust source directories in one temporary Cargo workspace, retaining their package settings, locked dependencies, pinned toolchain and common release profile. This keeps local crate paths relative. On POSIX hosts a temporary compiler wrapper also normalizes absolute paths. Two Linux builds with distinct checkout and target directories produced identical module bytes. Native Windows and macOS builds have not been run. Different compilers, system libraries or target builds can still change the binary. Set `CHROMIUM` to an existing Chromium path if preferred. Use `build.py --replace` and `reproduce.py --native --freeze` only for an intentional new release, with the paths under `coalitions/`. Both write release files.

## Engineering boundary

* [Rust](src/lib.rs) resolves ordinary registry receipts first. It derives a fixed intervention set, replays complete mixed graphs and computes [exact allocations](src/effects.rs). The module does not modify the legacy producers.
* [Python](check.py) uses the independent registry resolver, binds downstream arguments directly in the Python CR2 interpreter and averages explicit permutations. The checker has no dependency on the Rust program or its output beyond the supplied claim.
* [WebAssembly](src/wasm.rs) has no host imports. The [browser adapter](../public/assets/coalition-api.js) sends a complete frame to a synchronous instance on the local page. Query text stays in that page unless you export or share it. A large graph may briefly block interaction.
* [Conformance tests](tests/conformance.py) exhaust all 256 Boolean functions on three binary inputs, including nonmonotone tables, and compare all 2,048 values with the bit patterns defining the functions. Additional cases cover a shared ancestor in a diamond, the eight-factor limit, all 40,320 orderings at that limit, malformed streams, substitutions, future extensions, overflow and incompatible ports.

The model only switches between two observed values per changed input or rule version. It does not solve a continuous optimization problem. For the smallest integer edit to a single input, use [Decision margins](../margins/README.md).
