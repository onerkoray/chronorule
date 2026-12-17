# RFC 0001 · Replay contract

## Inputs

A query carries an effective day, a knowledge cut, an immutable snapshot reference and a decision identifier. The draft examples use ISO civil days, with at most one revision per key per day. A later production profile should use UTC instants and an ordered commit number for ties. Knowledge time denotes admission to the ledger. Keep publisher timestamps as separately sourced metadata. Do not silently substitute either clock for the other.

The fixture columns use the following vocabulary.

| Field | Meaning |
|---|---|
| id | Immutable version identifier within the example |
| valid | Two endpoints of the effective interval |
| known | Two endpoints of the recorded interval |
| value | Rate in basis points for a rule, integer basis units for a fact |
| null endpoint | Unbounded upper end only |

Both axes use half-open intervals. Exactly one applicable version must exist for each referenced key at the selected cut. Reject empty intervals, duplicate identifiers and overlapping active versions. Distinguish missing data from zero. Absence of a future version cannot be inferred from an earlier snapshot. The fixture contains retrospective interval ends for selection. A receipt must never expose a future closure, future versions or the digest of the unfiltered future history. Derive public receipts from an immutable view of the admitted prefix. Test the adapter's endpoint conventions explicitly.

## Proposed computation

Use a typed acyclic graph. The first profile allows integer basis units, a rate in basis points, checked multiplication, division by 10,000 and one explicit round-to-nearest operation with ties to even. Use checked signed i128 arithmetic, including intermediate values. No clock, I/O, randomness or binary floating point in the evaluator. Reject incompatible units, cycles, unknown operators and overflow. The demonstration covers one nonnegative expression. A later profile must specify negative ties, multiple currencies and conversions before admitting them.

For one effective day select old and new versions of both the rule and the fact. Evaluate four cells. The first index denotes the rule version, the second the fact version.

| Cell | Rule | Fact | Interpretation |
|---|---|---|---|
| y00 | old | old | Earlier replay |
| y01 | old | new | Mixed evaluation |
| y10 | new | old | Mixed evaluation |
| y11 | new | new | Later replay |

The baseline rule term is y10 − y00. The baseline fact term is y01 − y00. The interaction is y11 − y10 − y01 + y00. Their sum equals y11 − y00. The interaction may include rounding. The decomposition depends on the chosen baseline and does not identify causal effects. A mixed cell need never have occurred. Only call a state historical when it can be reproduced at a real cut. If a mixed cell is incompatible, return an explicit unsupported status and preserve both valid endpoint results.

## Proposed receipt and verifier

A versioned receipt binds the decision, effective day, knowledge cut, profile, engine version, authorized snapshot digest, selected version IDs, source references, typed operands, graph edges, rounding points, intermediate values and result. Distinguish content identifiers from the receipt envelope. A change in cut alone changes the envelope. It must not imply changed computation.

Specify a canonical byte grammar before freezing the wire format. Encode i128 values as canonical base-10 strings for JavaScript. Reject duplicate keys, ambiguous numeric spellings, unknown critical fields and excessive sizes. Use fixed graph traversal and stable node IDs. Set limits for graph depth, node count and receipt bytes. Enforce these limits before allocation where possible.

An independent checker takes the authorized snapshot and expected query from the reviewer. Reconstruct selection and arithmetic without importing the evaluator. Compare every receipt field including excluded candidates where recorded. A matching digest alone cannot establish that a receipt used the right inputs. A receipt can establish consistency with supplied evidence. Authenticity, completeness of an external record and correctness of policy interpretation remain separate questions. Keep private inputs local. Redacted exports must declare any verification no longer possible.

## Proposed Rust workspace

| Package | Responsibility |
|---|---|
| chronorule-core | Typed graph, arithmetic, evaluation and structural diff. No third-party dependencies. |
| chronorule-asof | Read selected rows from a pinned asof-contract release. Test bounds, units and admission semantics. |
| chronorule-receipt | Canonical bytes, hashing and versioned exchange format. Use reviewed dependencies for cryptography. |
| chronorule-cli | Local replay, diff and verification commands. |
| chronorule-wasm | Browser boundary. Identical evaluation semantics and receipt bytes. |
| verifier/ | Independent Python reference implementation and shared test vectors. |

Start with one workspace. Avoid a registry release per module until interfaces are stable. Keep bindings, persistence, policy packages and network access outside the core. Treat hesap-cekirdegi as a possible downstream comparison after a separately authorized integration study.
