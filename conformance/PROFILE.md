# CR13 · Interoperability profile 1

**Status** — Project-defined research preview. This profile specifies byte-level comparisons for the existing `cr-coalition/1` format. It is open for external implementations. It has no external standards-body status.

## Five-minute test

From the extracted top-level folder with Node.js 24, run the following. No package manager, Rust runtime, Python or WebAssembly is needed for this kit.

```sh
node conformance/cli.mjs suite
node conformance/cli.mjs check coalitions/examples/award.query.json coalitions/examples/award.claim.json
```

The first command checks the manifest pin, every query and reply fingerprint and independent reconstruction of all 351 responses. The second command emits one portable check. Run the same command with the saved check as a third path to replay and compare it.

To test a candidate, feed `conformance/fixtures/queries.jsonl` to its standard input and save its output as `candidate.jsonl`. Use a binary-transparent shell. The reference command below illustrates that worker interface in a POSIX shell.

```sh
node conformance/cli.mjs produce < conformance/fixtures/queries.jsonl > candidate.jsonl
node conformance/cli.mjs compare candidate.jsonl
```

Run the candidate in its own environment. The comparator only opens its output file. Do not convert line endings, add a BOM or use a shell that transcodes redirections. Changing a single field order fails this byte profile. A pass verifies this fixed response set only. The open answer key makes this unsuitable for blind assessment.

## Contract

1. Input is UTF-8 JSON Lines. Each LF-terminated frame contains an array of eight ASCII strings in the order defined by the [coalition specification](../coalitions/SPEC.md). The byte limit is 1,048,576 including LF. Queries bind exact decoded registry and ledger strings. Do not trim or reorder their contents.
2. Interpret the entire [registry](../registry/SPEC.md) and its nested [CR2 programs](../rules/SPEC.md). Resolve each endpoint independently and rebuild the complete receipts. Hash each receipt with its terminal LF. Registry and CR2 producer tags are the wire compatibility values `0.5.0-preview.1` and `0.4.0-preview.1`. They do not identify the verifier implementation.
3. Recompute the changed factors and all mixed cells for up to eight factors. Preserve the checked signed 128-bit calculation order. Quantities and fractions must stay exact. The first factor is the low bit. Check every field, including minimal sets, signed values, normalized fractions, context and endpoint hashes.
4. Emit exactly one LF-terminated canonical object per query, preserving order. Limit each reply to 65,536 bytes including LF. Use sorted object keys, compact JSON, ASCII, integer masks, decimal strings for values and one final LF. A byte comparison binds duplicate members, whitespace and framing. For the designated invalid inputs emit exactly `{"error":"CODE"}` followed by LF. Continue after these recoverable failures.
5. An empty stream, missing or additional replies, invalid claim bytes, oversized frames or a partial final frame fail comparison. The producer adapter stops for framing errors and uses `frame` for malformed JSON. Diagnostic precedence for arbitrary combinations of invalid inputs outside this corpus is unspecified. Never accept an error response as a verified certificate.

## Corpus

The [manifest](fixtures/manifest.json) binds the complete streams and their ordered row digests. It is pinned in the comparator. Each case has a unique ID. The profile contains 328 successful certificates and 23 designated errors.

| Group | Rows | Scope |
|---|---:|---|
| history | 66 | Two scaling graphs from zero to eight changed inputs, three variants each, four history controls and eight error cases |
| logic | 256 | Every labeling of the eight masks for three Boolean inputs. The integer in the case ID encodes the expected outputs by bit position. |
| edge | 29 | Negative rounding, four product families, large integers, provenance-only changes, line endings, dates, multiple outputs, validation failures and recovery |

Repeated requests for recovery are intentional. Use `manifest.json` to distinguish the case ID from the decision ID. The corpus contains synthetic examples only. A separate research run in the full distribution uses linked historical studies with their own terms.

## Machine-readable evidence

All digests are lowercase hexadecimal SHA-256. `C(x)` means recursively key-sorted compact JSON plus one LF. Reports are exact UTF-8 bytes with one LF. Commands print success JSON on standard output, and errors on standard error with a nonzero exit. In producer mode earlier successful rows may already have been emitted before a transport failure.

**Single check.** `check QUERY CLAIM [CHECK]` requires one row in each file. The browser and CLI compute `cr13-check/1` with `query_sha256 = SHA256(C(decoded_query))`, `certificate_sha256 = SHA256(original_claim_bytes)` and `verified = true`. Query whitespace outside strings is immaterial to this single check. If a check is supplied, the recomputed bytes must match it exactly.

**Stream audit.** `verify QUERIES CLAIMS` produces `cr13-report/1` after all records pass. `audit QUERIES CLAIMS REPORT` repeats verification and requires byte equality with the saved report. Both reject error rows. Use `suite` or `compare REPLIES` to evaluate the entire conformance profile, including expected failures.

| Field | Definition |
|---|---|
| profile | `cr-coalition/1` for strict success streams or `cr13-synthetic/1` for the fixed kit |
| rows, certificates, expected_errors | Counts as JSON integers. The last two sum to the first. |
| queries_sha256, replies_sha256 | SHA-256 over each original ordered byte stream, including every LF |
| pairs_sha256 | SHA-256 over concatenated `C([i,SHA256(query_i),SHA256(reply_i)])` for one-based i, hashing each original row including LF |
| checker_sha256 | SHA-256 of the exact `public/assets/independent.js` bytes. An implementation change requires fresh reports. |
| manifest_sha256 | Included only for the synthetic profile. Hashes the complete pinned manifest bytes. |

A report is a reproducible comparison record. It carries no signature, trusted timestamp or guarantee about the origin of the inputs. Obtain the query independently of the claim. A party who supplies both can present a consistent but misleading history. A valid future extension and a reordered ledger can preserve an earlier certificate while changing the query fingerprint. Distributing the query can reveal future data and personal information. Use the synthetic kit for public testing.
