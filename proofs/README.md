# CR14 · Machine-checked decision semantics

**Question.** What can a reviewer conclude about an earlier decision after the ledger grows? A second question concerns attribution. When several changes interact, how can we check that no part of the total was lost?

## Standalone replay

From this directory with Python 3.12 and Lean 4.19.0 (including Lake) on PATH, run `python kernel.py`. With elan, install the pinned toolchain once with `elan toolchain install leanprover/lean4:v4.19.0`. No extra Lean packages are required. The small downloadable proof kit supports this entire section. The Rust comparison requires the complete distribution.

The script builds the library from source in a new directory, independently of any local project cache. It asks Lean to report assumptions for all named public theorems. It compares the exact output with [the recorded log](results/axioms.txt) and recomputes the [statement and hash index](results/theorems.json). To inspect directly, run `lake build` then `lake env lean Audit.lean`. The audit permits only `propext`, `Classical.choice` and `Quot.sound`. A conservative source check also excludes placeholders and explicit extra axioms. The Lean kernel, tooling and these base principles remain trusted. Hashes bind a chosen snapshot and provide no publisher authentication.

The runner checks 11 negated claims in [Counterexamples](tests/Counterexamples.lean), removes each negation in a temporary copy and requires 11 matching false-proposition diagnostics at the original lines. A build or import failure cannot pass this test. These witnesses cover both interval edges, future visibility, redaction, correction, fallback, eager evaluation, negative ties, premature scaling, interactions and an insufficient denominator.

## Interpretation of the 31 theorems

- [Temporal](ChronoRule/Temporal.lean) · 15. Each key has a list of rows over ordinal valid and knowledge coordinates. Both intervals include their start and exclude their end. A future end of knowledge must be masked to avoid disclosing a later correction. Selection on the projected view agrees with selection on the original ledger. Pairwise disjoint rectangles suffice for uniqueness. Appending facts first known strictly after the cut preserves the view. A decision about a future valid date can already be known. Registry editions are read newest first. Strict admission order justifies maximality. A gap in the chosen edition ends lookup.
- [Execution](ChronoRule/Execution.lean) · 8. Assume a validated expression expanded from a typed graph. A successful relational derivation and a successful functional evaluation imply one another. They share the arithmetic primitives. Every success has one value inside the signed 128-bit range. Both conditional arms are required. A product that overflows before division fails. Equal projected environments imply equal evaluation, including failure. In particular, new facts first known after the cut cannot alter that outcome.
- [Attribution](ChronoRule/Attribution.lean) · 8. For any width n and integer table v indexed by masks, take the lower half and the pointwise upper-minus-lower difference recursively. Attach the new player to each term in the latter transform. Summing terms supported inside a mask recovers its value. The empty term is the baseline. Each nonempty term of order k contributes its dividend times s/k to each of its k distinct members. If every k from 1 through n divides s, the sum of all shares is exactly s times the difference between the full and empty entries. At n ≤ 8 the theorem discharges this condition for 840, including n = 0. For a two-player interaction worth one unit, each share is 420/840. A scale of one would truncate both.

## Connecting the model to implementations

In the **full repository root** run the following commands as needed.

```sh
python proofs/run.py
python proofs/run.py --lean
cargo fetch --locked --manifest-path coalitions/Cargo.toml
python proofs/run.py --native
python proofs/run.py --all
```

The first command needs only Python. It regenerates expected streams and checks archived metadata, source digests, page data and the standalone ZIP. It does not execute Lean or Rust. The Lean option adds kernel replay and execution of Probe.lean. The native option requires the pinned Rust toolchain with rustfmt and cached locked crates. The last command combines both with offline Chromium tests (Playwright 1.62.0 and its Chromium, or set CHROMIUM to a local executable). Maintainers can refresh records explicitly with `--lean --native --freeze` after reviewing changes. Preserve LF line endings when extracting.

[correspondence.py](correspondence.py) reconstructs six byte streams with SHA-256 digests in [bridge.json](results/bridge.json). It compares whole Rust effect records and registry responses to Python before projecting to the trusted, test-only [line adapter](Probe.lean). The following table lists the four adapter operations.

| Tag | Cases | Compared with Lean |
| --- | ---: | --- |
| A | 3,224 | All subset dividends and per-player shares scaled exactly to 840 using rational arithmetic |
| P | 210 | Rate or missing edition/rule at policy boundaries |
| T | 126 | Selected version, input and scaled output or missing input under ledger changes and reordering |
| M | 726 | Signed products with floor, nearest ties away and nearest ties even, including 75 overflow outcomes |

The A stream includes 328 synthetic, 32 policy, 2,225 research and 639 kernel cases. Rust and Python additionally agree on nine effect overflow errors. These are excluded from Lean attribution comparisons because the transform uses unbounded integers. Thus 3,233 effect records plus 1,062 registry replies yield 4,286 model comparisons. Counts refer to test rows, which may share inputs. No estimate of population error follows from these cases.

## Limits

The bridge is a differential test. Translation, parsing, calendar conversion, registry validation, graph expansion, failure precedence, hashing and serialization are outside the proofs. The execution semantics collapses failures into an absent result. The attribution proof does not establish permutation equivalence or bounded intermediate safety in Rust. The package does not establish a formal refinement of the compiled implementations or correctness of the source policy. No external review is claimed.
