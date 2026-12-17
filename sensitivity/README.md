# CR-09 · How close was the next income band?

An exact replay and a historically accurate classification are different claims. The original [World Bank reconstruction](../registry/study/README.md) reproduced the recorded group for 956 of 977 comparable economy-years. Here we hold each year's schedule fixed and ask two questions. How far is the nearest band? When a published label differs, how far is that specific band?

[Interactive lab](../public/margins.html) · [Protocol](PROTOCOL.md) · [Full panel](results/panel.csv) · [Statistics](results/summary.json) · [Input identities](results/fingerprints.json)

## Main observation

Nine of 982 observed economy-years (0.92%) could change band with a change in either direction of at most 1% of the observed income. Those nine records represent nine different economy codes. Only one of the 21 discrepancies could reach the recorded band within the same limit. This panel uses one later WDI snapshot. A distance is a hypothetical edit, not evidence that someone made it.

| Allowed edit | Can cross / 982 | Share | Distinct codes | Can reach recorded / 21 | Balanced panel / 910 | All 1,090 cells, range |
|---:|---:|---:|---:|---:|---:|---:|
| 0.5% | 4 | 0.41% | 4 | 1 | 4 | 0.37–10.28% |
| 1% | 9 | 0.92% | 9 | 1 | 9 | 0.83–10.73% |
| 2% | 19 | 1.93% | 16 | 4 | 19 | 1.74–11.65% |
| 5% | 62 | 6.31% | 38 | 13 | 62 | 5.69–15.60% |
| 10% | 132 | 13.44% | 53 | 19 | 131 | 12.11–22.02% |

The balanced panel retains 182 codes observed every year. Its 1% result is 9/910 (0.99%). The last column divides by all 1,090 cells and allows any of the 108 unobserved incomes to be sensitive. Under the conservative upper bound, the apparent rarity among observed incomes need not hold over the entire panel. These bounds describe missingness, not statistical uncertainty. Repeated codes receive one observation per available year. There is no population weighting.

| GNI year | Observed | Missing income | Sensitive at 1% | Sensitive at 5% | Historical differences | Reach recorded at 5% |
|---|---:|---:|---:|---:|---:|---:|
| 2021 | 201 | 17 | 1 | 16 | 7 | 5 |
| 2022 | 201 | 17 | 3 | 13 | 4 | 3 |
| 2023 | 200 | 18 | 0 | 9 | 6 | 4 |
| 2024 | 198 | 20 | 3 | 9 | 2 | 0 |
| 2025 | 182 | 36 | 2 | 15 | 2 | 1 |

Five observed incomes lack a historical group. They contribute to threshold sensitivity. They do not enter the 977 comparable cases. Missing income is retained without a computed band. Annual coverage changes, so the annual counts cannot establish a trend.

## Worked decisions

* **FSM, 2024.** The observed value is 4,490. The lower-middle band ends at 4,495. The nearest crossing is **+6**, including the extra dollar required to enter the next band. A five-dollar increase would leave the outcome unchanged. The recorded label and the baseline replay agree.
* **PSE, 2021.** The observed value is 4,270 in the upper-middle band. The recorded band is lower-middle. A change of **−15** lands on the upper endpoint of that band. It is the only historical discrepancy within 1%.
* **LBN, 2021.** The recorded band is lower-middle. Reaching it from 4,770 requires **−515** (10.80%). The discrepancy is outside every tested budget. Its cause remains undetermined.

The calculations use integer US dollars as supplied. No claim is made that an actual release would report a one-dollar increment or that an input revision is equally likely in both directions. Whole-dollar model resolution may be finer than source reporting precision.

## Evidence and implementation

Each observation uses the original effective day and the 2026-12-16 knowledge cut. Five separate CR2 rules are extracted from the selected registry schedule. The producer analyzes the nested income rule. Every margin binds its CR2 receipt, and the independent audit additionally verifies its enclosing registry record against the archived digest. This particular registry has a single active node. General propagation across multiple linked nodes is outside this study.

The [Rust algorithm](../margins/README.md) derives a stable interval. A separate Python implementation verifies the interior and the two neighboring values. [SQLite](reference.sql) derives closed bands directly from the threshold table and cross-checks all 1,090 cells. A further 3,493 Python registry calls test the interval endpoints, available adjacent witnesses and 21 projected historical targets. Coincident probes may repeat. These implementations share the same extracted source data. Agreement cannot independently validate the original source or recreate an unavailable vintage.

In [panel.csv](results/panel.csv), `stable_low` and `stable_high` are inclusive within [0, 200000]. `down` and `up` are nonnegative distances to a different band, blank where the domain ends. `distance` takes the minimum available distance. `edit` is the signed change into the recorded band, zero on agreement and blank when unavailable. `certificate_sha256` covers the complete LF-terminated JSON line. Ordered [queries](results/queries.jsonl) and [claims](results/certificates.jsonl) skip only the income-missing rows. They contain no signatures. Establish trust in the input files separately.

## Reproduce

From the repository root with Python 3.11+ and the standard library, run either the standalone certificate check or the full study audit. The second command reconstructs the trusted queries from the archived observations, checks the SQL results and compares every published artifact including the browser payload.

```sh
python margins/check.py --stream sensitivity/results/queries.jsonl sensitivity/results/certificates.jsonl
python sensitivity/reproduce.py
```

For a fresh Rust reconstruction, prepare the pinned compiler and dependencies once. The native run also checks the finite enumeration suite. The optional browser test uses Playwright 1.62.0 and Chromium. To use an existing local browser, set `CHROMIUM` to its executable path.

```sh
cargo fetch --manifest-path margins/Cargo.toml --locked
python sensitivity/reproduce.py --native
python -m pip install playwright==1.62.0
python -m playwright install chromium
python sensitivity/tests/web.py
```

The `--native --freeze` combination replaces generated study files and is reserved for an intentional new archive. Review and update the two pinned browser fingerprints for a changed dataset. Archive fingerprints are useful for detecting drift. They do not authenticate the distributor.

## Attribution

Adapted from World Bank, World Development Indicators, GNI per capita, Atlas method (current US$), NY.GNP.PCAP.CD, and historical income classifications DR0095334, accessed 16 December 2026. The Phase 9 adaptations include hypothetical perturbations, computed margins, summary counts, a balanced panel and browser views. Keep the [original source register](../registry/study/sources.json) and [terms and attribution](../registry/study/README.md#attribution-and-reuse) with these extracts. [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) and [additional dataset terms](https://www.worldbank.org/ext/en/legal/terms-conditions/datasets) apply as described there. No institutional endorsement is implied.

