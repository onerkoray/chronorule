# CR-AGR-01 · Historical replay of agricultural estimates

Design v1, 2026-12-16. Internal analysis plan fixed after checking availability, sample headers, rows and edition notes, before extracting the panel and computing pooled outcomes. The digest is a local change detector. No public registration, external timestamp or independent human adjudication is claimed.

## Questions

1. When the reported production total stays unchanged between successive editions, how often do displayed harvested area or yield change? How many series return to the same output after a temporary change?
2. Can a bitemporal fixed-point product recover published totals and their revisions? When does direct multiplication disagree with summing the constituent published outputs?
3. Can different implementations replay the same information without using later values? Can we detect changed claims, including those that preserve the total?

## Selection

Use the USDA National Agricultural Statistics Service Crop Production August, September, October and November editions in 2021–2024 and January annual summaries from 2022 through 2026. Select corn for grain and soybeans for beans. Each monthly edition contributes only its current-year forecast, excluding prior-month and prior-year comparator columns. Each summary contributes every 2021–2024 year appearing in its three-year tables. Later monthly comparator columns and out-of-scope summaries are excluded by design. Preserve every table row, including pools, missing cells and national aggregates. Stop on schema ambiguity. Match both official text and PDF formats. Archive the statistical rows, edition URLs and digests. Record mismatches explicitly before resolving them.

Index each series by commodity, crop year and geographical label. Assign the crop year the interval [January 1, next January 1) for indexing only. Use July 1 as the fixed lookup key in that interval. Use the printed issue day for monthly knowledge time and printed approval day for annual summaries. Treat these as edition-date proxies. Neither the physical growing season nor real-time availability can be inferred. Archive files can be replaced. Later annual columns are retrospective observations. Never call an annual value final.

Primary panel: every individually named state with all three fields observed at every scheduled edition for that crop and year. Secondary panel: United States, reported separately. Other States is an evolving pool, used only for component accounting. Exclude incomplete series in full from paired analysis and retain a coverage register. Use all adjacent pairs, label forecast to forecast, forecast to annual and annual to annual separately. Report a common window ending at the first annual summary for sensitivity to unequal follow-up. Count whole series once for endpoint analyses. Do not infer population frequencies, independence across pairs or causal effects.

## Endpoints and baselines

Reference labels are changes in the published triple of area A (thousand acres), yield Y (tenths of a bushel per acre) and production P (thousand bushels). Derive three binary targets directly from the original table cells: changed operands, changed published total, either. Compare a new-edition alert, published-total-only alert, operand-only alert, rounded-product alert and combined raw-field alert. Report TP, FP, FN, TN and undefined rates as null. Shared-field alerts are descriptive controls. Perfect agreement by construction is not predictive performance. Report reversals, numeric changes hidden by stable endpoints and the three distinct transition stages. No fitted model or significance test.

Compute Q = nearest-even(A × Y / 10). Compare to half-up, truncation and the published value. Record each residual Q − P, absolute error, signed mean and exact match count. A sensitivity band allows ±0.05 bushels/acre for yield and ±0.5 thousand bushels for production, holding displayed area fixed. Equivalently |2 A Y − 20 P| ≤ A + 10. This is a compatibility check only. Report direct national reconstruction against the sum of published components including the pool where present, preserving any unavailable components. Do not double count a national total.

Decompose the reconstructed change using old values as baseline, evaluating both mixed cells under nearest-even rounding. Yield effect plus area effect plus interaction plus change in (P − Q) must exactly reconcile the published difference. Neither yield nor area is a policy rule. Label all hypothetical quantities and the residual. Distinguish edition changes from actual numerical changes.

## Acceptance

Require identical selected versions and reconstructed integers across native Rust, browser Wasm and independent Python on every complete series and cut. Verify canonical histories and comparisons against independent Python checkers. Compare every prefix with the full ledger at the same cut. Require a changed artifact to fail. Compare source rows across formats, assert coverage, expose all exclusions and rerun offline from the distributed tables. Any numerical disagreement with USDA stays in the results. Any disagreement between implementations blocks acceptance. Record limitations, dependencies, software versions, checksums and deviations. This is a same-team computational replication of published table relationships. Independent external reproduction remains an open milestone.
