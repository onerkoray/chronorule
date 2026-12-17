# CR11 comparison kit · version 1

Copy this directory anywhere. Python 3.11+ with its standard library is sufficient to run the driver. All workloads are synthetic. MIT terms are included. No ChronoRule build, network, account or external dataset is required to compare a candidate with the archived answers.

## Interface

A process must accept UTF-8 JSON lines from standard input and flush one response per request on standard output. Use LF even on Windows. Send diagnostics to standard error. Exit successfully at EOF. Run only trusted local code. The driver provides no isolation. It limits a reply to approximately 64 KiB and each exchange to 15 seconds.

Each valid row is an array of eight strings in this order — registry text, facts CSV, decision ID, earlier valid date, earlier knowledge date, later valid date, later knowledge date, output name. The empty array tests malformed framing. Canonical responses are compact JSON with sorted keys, no extra whitespace and one LF. Numeric values in the certificate can exceed IEEE-754 precision. Keep decimal strings exact. Errors have one string field named `error`. The full repository includes `coalitions/SPEC.md` for implementation details.

Run from this directory and replace `my-engine` with an executable path. Arguments after `--` are passed directly without a shell.

```sh
python runner.py check -- my-engine
python runner.py verify candidate.jsonl
python runner.py bench -- my-engine > trial.csv
```

The verify command consumes a previously saved reply stream in corpus order. Check and bench first require all 78 byte comparisons to pass, including eight expected errors followed by a valid recovery. A changed field order also fails. Check the failing case ID and hashes against `manifest.json`. This tests a fixed corpus, not all accepted syntax or semantic equivalence.

The optional bench command then records one forward and one reverse pass over the 54 scaling inputs in the same process. Its 108 rows are for local exploration. The full repository uses a separate six-block design under `validation/PROTOCOL.md`. Use a binary-safe shell or a Python subprocess when saving raw streams.

## Corpus

* 54 scaling rows cover two graph families, 0–8 changed inputs and three amount variants. IDs encode graph, count and variant.
* 12 three-input Boolean tables include non-monotone responses.
* Four history rows include ledger permutation, a future edition and recovery.
* Eight negatives cover framing, output lookup, factor limit, cut order, edition availability, calendar validity, graph compatibility and arithmetic overflow.

The repository generates the expected rows with the Python oracle. Agreement with that oracle is a regression check for Python. Agreement with Rust and Wasm supplies a cross-implementation comparison, with both Rust builds sharing source. SHA-256 here detects file drift relative to a trusted manifest. It does not attest author identity.
