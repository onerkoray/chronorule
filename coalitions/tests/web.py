"""Local-file tests for the Phase 10 lab, including upload, invalidation and downloads."""

import json
import os
import sys
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from check import D, need, verify


def main():
    with sync_playwright() as pw:
        b = pw.chromium.launch(executable_path=os.environ.get("CHROMIUM"))
        p = b.new_page(offline=True, color_scheme="light")
        errors = []
        p.on("pageerror", lambda e: errors.append(str(e)))
        p.on(
            "request",
            lambda r: (
                errors.append(r.url) if r.url.startswith(("http:", "https:")) else None
            ),
        )
        p.on("console", lambda e: errors.append(e.text) if e.type == "error" else None)

        def text(key, expected):
            expect(p.locator("#" + key)).to_have_text(expected)

        def get(key):
            with p.expect_download() as d:
                p.click("#" + key)
            return d.value.path().read_bytes()

        def pair():
            text("check", "Matches archive")
            q, c = get("query"), get("save")
            return q, c, verify(json.loads(q), c)

        url = (D.parent / "public/effects.html").as_uri()
        p.goto(url)
        q, claim, d = pair()
        need(q == (D / "examples/award.query.json").read_bytes(), "query")
        text("net", "0")
        text("previewValue", "1,100")
        p.click("#none")
        text("previewValue", "1,200")
        p.locator("#factors input").nth(1).check()
        text("previewValue", "1,400")
        p.click("#all")
        text("previewValue", "1,200")
        for m, v in enumerate(d["values"]):
            p.locator("#records button").nth(m).click()
            text("previewValue", f"{int(v):,}")
        p.select_option("#source", "atlas")
        p.select_option("#pattern", "offset")
        expect(p.locator("#pair option")).to_have_count(18)
        p.fill("#search", "cri")
        _, _, c = pair()
        need(
            c["decision"] == "CRI" and c["values"] == ["3", "4", "3", "3"], "Costa Rica"
        )
        text("previewValue", "H")
        p.fill("#search", "nonesuch")
        expect(p.locator("#results")).to_be_hidden()
        expect(p.locator("#save")).to_be_disabled()
        p.select_option("#source", "nass")
        p.select_option("#pattern", "interaction")
        expect(p.locator("#pair option")).to_have_count(278)
        p.fill("#search", "arkansas")
        _, _, c = pair()
        need(c["output"] == "residual" and c["unit"] == "kbu", "gap")
        p.click("#theme")
        for w in (320, 390, 620, 710, 711, 901, 1201, 1361, 1440):
            p.set_viewport_size({"width": w, "height": 850})
            need(p.evaluate("document.documentElement.scrollWidth") <= w, f"width {w}")

        def upload(data):
            with p.expect_file_chooser() as fc:
                p.click("#open")
            fc.value.set_files(
                {"name": "local.json", "mimeType": "application/json", "buffer": data}
            )

        upload(q)
        text("check", "Local calculation")
        need(get("save") == claim, "local parity")
        upload(b"[]")
        expect(p.locator("#save")).to_be_disabled()
        expect(p.locator("#results")).to_be_hidden()
        upload(json.dumps(json.loads(q)[:-1] + ["absent"]).encode())
        text("check", "Cannot evaluate · unknown_output")
        p.select_option("#source", "example")
        text("check", "Matches archive")
        p.evaluate("CR_CASES.cases[0][2]='tampered'")
        p.dispatch_event("#pair", "change")
        text("check", "Cannot evaluate · Archived certificate differs")
        expect(p.locator("#save")).to_be_disabled()
        need(not errors, str(errors))
        print(
            "PASS Chromium",
            b.version,
            "16 combinations, 3 independent downloads, local replay, filters, tamper rejection and no remote requests",
        )
        b.close()


if __name__ == "__main__":
    main()
