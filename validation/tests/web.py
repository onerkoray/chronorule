"""Local-only browser smoke tests, including the files returned to researchers."""

import os, sys, json
from pathlib import Path
from playwright.sync_api import sync_playwright, expect

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from theory import D, ROOT, need
from publish import kit

with sync_playwright() as pw:
    browser = pw.chromium.launch(executable_path=os.environ.get("CHROMIUM"))
    page = browser.new_page(offline=True)
    errors = []
    page.on(
        "request",
        lambda r: (
            errors.append(r.url) if r.url.startswith(("https:", "http:")) else None
        ),
    )
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("console", lambda e: errors.append(e.text) if e.type == "error" else None)

    def download(key):
        with page.expect_download() as event:
            page.click("#" + key)
        return event.value.path().read_bytes()

    url = (ROOT / "public/effects.html").as_uri()
    page.goto(url)
    need(not page.evaluate("!!globalThis.CR11"), "bundle loaded before opening")
    page.locator("#validation summary").press("Enter")
    expect(page.locator("#studyBody")).to_be_visible()
    formal = json.loads((D / "results/formal.json").read_bytes())
    seen = []
    for p in formal["radii"]:
        page.select_option("#count11", str(p["n"]))
        expect(page.locator("#bound11")).to_have_text(p["bound"])
        seen += page.locator("#claim11 option").evaluate_all(
            "opts=>opts.map(o=>o.value)"
        )
        for graph in ("flat", "diamond"):
            page.select_option("#graph11", graph)
            expect(page.locator("#plot11 article")).to_have_count(3)
            need("NaN" not in page.inner_text("#plot11"), "plot")
    need(sorted(seen) == sorted(c["id"] for c in formal["claims"]), "solver coverage")
    for name in ("one_beyond-8", "order_average-8"):
        page.select_option("#claim11", name)
        need(
            download("smt11") == (D / "smt" / (name + ".smt2")).read_bytes(),
            "SMT download",
        )
    need(download("kit11") == kit(), "kit bytes")
    need(
        download("csv11") == (D / "results/paired/raw.csv").read_bytes(), "timing bytes"
    )
    for width in (320, 390, 768, 1024, 1440):
        page.set_viewport_size({"width": width, "height": 900})
        page.click("#theme")
        need(
            page.evaluate("document.documentElement.scrollWidth<=innerWidth"),
            ("overflow", width),
        )
    page.reload()
    page.goto(url + "#validation")
    page.reload()
    expect(page.locator("#studyBody")).to_be_visible()
    need(not errors, errors)
    print(
        "PASS Chromium",
        browser.version,
        "offline, 5 widths, 18 chart states, 70 options, 4 downloads",
    )
    browser.close()
