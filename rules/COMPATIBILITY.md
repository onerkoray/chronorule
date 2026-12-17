# Format compatibility and migration

The distribution version and the producer written inside a record serve different purposes. A newer distribution may include several producers. The reviewer chooses the expected format, trusted inputs and query. The claim cannot select its own verification policy.

| Artifact | Producer | Reader | Status |
|---|---|---|---|
| CR1 receipt, diff, history | 0.1.0-alpha.3 | Original CLI, Replay and Evidence, Python tools under verifier | Unchanged |
| Archived alpha.1 / alpha.2 examples | Original version | [Archive tests](../tests/archive.py) and explicitly versioned Python checks | Retained where supported |
| crop-replay/1 | CR1 plus reported observations | Study with Legacy v1 selected or research/nass/audit.py | Existing bytes retained |
| cr2-preview/1 | 0.4.0-preview.1 | Rule lab, crule, rules/reference/check_rule.py | Experimental |
| crop-replay/2 | CR2 plus reported observations | Study with Typed v2 selected or rules/migrate.py | Default study export |

## Migrating a study

1. Preserve the original claim. Verify it against independently obtained data and the expected series ID. In the Study screen select **Legacy v1** for that file.
2. Rebuild the v2 claim from the trusted observations using **Typed v2**. The selector changes the exported and checked format. The display always uses the typed computation.
3. Check the new claim independently with `python rules/migrate.py --verify SERIES_ID FILE`. For the frozen corpus, `python rules/reproduce.py --native --browser` compares the old and new values across all 251 complete series and checks both digest registers.
4. Keep the two originals and record the series identifier and their separate hashes. Do not substitute a version number inside JSON. There is no generic conversion from credit-labelled CR1 evidence into agricultural observations.

### Agricultural mapping

The legacy numerical representation encoded area as credits and the yield multiplied by 1,000 as basis points. The reported total appeared in the outer record. The new [harvest rule](examples/crop.rule) reads thousand acres, tenths of a bushel per acre and published thousand bushels directly. It emits reconstructed thousand bushels and published minus reconstructed amount. Both versions preserve the printed values. Only the legacy producer uses the old encoding.

The [change rule](examples/revision.rule) evaluates a separate comparison at the later cut. The six source operands are a projection of the two selected editions. Names with suffix 0 identify the earlier edition and suffix 1 the later. This comparison ledger becomes available when the pair is known. Both members have that later knowledge start in this derived ledger. The original chronology is in the per-cut receipts. The two mixed calculations are hypothetical. The change in the remainder reconciles the three effects with the published difference. This is arithmetic attribution under an earlier baseline.

A `crop-replay/2` document contains exactly `format`, `series`, `observations`, `receipts` and `comparisons`. For n observations, receipts has n entries in chronological order and comparisons has n − 1. Each comparison binds the indicated operand versions, dates, source lines, rules and results. The enclosing verifier rebuilds the whole object, including the publisher values and source locators. The full-series export includes later data. Use the single-cut receipt for a disclosure restricted to an earlier cut.

The [migration runner](migrate.py) orders series by crop, year and place. It verifies the earlier digest, compares each selected cut, delta, yield contribution, area contribution and interaction, then compares the canonical v2 stream against the new [per-series register](series.sha256) and [panel digest](panel.sha256). The numbers and original time intervals must survive. The receipt bytes differ by design. Regeneration with `--write` is for controlled fixture preparation only.

## Release review

- Run the existing native, browser and study suites before changing the recorded producer or format. Reject any unexpected drift in the archived corpora.
- Add a format identifier for incompatible field semantics, canonical encoding, rounding or visibility rules. Preserve a reader and sample bytes for withdrawn formats.
- New unit products need independent reference arithmetic, positive examples, dimension errors, boundary probes and a documented conversion factor.
- A stable release also needs the open platform checks and independent review. The Linux evidence in this package is unsigned. The GitHub workflows describe future runs.
