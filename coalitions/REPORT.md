# CR-10 · What can an unchanged endpoint conceal?

A Costa Rica comparison and a corn forecast both end where they started, for different mathematical reasons. The first compares an income measure with moving thresholds. The second reconciles a published total with the input quantities from which it can be reconstructed. We keep their units, samples and interpretations separate.

[Design](PROTOCOL.md) · [Methods](SPEC.md) · [Results by pair](results/panel.csv) · [Summary](results/summary.json) · [Certificates](results/claims.jsonl) · [Source file hashes](results/fingerprints.json)

## Results

| Panel | Series | Pairs | Cells | Constant | Offset | Changed | With interaction |
|---|---:|---:|---:|---:|---:|---:|---:|
| World Bank income bands | 201 | 781 | 3,114 | 741 | 18 | 22 | 18 |
| USDA-NASS state series | 243 | 1,398 | 5,025 | 537 | 861 | 0 | 261 |
| USDA-NASS national series | 8 | 46 | 238 | 4 | 0 | 42 | 17 |

**Constant** means all combinations agree. **Offset** means both endpoints have the same output but at least one intermediate combination differs. **Changed** means the endpoints differ. These three labels partition the rows. **With interaction** is a separate flag for a nonzero subset term of order two or higher. It can overlap another column. Offsetting contributions need not imply an interaction.

The [panel](results/panel.csv) and the claim stream use the same row order. The panel excludes the synthetic award. Each row identifies its series, two dates per endpoint, selected outcome, number of factors and evaluated combinations. The value of `target_sets` is the number of inclusion-minimal ways to obtain the final output. The last column hashes the corresponding LF-terminated certificate. No pair in these panels has multiple inclusion-minimal target sets. This observation does not hold for general programs.

### World Bank · Two annual threshold schedules

The [original panel](../registry/study/README.md) has 872 possible adjacent-year pairs, of which 781 have both incomes. Five of these have the same numerical income in both years. Changing the revision alone produces two cells in those five cases. The other 776 yield four cells each. The 91 unavailable pairs remain outside the comparison.

For **Costa Rica (CRI), 2021 to 2022**, the earlier income is US$12,750 and the later income is US$13,490. The upper-middle ceilings are US$13,205 and US$13,845 respectively.

| Income | FY23 schedule | FY24 schedule |
|---|---|---|
| 2021 | Upper-middle | Upper-middle |
| 2022 | High | Upper-middle |

Only the later income under the earlier thresholds yields the high band. On the chosen scale the four values are 3, 4, 3, 3 in mask order. Their single effects are +1 and 0. The interaction is −1. The order-averaged shares are +½ and −½ of a band step. A comparison of just the observed labels would miss this dependence on the schedule.

All 18 offsets reproduce the earlier [crossed comparisons](../registry/study/pairs.csv). This extends their representation and verification. It does not supply a second source of historical evidence. The effective days are the July 1 starts of the two schedules. Both cuts are 16 December 2026. The index maps L, LM, UM and H to 1, 2, 3 and 4. Different spacing would alter numeric contributions. An annual change is not a correction to the previous year's observation.

### USDA-NASS · A linked accounting calculation

The [complete-series sample](../research/nass/REPLICATION.md) contains 1,695 observations from 251 series and thus 1,444 adjacent comparisons. The fixed CR2 graph rounds the area-yield product to even at half-integers, then subtracts it from the published total. Both nodes run for every combination. Each pair uses the original release days, July 1 of the crop year as its effective day, and a reconstructed ledger of the two selected publications. No institutional rule revision is imputed here.

In **Arkansas corn, 12 August to 10 September 2021**, displayed area rose from 730 to 830 thousand acres. Displayed yield rose from 178.0 to 182.0 bushels per acre. The published total rose from 129,940 to 151,060 thousand bushels. The accounting gap was zero on both dates. For the gap, the area-only, yield-only and publication-only effects were −17,800, −2,920 and +21,120 thousand bushels. The area-by-yield interaction was −400. Splitting it equally gives contributions of −18,000, −3,120 and +21,120. They sum to zero.

All 861 offsets in this study come from state series. This reflects the near-mechanical link between reported totals and displayed components in this sample. It cannot establish that independent information shocks canceled each other. All 42 changed endpoints occur in the national series. National aggregates and state rows overlap and are not independent observations. The accounting gap must not be described as a change in production, a reporting error or manipulation.

## Checks, limits and reuse

The Rust producer emitted 8,377 distinct mask positions across both panels. Repeated numerical outcomes count separately. Every response table was checked with the Python reference, every income combination with the earlier SQL-derived table and every crop cell with exact rational arithmetic from the archived observations. For crops the interaction is checked against the negative of the older product interaction. The two calculations share observations, schedule choices and model assumptions. These checks cannot establish the truth or completeness of the underlying data.

Adapted from World Bank WDI, Atlas GNI per capita (NY.GNP.PCAP.CD) and historical income classifications DR0095334, and from USDA National Agricultural Statistics Service, *Crop Production* and *Crop Production Summary*, using extracts retrieved 16 December 2026. Changes include pairing, synthetic ledgers, mixed evaluations and attributed effects. Retain the [World Bank data terms, source details and CC BY 4.0 notice](../registry/study/README.md#attribution-and-reuse) and [USDA-NASS attribution and source limitations](../research/nass/REPLICATION.md#sources-attribution-and-reuse). Source terms are separate from the MIT software license. No institutional endorsement or peer review is claimed.
