"""Execute the distributed Wasm in a real browser without a server."""

import base64
import hashlib
import os
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import migrate
from parity import ARGS, D, expected, fixtures, need
from playwright.sync_api import expect, sync_playwright


def lab(page, tmp):
    get = page.locator
    page.goto((D.parent / "public/index.html").as_uri())
    page.get_by_role("link", name="Rules", exact=True).click()
    expect(get("#out")).to_contain_text("4,274,230")
    expect(get("#out")).to_contain_text("-3,849")
    wasm = base64.b64decode(page.evaluate("TYPED_DATA.wasm"), validate=True)
    need(
        hashlib.sha256(wasm).hexdigest() == page.evaluate("TYPED_DATA.sha256"),
        "Wasm drift",
    )
    print("PASS zero-import Wasm", len(wasm), "bytes", hashlib.sha256(wasm).hexdigest())
    for width in (320, 390, 768, 960, 1440):
        page.set_viewport_size({"width": width, "height": 840})
        need(page.evaluate("document.documentElement.scrollWidth<=innerWidth"), width)
    with page.expect_download() as d:
        get("#download").click()
    claim = tmp / "receipt.json"
    d.value.save_as(claim)
    subprocess.run(
        [
            sys.executable,
            D / "reference/check_rule.py",
            D / "examples/crop.rule",
            D / "examples/crop.csv",
            migrate.audit.SAMPLE,
            *ARGS[1:],
            claim,
        ],
        check=True,
        timeout=15,
    )
    get("#check").click()
    get("#claim").set_input_files(claim)
    expect(get("#verdict")).to_contain_text("Verified")
    get("#claim").set_input_files(
        {
            "name": "changed.json",
            "mimeType": "application/json",
            "buffer": claim.read_bytes().replace(b"4270381", b"4270382"),
        }
    )
    expect(get("#verdict")).to_contain_text("Rejected")
    get("#close").click()
    get("#cut").fill("2023-01-12")
    expect(get("#evidence")).to_be_hidden()
    get("#run").click()
    expect(get("#out")).to_contain_text("4,273,632")
    get("#program").fill(get("#program").input_value().replace("area kac", "area wh"))
    get("#run").click()
    expect(get("#problem")).to_contain_text("unit_mismatch")
    expect(get("#evidence")).to_be_hidden()
    get("#case").select_option("cap")
    expect(get("#out")).to_contain_text("1,250")
    expect(get("#trace")).to_contain_text("selected guaranteed")
    get("#case").select_option("energy")
    expect(get("#out")).to_contain_text("-80")
    get("#csvTab").click()
    get("#ledger").fill("bad")
    get("#run").click()
    expect(get("#problem")).to_contain_text("header")
    get("#import").set_input_files(D / "examples/energy.csv")
    expect(get("#ledger")).to_have_value((D / "examples/energy.csv").read_text())
    get("#run").click()
    expect(get("#out")).to_contain_text("1,080")
    get("#case").select_option("credit")
    expect(get("#out")).to_contain_text("1,500")
    print(
        "PASS lab, 5 widths, 4 examples, stale state, unit rejection, file import, export and tamper rejection"
    )
    jobs = list(fixtures())
    outputs = page.evaluate(
        r"""([jobs,query])=>jobs.map(([spec,csv])=>{
    try{return TypedRule.run(spec,csv,...query)}catch(e){return "ERROR "+e.message+"\n"}})""",
        [jobs, ARGS],
    )
    for i, ((s, c), out) in enumerate(zip(jobs, outputs, strict=True)):
        need(expected(s, c) == out.encode(), (i, out[:100]))
    print("PASS browser conformance", len(jobs), "cases")


def panel(page, tmp):
    page.get_by_role("link", name="Study", exact=True).click()
    page.wait_for_url("**/study.html")
    get = page.locator
    expect(get("#format")).to_have_value("2")
    expect(get("#reported")).to_have_text("-5,742")
    expect(get("#replayed")).to_have_text("+598")
    with page.expect_download() as d:
        get("#download").click()
    file = tmp / "series.json"
    d.value.save_as(file)
    need(file.read_bytes() == (D / "examples/series.json").read_bytes(), "Download")
    get("#verify").click()
    get("#claim").set_input_files(file)
    expect(get("#verdict")).to_contain_text("Verified")
    get("#close").click()
    get("#format").select_option("1")
    get("#verify").click()
    get("#claim").set_input_files(file)
    expect(get("#verdict")).to_contain_text("Rejected")
    get("#close").click()
    digest = hashlib.sha256()
    series = migrate.analyze()[1]
    keys = list(series)
    for i in range(0, len(series), 10):
        part = keys[i : i + 10]
        outputs = page.evaluate(
            r"""keys=>keys.map(k=>JSON.stringify(TypedRule.series(k,true))+"\n")""",
            part,
        )
        for k, c in zip(part, outputs, strict=True):
            need(migrate.envelope(k, series[k]) == c.encode(), k)
            need(
                not any(x in c for x in ('"credit"', '"bps"', '"service-credit/1"')), k
            )
            digest.update(c.encode())
    need(digest.hexdigest() == (D / "panel.sha256").read_text().strip(), "Digest drift")
    print(
        "PASS typed browser vs Python, every serialized series, prefix replays, version mismatch",
        digest.hexdigest(),
    )


def main():
    errors = []
    with sync_playwright() as pw, tempfile.TemporaryDirectory() as folder:
        b = pw.chromium.launch(
            executable_path=os.environ.get("CHROMIUM"),
            args=["--disable-dev-shm-usage", "--disable-gpu"],
        )
        print("Chromium", b.version)
        page = b.new_page(offline=True)
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.on(
            "request",
            lambda r: (
                errors.append(r.url[:90])
                if not r.url.startswith(("file:", "blob:", "data:"))
                else None
            ),
        )
        page.on(
            "console", lambda m: errors.append(m.text) if m.type == "error" else None
        )
        lab(page, Path(folder))
        panel(page, Path(folder))
        b.close()
    need(not errors, errors)
    print("PASS no external requests or console errors observed")


if __name__ == "__main__":
    main()
