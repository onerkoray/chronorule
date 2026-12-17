# Revision dashboard · CR16

Open [the dashboard](../public/index.html) after extracting the full archive. It runs from a local file with no server. Leave the assets and fonts beside the pages. All processing stays on this device. The Open Source directory and publisher links are optional external destinations.

## Try three questions

1. **Can two changes cancel?** Choose Crop estimates, select Offset and open a row. Switch one factor back to A to inspect the mixed calculation. Shares describe the complete A to B change. The selected mix changes the output preview only. Use Inspect effects to examine all subsets and export the original query.
2. **Would a different income threshold matter?** Choose Income bands and search by economy name or code. Select a row, pin it, then select another year and compare. The two sets of effective and knowledge dates are shown separately. See [Margins](../public/margins.html) for distance to a boundary.
3. **What if the tax base also changes?** Choose Tax scenarios, search for Canada and compare fixed and rising bases for the same rate change. Clear an active group by selecting its legend item again. [Effects](../public/effects.html#policy) identifies the official sources and the event assumptions.

## Count definitions

| View | Pairs | Distinct decision IDs | Factor combinations | Time axis |
| --- | ---: | ---: | ---: | --- |
| All research | 2,225 | 452 | 8,377 | Later endpoint year, defined per study |
| Income bands | 781 | 201 | 3,114 | Effective date of the later schedule |
| Crop estimates | 1,444 | 251 | 5,263 | Later publication date |
| Tax scenarios | 32 | 16 | 90 | Effective date of endpoint B |

All research is the union of the first two research studies. It excludes the illustrative tax scenarios. The year chart counts comparison records, including repeated series. It cannot be interpreted as a common economic trend. Within each year, Share divides each segment by the number of pairs in that bar. The chart retains other years and groups for context. The ring retains other outcomes. The top totals, table, CSV and audit all use the final intersection of filters.

- Changed means A and B differ. Offset means A and B match but another combination differs. Constant means every combination matches.
- A row with n factors has 2ⁿ combinations, including the baseline. Interactions counts rows with a nonzero dividend of order two or higher. See the [joint-effects specification](../coalitions/SPEC.md).
- The income study uses a single later WDI vintage. Its band codes are 1 low, 2 lower middle, 3 upper middle and 4 high. The crop output is a reconstruction gap in thousand bushels. Tax outputs are illustrative levy units. The interface never sums incompatible outputs.

## Reproduction and reuse

```sh
python dashboard/build.py
python dashboard/web.py
```

The first command uses Python's standard library to regenerate the index in memory. It checks certificate hashes, queries, endpoints, output and factor counts, classifications and full coverage of both archives. Use `--write` only to refresh the derived index deliberately. No package downloads are needed for this step.

The browser check needs Playwright 1.62.0 and Chromium, or CHROMIUM set to a browser executable. It runs both cohorts, checks the downloaded digests against the original certificate streams, exercises all three links to the effects engine and confirms rejection of an altered result. The audit compares a Wasm calculation to an independent JavaScript reconstruction against the same input and checks the archived SHA-256. A successful replay does not establish the authenticity of a source document.

- [Income study and World Bank attribution](../registry/study/README.md) and [pinned source digests](../registry/study/sources.json). The additional economy labels in [economies.json](economies.json) are a subset of the same WDI response, taken from the country value field for 201 matched codes. Preserve the original attribution and data terms. To check the labels with a local copy of that exact response, run `python dashboard/economies.py PATH_TO_GNI_RESPONSE`. No remote call occurs.
- [USDA NASS replication and attribution](../research/nass/REPLICATION.md) and [policy source register](../policy/sources/README.md).
- [Research pairs](../coalitions/results/panel.csv) and [policy panel](../policy/results/panel.csv). The shipped browser data includes all queries required for independent replay.

## Saved views and exports

Copy view records the filters, sort order, chart scale, selected digest and optional pin. It omits transient factor switches. A local file URL contains a machine path. Share only the fragment when transferring a view between machines with identical releases. The CSV covers every matching row in sort order. Save report exports a JSON record per checked digest. A cancelled run offers no partial report. Filter changes invalidate the previous audit. The selected certificate button exports only verified bytes.

Legacy links ending in `index.html#replay`, `#evidence` and `#methods` route to the [dedicated replay page](../public/replay.html). The rest of the dashboard is independent of that simulator.
