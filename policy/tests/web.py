"""Test all policy scenarios through the offline UI and inspect downloaded bytes."""

import json, os, sys
from pathlib import Path
from playwright.sync_api import sync_playwright, expect

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from model import D, ROOT, need, inputs
from check import verify


def main():
    results = D / "results"
    events, _, refs = inputs()
    raw = (results / "claims.jsonl").read_bytes().splitlines(keepends=True)
    qs = (results / "queries.jsonl").read_bytes().splitlines(keepends=True)
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.environ.get("CHROMIUM"))
        p = browser.new_page(offline=True, viewport={"width": 1280, "height": 950})
        p.set_default_timeout(5000)
        problems = []
        p.on(
            "request",
            lambda req: (
                problems.append(req.url)
                if req.url.startswith(("http:", "https:"))
                else None
            ),
        )
        p.on("pageerror", lambda e: problems.append(str(e)))
        p.on(
            "console",
            lambda msg: problems.append(msg.text) if msg.type == "error" else None,
        )

        def download(id):
            with p.expect_download() as result:
                p.click("#" + id)
            return result.value.path().read_bytes()

        def matched():
            expect(p.locator("#check")).to_have_text("Matches archive")

        p.goto((ROOT / "public/effects.html").as_uri() + "#policy")
        matched()
        expect(p.locator("#pair")).to_have_value("ZA25.revision")
        expect(p.locator("#net")).to_have_text("-50")
        need(download("csv12") == (results / "panel.csv").read_bytes(), "CSV export")
        p.click("#evidence12 summary")
        seen = set()
        for i, (q, claim) in enumerate(zip(qs, raw, strict=True)):
            case = json.loads(q)[2]
            mode = ["fixed", "joint"][i % 2]
            p.select_option("#pair", case)
            p.select_option("#mode12", mode)
            matched()
            expect(p.locator("#pair")).to_have_value(case)
            seen.update(
                p.locator("#links12 a").evaluate_all(
                    "a=>a.map(x=>x.getAttribute('href'))"
                )
            )
            answer = json.loads(claim)
            need(json.loads(p.text_content("#raw")) == answer, case)
            if case in ("ZA25.revision", "CA08.implemented"):
                query = download("query")
                got = download("save")
                need(query == q and got == claim, "download mismatch")
                verify(json.loads(query), got)
        need(seen == {s["url"] for s in refs.values()}, "source coverage")
        p.select_option("#pattern", "interaction")
        expect(p.locator("#pair option")).to_have_count(14)
        p.select_option("#pattern", "offset")
        expect(p.locator("#pair")).to_have_value("CA08.implemented")
        matched()
        expect(p.locator("#net")).to_have_text("0")
        p.select_option("#mode12", "fixed")
        matched()
        expect(p.locator("#net")).to_have_text("-100")
        p.fill("#search", "no-such-country")
        expect(p.locator("#policy12")).to_be_hidden()
        expect(p.locator("#save")).to_be_disabled()
        p.fill("#search", "ZA25")
        expect(p.locator("#pair option")).to_have_count(4)
        matched()
        for width in [320, 375, 480, 560, 768, 840, 960, 1024, 1440]:
            p.set_viewport_size({"width": width, "height": 900})
            p.click("#theme")
            need(
                p.evaluate("document.documentElement.scrollWidth<=innerWidth"),
                ("overflow", width),
            )
        p.select_option("#source", "example")
        matched()
        expect(p.locator("#policy12")).to_be_hidden()
        need(not problems, problems)
        print(
            "PASS Chromium",
            browser.version,
            "32 policy replays, 19 references, 9 downloads, 9 widths, no external requests",
        )
        browser.close()


if __name__ == "__main__":
    main()
