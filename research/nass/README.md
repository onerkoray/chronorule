# When a revision changes direction

**ChronoRule technical note 02 · CR-AGR-01 · 16 December 2026**

[Explore the data](../../public/study.html) · [Analysis plan](PROTOCOL.md) · [Methods and replication](REPLICATION.md) · [Source register](sources/editions.json) · [Run log](../../evidence/study.txt)

## Abstract

Can an analyst reconstruct a revision by multiplying the inputs displayed in two editions of the same statistical report? We compared 21 USDA National Agricultural Statistics Service (USDA-NASS) editions covering corn for grain and soybeans for beans in crop years 2021–2024. At the published precision, multiplying harvested area by displayed yield reproduced 1,641 of 1,641 complete-panel state estimates and zero of 54 national estimates. In one national comparison the reconstructed and published changes had opposite signs. The sum of available published components matched each national value. Every direct discrepancy was compatible with the specified precision band. A faithfully reproduced formula can therefore give a misleading direction for a change in an aggregate. Store the published total, displayed inputs, edition and aggregation level separately.

## Design and coverage

We matched the source text and PDF tables cell by cell, retained missing markers and extracted 1,889 crop-year, place and edition observations. Of 320 candidate series, 243 complete state series form the primary panel, including 127 corn and 116 soybean series. Eight national series form a separate diagnostic panel. The [coverage register](results/coverage.csv) identifies 37 series with incomplete schedules, 28 with unavailable cells and four changing pools called Other States. A pooled row can contribute to an aggregate without entering the paired state analysis.

Each series begins with four August–November forecasts and continues through the first annual estimate and the available reprints in up to two later annual summaries. A reference year has six or seven observations. A comparison is between adjacent **selected** editions. Publication and approval dates stand in for admission to the analytical ledger. The schedule excludes intermediate releases and later monthly comparator columns. It cannot identify the precise day the agency first knew a correction.

## Results

### Reconstructing published levels

Units of error are thousand bushels. The signed error is reconstructed minus published. MAE denotes mean absolute error.

| Panel | Observations | Exact | Mean error | MAE | Maximum absolute error |
|---|---:|---:|---:|---:|---:|
| Complete states | 1,641 | 1,641 | 0 | 0 | 0 |
| National corn | 27 | 0 | −487.52 | 2,283.00 | 4,195 |
| National soybeans | 27 | 0 | +280.48 | 2,415.81 | 4,310 |
| National combined | 54 | 0 | −103.52 | 2,349.41 | 4,310 |

Nearest-even, half-up and truncation gave the same exact-match counts. Changing only the final rounding convention did not resolve the national differences. Holding displayed harvested area fixed, allowing half a last printed digit for yield and production covered all direct-product discrepancies. This establishes numerical compatibility. It cannot recover the agency's internal estimates or prove how the discrepancies arose.

The sum of available component production equalled the printed national total for all 54 comparisons. In 43 tables every component was numeric. In the other 11, seven rows per table were unavailable. We omitted those cells from the available sum and preserved their missing status. Equality of the available sum does not establish that unavailable values are zero. See [component accounting](results/composition.csv) and [rounding sensitivity](results/accuracy.csv).

### Reconstructing changes

| Adjacent editions | State pairs | State output changed | National pairs | National output changed |
|---|---:|---:|---:|---:|
| Forecast to forecast | 729 | 548 | 24 | 24 |
| Forecast to first annual | 243 | 227 | 8 | 8 |
| Annual to later annual | 426 | 86 | 14 | 10 |
| All | 1,398 | 861 | 46 | 42 |

The displayed-product change matched all 1,398 state revisions, including unchanged pairs. It matched only 4 of 46 national changes. All four matches occurred in unchanged pairs. An edition-only alarm would also have flagged 537 numerically identical state pairs. No adjacent state pair in this selected panel had changed displayed inputs and an unchanged total. The synthetic cancellation example in the workbench is a possibility, with no such adjacent observation here.

With a common window ending at the first annual estimate, 775 of 972 state transitions changed output. All 32 national transitions changed output in that window. The retrospective sign reversal lies outside that shorter observation window. These are descriptive counts over related releases. The tables do not provide independent random draws.

[All transitions](results/transitions.csv) · [By crop and stage](results/summary.csv) · [All alert matrices](results/confusion.csv)

### Three cases to inspect

**1. Opposite directions.** For 2022 US soybeans, the [January 2023 summary](https://release.nass.usda.gov/reports/cropan23.pdf#page=50) and [January 2024 summary](https://release.nass.usda.gov/reports/cropan24.pdf#page=50) give the following values on pages 50–51.

| Measure | January 2023 | January 2024 | Change |
|---|---:|---:|---:|
| Harvested area, thousand acres | 86,336 | 86,174 | −162 |
| Yield, bushels per acre | 49.5 | 49.6 | +0.1 |
| Published production, thousand bushels | 4,276,123 | 4,270,381 | −5,742 |
| Rounded product, thousand bushels | 4,273,632 | 4,274,230 | +598 |
| Published minus product | +2,491 | −3,849 | −6,340 |

Relative to the earlier edition, the yield effect is +8,634, the area effect is −8,019 and the interaction is −17. The three terms sum to +598. Including the −6,340 change in the remainder recovers the published −5,742. The two mixed cells are hypothetical. These terms allocate arithmetic differences without identifying causal mechanisms.

**2. Same inputs.** In [August 2024](https://release.nass.usda.gov/reports/crop0824.pdf#page=23) and [September 2024](https://release.nass.usda.gov/reports/crop0924.pdf#page=11), national soybean estimates displayed the same 86,271 thousand acres and 53.2 bushels per acre. The published total fell by 3,301 thousand bushels. An alert based solely on displayed inputs missed the change.

**3. A return to the starting value.** New York soybean production for 2024 went from 18,615 to 19,345, then 20,075, then 20,075 and finally back to 18,615 thousand bushels, where it remained. Two of 243 state series ended at their initial value after moving away from it. A broader definition that allows any repeated level separated by a different level identified 39 series. Through the first annual estimate alone these counts were four and 37. The apparent frequency depends on the chosen endpoints. [Endpoint definitions and series](results/endpoints.csv)

## Interpretation and limits

This study reproduces published numerical relationships, with a second implementation checking the extraction logic. It does not reproduce the original field surveys or predict future revisions. It tests one national producer and two crops. Text and PDF are two representations from that producer. The implementation paths share a protocol and source data. Native Rust and WebAssembly share the same Rust code. Independent researchers have yet to replicate the work. The selected cases above illustrate results after analysis. Their selection was exploratory.

The plan was hashed locally before pooling outcomes. It has no public timestamp. The runtime was restarted during development. The restored plan, normalized source tokens, edition manifest and full series digest matched the values recorded before the restart. The public evidence consists of the rerunnable package and checksums. The article has not undergone peer review.
