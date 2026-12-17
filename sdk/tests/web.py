"""Shared portfolio shell checks, archived output parity and offline downloads."""

import csv
import hashlib
import json
import os
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[2]
PUBLIC = ROOT / "public"


def require(value, label):
    if not value:
        raise AssertionError(label)


def main():
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.environ.get("CHROMIUM"))
        page = browser.new_page(offline=True, color_scheme="dark")
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.on(
            "request",
            lambda r: (
                errors.append(r.url) if r.url.startswith(("http:", "https:")) else None
            ),
        )
        page.on(
            "console", lambda m: errors.append(m.text) if m.type == "error" else None
        )

        def save(selector):
            with page.expect_download() as d:
                page.click(selector)
            return d.value.path().read_bytes()

        pages = sorted(PUBLIC.glob("*.html"))
        require(len(pages) == 9, "page count")
        for path in pages:
            page.goto(path.as_uri())
            page.evaluate("document.fonts.ready")
            require(
                page.evaluate("getComputedStyle(document.body).backgroundColor")
                == "rgb(11, 13, 16)",
                path.name + " theme",
            )
            require(
                page.locator("header .kd-brand").count() == 1
                and page.locator(".kd-foot .kd-by").count() == 1,
                "identity",
            )
            require(page.locator("header nav a").count() == 9, "navigation")
            require(page.locator("header nav [aria-current]").count() == 1, "current")
            for width in (320, 375, 620, 720, 790, 900, 901, 1050, 1261, 1440):
                page.set_viewport_size({"width": width, "height": 900})
                require(
                    page.evaluate("document.documentElement.scrollWidth") <= width,
                    f"overflow {path.name} {width}",
                )
            require(
                abs(page.locator("header").bounding_box()["height"] - 56) < 1, "top bar"
            )
            page.click("footer summary")
            expect(
                page.get_by_role("link", name="All open-source projects", exact=False)
            ).to_be_visible()
            page.keyboard.press("Escape")
            require(
                not page.locator("footer details").evaluate("e=>e.open"), "footer menu"
            )
        page.click('header a[href="batch.html"]')
        page.wait_for_url("**/batch.html", wait_until="load")
        expect(page.locator("#matches")).to_have_text("982", timeout=15000)
        expect(page.locator("#excluded")).to_have_text("108")
        multi = save("#exportBatch").splitlines(keepends=True)
        with (ROOT / "registry/study/results.csv").open(encoding="ascii") as f:
            hashes = [r["receipt_sha256"] for r in csv.DictReader(f) if r["atlas_usd"]]
        require(
            [hashlib.sha256(r).hexdigest() for r in multi] == hashes, "ordered receipts"
        )
        page.select_option("#show", "different")
        expect(page.locator("#shown")).to_have_text("21 rows")
        page.fill("#search", "GIN")
        got = json.loads(save("#saveOne"))
        require(got["decision"] == "GIN.2021", "individual receipt")
        page.select_option("#show", "missing")
        page.fill("#search", "TWN")
        expect(page.locator("#saveOne")).to_be_disabled()
        page.fill("#search", "")
        page.select_option("#show", "")
        page.select_option("#size", "256")
        page.select_option("#period", "2025")
        expect(page.locator("#matches")).to_have_text("182")
        expect(page.locator("#excluded")).to_have_text("36")
        page.click("#theme")
        page.reload()
        expect(page.locator("html")).to_have_attribute("data-theme", "light")
        page.keyboard.press("/")
        expect(page.locator("#period")).to_be_focused()
        require(not errors, str(errors))
        print(
            "PASS",
            browser.version,
            "nine offline pages, ten widths, persisted theme, 982 ordered receipts, filtering and downloads",
        )
        browser.close()


if __name__ == "__main__":
    main()
