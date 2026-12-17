# Source register and reuse boundaries

Reviewed on 17 December 2026. Each identifier below opens a publisher record. The [machine register](register.json) maps identifiers to locators. A blank document date means no exact posting date is asserted here. It does not mean that an event lacked a date. A later source may document an earlier announcement.

| Key | Publisher | Document date if used | Evidence locator |
|---|---|---|---|
| [ca06](https://www.canada.ca/en/news/archive/2006/05/budget-2006-tax-cuts-focused-spending-debt-paydown.html) | Finance Canada | 2006-05-02 | Budget release, first GST measure |
| [ca08](https://www.canada.ca/en/news/archive/2007/10/canada-government-delivers-broad-based-tax-relief-individuals-families-businesses.html) | Finance Canada | 2007-10-30 | Economic statement 2007-083, GST reduction |
| [caCheck](https://www.canada.ca/en/news/archive/2007/12/prime-minister-rings-new-year-gst-cut.html) | Prime Minister of Canada | 2007-12-31 | New Year GST announcement, first two reductions |
| [nz10](https://www.beehive.govt.nz/release/fact-sheet-gst-and-compensation) | New Zealand Government | 2010-05-21 | Budget fact sheet, rate change |
| [nzCheck](https://www.taxtechnical.ird.govt.nz/new-legislation/act-articles/taxation-budget-measures-act-2010/gst-rate-increase) | Inland Revenue New Zealand | — | Taxation (Budget Measures) Act 2010 commentary |
| [ec16](https://www.sri.gob.ec/o/sri-portlet-biblioteca-alfresco-internet/descargar/e4efc986-12b9-4fab-9ee4-5e5acc3bd827/25%2BA%2BPARTIR%2BDEL%2B1%2BDE%2BJUNIO%2BRIGE%2BNUEVA%2BTARIFA%2BTEMPORAL%2BDE%2BIVA.pdf#page=1) | Servicio de Rentas Internas | 2016-05-25 | May bulletin, initial temporary national rate |
| [ec17](https://www.sri.gob.ec/o/sri-portlet-biblioteca-alfresco-internet/descargar/a5dcfa07-b025-462c-99d0-f55f62c09e03/Bolet%EF%BF%BDn%2Bde%2BPrensa%2BNo.%2B33.pdf#page=1) | Servicio de Rentas Internas | 2017-05-29 | NAC-COM-17-0033, end of temporary rate and exclusions |
| [ecCheck](https://www.sri.gob.ec/o/sri-portlet-biblioteca-alfresco-internet/descargar/f8adeb21-8b98-4dec-9d06-e91c056f8955/Bolet%EF%BF%BDn%2Bde%2BPrensa%2BNo.%2B41.pdf#page=1) | Servicio de Rentas Internas | 2017-07-04 | Compliance inspections, first paragraph and rate history |
| [ecStart](https://www.sri.gob.ec/o/sri-portlet-biblioteca-alfresco-internet/descargar/d9995fcc-d747-4e0b-a1db-3790774fb5a5/PREGUNTAS%20FRECUENTES%20NUEVA%20TARIFA%20IVA%20Y%20PROCEDIMIENTO%20PARA%20FACTURAS.pdf#page=1) | Servicio de Rentas Internas | — | FAQ on new IVA rate, effective date |
| [za18](https://www.sars.gov.za/wp-content/uploads/Ops/Guides/LAPD-VAT-G14-VAT-FAQs-Increase-in-the-VAT-Rate-from-1-April-2018.pdf#page=3) | South African Revenue Service | — | FAQ 1, budget announcement date and standard rate |
| [zaCheck](https://www.sars.gov.za/wp-content/uploads/Docs/VAT/NON-BDE-Rate-change-letter-final-.pdf#page=1) | South African Revenue Service | — | VAT vendor letter, opening paragraph |
| [de20](https://www.bundesregierung.de/breg-en/service/faq-mehrwertsteuersenkung-1765150) | German Federal Government | 2020-06-29 | VAT questions and answers, duration and both rates |
| [deCheck](https://www.destatis.de/DE/Methoden/WISTA-Wirtschaft-und-Statistik/2021/03/senkung-mehrwertsteuersaetze-corona-pandemie-032021.pdf?__blob=publicationFile#page=2) | Federal Statistical Office of Germany | — | WISTA 3/2021, Figure 1 and Section 2 on the temporary reduction |
| [sg22](https://www.mof.gov.sg/news-resources/newsroom/public-consultation-on-proposed-gst-amendment-bill-2022-pr/) | Ministry of Finance Singapore | 2022-06-13 | Consultation, first amendment and budget date |
| [sgCheck](https://www.iras.gov.sg/taxes/goods-services-tax-%28gst%29/basics-of-gst/current-gst-rates) | Inland Revenue Authority of Singapore | — | Historical GST rates and current rate, updated 13 June 2025 |
| [zaPlan](https://www.sars.gov.za/wp-content/uploads/Guides/Legal-Arc-Pub-Guide-VAT02-Pocket-Guide-on-the-VAT-rate-increase-from-1-May-2025-13-03-2025.pdf#page=1) | South African Revenue Service | — | Archived 2025 pocket guide, rate change section, withdrawn |
| [zaStop](https://www.gov.za/news/media-statements/treasury-reversal-vat-increase-24-apr-2025) | National Treasury of South Africa | 2025-04-24 | Reversal statement, first paragraph |
| [zaHistory](https://www.sars.gov.za/businesses-and-employers/my-business-and-tax/vat-connect-issue-19-june-2025/) | South African Revenue Service | — | VAT Connect 19, June 2025, reversal chronology |
| [zaCourt](https://www.treasury.gov.za/comm_media/press/2025/2025042701%20Media%20Statement%20-%20Court%20Order%20suspending%20VAT%20increase.pdf#page=1) | Ministry of Finance South Africa | 2025-04-27 | Court order statement, first three paragraphs and April date ambiguity |

## Reading the two transcriptions

The [event file](events.csv) records dates and integers in basis points. It generates the executable schedules. Each admission is the selected evidence date. The annex field gives the replacement edition's admission. Each event lists an anchor and one or more checks. The [landmarks](landmarks.csv) record the previous, planned and realized percentages for a separate point calculation. These are two project encodings, not two independent human annotations. The same agency can publish both records.

* **Canada.** Finance releases date the one-point federal reductions. The December 2007 statement supplies the complete 7% → 6% → 5% sequence. No HST or provincial component enters the calculation.
* **New Zealand.** Use the May 21 date shown on the Beehive release. Other budget material may use May 20. Inland Revenue corroborates the change under the 2010 Budget Measures Act.
* **Ecuador.** The May 2016 notice specifies a temporary rate and a maximum duration. Use the separate May 2017 return notice for the second event. Exclude Manabí and Esmeraldas and special treatments. The FAQ and July follow-up provide additional checks.
* **South Africa, 2018.** The FAQ documents the February budget announcement. A vendor letter confirms both rates and the April boundary.
* **Germany.** Use the June 29 notice for the start and end of the same temporary schedule. The final inclusive day is December 31. Destatis confirms both historical classes. Ignore shifts of specific goods between classes.
* **Singapore.** The June consultation explicitly dates the two steps to the February 18 budget announcement. The later IRAS history checks the 7% and 8% intervals and identifies the 9% rate. The consultation itself was not published in February.
* **South Africa, 2025.** The archived guide describes the March 12 plan and has since been withdrawn. The April 24 government publication and the June SARS retrospective anchor the replacement. The April 27 statement mentions April 23. Compare [both anchors](../results/date_sensitivity.csv). Neither the April 27 court order nor later proceedings are treated as an earlier public statement. The proposed second step in 2026 is outside the study.

## Rights and attribution

This package contains project-written code, original test fixtures, bibliographic links, selected dates and numerical parameters, and computed results. No source pages, PDFs, logos, screenshots, prose extracts or copies of official tables are included. No API, credentials, application or external service is needed to run this study. Opening a citation is optional. External sites may change.

The repository MIT notice covers the project authors' contributions. It grants no rights in the underlying government publications. The register marks them as citation-only, including records whose sites may allow some reuse. No agency has endorsed the study. This is a distribution choice, not an opinion on all national rights regimes.

Examples of publisher terms include [Canada](https://www.canada.ca/en/transparency/terms.html), [New Zealand](https://www.beehive.govt.nz/copyright), [Singapore MOF](https://www.mof.gov.sg/terms-of-use/) and [South African Government](https://www.gov.za/terms-and-conditions-use). They have different reproduction conditions. Do not infer a blanket open-content license for any linked record. If adding original material later, examine that specific publication's terms.

The release hashes the local transcriptions. It does not pin or authenticate upstream bytes. For independent source review, read the specified passages, enter the dates and percentages separately, record discrepancies and retain the original release intact. A matching computed certificate cannot detect a shared source error.
