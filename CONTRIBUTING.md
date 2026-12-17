# Contributing to the research preview

Use English for code, tests, documentation and review. Supply a small synthetic reproducer, its expected result, the version and the platform. Avoid customer data. Discuss wire changes in a new RFC before changing the published vectors.

1. State the invariant being tested. Add a failing case with independently derived expectations.
2. Update the Rust implementation and independent checker separately. Document any change to the protocol. Never regenerate expected bytes merely to make a discrepancy disappear.
3. Run `cargo fetch --locked` once, then `python reproduce.py`. Include the complete result and any outstanding failures in the review package.
4. Keep source rows synthetic or document attribution, license, acquisition method and release rights. Never include raw proprietary data.
5. Update the dependency inventory after reviewing a lock change using `python scripts/inventory.py --write`. Inspect the diff and preserve historical fixture versions.

Submit a pull request with a concise test summary. For security concerns follow [SECURITY.md](SECURITY.md). A published release requires versioned changes, reviewed licenses, public build instructions, a private reporting route and native evidence for supported platforms.
