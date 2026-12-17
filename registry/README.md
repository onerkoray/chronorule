# Rule registry · Phase 5

A decision has two dates. The **decision date** selects the interval a rule covers. The **knowledge cut** selects the last edition admitted by that day and the input facts visible on that day. ChronoRule records both selections, including every contributing rule and its input versions.

Open [Registry](../public/registry.html) from the extracted directory. The browser runs a bundled WebAssembly module without a server. Start with 15 February 2026, move the later cut from 3 March to 1 April and watch the cap change. Switch to **Income groups** for the [international replication study](study/README.md).

## One decision, three histories

The [synthetic package](examples/award.crp) uses 10,000 units in each run. Each column below is a separate replay. A March correction changes the rate only for January and February. In April, a lower cap takes effect from February.

| Decision | 2 Mar · E1 | 3 Mar · E2 | 1 Apr · E3 |
|---|---:|---:|---:|
| 15 Jan | 1,000 | 1,200 | 1,200 |
| 15 Feb | 1,000 | 1,200 | 1,100 |
| 15 Mar | 1,000 | 1,000 | 1,000 |

In the March row the cap changed but never bound the award. Inspect [the change report](examples/changes.json) to see that revision even though the total stayed constant. Future decision dates are allowed and describe the schedule known at the cut.

## Reproduce from the repository root

Python 3.11+ with the standard SQLite module runs the reference checks offline. The verifier receives the expected query separately from the receipt. Exit status 2 indicates a rejected request or claim.

```sh
python registry/reproduce.py
python registry/reference/check_registry.py changes registry/examples/award.crp
python registry/reference/check_registry.py verify registry/examples/award.crp registry/examples/award.csv demo 2026-02-15 2026-03-03 registry/examples/award.json
```

Replace `verify` with `run` and omit the final claim path to emit a receipt. Preserve the exact output bytes, including the final LF. For Windows shells that transcode redirected output, save the browser export or capture the program using Python `subprocess.check_output`.

### Native and browser checks

Use the repository Rust toolchain. On a fresh machine prepare the dependencies once. The new workspace reuses the locked dependencies of the existing browser inventory. The ZIP includes browser modules. Native compilation requires Cargo and the locked packages locally.

```sh
cargo fetch --manifest-path registry/Cargo.toml --locked
cargo run --manifest-path registry/Cargo.toml --locked --offline --release --bin crpolicy -- changes registry/examples/award.crp
cargo run --manifest-path registry/Cargo.toml --locked --offline --release --bin crpolicy -- run registry/examples/award.crp registry/examples/award.csv demo 2026-02-15 2026-03-03
python registry/reproduce.py --native
```

For browser automation install Playwright 1.62.0 and Chromium. Alternatively point `CHROMIUM` at an existing compatible executable after installing Playwright. Only the rebuild step needs the Rust Wasm target. Since Phase 7 the build stages a separate site in the Cargo target directory under registry-site. Use --rebuilt to test it. The public site retains the historical binary required by the Phase 6 evidence.

```sh
python -m pip install playwright==1.62.0
python -m playwright install chromium
python registry/reproduce.py --browser
rustup target add wasm32-unknown-unknown
python registry/build.py
python registry/reproduce.py --native --rebuilt --signatures
```

## Publication and trust

`sign.py` uses the OpenSSL 3 command-line tools with Ed25519. The test key pair was generated for a fixture and the private key discarded. Anyone distributing an altered archive can also replace its bundled public key. Supply an independently authenticated key for your own issuer.

```sh
python registry/sign.py verify registry/examples/demo.pem registry/examples/award.crp registry/examples/award.sig
python registry/sign.py verified-run registry/examples/demo.pem registry/examples/award.crp registry/examples/award.sig registry/examples/award.csv demo 2026-02-15 2026-03-03
python registry/reproduce.py --signatures
```

To sign a valid package with a separately provisioned Ed25519 PEM key, run `python registry/sign.py sign PRIVATE.pem NEW.crp NEW.sig`. Use a protected key file outside the project. The helper runs without interactive passphrase prompts and refuses to overwrite a signature. The signed message consists of ASCII `ChronoRule registry v1`, one zero byte and the entire unmodified package. The signature is 64 raw bytes. The key type is checked against the Ed25519 SubjectPublicKeyInfo encoding.

For updates, run `python registry/sign.py verify-update PINNED.pem NEW.crp NEW.sig TRUSTED.crp`. This checks the candidate signature, both schedules, byte-for-byte preservation of the trusted prefix and the addition of at least one edition. The caller must retain the last trusted copy and protect it from rollback. The command performs no installation or key rotation. A signed fork sharing the same trusted prefix requires separate monitoring.

`verified-run` passes the exact verified bytes to the independent evaluator. Direct CLI and browser replay assume caller-trusted packages. No signature covers the input CSV, observation dates, claimed publication time or result. The release has no external timestamp authority, publication service or revocation system. Signing the demo does not convey an institutional endorsement.

[Protocol and limits](SPEC.md) · [Source register](study/sources.json) · [Observed checks](../evidence/registry.txt) · [Security](../SECURITY.md)

