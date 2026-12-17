# CR-AGR-01 replication guide

This guide describes the original crop-replay/1 study. Choose **Legacy v1** in Study for the exact frozen artifact below. The default **Typed v2** carries the agricultural units directly. See the [migration guide](../../rules/COMPATIBILITY.md) and use `python rules/migrate.py --verify SERIES_ID FILE` for v2.

## Offline path

Run from the extracted repository root with Python 3.11+ and SQLite 3.25+. No package install or credentials are needed for the default command. Open [study.html](../../public/study.html) to inspect any complete series.

```sh
python research/nass/reproduce.py
python research/nass/audit.py --verify soybeans.2022.united_states research/nass/results/example.json
```

The first command checks the independent SQL reconstruction, ten regression tests, frozen inputs, deterministic results, per-series digests, full-panel digest and example record. It fails on discrepancies. The second checks an exact exported series against independently supplied context. Save your own series from the Study page and use the command shown under Coverage. Use the matching series identifier from [coverage](results/coverage.csv). The verifier treats the bundled tables as trusted inputs.

## Extended checks

For the native CLI follow the [root build instructions](../../README.md). For Chromium install the [browser test prerequisites](../../browser/README.md). Use `.exe` where appropriate. Each option is independent.

```sh
python research/nass/reproduce.py --native target/release/chronorule --browser
```

To verify original publisher files, install Poppler with `pdftotext` on PATH. The initial download needs network access. Use a cache directory outside the repository. A changed source file stops the comparison. The saved table extract supports continued offline use if a source disappears.

```sh
python research/nass/extract.py ../nass-cache --download
python research/nass/reproduce.py --originals ../nass-cache --native target/release/chronorule --browser
```

The release run used downloaded copies of the 42 source files. The [run log](../../evidence/study.txt) records the comparison of these files with the frozen extracts. A second run can compare a local cache without downloading anything. The optional `--candidate` flag writes an extraction to a new directory for review. To rebuild outputs in a disposable copy, run `python research/nass/study.py --write` and then `python research/nass/audit.py --write`. Never overwrite reference values to make a failed test pass.

## Sources, attribution and reuse

Source — United States Department of Agriculture, National Agricultural Statistics Service (USDA-NASS), *Crop Production*, August through November of 2021, 2022, 2023 and 2024, plus *Crop Production Summary* for 2021–2025 issued in January of the following year. Retrieved 16 December 2026. The [edition register](sources/editions.json) contains the full URLs, dates, byte sizes and SHA-256 digests of both representations of each edition. Cite the specific editions and table names along with ChronoRule when reusing results.

The [agency citation statement](https://www.nass.usda.gov/data-and-statistics/citation-request) permits reproduction of its public-domain material and requests acknowledgment. It describes most material on the site as public domain. This distribution uses factual cells, geographic names, dates and locators from the agency's own tables. It excludes complete reports, logos, photographs and third-party illustrations. No blanket license is asserted over the agency website. No endorsement is implied. The project MIT license applies to original software and documentation. Preserve this data attribution and the [third-party notices](../../public/assets/notices.txt).

The archived [2023 Summary PDF](https://release.nass.usda.gov/reports/cropan24.pdf#page=3) contains a March 11, 2024 update notice covering hops tables. The crops in this study are corn and soybeans. We retain the approval date as an edition label and hash the file retrieved. The archive does not certify original-day byte identity. The two representations are a transcription check from one producer.

## Field definitions

- [cells.jsonl](sources/cells.jsonl) has one array per matched statistical row. Fields in order are document ID, commodity, block, geographical label, one-based TXT line, one-based PDF file page and printed cells. Footnote markers are removed from labels. Number punctuation and unavailable tokens are preserved. The 11,625 tokens include comparator columns and unavailable cells.
- Monthly tables use the titles beginning with Corn for Grain Area Harvested or Soybeans for Beans Area Harvested, followed by Yield and Production. Use the second area column, the final yield column and the final production column. August has six numeric columns. The other months have seven. Annual planted-and-harvested tables use two blocks of six columns. Select the last three area columns from the first block and corresponding yield and production columns from the second. The three reference years end one year before the summary date.
- [Observations](results/observations.csv) includes all 1,889 extracted triples, including incomplete ones. Blank numeric fields mean unavailable. Area is in thousand acres, yield in tenths of a bushel per acre and output in thousand bushels. The browser CSV displays yield in bushels per acre. [Coverage](results/coverage.csv) names missing editions and unavailable rows. An unavailable cell takes precedence over incomplete coverage.
- [Estimates](results/estimates.csv) holds Q, two rounding alternatives, the signed residual Q − P and a band indicator for nearest-even rounding. [Accuracy](results/accuracy.csv) reports errors by method. The band check uses the unrounded inputs and is repeated across methods. [Composition](results/composition.csv) sums numeric component rows, counting omissions separately.
- [Transitions](results/transitions.csv) holds changes between selected cuts. The reconciliation term is the change in P − Q, the opposite sign of the change in the level residual. [Summary](results/summary.csv) and [confusion](results/confusion.csv) include a common horizon through the first annual estimate and nonoverlapping transition stages. Blank rates have a zero denominator. The edition alert always fires. The combined alert fires on any changed field. Same-field matches are controls. They are not estimates of predictive performance.
- [Endpoints](results/endpoints.csv) compares the full window with the window stopping at the first annual estimate. Reversal requires consecutive nonzero changes of opposite sign after dropping zeros. Return to start requires an interim change. Any round trip permits any repeated level with an intervening excursion.

## Representation and verification

One series binds one crop, year and geography. Each version has a January-to-January effective interval. The July 1 query is a year key. Knowledge intervals open on an edition date and close just before the next edition takes effect. Every new edition creates two provenance records even when their numbers repeat. A replay sees only the admitted prefix. All complete cuts are compared with independently shortened prefixes.

The study maps published area A to the internal CR1 basis field and yield Y in tenths to the rate field as 1,000 × Y. The unchanged Rust kernel divides the product by 10,000 with nearest-even rounding. Thus Q equals the rounded value of A × Y / 10. The legacy CR1 labels `bps` and `credit` are internal arithmetic slots. The outer `crop-replay/1` record supplies the agricultural units through its observations. Never interpret the embedded credit label as a financial amount or a policy rule. A raw CR1 receipt alone does not bind the reported production P. Verification of the outer record covers P, source lines, pages, all observations, history and adjacent comparisons. The full series contains later editions and should not be used as an earlier-only disclosure.

The browser and Python independently build ledgers from the observations. Rust computes the canonical receipts. Python uses rational arithmetic and a separate SQLite/Decimal verification path. An additional [SQL script](tests/independent.py) reads the table tokens directly, joins the annual blocks, reconstructs the sample, uses integer tie handling and compares levels, adjacent differences and component sums. All paths share the frozen data. A sorting error shared by all source formats or an incorrect scientific assumption could survive these checks.

Records are compact ASCII JSON with sorted keys and a terminal LF. [Series digests](results/series.sha256) cover individual records. [Panel digest](results/panel.sha256) covers their concatenation in crop, year and geographical label order. The format is unsigned and experimental. The [protocol digest](PROTOCOL.sha256) detects local changes only.

## Related systems

[XTDB](https://docs.xtdb.com/about/time-in-xtdb) supports queries over valid and system time. Here an analyst supplies an edition proxy instead of a database-maintained transaction clock. [OpenFisca](https://openfisca.org/doc/coding-the-legislation/legislation_parameters.html) supports dated parameters for legislation and [period-based computations](https://openfisca.org/doc/coding-the-legislation/35_periods.html). ChronoRule's study fixes a single product and uses the temporal kernel to issue byte-comparable evidence. This is a scope comparison from documentation. Neither external engine was benchmarked. Intraday chronology, general policy expressions, forecasting, issuer signatures and model estimation lie outside this study.
