# When a decision changes but its total does not

**Technical note 01 · 16 December 2026 · Synthetic conformance study**

## Question and scope

Can a reviewer distinguish a change in the selected rule and input from a change in the final amount? The unit of analysis is one fixed effective day, one ledger and two knowledge cuts. The outcome is an integer service credit. All examples were constructed for this study. No observations about people, markets or jurisdictions were collected.

## Worked example

The same January 15 service is evaluated with knowledge as of January 15 and March 3. A correction recorded February 10 raises recorded usage from 10,000 to 12,500. The March 3 rule applies from January 1. Its rate rises from 1,000 to 1,200 basis points. The operator observes a change of 500.

| Rule | Earlier usage | Later usage |
|---|---:|---:|
| Earlier rate | 1,000 | 1,250 |
| Later rate | 1,200 | 1,500 |

The historical path visits 1,000, 1,250 and 1,500. It never visits 1,200. At the earlier usage, the rule change contributes 200. At the earlier rate, the usage change contributes 250. The difference between the observed change and the sum of those terms is 50. This is a baseline-dependent interaction. The historical sequence of two increments of 250 gives a different breakdown. Adding the two descriptions would double count the revision.

[Ledger](../examples/retroactive-credit.csv) · [Machine-readable comparison](../examples/diffs/retroactive-credit.json)

## Counterexample to result-only monitoring

The second ledger changes usage from 10,000 to 8,000 and the rate from 10% to 12.5%. The two endpoints both yield 1,000. The later rule at the earlier usage yields 1,250 and the earlier rule at the later usage yields 800. The terms are +250, −200 and −50. Both selected version IDs and both operands changed. Final-value equality cannot imply stable dependencies.

[Ledger](../examples/unchanged-result.csv) · [Machine-readable comparison](../examples/diffs/unchanged-result.json)

## Controls and interpretation

| Fixture | What it controls | Expected behavior |
|---|---|---|
| Rule only | The fact is constant | Entire change assigned to the rule |
| Source only | Equal numerical operands, new source and ID | Provenance change with no numeric terms |
| Partial correction | The revised rule changes a single leap day | Only February 29 changes numerically after March 10 |
| Mixed overflow | The two endpoints fit, one hypothetical product does not | Report valid endpoints, withhold attribution |
| Future extension | A later record closes a previously open interval | Prior authorized view and receipt remain unchanged |

Direct replay evaluates actual ledger cuts. The two mixed cells are algebraic constructs. Rounding can contribute to the interaction. Provenance changes need not change economic meaning. A new version can repeat the same value. The study makes no causal inference, prevalence estimate, claim of institutional legitimacy or claim of algorithmic novelty.

## Validation and limitations

The Rust implementation selects through an external catalog and uses checked fixed-width products and integer quotient/remainder rounding. Python scans pairs of overlapping intervals using calendar ordinals and uses unbounded integer multiplication with an explicit i128 range check and rational rounding. Both use the same specification and test inputs. Implementation diversity can reveal discrepancies but cannot rule out shared specification errors. Both implementations were developed together. External replication remains open.

The frozen corpus is a regression resource assembled during development. It is not a preregistered evaluation. Its fixed expected amounts and failure labels are in [cases.json](../tests/cases.json). Python produced the reference receipt bytes. The [test driver](../tests/conformance.py) compares Rust against the expected labels, bytes, aggregate digest and independent calculation. It also changes explanation terms in opposite directions while leaving the total fixed. This catches checks that only enforce reconciliation.

## Proposed external study

Before testing real cases, publish a sampling protocol, allowed redistribution terms and a frozen labeling rubric. Have independent reviewers distinguish version changes, operand changes, changed outputs and unsupported counterfactuals. Include unchanged controls. Compare final-value monitoring, identifier monitoring and full replay against each target separately. Report the complete confusion matrices and all unclassified cases. Keep related cuts from the same decision together. Do not present tests drawn from a designed challenge set as population frequencies.

The [RFC bibliography](../rfc/README.md#prior-work-and-design-boundaries) places this work alongside bitemporal history, executable legislative specifications and rules engines. The immediate contribution is a small, independently executable test contract. Wider empirical validity remains untested.
