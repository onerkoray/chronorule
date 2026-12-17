# Testing temporal selection and rule arithmetic

**Research note CR-06 · 16 December 2026.** This is a software replication artifact. It has no external review or certification.

## 1. What the model can establish

For each property P with assumptions A, [formal.py](formal.py) checks A for satisfiability and then asks whether A and the negation of P can both hold. A contradictory premise, a counterexample, an unknown result or solver failure prevents acceptance. [Z3](https://doi.org/10.1007/978-3-540-78800-3_24) 4.15.4 and [cvc5](https://doi.org/10.1007/978-3-030-99524-9_24) 1.3.2 received the same quantifier-free linear integer formulas. Results in [formal.json](results/formal.json) use that solver order. Each .smt2 file contains the counterexample query. The runner separately executes its premise.

- **Eight temporal properties.** Disjoint intervals cannot both select one point. Adjacent intervals cover their union exactly once. Membership is constant inside a partition cell with no interior boundary. Clipping removes all points on or after admission. Selection over three ordered admissions returns the latest available entry when at least one exists. Adding one later admission leaves a prior selection intact. Redacting a future closure preserves membership at every earlier cut. Two disjoint valid-time and knowledge-time rectangles cannot both select a query.
- **Two income properties.** An integer ladder of three inclusive upper bounds agrees with a count of exceeded ceilings. Under fixed ordered ceilings the resulting category is monotone in nonnegative income. The model uses unbounded integer addition for the floors. The actual study thresholds and their successors fit in i128.
- **Nine rounding properties.** For each divisor 1, 10 and 10,000, take any already representable signed 128-bit product x. For y rounded down, the residual x − dy is in [0,d). For nearest modes, twice its magnitude is at most d. At ties the chosen y is even or the error has sign opposite to x, according to mode. Each result stays in range. The model derives truncation from a nonnegative magnitude, which is safe in mathematical integers. Rust uses signed division and a small remainder.

The formulas abstract dates to integer coordinates. They exclude parsing, memory, cryptography, compiler correctness, arbitrary graph execution and the correctness of real-world inputs. A successful query is evidence about the encoded property. The solver runs share an encoding and provide no independently checked proof certificate.

## 2. Exhaustive finite execution

Three one-day effective cells start on 28 February, 29 February and 1 March 2024. Each cell is empty or takes one of two bonus rules. Removing the all-empty edition leaves 26 possibilities. All 26 × 26 ordered pairs of editions are exercised, including unchanged schedules. Edition A is admitted on 28 February and B on 1 March. A separate ledger input changes from 10 to 20 on 29 February.

A direct array lookup checks three decision dates against five knowledge cuts from 27 February to 2 March. Of 10,140 primary queries, 5,616 select a result. The remaining queries reject a pre-admission cut or a gap. Earlier results are compared with a truncated policy and the corresponding visible facts. The direct oracle also checks all 900 reported retroactive slices, including additions and withdrawals. This finite model deliberately excludes nested dependencies. The existing registry suite covers a shared ancestor and an upstream correction separately.

For each divisor d and mode the native compiler evaluates every integer product from −2d through 2d plus the two values ±(2¹²⁷ − 1). Postconditions on the residual avoid a second rounding implementation. The total is 120,159 probes. Signed minimum is covered in the integer model. The finite input generator uses nonnegative operands and subtraction, so that one extreme is absent from its direct probes.

## 3. Counterexample search

The mutation operators alter admission equality, effective end inclusion, clipping, dependency comparison, closure hiding, branch equality, nearest-even parity, negative floor and overflow. The [runner](mutations.py) applies each operator to actual Rust source in isolation. For each mutation it searches a documented deterministic input sequence and stores the first distinguishing input, its one-based index, query, program, expected and observed summaries, and hashes of both raw responses. Rejections use the stripped ASCII error line. Successful responses retain their final LF.

The observed detection count is 9/9 for this specific suite. The examples were chosen to probe known obligations. The first distinguishing example is minimal only within that ordering. No population-wide fault coverage estimate follows. In the future-closure case both builds return one unit. Only the altered receipt discloses 1 March to an observer on 28 February. A result-only oracle would miss this defect. These are injected faults, with no implication that production code contained them.

## 4. Cross-engine experiment

The [protocol](benchmarks/PROTOCOL.md) specifies 982 observed values, 45 boundary probes and 1,562 crossed values. The 2,589 requests contain 2,312 distinct schedule-year and amount pairs. Each of four paths matched every category. The [comparison file](results/comparison.json) binds the ordered workload, output bytes and Wasm modules. The task uses the same World Bank-derived thresholds for every engine. This is a translation check. It supplies no new independent income estimates.

| Path | Timed response | Q1 | Median | Q3 |
|---|---|---:|---:|---:|
| ChronoRule Registry Wasm | Full schedule and nested receipt | 698.93 | 749.95 | 817.30 |
| ChronoRule CR2 Wasm | Preselected rule source and typed receipt | 113.73 | 124.73 | 146.76 |
| [JsonLogic 2.0.5](https://www.npmjs.com/package/json-logic-js/v/2.0.5) | Integer category | 1.43 | 1.58 | 1.70 |
| [json-rules-engine 7.3.1](https://www.npmjs.com/package/json-rules-engine/v/7.3.1) | One matching event | 47.27 | 54.80 | 64.55 |

Units are microseconds per request within a batch. Quartiles summarize 24 batch means per path. Each block includes 128 requests per path. Every permutation occurs once. The run includes 12,288 timed requests. None were discarded. See [raw observations](results/timings.csv), [host and input digests](results/host.json) and [position medians](results/statistics.json).

The full registry path parsed the complete five-edition history on every request and generated a nested receipt. The typed path also parsed its selected program on each request. JsonLogic received an existing expression object. The event engine reused already-constructed rules. These measurements include different forms of work and runtime overhead. They do not isolate the cost of the temporal algorithm. Selection-only performance would require the same precompiled representation and equivalent outputs. The repeated warm batches share one process and are unsuitable for population-level uncertainty or a general speed claim.

A useful next experiment is to reuse a parsed immutable schedule while keeping receipt bytes fixed. Run matched cold and warm workloads over multiple independent processes and multiple policy sizes before deciding whether a cache is warranted.

