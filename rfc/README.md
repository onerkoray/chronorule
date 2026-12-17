# ChronoRule

**Replay a decision. Explain its revision. Verify the calculation offline.**

RFC 0001 · Design candidate · 2026-12-16 · English

## Decision

Investigate a narrow protocol for reproducible decision replay. Keep temporal lookup in an adapter to asof-contract. Use a small synthetic corpus to define the boundaries of a proposed Rust evaluator. No public release, package reservation, security badge or institutional endorsement is implied.

This package contains a design, two hand-calculated examples and a Python reference calculation for the examples. It does not contain a production evaluator. Run `python check.py` from this directory with Python 3.10 or later. Only the standard library is used. Read [the specification](SPEC.md) and [the milestone plan](PLAN.md) before extending the examples.

## What should a reviewer see?

Suppose an account earns a service credit on January 15. The recorded usage is corrected on February 10. A rate revision recorded on March 3 applies from January 1. Amounts use fictitious credit units. Each rate is measured in basis points. Neither example models a real legal or financial obligation.

| Information available | Basis | Rate | Credit |
|---|---:|---:|---:|
| January 15 | 10,000 | 10% | 1,000 |
| February 10 | 12,500 | 10% | 1,250 |
| March 3 | 12,500 | 12% | 1,500 |

The historical sequence adds 250, then 250. A different question asks how the two revisions combine. Holding the old basis fixed yields a rate effect of 200. Holding the old rate fixed yields a basis effect of 250. Their interaction adds 50. Both descriptions reconcile to 500. They answer different questions. Combining both descriptions would count the same revision twice.

In the second example, 10,000 at 10% and 8,000 at 12.5% both give 1,000. A result-only diff misses every input and rule change in this pair. Both examples are synthetic. They establish useful test cases, not empirical performance.

## Research question

For a fixed rule language, how often does a result-only comparison miss a change in selected dependencies? Compare three detectors on published, labelled edits: result comparison, selected-version comparison and independent replay. Report precision and recall separately for dependency changes, semantic changes and output changes. Include cases where only the source label changes, unrelated revisions, missing values, cancellation and rounding. A changed source identifier does not establish a semantic change. Freeze the corpus and protocol before collecting comparative results. Publish all failures.

## Prior work and design boundaries

- [asof-contract 0.4.0](https://docs.rs/asof-contract/0.4.0/asof_contract/) and its [timeline module](https://docs.rs/asof-contract/latest/asof_contract/timeline/index.html) cover temporal rule lookup and explanations. Test adapter equivalence before reuse.
- [Bitemporal History](https://martinfowler.com/articles/bitemporal-history.html) illustrates how effective and record time diverge.
- [Catala](https://book.catala-lang.org/) addresses executable legislative specifications. [ZEN](https://docs.rs/zen-engine/latest/zen_engine/) provides a Rust business rules engine. A new general-purpose language would need a separate justification.
- [OpenSSF passing criteria](https://www.bestpractices.dev/en/criteria/0) guide the evidence plan.

No third-party datasets, code, policies or legal texts are bundled. The project name is provisional. Confirm registry availability and review code, documentation and data licenses separately before publication.
