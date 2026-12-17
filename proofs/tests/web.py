"""Inspect the offline theorem viewer against the published sources."""

import json
import os
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

D = Path(__file__).resolve().parents[1]
P = D.parent / "public"
index = (D / "results/theorems.json").read_bytes()
refine = (D / "results/refinement.json").read_bytes()
new = json.loads(refine)["theorems"]
rows = json.loads(index)["theorems"] | new


def need(ok, label):
    if not ok:
        raise ValueError(label)


with sync_playwright() as pw:
    browser = pw.chromium.launch(executable_path=os.environ.get("CHROMIUM"))
    page = browser.new_page(offline=True)
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on(
        "request", lambda r: errors.append(r.url) if r.url.startswith("http") else None
    )
    page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
    page.goto((P / "verify.html").as_uri() + "#proofs")
    expect(page.locator("#proofs")).to_be_visible()
    expect(page.locator("#run")).to_be_hidden()
    expect(page.locator("#theorem14 option")).to_have_count(len(rows))
    page.click("#proof14 summary")
    page.click("#limits14 summary")
    expect(page.locator("#matches14")).to_contain_text("4,286")
    expect(page.locator("#matches14")).to_contain_text("28,535")
    with page.expect_download(timeout=6000) as save:
        page.click("#download")
    need(save.value.path().read_bytes() == refine, "refinement download")
    for key, t in rows.items():
        page.select_option("#theorem14", key)
        need(page.locator("#statement14").text_content() == t["statement"], key)
        expect(page.locator("#axioms14")).to_have_text(", ".join(t["axioms"]))
        need(len(page.locator("#meaning14").inner_text()) > 24, key)
        proof = page.locator("#body14").text_content()
        lines = (
            (
                D
                / ("Refinement" if key in new else "ChronoRule")
                / (t["module"] + ".lean")
            )
            .read_text(encoding="utf-8")
            .splitlines()
        )
        start = t["line"] - 1
        end = start + 1
        while end < len(lines) and (not lines[end] or lines[end].startswith(" ")):
            end += 1
        need(
            proof.strip() == "\n".join(lines[start:end]).strip()
            and proof.startswith(t["statement"] + " :="),
            key,
        )
    page.select_option("#theorem14", "reconstruct_any")
    for w in (320, 390, 540, 768, 821, 900, 901, 1024, 1440):
        page.set_viewport_size({"width": w, "height": 900})
        need(page.evaluate("document.documentElement.scrollWidth") <= w, w)
    page.click("#theme")
    for selector, data in [
        ("#kit14", (P / "assets/cr14-proofs.zip").read_bytes()),
        ("#download", index),
    ]:
        with page.expect_download(timeout=6000) as event:
            page.click(selector)
        need(event.value.path().read_bytes() == data, selector)
    for mode in ("models", "mutations", "timing", "proofs"):
        page.click(f'[data-screen="{mode}"]')
        expect(page.locator("#" + mode)).to_be_visible()
    expect(page.locator("#download")).to_have_text("Save proof record")
    need(not errors, errors)
    print(
        "PASS Chromium",
        browser.version,
        "46 proof texts, nine widths, offline navigation and three exact downloads",
    )
    browser.close()
