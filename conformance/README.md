# CR13 · Independent reconstruction of joint-effect certificates

[Open profile](PROFILE.md) · [Standalone kit](../public/assets/cr13-kit.zip) · [Browser](../public/effects.html) · [Local execution](../evidence/conformance.txt)

**Question.** Can another implementation recover every byte of a joint-effect certificate, starting only from the supplied registry, ledger, dates, decision and output? Would it detect a changed attribution if the total still balances?

The [JavaScript checker](../public/assets/independent.js) takes those eight fields as the trust boundary. It receives no computed values from the producer. It validates all registry editions, including later ones, resolves each endpoint and rebuilds each CR2 and registry receipt. It reconstructs the mixed cases from named inputs and rule identities, checks arithmetic limits and compares complete canonical bytes. It never parses a candidate certificate to obtain an intermediate value.

## Results

| Evidence | Test unit | Outcome |
|---|---|---|
| [Synthetic profile](results/synthetic.json) | 351 ordered requests | 328 certificates and 23 expected errors matched in Rust, Wasm, Python and JavaScript |
| [Historical studies](results/research.json) | 781 World Bank and 1,444 USDA-NASS pairs | All 2,225 archived certificates reconstructed by JavaScript and Python |
| [Policy panel](results/policy.json) | 16 comparisons, fixed and joint scenarios | All 32 archived certificates reconstructed |
| [Alterations](results/controls.json) | 89 negative cases, four positive controls | Rust, Python and JavaScript agreed on every decision |
| [Direct effect tables](../validation/results/bridge.json) | 648 tables including 511 basis vectors | JavaScript output stream matched the earlier Rust and Python bridge digest |

The same examples recur in different tests. Counts are per test family. Native Rust and Rust compiled to Wasm share source. JavaScript running under Node and Chromium is one implementation. This project contains three implementations of the certificate calculation. They were developed in the same project, with access to the existing design and code. The comparison has no independent organizational review.

### Independent calculation strategy

For factor i and predecessor set S, exactly |S|! × (n − |S| − 1)! permutations put precisely S before i. The checker multiplies the marginal contribution by that weight, sums using BigInt and reduces the fraction over n!. This uses no floating-point quantities. The Python oracle enumerates permutations explicitly. The Rust producer splits nonempty interaction dividends. JavaScript also verifies the checked intermediate ranges of the Rust accumulation order using memoized differences and cross-multiplication. The inequality checks use the signed 128-bit domain. Minimal sets are selected by comparing matching masks against every matching proper subset.

A second hash contract binds paired input and output rows in their original order. The Python driver reconstructs the reports without using the report writer in Node. A valid report always requires a fresh replay when used as evidence. The [profile](PROFILE.md) specifies how to implement the digest calculations.

### Falsification

One altered award keeps the total unchanged by replacing −50 and 250/3 with −49 and 247/3. The increase of one unit offsets the decrease of one unit. The actual table still implies the original shares. All three verifiers rejected the edited certificate.

The [generator](adversarial.py) also changes each of 71 scalar leaves individually. The remaining 18 negative cases cover the balanced edit, an unreduced fraction, exchanged inner cells, a nonminimal superset, ten wire changes and four changes to the supplied context. Positive controls replay the original, reorder ledger rows, append a future edition and rerun the original after the failures. Two valid representations of the context can lead to identical certificate bytes but different query hashes.

The browser checks the generated Wasm certificate before enabling exports. An optional external certificate is compared to the active query. If it fails, the check download stays disabled until the user restores the verified generated result or supplies a valid file. [Browser tests](tests/web.py) exercise stale verification, wrong context, altered files, a deliberately wrong local producer and a browser-to-Node round trip.

## Reproduce

For the standalone test, use Node.js 24 with the standard library. Run from the distribution root or the extracted comparison kit.

```sh
node conformance/cli.mjs suite
node conformance/cli.mjs check coalitions/examples/award.query.json coalitions/examples/award.claim.json
```

A full archive audit requires the complete distribution, Node 24 and Python 3.11+. It runs offline. For the export example choose a new directory and retain the corpus-specific attribution notices.

```sh
python conformance/run.py --export local-run/cr13
node conformance/cli.mjs audit local-run/cr13/research.queries.jsonl local-run/cr13/research.claims.jsonl conformance/results/research.json
node conformance/cli.mjs audit policy/results/queries.jsonl policy/results/claims.jsonl conformance/results/policy.json
python policy/run.py --javascript
```

The policy command checks 3,212 baseline and sensitivity replies and 720 additional schedule probes against the JavaScript worker. The 32 panel certificates are included in those main replies. For a native build use Rust 1.100.1 and rustfmt. To run the complete local test with Chromium, prepare the dependencies once. The driver then uses Cargo offline.

```sh
cargo fetch --locked --manifest-path coalitions/Cargo.toml
python -m pip install playwright==1.62.0
python -m playwright install chromium
python conformance/run.py --all
```

Use `--native` or `--browser` to select specific checks. The driver validates the existing Wasm artifact. [Wasm build instructions](../coalitions/README.md) are separate. The [workflow](../.github/workflows/conformance.yml) describes future CI runs. A local run supplies no hosted CI result.

## Interpretation and citation

The experiment establishes agreement on the listed requests and controlled failures. It cannot exclude common interpretation errors, untested inputs or differences in rejection order for malformed requests. Public examples can be memorized. Conformance to the kit does not certify an implementation. The browser components share a runtime and delivery channel. For higher assurance use a separately obtained copy of the checker and a trusted query.

The MIT-licensed kit contains original code, documentation and synthetic records. It does not redistribute the study inputs. See [policy references](../policy/sources/README.md), [income data terms](../registry/study/README.md) and [agricultural attribution](../research/nass/REPLICATION.md). Cite the distribution version, profile, manifest hash, checker digest, execution commands, runtimes and study identifiers. Report all failures and distinguish external replication from local tests.
