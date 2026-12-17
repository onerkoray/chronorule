# CR15 · Refinement of signed arithmetic

Consider −25 divided by 10. Rust truncates the quotient to −2 with remainder −5. The model uses floor division and starts at −3 with remainder 5. Ties to even must return −2. Ties away from zero and floor must return −3. This difference in intermediate representations is where the refinement proof starts.

## Three levels of evidence

| Scope | Result | Assumption |
| --- | --- | --- |
| Two translated arithmetic functions | Equality to the CR14 rounding rules, signed bounds and checked product equivalence | The translation preserves the reviewed Rust syntax and integer primitives |
| Bounded attribution model | Every successful return conserves the scaled change, including the zero-factor case | The model enforces a checked balance condition |
| Executed implementations | Exact comparison of selected results and errors across Rust, Python and Lean | Finite test streams and trusted adapters |

The [base model](README.md) still permits arbitrary mathematical integers in attribution. [Bounded.lean](Refinement/Bounded.lean) adds a separate implementation following the low-bit-first loop order in [effects.rs](../coalitions/src/effects.rs). It checks the endpoint subtraction, every difference, each scaled term, player accumulations, the final sum and scaled target. A table can overflow in an intermediate subtraction even when the endpoint difference is representable.

## What connects the source to the proof?

[extract.py](extract.py) accepts two precise function templates in [core](../crates/core/src/lib.rs) and [rules](../rules/src/lib.rs). It translates designated operators and constants, rejecting unsupported body edits. The driver regenerates [Generated.lean](Refinement/Generated.lean) and compares its bytes. The report also binds the full source files. Template interpretation, Rust primitive semantics, symbol resolution, compilation, runtime and the source selection procedure remain trusted. This is a small translation with a reviewable boundary. It cannot validate arbitrary Rust.

[Arithmetic.lean](Refinement/Arithmetic.lean) proves the parity, quotient and remainder identities. For every integer numerator and positive divisor, `signed_round` establishes equality for floor, nearest with ties away, and nearest with ties even. `rounding_range` bounds the result for signed 128-bit inputs. The CR1 model checks invalid divisors separately and avoids doubling. For valid CR2 divisors 1, 10 and 10,000, `twice_safe` bounds the doubled magnitude. `product_refines` includes the failure of a product before division. The theorem uses the CR14 checked product and abstracts all failures as absence. The multiplication wrapper is manually modeled.

The attribution proof uses an explicit checked sum invariant. `accepted_total` is a postcondition of the guard. It does not prove that all mathematically representable results succeed or that the loop always computes each correct share. `scale_efficiency` concerns the ideal transform at the actual denominator. A proof connecting every intermediate bounded array to that transform remains open.

## Replication protocol

Use Python 3.12, the pinned Rust toolchain with rustfmt and Lean 4.19.0 with Lake. From the distribution root, prepare the locked crates once, then run offline.

```sh
cargo fetch --locked
cargo fetch --locked --manifest-path coalitions/Cargo.toml
python proofs/refinement.py --all
```

The full run builds in a clean temporary directory, checks 31 base and 15 additional declarations, and inspects their axiom dependencies. It accepts only the three base principles listed in the [proof kit](README.md). Eight altered Rust functions are compiled in isolated test wrappers. Each must produce a different observation on its witness. The corresponding original Lean claims must succeed, and each altered translation must generate a false-proposition diagnostic. Compilation failures, recursion limits and missing dependencies fail the run.

| Stream | Rows | Comparison |
| --- | ---: | --- |
| C | 24,576 | All operation-zero cases in the original 65,536-vector numeric suite. CR1 signed nearest-even division or invalid divisor |
| M | 726 | CR2 products, all modes and all four unit pairs, including 75 overflows |
| A | 3,233 | Every effect table from CR14. Exact subset dividends and shares at the computed least common denominator, or one of nine effect overflows |

Python uses rational arithmetic or the archived unit oracle and independent order enumeration. Rust produces complete effect records and registry replies during the base replay. The Lean adapter compares the projections specified above. The 28,535 rows overlap prior suites and carry no statistical independence claim.

Run `python -S proofs/refinement.py` to reconstruct expectations and validate the archived [report](results/refinement.json) and browser data with Python alone. It does not execute the toolchains. The maintainer-only `--all --freeze` command rewrites both records and requires review of any changed inputs. The standalone CR14 kit remains a smaller independent reproduction of the base theorems.
