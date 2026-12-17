# Release review · 0.16.0-preview.1

**Disposition on 17 December 2026.** Suitable for a controlled research preview on Linux and offline review in Chromium. The maintainer confirmed the private reporting route for this public research preview. A production or stable cross-platform release is outside the current evidence.

## First review

Extract the entire ZIP. Open [Dashboard](../public/index.html), [Replay](../public/replay.html) or [Verify](../public/verify.html#proofs) locally. No account or backend is needed. In a terminal at the distribution root run the following with Python 3.12.

```sh
python -S release/check.py
```

This checks listed file digests, nested archive integrity, selected release links, inclusion of notices, citation version, native Linux records, site assets and the dashboard index and both proof records. It reconstructs the expected numerical streams without a network connection. It does not authenticate the ZIP, check legal rights, run the prover or prove the origin of the records. Compare the outer archive digest with a trusted independent record before executing downloaded code. A changed source checkout requires a new release manifest.

## Rebuild and compare

Follow the [toolchain setup](../proofs/REFINEMENT.md). For Chromium install Playwright 1.62.0 and its browser. Use Node.js 24 for independent certificate replay. Run from the root and keep generated reports in new directories outside the source tree.

```sh
python reproduce.py --report ../linux-run
python dashboard/web.py
python proofs/refinement.py --all
python proofs/run.py --browser
python conformance/run.py --all
```

The [dashboard record](../evidence/dashboard.txt) covers the new interface. The [arithmetic record](../evidence/refinement.txt) identifies the tested environment. The [CI workflow](../.github/workflows/proofs.yml) is supplied for hosted replay. Check the [hosted runs](https://github.com/onerkoray/chronorule/actions) for the exact revision. The manual Pages workflow verifies the package and requires every push workflow to pass before publishing the public directory. The native report concerns the legacy CR1 package. The wider distribution has its own version.

## Remaining decisions

| Check | Evidence | Release consequence |
| --- | --- | --- |
| Private reporting channel | The maintainer confirmed monitoring and previous receipt at the address in [SECURITY.md](../SECURITY.md) | Use synthetic examples only |
| Platform parity | [Native replay and comparison](https://github.com/onerkoray/chronorule/actions/runs/49991811691) passed on Linux, Windows and macOS for the initial public revision | Obtain native workflow records from the same revision before claiming three-platform support |
| Academic claims | Source, definitions, bounded tests, studies and limits accompany the package | Describe this as a research preview. No independent peer review, DOI or security certification is claimed |
| Trusted publication | This archive has local byte checks only | Bind any later public release to a reviewed revision and publish its digest with that release |
| Source rights | Project code, fonts, site kit, dependencies and study data have separate notices | Keep attribution and reuse terms with the archive. Review any new data before adding it |

Use the [native workflow](../.github/workflows/check.yml) for fresh records. Place the downloaded Linux, macOS and Windows artifact directories under one new parent, then run `python release/check.py --platforms ../native-results`. A directory with only Linux records must fail this stricter check. An unsigned record alone cannot establish the identity of a runner.

The [proof boundary](../proofs/REFINEMENT.md) remains essential even after these steps. The current arithmetic bridge relies on a reviewed template translator. There is no end-to-end equivalence theorem for parsing, execution, failure precedence, serialization and the compiled binaries.
