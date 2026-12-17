# When does an income band change?

**Question.** If we apply each fiscal year's thresholds to a single later snapshot of Atlas GNI per capita, how often do we recover the group recorded for that fiscal year? Can a group stay unchanged even when one component crosses a boundary?

This descriptive study covers 218 World Bank economy codes and five GNI years. It reconstructs historical schedules from one workbook. The cut for every income input is the collection day, 2026-12-16. The WDI response reports last update 2026-11-11. A July 1 admission models the beginning of a fiscal schedule for this exercise. No original release-day WDI vintage, historical ledger or cryptographic institutional signature is assumed. See the [World Bank classification guide](https://datahelpdesk.worldbank.org/knowledgebase/articles/906519-world-bank-country-and-lending-groups).

## Results

| GNI year | Schedule | Same group | Different | Missing GNI | Missing group |
|---|---|---:|---:|---:|---:|
| 2021 | FY23 | 193 | 7 | 17 | 1 |
| 2022 | FY24 | 196 | 4 | 17 | 1 |
| 2023 | FY25 | 193 | 6 | 18 | 1 |
| 2024 | FY26 | 194 | 2 | 20 | 2 |
| 2025 | FY27 | 180 | 2 | 36 | 0 |
| All | | 956 | 21 | 108 | 5 |

Agreement is 956/977 (97.85%) conditional on a recorded classification and an input value. The [full panel](results.csv) retains the excluded rows. The [matrix](summary.json) uses recorded groups as rows and reconstructed groups as columns. Of 21 differences, 17 move to a higher reconstructed group and four to a lower group. Missingness varies by year, especially in 2025. These descriptive frequencies do not estimate a population error rate or a trend. They cannot distinguish later GNI revisions, rounding, source differences and discretionary decisions. Observations repeat within economies.

### Crossed comparisons

Match consecutive calendar years within each code when both GNI values exist. This separate analysis needs no recorded label. Of 872 possible pairs, 781 are available. Let A and B be earlier and later annual schedules and x and y their income inputs. The [pair table](pairs.csv) stores A(x), A(y), B(x) and B(y), in that order. A(y) and B(x) are counterfactual. The checker labels their source `hypothetical.cross`. SQLite computes bands using three integer comparisons and a self-join. The registry independently evaluates both crossed inputs and both observed annual endpoints.

- **741 stable.** All four outcomes are identical.
- **18 offset.** A(x) equals B(y), but changing just one component can produce another band.
- **22 income.** The endpoints differ. A(y) yields the later band while B(x) does not.
- **0 threshold, either or joint.** These alternatives identify only the schedule change, either single change or neither single change as sufficient to reach a different final band.

For example, the CHN observation rises from $13,660 in 2024 to $14,230 in 2025. Under the earlier $13,935 ceiling it would enter the high-income band. The later ceiling is $14,375. Both observed combinations are upper middle. This is a threshold sensitivity result, without causal interpretation. The annual comparisons concern different reference years. The synthetic award case separately demonstrates retroactive revision of the same decision.

## Data and executable definitions

- [Observations](observations.csv) come from rows 7–224 of the historical workbook joined to WDI on code and GNI year. The workbook supplies the roster and recorded groups. Former-economy rows below the active block and API aggregates are excluded. `absent` means no matching code-year (five TWN records), `null` means the API returned no value (103 records). Blanks are never zero. The worksheet row and code identify the original entry.
- [Thresholds](thresholds.csv) list inclusive upper bounds for low, lower-middle and upper-middle income. Higher values are high income. The [package](atlas.crp) uses one more than each bound as a lower floor and half-open years beginning on 1 July of the following calendar year. `count` encodes whole current US dollars per person on input. Output is a category code from 1 to 4 in ascending order (L, LM, UM, H). Differences between those codes have no cardinal interpretation.
- [OECD DAC](oecd.csv) compares the column headings for 2024 and 2025 flows. Both repeat the 2022 GNI thresholds of 1,135, 4,465 and 13,845. This is a check on reuse and reference-year alignment. The OECD is not an independent GNI producer here. We infer no aid eligibility and reproduce no recipient lists.
- [Source register](sources.json) records four original byte digests, URLs and locators. Inputs are compact extracts. The original documents and API payload are excluded. A later download at the same URL can change. A digest mismatch stops extraction. It may be impossible to retrieve identical original bytes later.

From the repository root, run `python registry/reproduce.py` to rebuild and compare the schedules, panel, annual matrix, 45 threshold probes and adjacent pairs offline. Run `python registry/study/analyze.py` for the annual results only. To audit original files when available, place them under the exact keys in the source register and run `python registry/study/extract.py PATH_TO_FILES` with openpyxl 3.1.5 and Poppler pdftotext 25.03.0. The optional `--write` switch for the extraction and annual scripts replaces fixtures and is for curators only. Publish a distinct snapshot when upstream data change.

## Attribution and reuse

World Bank, [World Development Indicators, GNI per capita, Atlas method (current US$), NY.GNP.PCAP.CD](https://data.worldbank.org/indicator/NY.GNP.PCAP.CD), and [World Bank Country and Lending Groups, historical classification by income, DR0095334](https://datahelpdesk.worldbank.org/knowledgebase/articles/906519-world-bank-country-and-lending-groups), accessed 16 December 2026. The series cites national statistical offices and central banks, OECD national accounts files and World Bank staff estimates. Adaptations include selection, joins, recoding, derived schedules and comparisons. See [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) and the [World Bank dataset terms](https://www.worldbank.org/ext/en/legal/terms-conditions/datasets), including their additional dispute resolution terms, metadata exceptions and third-party rights.

OECD, [DAC List of ODA Recipients](https://www.oecd.org/en/topics/sub-issues/oda-eligibility-and-conditions/dac-list-of-oda-recipients.html), 2024 and 2025 flows, page 1 column headings, accessed 16 December 2026. The extracted thresholds refer to World Bank income bands. See [OECD terms, section 3](https://www.oecd.org/en/about/terms-conditions.html). Preserve source attribution and any applicable underlying restrictions. The repository software license covers the original code. Source data retain their own terms. Neither organization has endorsed this reconstruction.

