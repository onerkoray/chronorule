"""Exercise the actual file URL, receipt downloads, budget counts and failure state."""

import csv
import json
import os
import sys
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "margins"))
from check import need, verify


def main():
    report = json.loads((ROOT / "sensitivity/results/summary.json").read_text())
    with sync_playwright() as pw:
        b = pw.chromium.launch(executable_path=os.environ.get("CHROMIUM"))
        p = b.new_page(offline=True)
        errors = []
        p.on("pageerror", lambda e: errors.append(str(e)))
        p.on(
            "request",
            lambda req: (
                errors.append(req.url)
                if req.url.startswith(("http:", "https:"))
                else None
            ),
        )
        p.on(
            "console",
            lambda obj: errors.append(obj.text) if obj.type == "error" else None,
        )

        def save(selector):
            with p.expect_download() as d:
                p.click(selector)
            return d.value.path().read_bytes()

        def text(id, value):
            expect(p.locator("#" + id)).to_have_text(str(value))

        def check_pair():
            text("check", "Boundaries checked")
            q = json.loads(save("#query"))
            cert = save("#claim")
            return q, verify(q, cert)

        page = (ROOT / "public/margins.html").as_uri()
        p.goto(page)
        text("coverage", "982 / 1,090")
        text("sensitive", 9)
        text("reconciled", "1 / 21")
        text("share", "0.92%")
        p.click("#above")
        text("outcome", "LM → UM · changed")
        p.fill("#trial", "4495")
        text("outcome", "LM → LM · same")
        p.fill("#trial", "200001")
        text("outcome", "Enter 0–200,000")
        p.click("#reset")
        q, c = check_pair()
        need(q[2] == "FSM.2024" and c["above"]["x"] == "4496", "first observation")
        p.click("#next")
        text("page", "2 / 137")
        p.click("#prev")
        for year, group in [("", report["pooled"]), *report["years"].items()]:
            p.select_option("#year", year)
            for idx, limit in enumerate(group["budgets"]):
                p.locator("#bars button").nth(idx).click()
                text("sensitive", limit["sensitive"])
                text("reconciled", f"{limit['reconciled']} / {group['different']}")
        p.select_option("#year", "")
        p.select_option("#budget", "100")
        p.select_option("#scope", "near")
        data = list(csv.DictReader(save("#savePanel").decode().splitlines()))
        need(
            len(data) == 9
            and all(int(r["distance"]) * 100 <= int(r["atlas_usd"]) for r in data),
            "export",
        )
        p.select_option("#scope", "different")
        text("size", "21 rows")
        p.fill("#code", "pse")
        q, c = check_pair()
        need(q[2] == "PSE.2021" and c["below"]["x"] == "4255", "recorded target")
        p.click("#below")
        text("outcome", "UM → LM · changed")
        p.fill("#code", "ZZZ")
        text("size", "0 rows")
        expect(p.locator("#savePanel")).to_be_disabled()
        p.select_option("#scope", "missing")
        p.fill("#code", "TWN")
        text("size", "5 rows")
        expect(p.locator("#editor")).to_be_hidden()
        p.fill("#code", "")
        p.select_option("#scope", "")
        p.fill("#code", "AFG")
        text("check", "Boundaries checked")
        expect(p.locator("#below")).to_be_disabled()
        p.set_viewport_size({"width": 360, "height": 760})
        p.click("#records tr:nth-child(2) button")
        text("check", "Boundaries checked")
        need(
            p.evaluate("document.documentElement.scrollWidth") == 360, "mobile overflow"
        )
        # Change the data before the page controller runs. No decision may be presented.
        p.add_init_script("""Object.defineProperty(window,'MARGIN_DATA',{
            set(data){data.cut='2026-12-15'; this.modified=data},get(){return this.modified}
        })""")
        p.reload()
        text("status", "Check failed")
        expect(p.locator("#savePanel")).to_be_disabled()
        expect(p.locator("#editor")).to_be_hidden()
        need(not errors, str(errors))
        print(
            "PASS Chromium",
            b.version,
            "30 budget views, 2 independent file pairs, CSV, edits, missingness, mobile and changed archive",
        )
        b.close()


if __name__ == "__main__":
    main()
