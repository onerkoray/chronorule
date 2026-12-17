# ChronoRule in the korayoner.dev project family

The static [entry page](../public/index.html) opens on the [interactive revision dashboard](../dashboard/README.md). The [Replay page](../public/replay.html) keeps the original ledger, evidence and methods views. Both pages work from an extracted directory. The [Batch page](../public/batch.html) runs the prepared policy. The [Margins page](../public/margins.html) checks interval endpoints and exports independent verification inputs. The [Effects page](../public/effects.html) runs multivariate counterfactuals and checks archived claims locally. Every page is in English and can run from a local file.

The Effects page now loads its [validation panel](../public/effects.html#validation) from a separate local asset on first expansion. It includes recorded timings, portable formulas and a synthetic comparison ZIP. The solver results are archived. No solver runs in the page. Run `python validation/tests/web.py` with Playwright and Chromium to test local exports, all 18 graph and count selections, and five viewport widths.

[Policy replay](../public/effects.html#policy) uses the same Effects controls and certificate viewer. The CR12 data adapter supplies source identifiers and case-specific schedules to the existing Wasm interface. Open an external link explicitly to inspect a government record. The application itself makes no external requests. The [browser test](../policy/tests/web.py) covers both scenarios, all cases, query and certificate exports, the research CSV, filtering and layout.

The [independent replay panel](../public/effects.html) runs a separate JavaScript calculation before approving each result. Its downloadable check binds the canonical query and exact certificate bytes. The optional upload stays local. Source changes invalidate the previous verification. The [browser test](../conformance/tests/web.py) includes a stale-result check and simulated producer disagreement. The standalone [comparison kit](../public/assets/cr13-kit.zip) is downloaded only on request.

The [Lean proofs panel](../public/verify.html#proofs) lets readers inspect archive evidence without network access. The reader now includes 31 base and 15 refinement theorems. Save proof record exports the index for the selected group. The standalone ZIP contains the 31 base proofs. The complete distribution includes both sets. Select a theorem to see the statement, proof, module, source line and reported axioms. Save the theorem index or download the standalone proof kit to recheck the results outside the browser. The [offline test](../proofs/tests/web.py) compares all rendered proofs with the library source and checks both download payloads.

## Source and identity

On 16 December 2026 the CSS bytes at [oss.korayoner.dev](https://oss.korayoner.dev/kit.css) and in [onerkoray/onerkoray](https://github.com/onerkoray/onerkoray/tree/main/site-kit) matched. The shared [stylesheet](../public/kit.css) is vendored unchanged. Its SHA-256 is `7fca25e9f31fc9b73e9e09e6e725d7adfdedb3b98eedc9e1f0b11595a4563e9b`. [Asset digests](../scripts/site-assets.sha256) also cover the site kit license, four local font subsets and both font notices. These are a pinned snapshot. Upstream changes are not fetched automatically.

On 17 December 2026 the live OSS stylesheet also matched the pinned file byte for byte. The central catalogue inspected for this release did not include ChronoRule. The [local renderer](../scripts/site.py) applies the common brand, toolbar and byline conventions to the nine HTML documents. It uses the project’s own clock mark, local navigation, an Open Source directory link, and a short set of related projects. It omits a guessed repository address, canonical URL and absolute social URL. The social card and favicon set are included. No upstream FAMILY entry, deployment, external catalogue edit or central kit check is claimed.

When a public destination and a catalogue identity exist, synchronize the official project entry and links through the upstream site-kit workflow. Retain the offline pages and run the same layout tests. The [MIT notice](../public/kit-LICENSE.txt) covers the upstream stylesheet. Inter and JetBrains Mono retain their [Inter](../public/fonts/OFL-Inter.txt) and [JetBrains Mono](../public/fonts/OFL-JetBrainsMono.txt) notices. No upstream project logo collection is redistributed.

## Interaction and local checks

The project styles use the kit's theme tokens. Inter is used for the interface and JetBrains Mono for data, dates and code. The desktop toolbar is 56 px high. Navigation reflows on narrower screens. The interface follows the system until a theme is chosen. The preference is stored under `theme` where local storage is supported. Browsers can isolate storage between file URLs. Press `/` to focus the first visible input, or Escape to dismiss the project menu. The app runs locally without analytics or automatic requests to external services.

```sh
python scripts/site.py
python sdk/tests/web.py
```

The first command checks shared assets and the rendered regions. After updating the ChronoRule-specific layout source, use `python scripts/site.py --write` to regenerate those regions. Change upstream CSS by replacing the vendored bytes from a reviewed source and updating the pin and asset register together. The second command checks Chromium across ten widths, navigation, the theme, local exports, missing data and every archived batch digest. It requires Playwright and Chromium as described in the [SDK guide](../sdk/README.md).

