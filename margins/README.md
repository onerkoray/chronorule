# CR-08 · Exact local decision margins

Given a CR2 program, a ledger and two dates, what is the smallest integer edit to one selected input that changes one emitted value? The [Rust library](src/lib.rs) returns the maximal contiguous interval containing the observed input on which the selected output stays equal. A [separate checker](check.py) accepts trusted queries and untrusted certificates. This is an additional protocol. CR1, CR2, registry and SDK bytes retain their own contracts.

## Try the isolated spike

On the integer domain 0 through 32, output 11 occurs only at input 11. Every other value gives zero. Starting from 4 the certified component is [0,10]. At 12 the output returns to zero. A search assuming a monotone predicate, or checking only the extreme values, could miss that change.

From the repository root, replay the included pair using Python 3.11+ and the standard library. To regenerate it, use the pinned Rust toolchain. Cargo fetch requires the registry cache or network access once. The example invocation below uses a POSIX shell. The streaming CLI accepts redirected input in Windows cmd as well.

```sh
python margins/check.py margins/examples/example.query.json margins/examples/example.claim.json
cargo fetch --manifest-path margins/Cargo.toml --locked
python margins/reproduce.py
cargo run --offline --locked --release --manifest-path margins/Cargo.toml < margins/examples/example.query.json
```

Rust API `certify([&str; 9])`, `verify(query, claim)`. The CLI accepts one JSON array per LF-terminated line. Nine strings in order encode CR2 program, CSV, decision ID, effective day, knowledge cut, input name, emitted name, inclusive domain minimum and maximum. The frame including LF is at most 1 MiB. Invalid JSON or query errors produce an error object in their slot. Oversize or unterminated frames stop the process. Values and limits are canonical nonnegative i128 decimals. The observed x must belong to the requested domain. Signed outputs are supported.

## Certificate and verification

[Example](examples/example.claim.json) · `cr-margin/1` · sorted JSON keys, no spaces, one final LF. All quantities are decimal strings. The baseline CR2 receipt SHA-256 binds rule, ledger prefix, decision, dates and selected facts. The certificate carries both port names, domain, observed x and y, inclusive stable endpoints and adjacent witnesses below and above. A null witness means the domain ends there. It makes no statement about values outside the domain. Changing one selected value is a hypothetical intervention after temporal selection. No source row is rewritten. Unselected versions, labels, units and other selected facts stay fixed.

1. The producer independently searches each side in order of distance. For a closed interval it computes a conservative range for every instruction. Addition and subtraction use extreme pairs. Min and max are monotone. Multiplication uses the four corner products and monotone integer rounding. For a comparison with unknown truth, the hull of both branches encloses every possible result. Both branches must remain defined.
2. By induction on declaration order, each interval encloses every concrete execution or signals possible overflow. At a singleton the bounds are exact. An interval can be skipped only when every instruction is safe and the selected output is forced to y. Otherwise bisect it, examining the nearer half first. The first distinct singleton therefore has minimal distance. The interval beyond a witness is unconstrained. Lower and upper ties are both retained.
3. The Python checker regenerates the receipt using the existing independent CR2 parser. It reconstructs the complete canonical claim, evaluates each immediate neighbor and proves constancy over the **claimed** interval by corner enumeration, Fraction arithmetic and subdivision into thirds. The checker does not call Rust or need its search history. Both implementations rely on the same mathematical interval principle. Enumeration against concrete replay supplies a third, finite check.

A definite overflow reached before a witness fails the request (`domain_overflow`). A range that might overflow is refined. Invalid dependencies, potential cancellations and correlated expressions can make interval bounds loose. Rust caps each direction at 8,192 interval evaluations. Python caps verification at 32,768. Either may return `inconclusive` even when a mathematical answer exists. A budget failure provides no evidence of stability. Work scales with visits times program length. No assumption of monotonicity, convexity, probability or causal validity is made. Exactness concerns only successful calculations under the typed CR2 integer model.

## Evidence

[Locked corpus identity](examples/summary.json) · [Rust regressions](tests/bounds.rs) · [enumeration driver](reproduce.py). For each of 96 deterministic programs, evaluate all 33 integer inputs with the independent CR2 evaluator. For each starting value, scan that table in both directions and require agreement with Rust and acceptance by the checker. Test negative intermediates, three rounding modes, caps, exact ties, repeated arguments, thresholds and a single-value island. The negative suite includes a forged interval with correct endpoints and a wrong interior. Further Rust cases exercise i128::MAX, hidden later disclosures, arithmetic overflow and exhaustion. This finite evidence is not a machine-checked proof of the implementations.


## Checking a stream

`python margins/check.py --stream sensitivity/results/queries.jsonl sensitivity/results/certificates.jsonl` reads pairs in order with bounded lines. A malformed or missing record, an unpaired tail or two empty streams fails the check. The query file must be obtained from a trusted source. This command checks the pairs provided. For completeness against the archived panel and its rules, run `python sensitivity/reproduce.py` as well.

