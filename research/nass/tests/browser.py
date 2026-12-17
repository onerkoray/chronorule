"""Offline browser conformance for the entire crop panel and study workflow."""

import hashlib
import json
import os
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from playwright.sync_api import expect, sync_playwright

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))
import audit


def compare(p):
    series = audit.analyze()[1]
    expected = (HERE / "results/series.sha256").read_text().splitlines()
    ids = list(series)
    if set(p.evaluate("Object.keys(CROP_PANEL)")) != set(ids):
        raise ValueError("Panel mismatch")
    digest = hashlib.sha256()
    for i in range(0, len(ids), 12):
        keys = ids[i : i + 12]
        blobs = p.evaluate(
            "(keys)=>keys.map(k=>CropReplay.encode(CropReplay.replay(k,true)))", keys
        )
        for j, (key, b) in enumerate(zip(keys, blobs, strict=True)):
            data = b.encode()
            if expected[i + j] != hashlib.sha256(data).hexdigest() + "  " + key:
                raise ValueError(key)
            if data != audit.envelope(key, series[key]):
                raise ValueError("Byte mismatch: " + key)
            digest.update(data)
    if digest.hexdigest() != (HERE / "results/panel.sha256").read_text().strip():
        raise ValueError("Panel drift")
    print(
        "PASS browser Wasm vs Python, every series, all adjacent diffs and truncated-prefix replays",
        digest.hexdigest(),
    )


def interact(p, folder):
    p.set_default_timeout(8000)
    get = p.locator
    expect(get("#reported")).to_have_text("-5,742")
    expect(get("#replayed")).to_have_text("+598")
    expect(get("#timeline tr")).to_have_count(7)
    for width in [320, 390, 768, 960, 1400]:
        p.set_viewport_size({"width": width, "height": 850})
        if p.evaluate("document.documentElement.scrollWidth>innerWidth"):
            raise ValueError(("width", width))
    get("#format").select_option("1")
    with p.expect_download() as info:
        get("#download").click()
    path = folder / "claim.json"
    info.value.save_as(path)
    if path.read_bytes() != (HERE / "results/example.json").read_bytes():
        raise ValueError("Export")
    audit.verify_external(audit.analyze()[1], audit.SAMPLE, path)
    get("#verify").click()
    get("#claim").set_input_files(path)
    expect(get("#verdict")).to_contain_text("Verified")
    fake = json.loads(path.read_bytes())
    fake["observations"][0]["published_kbu"] += 1
    get("#claim").set_input_files(
        {
            "name": "forged.json",
            "mimeType": "application/json",
            "buffer": audit.json_bytes(fake),
        }
    )
    expect(get("#verdict")).to_contain_text("Rejected")
    get("#close").click()
    get('button[data-index="1"]').click()
    expect(get("#reported")).to_have_text("-3,301")
    expect(get("#replayed")).to_have_text("0")
    get('button[data-index="4"]').click()
    expect(get("#place")).to_have_value("new_york")
    expect(get("#timeline tr")).to_have_count(6)
    get("#year").select_option("2021")
    get("#crop").select_option("corn")
    get("#place").select_option("alabama")
    expect(get("#reported")).to_have_text("+340")
    get("#pair").select_option("4")
    expect(get("#timeline .chosen")).to_have_count(1)
    get("#theme").click()
    expect(get("html")).to_have_class("dark")
    with p.expect_download() as info:
        get("#saveTable").click()
    info.value.save_as(folder / "table.csv")
    if (
        not (folder / "table.csv")
        .read_text()
        .splitlines()[1]
        .startswith("corn.2021.alabama,")
    ):
        raise ValueError("CSV")
    print(
        "PASS UI, 5 widths, real source cases, download and altered published total rejection"
    )


def main():
    errors = []
    with sync_playwright() as pw, TemporaryDirectory() as folder:
        b = pw.chromium.launch(
            executable_path=os.environ.get("CHROMIUM"),
            args=["--disable-dev-shm-usage", "--disable-gpu"],
        )
        print("Chromium", b.version, "offline")
        p = b.new_page(offline=True)
        p.on("pageerror", lambda e: errors.append(str(e)))
        p.on(
            "request",
            lambda r: (
                errors.append(r.url[:200])
                if not r.url.startswith(("file:", "data:", "blob:"))
                else None
            ),
        )
        p.on(
            "console",
            lambda msg: errors.append(msg.text) if msg.type == "error" else None,
        )
        p.goto((audit.ROOT / "public/index.html").as_uri())
        p.get_by_role("link", name="Study", exact=True).click()
        p.wait_for_url("**/study.html")
        compare(p)
        interact(p, Path(folder))
        b.close()
    if errors:
        raise ValueError(errors)
    print("PASS no external request or console error observed")


if __name__ == "__main__":
    main()
