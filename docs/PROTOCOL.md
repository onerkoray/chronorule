# CR1 · Service-credit replay protocol

This implementation profile narrows [RFC 0001](../rfc/SPEC.md) to one expression and an ASCII CSV ledger. The earlier JSON illustrations remain available as design history. The CSV fixtures are the CLI inputs. CR1 is an experimental interchange format.

## Ledger

[Example](../examples/retroactive-credit.csv) · [Authorized receipt](../examples/retroactive-credit.2026-01-15.json) · [Comparison](../examples/diffs/retroactive-credit.json)

One header, exactly nine comma-separated fields per row. UTF-8 input with ASCII fields, no quoting, no embedded whitespace, LF or CRLF, optional terminal newline. Up to 524,288 bytes, 1,024 rows and 320 bytes per data line. The header is literal.

```csv
id,key,valid_from,valid_until,known_from,known_until,value,unit,source
```

- Use 1–64 ASCII letters, digits, dots, hyphens or underscores for version IDs, source labels and the external decision label. A source label is an opaque reference to separately controlled evidence. Version IDs are unique across keys in the admitted prefix.
- The only keys are `rate` in `bps` and `basis` in `credit`. Values are nonnegative signed i128 integers in canonical decimal notation. Only zero itself may start with zero. No plus sign or exponent.
- Use civil dates YYYY-MM-DD from year 0001 through 9999. The interval contains its start and excludes its end. An empty upper bound means open. The start must precede a finite end. Intraday revisions fall outside this profile.
- Effective time identifies the day under evaluation. Knowledge time means admission to the selected ledger. Publication, arrival and approval may occur at different times. The caller owns the admission convention.

## Historical view

1. Check file and line limits, row structure and admission dates. Skip rows admitted after the cut. For admitted rows validate IDs, units, dates and numbers. Replace a knowledge end later than the cut with an open end. Preserve effective intervals as recorded at admission.
2. Order the resulting rows by ASCII ID, join fields with commas and emit the header and every row with a trailing LF. Hash these bytes for `snapshot_sha256`. This includes previously admitted, subsequently closed versions. Only still-visible rows may be selected.
3. Project each row into the eight-field asof-contract catalog. Put the immutable ID in its source slot for the lookup, then retrieve the original source label by ID. Reject same-key records intersecting on both temporal axes, including historical overlaps in the admitted prefix.
4. Look up rate then basis at the supplied day and cut. Require exactly one applicable version per key. Missing values never imply zero. The caller's decision label does not filter subjects.

The future-invariance contract assumes valid, in-limit ledgers and append-only correction semantics. Preserve prior version payloads. Close the old knowledge interval and admit a new version. Editing an old effective end or value in place destroys information that no evaluator can recover. Oversized inputs, broken framing or invalid admission dates can fail before filtering. This is an output invariant, not a timing or memory isolation guarantee.

## Arithmetic

The fixed graph has rate and basis leaves, a product and one result. Compute the product in checked i128, divide by 10,000 and round to the nearest integer with exact halves sent to the even integer. A product outside range fails before division even when the final quotient could fit. The core rounding helper also tests signed ties and rejects nonpositive divisors. The CLI profile fixes the denominator and admits no negative inputs.

## Receipt wire format

CR1 uses an ASCII subset of JSON. Sort object keys recursively in ascending ASCII order. Preserve array order. Emit compact JSON without spaces, BOM or carriage returns and append exactly one LF. All quantities use decimal strings. The profile restricts dynamic identifiers to the token alphabet above. The only Boolean values occur in change indicators. Wire behavior is locked by eight full receipt fixtures and four comparisons.

The envelope includes format, engine version, decision, effective day (`on`), knowledge cut, snapshot digest, computation digest, computation and result. The computation includes the profile and an ordered node list with source IDs, versions, values, units, operators, edges and rounding semantics. Hash its canonical bytes including the LF separately for `computation_sha256`. Digests use lowercase hexadecimal SHA-256. An envelope can change without altering the computation. A provenance-only revision changes the computation digest even when operands are numerically identical.

The verifier rebuilds the expected bytes from a trusted query and ledger. It compares the whole claim, with a 16,384-byte input cap. Unknown fields, duplicate keys, reordered keys and alternative number encodings cannot match. Reformatting an otherwise valid receipt invalidates it. The checker does not rely on a digest supplied by the claimant.

## Difference semantics

Require the same ledger, decision and effective day, with strictly increasing knowledge cuts. Write y00 and y11 for the earlier and later results. Evaluate y01 with the earlier rule and later fact, and y10 with the later rule and earlier fact. The mixed cells are hypothetical unless independently established as historical.

- Rule = y10 − y00
- Fact = y01 − y00
- Interaction = y11 − y10 − y01 + y00
- Total = y11 − y00

The explanation contains both receipts, change flags for version, source and value, the two mixed cells, total and terms. If a mixed product overflows, keep both historical results and the total, identify the failed cell and set `terms.status` to `unsupported_mixed_cell`. Do not assign a partial explanation. Verification rebuilds the entire comparison.

## CLI behavior

Use `chronorule --help` for positional arguments. An optional output path is created exclusively. Success exits 0. Validation and file failures exit 2 with an error code on stderr. Examples include `invalid_day`, `invalid_interval`, `duplicate_id`, `unit_mismatch`, `invalid_value`, `overlap`, `missing_rate`, `missing_basis`, `overflow`, `invalid_comparison`, `receipt_mismatch` and `too_large`. Output files may be incomplete after I/O failure. Require a successful exit and verify before use.

## Changes in alpha.2

The Rust comparison API now rejects an inconsistent earlier prefix with history_mismatch before comparing endpoints. Both mixed cells and checked attribution are part of the dependency-free core. The [history extension](HISTORY.md) documents change point selection, its separate wire limit and version compatibility. The ordinary receipt and comparison limit remains 16,384 bytes.

## Changes in alpha.3

The history query processes a sorted map of events. Discard rows outside the effective day and intervals already closed at the start. Clamp earlier admissions to start. At each boundary close every expiring interval, then admit replacements for both keys before emitting one state. Endpoints beyond the final cut have already been removed by historical projection. An empty event at the start preserves an initial gap. The numeric expression and CR1 field grammar remain unchanged. The independent Python receipt checker supports alpha.1, alpha.2 and alpha.3 with the expected engine supplied explicitly for earlier versions. The history checker supports alpha.2 and alpha.3.
