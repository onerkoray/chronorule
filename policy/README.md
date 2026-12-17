# CR12 · When a proposed rate never takes effect

[Interactive study](../public/effects.html#policy) · [Design](PROTOCOL.md) · [Official sources](sources/README.md) · [Comparison panel](results/panel.csv) · [Execution record](../evidence/policy.txt)

**One day, two answers.** The original South African budget announcement projected a 15.5% standard VAT rate for 1 May 2025. A later withdrawal left the rate at 15%. Using the same target day, the model returns 1,550 illustrative units at the March 12 information cut and 1,500 at the April 24 cut. Comparing April 30 with May 1 under the updated schedule instead yields no change. This is a revision to a projection before implementation. Calling it a realized 50 basis point tax cut would misstate the history.

## What is observed

The sample comprises six countries and 19 public records. Twelve implemented class transitions occur on ten country-days. Seven move up and five down. The withdrawn proposal is analyzed separately. Each schedule has a deliberately short observation window. The 13 registry programs under [results](results) represent local windows, not continuous tax histories.

| Country | Boundary dates | Rate path in percent | Scope |
|---|---|---|---|
| Canada | 2006-07-01, 2008-01-01 | 7 → 6 → 5 | Federal GST |
| New Zealand | 2010-10-01 | 12.5 → 15 | GST |
| Ecuador | 2016-06-01, 2017-06-01 | 12 → 14 → 12 | General IVA outside two excluded provinces |
| South Africa | 2018-04-01 | 14 → 15 | Standard VAT |
| Germany | 2020-07-01, 2021-01-01 | 19 → 16 → 19 and 7 → 5 → 7 | Standard and reduced VAT |
| Singapore | 2023-01-01, 2024-01-01 | 7 → 8 → 9 | GST |

The [source register](sources/README.md) distinguishes posting dates, announcement dates and later cross-checks. All monetary examples are dimensionless stress tests. No transaction records, actual bills, incidence or behavioral effects are measured.

### Identification by holding one clock fixed

| South Africa case | Effective day A → B | Information cut A → B | Change at fixed base |
|---|---|---|---:|
| Proposal | Apr 30 → May 1 | Mar 12 → Mar 12 | +50 |
| Retained rate | Apr 30 → May 1 | Apr 24 → Apr 24 | 0 |
| Revision | May 1 → May 1 | Mar 12 → Apr 24 | −50 |
| Prior-day control | Apr 30 → Apr 30 | Mar 12 → Apr 24 | 0 |

All four rows refer to 2025. The two paths through the rectangle agree, since +50 − 50 = 0 + 0. The prior-day control still changes receipt provenance. At a disputed publication boundary, moving the withdrawal to April 23 affects exactly one of four tested cuts for May 1. [Sensitivity table](results/date_sensitivity.csv).

### A stable output can hide a rate change

Each contrast has two certificates. The first uses a fixed net base of 10,000 units. The second raises the base to 12,000 at B. This second scenario is hypothetical. In three of the five implemented cuts, the larger base reverses the sign of the amount change. In one it cancels the rate change exactly. These counts depend on the chosen 20% perturbation.

For Canada in 2008 the four combinations are 600, 720, 500 and 600. The interaction is −20. Averaging both orders assigns +110 to the base and −110 to the rate. Only inspecting the final amount would hide both changes. The independent check for rates a,b and bases x,y uses the exact formulas below on these integral examples.

* Base share = (y − x)(a + b) / 2
* Rate share = (b − a)(x + y) / 2
* Interaction = (y − x)(b − a)

The [rounding panel](results/rounding.csv) contains 2,960 probes. The peak absolute discrepancy of a rounded difference from its exact rational value reaches one unit for the German reduced-rate transitions. For example, a base of 50 gives 3.5 and 2.5 at 7% and 5%. Ties to even give 4 and 2. The rounded change is −2 while the exact change is −1. This is a property of the chosen arithmetic.

### What would fail

Each of 210 boundary queries examines an effective day at a specific cut. There are 65 expected missing-edition errors and 58 missing-rule errors. Queries outside the window cannot silently inherit a rate. The archived [boundary records](results/boundaries.csv) retain the result and response digest.

An additional diagnostic, designed after the main panel, changes schedules in six ways. The [720 trials](results/faults.csv) compare values or explicit error codes. Hash changes alone never count. Each altered schedule yields at least one disagreement and at least one unchanged result. [First witnesses](results/faults.json).

| Deliberate schedule fault | Disagreements | Probes |
|---|---:|---:|
| Apply the new rate one day early | 27 | 210 |
| Apply it one day late | 27 | 210 |
| Delay the first admission by one day | 65 | 210 |
| Keep the withdrawn plan | 4 | 30 |
| Expose the withdrawal at the first cut | 6 | 30 |
| Delay the withdrawal one day | 2 | 30 |

These are targeted schedule mutations, not estimates of defect frequencies or a formal proof of the compiler. The single withdrawal and purposive selection limit external validity. A second human review of the transcriptions would strengthen the evidence.

## Run and audit

Extract the archive first. Open `public/effects.html` and select **Policy · VAT and GST**. The first case is the withdrawal. Choose Canada 2008 and switch the base to see the offset. The page runs the existing Rust Wasm module locally and checks the certificate digest before displaying results. Save a query, claim or the panel without a server.

From the project root, the following commands need Python 3.11+ and only its standard library.

```sh
python policy/run.py
python coalitions/check.py policy/examples/withdrawal-fixed.query.json policy/examples/withdrawal-fixed.claim.json
python coalitions/check.py --stream policy/results/queries.jsonl policy/results/claims.jsonl
```

The first command regenerates expected evidence in memory. The last checks all 32 registered claims. For producer execution use Rust 1.100.1, Node 24 and Python 3.12. Setup may need internet access once.

```sh
cargo fetch --locked --manifest-path coalitions/Cargo.toml
python -m pip install playwright==1.62.0
python -m playwright install chromium
python policy/run.py --all
```

Individual switches are `--native`, `--wasm`, `--javascript` and `--browser`. From CR13, `--all` includes the independent JavaScript worker. The release tests the shipped Wasm. See [source rebuild instructions](../coalitions/README.md). The regular driver cannot overwrite reference files.

[Replay](replay.py) builds 3,212 replies per execution path. These include 32 main comparisons, 210 boundary queries, 2,960 rounding probes, eight date sensitivity queries and two checks of invariance to appending a future edition. [Fault injection](faults.py) adds 720 separate replies. Identical test vectors across runtimes are repeated measurements of the same implementation contract. Python's interpreter is separate from the shared native and Wasm Rust source.

## Machine-readable outputs

* [Queries](results/queries.jsonl) and [claims](results/claims.jsonl) are aligned by row in panel order, fixed then joint. Hashes in the panel include the terminal LF.
* In [panel.csv](results/panel.csv), `on` denotes the effective day and `cut` the information day. `bps` represents hundredths of a percentage point. Grid statistics concern only the fixed-base comparison over the finite range in the protocol. Joint shares use abstract units. The interaction is already divided between the shares.
* [Summary](results/summary.json) provides counts, stream fingerprints and hashes of the local input files. The complete probe streams are generated on demand. Publisher files are not mirrored. Cite the distribution version, study ID CR12, event IDs, scenario and relevant official sources.
