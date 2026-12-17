# Prepared execution · Phase 7

Resolve a policy once, reuse it across many decisions and retain the existing registry receipt format. [Batch replay](../public/batch.html) runs locally in an extracted folder. It shows 1,090 World Bank economy-year records, including 108 without an income observation. A successful digest check confirms the archived computation. It says nothing about the accuracy of a historical group. See [the original study and source terms](../registry/study/README.md).

## Quick start

Use the repository root as the working directory. The checked-in WebAssembly module, compiled JavaScript and type declarations let you run the Node example without installing npm packages. The page also works offline without Node. The Python 3.11+ audit only requires the standard library. It verifies the pinned site assets, benchmark sample design, input identities, recorded summaries, historical evidence and browser wrapper.

```sh
node sdk/examples/replay.mjs
python sdk/reproduce.py
```

The [Rust](examples/replay.rs), [Python](examples/replay.py) and [JavaScript](examples/replay.mjs) examples verify the same archived claim and print three results. A later rate correction increases the award. A later cap then lowers it.

```text
E1 1000
E2 1200
E3 1100
```

### Rust

Use the pinned toolchain and fetch the locked workspace once. This workspace reuses the registry dependencies. A separate source build is required for native use.

```sh
cargo fetch --manifest-path sdk/Cargo.toml --locked
cargo run --manifest-path sdk/Cargo.toml --offline --locked --release --example replay
cargo build --manifest-path sdk/Cargo.toml --offline --locked --release --bin crbatch
```

Depend on `chronorule-sdk` using a Cargo path to `sdk/`. An `Engine` borrows immutable package text and owns its compiled schedules. Hold the source as long as the handle. It can serve shared reads from scoped threads. The batch method is sequential and preserves input order. Multiple handles need no shared mutable cache.

### Python

Import `Policy` and `Query` from [chronorule.py](python/chronorule.py). The standard-library adapter starts one persistent native worker per open policy. Pass the binary path explicitly or set `CHRONORULE_BIN`. Otherwise the adapter searches PATH for `crbatch`. Use a context manager to close the process. Multiple threads using one policy share a lock. This client calls Rust. The separate [independent checker](../registry/reference/check_registry.py) does not.

```sh
python sdk/examples/replay.py sdk/target/release/crbatch
```

On Windows use `sdk/target/release/crbatch.exe`. A custom Cargo target directory changes the path. The conformance runner locates it through Cargo metadata.

### TypeScript and WebAssembly

Import the local ES module from `sdk/typescript/dist/index.js`. The [TypeScript implementation](typescript/index.ts) provides typed queries, a result union, receipt checking, change reports and explicit disposal. Compile `sdk/chronorule_sdk.wasm` to a WebAssembly.Module once and pass it with the UTF-8 policy string to `new Policy(module, source)`. Each Policy gets its own instance. In an offline HTML page, load `public/assets/batch-engine.js` and call `ChronoBatch.compile(source)`. The adapter has no network imports. Calls are synchronous. For sustained workloads consider a worker thread to avoid blocking an interactive page.

```ts
import { Policy, type Query } from "./sdk/typescript/dist/index.js";

export function replay(module: WebAssembly.Module, source: string, rows: Query[]) {
  const policy = new Policy(module, source);
  try {
    return policy.batch(rows);
  } finally {
    policy.close();
  }
}
```

## Execution model

The [prepared index](../registry/src/prepared.rs) validates the complete package before admitting queries. For each edition, it stores sorted effective boundaries. At each boundary it records validated dependency order as offsets into that edition and the union of external input names. Empty intervals are represented explicitly, including the region after a closed final rule. This prevents an expired rule from being selected across a gap.

A query uses two binary searches. First it locates the latest admission no later than the knowledge cut. Next it finds the latest boundary no later than the decision date in that edition. The graph is constant inside the resulting interval. The selected plan enters the same execution routine used by the ordinary resolver. Selection costs O(log E + log B) for E editions and B boundaries in the chosen edition. Input validation, fact selection, arithmetic and serialization still run for every request. Storage scales with the sum of plan sizes across boundaries. Cold preparation includes validation and index construction.

This is a bounded, per-handle plan cache. It never indexes or caches ledger contents, results or request IDs between queries. A new package needs a new handle. The full source digest is available for local identification in `info`. Only the admitted prefix digest enters a historical receipt. Do not append the handle metadata to a restricted historical disclosure. Trust and signature checks remain separate, as described in the [registry guide](../registry/README.md).

## Batch protocol

One query has four strings in this order, `csv`, `id`, `on` and `cut`. UTF-8 receipts are canonical JSON with one LF. Rust and Python return bytes. TypeScript returns a string including that LF. Never reformat a claim before verifying. Order and duplicates are preserved. A bad date or missing fact yields an error in its own slot. A malformed envelope or a limit error rejects the whole batch. An empty batch is valid.

| Limit | Bound |
|---|---:|
| Source bytes | 131,072 |
| Queries per batch | 256 |
| CSV bytes per query | 524,288 |
| Request | 4 MiB |
| Response | 16 MiB |

In-process Rust counts input field bytes and raw receipts. The wire protocol also bounds the encoded JSON request and response, including escaping. Use smaller batches for large ledgers. Standard [registry limits](../registry/SPEC.md) apply to each case.

The native worker consumes newline-delimited JSON from stdin. The first line is the quoted policy string. The handshake reports `cr-batch/1`, full package digest, edition count and boundary count. Later lines are arrays of four-string tuples. Responses contain ordered pairs `["ok", receipt]` or `["error", code]`. A quoted `"changes"` requests the registry change report. Envelope failures return an object with an error key. Invalid initialization or framing terminates the worker. The SDK handles framing. The local process has no listening socket.

The Wasm transport reserves an input buffer and exposes the same batch tuples. Its first frame is raw package text. A single-assignment source cell and handle belong to the instance, so an existing instance cannot be repurposed for another policy. Disposal releases the JavaScript reference. Runtime garbage collection controls reclamation. The API offers no secure memory erasure guarantee.

## Rebuild and test

```sh
python sdk/reproduce.py --native
python -m pip install playwright==1.62.0
python -m playwright install chromium
python sdk/reproduce.py --all
rustup target add wasm32-unknown-unknown
npm ci --prefix sdk/typescript --ignore-scripts --no-audit --no-fund
python sdk/build.py
```

The native suite requires a prepared Cargo cache, Python and Node. The browser suite accepts `CHROMIUM` as a path to an existing compatible browser. The build checks local output against the shipped module, compiled TypeScript, type declarations and offline bundle. The build remaps both the source tree and Cargo home to stable paths in Rust source locations. Two clean builds in separate checkout paths produced identical SDK Wasm bytes on the release Linux host. A different toolchain or build environment can change binary bytes. Only release curators should use `--replace`. Replacing benchmarked files also requires a distinct measurement archive. The earlier registry build now stages a separate site to protect the historical benchmark binary.

[Performance study](BENCHMARK.md) · [Local evidence](../evidence/sdk.txt) · [Portfolio integration](../docs/SITE.md) · [CI definition](../.github/workflows/sdk.yml)

