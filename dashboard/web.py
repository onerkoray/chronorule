"""Offline end-to-end checks of the distributed dashboard and all selected outputs."""

import csv
import hashlib
import io
import json
import os
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[1]
HOME = (ROOT / "public/index.html").as_uri()


def require(ok, label):
    if not ok:
        raise ValueError(label)


def exported(selector):
    with page.expect_download(timeout=8000) as d:
        page.click(selector)
    return d.value.path().read_bytes()


def all_checks(family, count):
    lines = (
        (ROOT / family / "results/claims.jsonl").read_bytes().splitlines(keepends=True)
    )
    ids = {hashlib.sha256(x).hexdigest() for x in lines}
    page.click("#audit")
    expect(page.locator("#saveaudit")).to_be_visible(timeout=180000)
    report = json.loads(exported("#saveaudit"))
    require(
        report["total"]
        == report["passed"]
        == len(report["entries"])
        == len(ids)
        == count,
        report["failed"],
    )
    require(
        {
            r["expected"]
            for r in report["entries"]
            if r["verified"] and r["check"]["certificate_sha256"] == r["expected"]
        }
        == ids,
        family,
    )
    data = list(csv.DictReader(io.StringIO(exported("#csv").decode())))
    require(
        len(data) == count and {r["certificate_sha256"] for r in data} == ids, "CSV"
    )
    print(
        "PASS Rust and independent JavaScript",
        count,
        family,
        "certificates, audit and CSV",
        flush=True,
    )


def link():
    target = page.locator("#openEffects").get_attribute("href")
    digest = target.split("=")[-1]
    require(
        hashlib.sha256(exported("#proof")).hexdigest() == digest, "selected download"
    )
    page.click("#openEffects")
    expect(page.locator("#hashc13")).to_have_text(digest)
    expect(page.locator("#check")).to_have_text("Matches archive")
    page.go_back()
    expect(page.locator("#openEffects")).to_have_attribute("href", target)


with sync_playwright() as pw:
    browser = pw.chromium.launch(executable_path=os.environ.get("CHROMIUM"))
    page = browser.new_page(offline=True)
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
    page.on(
        "request", lambda r: errors.append(r.url) if r.url.startswith("http") else None
    )
    page.goto(HOME)
    page.set_default_timeout(6500)
    get = page.locator
    expect(get("#checked")).to_contain_text("Verified")
    expect(get("#count16")).to_have_text("2,225")
    require(
        get("#stats strong").all_text_contents() == ["2,225", "452", "8,377", "296"],
        "reference totals",
    )
    all_checks("coalitions", 2225)
    page.click('[data-study="policy"]')
    all_checks("policy", 32)
    for theme in ("light", "dark"):
        page.emulate_media(color_scheme=theme)
        for width in (320, 375, 390, 540, 640, 700, 820, 900, 901, 1024, 1152, 1440):
            page.set_viewport_size({"width": width, "height": 900})
            require(
                page.evaluate("document.documentElement.scrollWidth") <= width,
                (theme, width),
            )
    page.click('[data-group="joint"]')
    expect(get("#count16")).to_have_text("16")
    page.fill("#search", "South Africa")
    link()
    page.click('[data-study="nass"]')
    expect(get("#count16")).to_have_text("1,444")
    page.click('[data-unit="share"]')
    page.click('[data-year="2021"]')
    page.click('#classes [data-out="offset"]')
    expect(get("#year")).to_have_value("2021")
    expect(get("#shares input").first).to_be_visible()
    get("#shares input").first.click()
    expect(get("#shares output")).to_contain_text("Mixed result")
    page.click("#pin")
    page.click("#entries tr:nth-child(2) button")
    page.click("#both")
    expect(get("#matrix section")).to_have_count(2)
    page.keyboard.press("Escape")
    link()
    page.click("#unpin")
    page.click("#reset")
    page.click("#interact")
    expect(get("#count16")).to_have_text("296")
    page.click("#next")
    expect(get("#range")).to_contain_text("9–16")
    page.click("#prev")
    page.click("#reset")
    page.click("#audit")
    page.click("#audit")
    expect(get("#auditresult")).to_have_text("Cancelled")
    page.click('[data-study="atlas"]')
    expect(get("#count16")).to_have_text("781")
    page.fill("#search", "Argentina")
    expect(get("#selected16 h3")).to_have_text("Argentina")
    page.select_option("#sort", "old")
    page.reload()
    expect(get("#sort")).to_have_value("old")
    expect(get("#search")).to_have_value("Argentina")
    link()
    page.fill("#search", "<unmatched>")
    expect(get("#proof")).to_be_disabled()
    expect(get("#csv")).to_be_disabled()
    expect(get("#nothing")).to_be_visible()
    page.click("#clear")
    page.evaluate("globalThis.CR10={run:()=>'{bad}'}")
    page.click("#next")
    expect(get("#checked")).to_contain_text("failed")
    expect(get("#proof")).to_be_disabled()
    page.goto(HOME + "#methods")
    page.wait_for_url("**/replay.html#methods")
    expect(get("#methods")).to_be_visible()
    require(not errors, errors[:3])
    print(
        "PASS",
        browser.version,
        "offline, 12 widths, both themes, mixed values, pin, cancel, fragments, invalid result and three Effects links",
    )
    browser.close()
