# CR11 · Validation of joint effects

**Research question.** For a table of substitution values, under what conditions does the checked integer implementation return an exact allocation, and what does it cost to issue a complete certificate?

[Open the validation lab](../public/effects.html#validation) after extracting the release. The page reads local data on demand. Choose a graph and factor count to inspect latency, select a solver check to download its SMT-LIB file, or save the portable comparison kit. The live decision calculator below the panel is separate from the archived experiment.

## Replicate

Run from the repository root. Use Python 3.11 or later. The first command needs only the standard library and no network.

```sh
python validation/run.py
```

This regenerates every problem, range profile, reference table digest and synthetic query and answer. It checks the archived solver status against the specified expectations, verifies the raw timing design and recomputes the summary, validates browser assets and exercises the test apparatus. It does not invoke the solvers, compile Rust, launch Chromium or collect new timings.

For execution use Rust 1.100.1 with rustfmt, Node 24 and Python 3.12. Prepare a virtual environment. The following setup commands may use the network. The validation driver uses cached Cargo dependencies.

```sh
cargo fetch --locked --manifest-path coalitions/Cargo.toml
python -m pip install -r verification/requirements.txt playwright==1.62.0
python -m playwright install chromium
python validation/run.py --all
```

Use `--solvers`, `--native` or `--browser` to run individual stages. Set `CHROMIUM` to use a local executable. The browser and Node tests execute the shipped Wasm module. The separate [source build procedure](../coalitions/README.md) describes rebuilding it. To rerun the real study, use `python coalitions/reproduce.py --native` and `node coalitions/tests/wasm.mjs`. See the [recorded execution](../evidence/validation.txt).

## Model and evidence

Let N be n changed factors, 0 ≤ n ≤ 8. A mask S represents the factors switched to their later versions. The table v assigns any integer to each mask. No monotonicity, positivity or causal model is assumed. The [producer](../coalitions/src/effects.rs) applies one difference along each bit, then divides each nonempty dividend equally among its members. The common denominator L is lcm(1,…,n), with L = 1 at n = 0.

For each size, [the generator](theory.py) writes a quantifier-free linear integer problem. The [solver adapter](../verification/formal.py) checks the premise alone and then the premise with the negation of the goal. Every premise was satisfiable. Z3 4.15.4 and cvc5 1.3.2 both returned UNSAT for the 59 negated properties and SAT for all 11 controls. That makes 280 solver checks. Timeouts, unknown results and mismatches fail the run. The [status file](results/formal.json) and [formulas](smt) support replay. No independently checkable proof terms are distributed.

| Family | Sizes | What one problem checks |
|---|---|---|
| Inversion | 0–8 | Summing all subset dividends recovers every table value. |
| Efficiency | 0–8 | Scaled shares sum to L times the endpoint difference. |
| Minimality | 0–8 | Scanning in mask order and excluding supersets of selected masks agrees with checking all proper subsets for any Boolean labeling. |
| Order average | 1–8 | For every factor, dividend allocation equals its exact average increment over all orders. A predecessor set of size k occurs in k! (n−k−1)! orders. |
| Null factor | 1–8 | An irrelevant bit 0 has zero share. |
| Symmetry | 2–8 | Interchanging bits 0 and 1 without changing values implies equal shares. |
| Safe extreme | 0–8 | One maximum-norm intermediate fits in signed 128 bits throughout the stated box. |

Null and symmetry obligations use representative index choices. The order-average obligations quantify all players by finite conjunction. The three deliberate defects reverse a subtraction, omit an interaction, or inspect only immediate subsets. For the last case the only good masks are 1 and 7. Every immediate predecessor of 7 fails, yet mask 1 already suffices. Eight further controls test values one unit outside the uniform safety boundary.

### Sharp uniform range for the current evaluation order

For each checked linear intermediate, write its mathematical value as a coefficient vector c dotted with v. [The enumerator](envelope.py) follows the loop order, including the endpoint difference, successive in-place differences, every scaled dividend, every partial share, the running sum and the scaled endpoint check. Input coordinates are represented by one unit vector since all have norm one. Let M be the largest sum of absolute coefficients. Then

```text
|c · v| ≤ sum_i |c_i| × max_i |v_i| ≤ M × max_i |v_i|
B = floor((2^127 − 1) / M)
```

All such intermediates fit for every table with absolute entries at most B. For any first maximizer c and n ≥ 1, set v_i = sign(c_i) × (B+1). Its mathematical value is strictly greater than the signed maximum. This forces a checked overflow at that operation or earlier. At n = 0 the positive input limit itself is binding. Thus B is sharp for a symmetric box over arbitrary integer tables. A particular larger table can succeed. Some witness tables may be unreachable from a given registry.

| n | Forms inspected | M | First maximum |
|---:|---:|---:|---|
| 0 | 3 | 1 | input.0 |
| 1 | 7 | 2 | delta |
| 2 | 16 | 4 | difference.1.3 |
| 3 | 37 | 16 | scaled.7 |
| 4 | 86 | 48 | share.0.13 |
| 5 | 199 | 384 | scaled.31 |
| 6 | 456 | 640 | share.0.61 |
| 7 | 1,033 | 7,680 | scaled.127 |
| 8 | 2,314 | 26,880 | share.0.253 |

At eight factors the bound is **6,329,657,122,785,313,680,494,319,334,668,307**. The limiting operation is a partial share after mask 253. A range argument inspecting only final shares could overlook this operation. The status file includes exact bounds as decimal strings, maximizing vectors and a digest of all forms.

The two solvers check the selected extremal expression. Coverage of other intermediates follows from coefficient enumeration and the inequality above. The model excludes registry execution, parsing, denominator construction, normalization and code generation. Changing the accumulation order requires redoing the range analysis. Solver agreement cannot rule out a shared specification error.

### Connection to the Rust implementation

The [test executable](../coalitions/examples/cr11_probe.rs) compiles the actual Rust function by source inclusion. [The bridge](bridge.py) compares complete canonical responses on 648 tables. All 511 basis cases across the nine sizes use closed forms. For an indicator table concentrated at mask T, a player in T contributes positively only when preceded by T without that player. A player outside T contributes negatively only when preceded by T. Each such predecessor set of size r has probability 1 / (n × binomial(n−1,r)). Minimal masks and dividends are also checked.

The other 137 cases use the [independent Python algorithm](../coalitions/check.py), including explicit permutation averaging, direct inclusion-exclusion and separate range checks. They cover 108 deterministic signed cases, 18 boundary tables of both signs, nine expected failures and two signed-minimum cases. [Digests](results/bridge.json) bind inputs, answers, Rust source and probe. These are finite implementation tests. They provide no exhaustive equivalence guarantee for compiled code.

## Portable comparison and timing

The self-contained [kit](suite/README.md) provides 78 canonical queries and responses, including 8 expected failures. All three workers reproduced the corpus. Python generates the reference responses. Native and WebAssembly workers share Rust source. This is two algorithmic implementations, with three execution paths.

Read the [measurement protocol](PROTOCOL.md), [host metadata](results/paired/host.json), [raw observations](results/paired/raw.csv) and [54-cell summary](results/paired/summary.json). For a new run use a fresh destination. The collector refuses to replace an existing directory.

```sh
python validation/timing.py --collect local-run/cr11
python validation/timing.py --audit local-run/cr11
```

Median of six process medians in milliseconds, rounded to three decimals. Each process contributes six validated requests per cell. The table selects the two endpoints and midpoint of the supported count range.

| Graph | Changes | Rust | Wasm in Node | Python |
|---|---:|---:|---:|---:|
| Flat | 0 | 0.798 | 1.473 | 1.278 |
| Flat | 4 | 3.995 | 6.549 | 4.295 |
| Flat | 8 | 52.039 | 82.993 | 90.087 |
| Shared subtotal | 0 | 1.466 | 2.672 | 2.224 |
| Shared subtotal | 4 | 7.569 | 13.059 | 8.390 |
| Shared subtotal | 8 | 105.249 | 175.621 | 142.556 |

At eight changes the Rust median was about twice as high for the shared subtotal workload. The two graphs also differ in operations and units. No causal effect of graph topology alone can be inferred. On that shared workload Rust process medians ranged from 103.069 to 109.723 ms. All measurements include the local transport. The study describes a single Linux x86-64 run and does not establish a portable speed ranking.

## Reporting a replication

Cite the distribution version using [CITATION.cff](../CITATION.cff). Report the suite manifest digest, the exact command, solver and runtime versions, graph, changed count, all process medians and any failures. Keep new observations separate from the release. This synthetic suite uses no upstream records. The original studies retain their own source notices.
