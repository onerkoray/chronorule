"""Exercise all witnesses, exported artifacts and viewport states without a server."""

import json
import os
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

D = Path(__file__).resolve().parents[1]
ROOT = D.parent


def require(x, label):
    if not x:
        raise ValueError(label)


def exercise():
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.environ.get("CHROMIUM"))
        page = browser.new_page(offline=True)
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.on(
            "console", lambda m: errors.append(m.text) if m.type == "error" else None
        )
        page.on(
            "request",
            lambda r: errors.append(r.url) if r.url.startswith("http") else None,
        )
        page.goto((ROOT / "public/index.html").as_uri())
        page.get_by_role("link", name="Verify", exact=True).click()
        page.wait_for_url("**/verify.html", wait_until="load")

        def layout():
            for w in (320, 390, 540, 768, 821, 920, 1024, 1100, 1440):
                page.set_viewport_size({"width": w, "height": 845})
                require(
                    page.evaluate("document.documentElement.scrollWidth") <= w,
                    f"overflow at {w}",
                )

        def exported():
            # Space successive saves to stay below Chromium's download burst limit.
            page.wait_for_timeout(200)
            with page.expect_download(timeout=6000) as event:
                page.click("#download")
            return event.value.path().read_bytes()

        examples = json.loads((D / "results/mutations.json").read_bytes())
        layout()
        for r in examples:
            page.click(f'button[data-key="{r["id"]}"]')
            expect(page.locator("#badge")).to_have_text("Digest matched")
            expect(page.locator("#output")).to_contain_text(r["baseline_sha256"])
            require(json.loads(exported()) == r, "wrong witness")
        page.click("#theme")
        page.click('[data-screen="models"]')
        layout()
        for query in sorted((D / "smt").glob("*.smt2")):
            page.select_option("#formula", query.stem)
            require(exported() == query.read_bytes(), "wrong query")
        page.click('[data-screen="timing"]')
        layout()
        for k in ["registry", "typed", "jsonlogic", "events"]:
            page.select_option("#path", k)
            require(page.locator("#bars span").count() == 24, "missing batch")
        require(exported() == (D / "results/timings.csv").read_bytes(), "timing export")
        page.click('[data-screen="mutations"]')
        page.evaluate("VERIFICATION.examples.at(-1).baseline_sha256='0'.repeat(64)")
        page.click("#run")
        expect(page.locator("#badge")).to_have_text("Mismatch")
        require(not errors, str(errors))
        print(
            "PASS Chromium",
            browser.version,
            "offline, all nine witnesses, mismatch, 19 formulas, 96 batches and nine widths",
        )
        browser.close()


if __name__ == "__main__":
    exercise()
