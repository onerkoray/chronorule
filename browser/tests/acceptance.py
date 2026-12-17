"""Exercise the actual offline page and compare its bytes with independent references."""

import base64
import hashlib
import json
import os
import platform
import re
import shlex
import subprocess
import sys
import tempfile
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[2]
BIN = Path(sys.argv[1]).resolve()
sys.path.insert(0, str(ROOT / "tests"))
import history_matrix as matrix

ON = "2026-01-15"
END = "2026-04-15"
URI = (ROOT / "public/replay.html").as_uri()


def require(test, reason):
    if not test:
        raise AssertionError(reason)


def native(op, path, on, start, *tail):
    p = subprocess.run(
        [BIN, op, ROOT / path, "demo", on, start, *tail],
        check=False,
        capture_output=True,
        timeout=15,
    )
    require(
        (p.returncode == 0 and not p.stderr)
        or (p.returncode == 2 and not p.stdout and p.stderr.startswith(b"ERROR ")),
        (op, p.stderr),
    )
    return p.stdout or p.stderr


def invoke(page, tasks):
    return [
        base64.b64decode(item)
        for item in page.evaluate(
            r"""jobs => jobs.map(args=>{
        const r=ChronoRule.call(...args);
        const data=r.ok?r.bytes:new TextEncoder().encode("ERROR "+r.text+"\n");
        let s="";
        for(let i=0;i<data.length;i+=4096)s+=String.fromCharCode(...data.subarray(i,i+4096));
        return btoa(s);
        })""",
            tasks,
        )
    ]


def digest(name, outputs):
    observed = hashlib.sha256(b"".join(outputs)).hexdigest()
    require(observed == (ROOT / f"tests/{name}.sha256").read_text().strip(), observed)
    print("PASS", name, len(outputs), "outputs", observed)


def parity(page):
    data = page.evaluate("CHRONO_DATA")
    raw = base64.b64decode(data["wasm"], validate=True)
    require(hashlib.sha256(raw).hexdigest() == data["sha256"], "Bundle hash mismatch")
    require(
        page.evaluate("""WebAssembly.Module.imports(new WebAssembly.Module(
        Uint8Array.from(atob(CHRONO_DATA.wasm), c=>c.charCodeAt(0))))""")
        == [],
        "Imports",
    )
    print("PASS WebAssembly", len(raw), "bytes, zero imports", data["sha256"])
    tasks = []
    expected = []
    for case in json.loads((ROOT / "tests/cases.json").read_bytes()):
        path = case["ledger"]
        on, cut = case["on"], case["cut"]
        tasks.append(["replay", (ROOT / path).read_bytes().decode(), "demo", on, cut])
        expected.append(native("replay", path, on, cut))
    out = invoke(page, tasks)
    for i, (x, y) in enumerate(zip(out, expected, strict=True)):
        require(x == y, ("Native mismatch", i, x[:160], y[:160]))
    require(len(out) == 80, "Replay count")
    digest("expected", out)
    tasks = []
    for seed in range(8):
        rows, _ = matrix.make(seed)
        ledger = matrix.materialize(list(reversed(rows))).decode()
        for v in range(-1, 11):
            tasks.append(
                ["history", ledger, "demo", matrix.at(v), matrix.at(0), matrix.at(24)]
            )
    histories = invoke(page, tasks)
    require(len(histories) == 96, "History count")
    digest("history", histories)
    require(len(data["examples"]) == 5, "Bundled ledger count")
    for key, s in data["examples"].items():
        path = "browser/quarter.csv" if key == "quarter" else f"examples/{key}.csv"
        require(s == (ROOT / path).read_text(), path)
        end = END if key == "quarter" else "2026-03-03"
        for op in ["view", "replay", "history", "diff"]:
            tail = [end] if op in ["diff", "history"] else []
            args = [s, "demo", ON, ON, *tail]
            result = invoke(page, [[op, *args]])[0]
            require(
                result == native(op, path, ON, ON, *tail)
                and not result.startswith(b"ERROR"),
                (key, op),
            )
            if op == "view":
                continue
            status = page.evaluate(
                """([op,args])=>{
              const bytes=ChronoRule.call(op,...args).bytes;
              const verify=op==="replay"?"verify":"verify-"+op;
              if(args.length===4)args.push("");
              const check=()=>ChronoRule.call(verify,...args,bytes).text;
              const original=check();
              bytes[bytes.length-1]^=1;
              return [original,check()]
              }""",
                [op, args],
            )
            require(status == ["VERIFIED\n", "receipt_mismatch"], (key, op, status))
    print("PASS 20 native comparisons, 15 matching and 15 modified claims")


def bounds(page, tmp):
    at = matrix.at
    rows = [
        [f"r{i}", "rate", at(0), "", at(2 * i), at(2 * i + 1), "1", "bps", "src"]
        for i in range(1024)
    ]
    for excess in (False, True):
        raw = matrix.materialize(rows + ([rows[0]] if excess else []))
        path = tmp / "limit.csv"
        path.write_bytes(raw)
        dates = [at(0), at(-1), at(2048)]
        actual = invoke(page, [["history", raw.decode(), "demo", *dates]])[0]
        require(actual == native("history", path, *dates), "Large ledger mismatch")
        if excess:
            require(actual.strip() == b"ERROR too_many_rows", "Row cap")
        else:
            require(len(json.loads(actual)["states"]) == 2049, "Lost transitions")
    print("PASS 1,024 rows, 2,049 states, one-row excess rejected")


def ui(p, tmp):
    p.set_default_timeout(4000)

    def get(name):
        return p.locator("#" + name)

    def read(name):
        return get(name).inner_text()

    def nav(tab):
        p.locator(f'nav a[href="#{tab}"]').click()
        get(tab).wait_for(state="visible")

    def fits():
        require(
            p.evaluate("document.documentElement.scrollWidth<=innerWidth"),
            p.viewport_size,
        )

    def download(selector, name):
        with p.expect_download() as d:
            p.locator(selector).click()
        d.value.save_as(tmp / name)
        return (tmp / name).read_bytes()

    require(read("count") == "7 states" and "+500" in read("total"), "First view")
    require(
        [cell.inner_text() for cell in p.locator("#changes td:nth-child(7)").all()]
        == ["1,000", "1,140", "1,026", "1,170", "1,430", "1,375", "1,500"],
        "Quarter values",
    )
    require(
        [cell.inner_text() for cell in p.locator("#terms strong").all()]
        == ["+200", "+250", "+50"],
        "Quarter allocation",
    )
    get("export").click()
    early = download('#files button:has-text("Earlier snapshot")', "early.csv")
    require(
        early == native("view", "browser/quarter.csv", ON, ON)
        and b"2026-02-08" not in early
        and b"policy.final" not in early,
        "future disclosure",
    )
    require(
        hashlib.sha256(early).hexdigest()
        == json.loads((ROOT / "browser/records/early.json").read_bytes())[
            "snapshot_sha256"
        ],
        "snapshot digest",
    )
    p.keyboard.press("Escape")
    print("PASS authorized earlier snapshot, closure redaction and receipt digest")
    get("previous").press("Enter")
    require("1,375" in read("selected"), "Keyboard step")
    p.locator("#changes button").first.click()
    require(get("previous").is_disabled(), "First selection")
    get("next").click()
    require("1,140" in read("selected"), "Forward")
    get("chart").click(
        position={"x": get("chart").bounding_box()["width"] - 16, "y": 80}
    )
    require("1,500" in read("selected"), "End selection")
    get("theme").click()
    require(p.locator("html").get_attribute("class") == "dark", "Theme")
    get("theme").click()
    get("explain").click()
    require(
        "C · 1,200" in read("matrix") and "B · 1,250" in read("matrix"), "Mixed cells"
    )
    get("seeProof").click()
    get("evidence").wait_for(state="visible")
    for kind in ["diff", "early", "late", "history"]:
        get("kind").select_option(kind)
        output = download("#save", "claim.json")
        require(
            output == (ROOT / f"browser/records/{kind}.json").read_bytes(),
            "Frozen export " + kind,
        )
        require(output.endswith(b"\n"), "Trailing LF")
        command = shlex.split(read("command"))
        require(
            command[0] == "python"
            and command[1] in {"verifier/check.py", "verifier/history.py"},
            command,
        )
        command[-1] = str(tmp / "claim.json")
        # Never execute a shell command or arbitrary program from the page.
        proc = subprocess.run(
            [sys.executable, *command[1:]],
            cwd=ROOT,
            check=False,
            capture_output=True,
            timeout=10,
        )
        require(proc.returncode == 0, (kind, proc.stderr, proc.stdout))
        get("claim").set_input_files(tmp / "claim.json")
        expect(get("verdict")).to_contain_text("Verified")
        get("claim").set_input_files(
            {
                "name": "altered.json",
                "mimeType": "application/json",
                "buffer": output.rstrip(),
            }
        )
        expect(get("verdict")).to_contain_text("receipt_mismatch")
    get("late").fill("2026-03-05")
    require(not read("verdict"), "Stale verification")
    get("late").fill("2025-01-01")
    require(
        get("evidence").is_hidden() and get("export").is_disabled(), "Stale records"
    )
    get("reset").click()
    nav("methods")
    get("teach").click()
    get("replay").wait_for(state="visible")
    require(
        "800" in read("changes") and read("total").startswith("0"),
        "Temporary correction",
    )
    get("example").select_option("mixed-overflow")
    require(
        "overflow" in read("terms")
        and "17,014,118,346,046,923,173,168,730,371,588,411" in read("headline"),
        "BigInt",
    )
    get("explain").click()
    require("Overflow" in read("matrix"), "Mixed overflow")
    p.keyboard.press("Escape")
    for width in [320, 390, 768, 1024, 1440]:
        p.set_viewport_size({"width": width, "height": 820})
        fits()
    get("example").select_option("quarter")
    get("early").fill("2026-01-01")
    require(
        "missing basis" in read("changes") and get("explain").is_disabled(),
        "Missing endpoint",
    )
    nav("evidence")
    require(get("kind").input_value() == "history", "Unavailable comparison")
    nav("replay")
    get("reset").click()
    get("early").fill(END)
    require(read("count") == "1 state" and get("next").is_disabled(), "Single day")
    get("reset").click()
    get("openEditor").click()
    get("raw").fill("<bad>")
    get("apply").click()
    require("header" in read("editError"), "Malformed source")
    get("decision").fill("test-01")
    get("file").set_input_files(ROOT / "tests/fixtures/gap.csv")
    expect(get("raw")).to_have_value(re.compile("synthetic[.]rate1"))
    get("apply").click()
    require("missing rate" in read("changes"), "Gap")
    data = download("#csv", "states.csv")
    require(b"missing_rate" in data and len(data.splitlines()) == 4, "CSV")
    get("export").click()
    require(
        download("#files button:last-child", "ledger.csv")
        == (ROOT / "tests/fixtures/gap.csv").read_bytes(),
        "Input export",
    )
    p.keyboard.press("Escape")
    nav("evidence")
    require(
        "test-01" in read("command") and "ledger.csv" in read("command"), "Local query"
    )
    for key in ["replay", "evidence", "methods"]:
        nav(key)
        for width in [320, 390, 768, 1280]:
            p.set_viewport_size({"width": width, "height": 820})
            fits()
    print(
        "PASS replay, attribution, gaps, overflow, date rejection, file import, CSV, keyboard, theme and responsive layout"
    )
    print(
        "PASS all four downloaded JSON artifacts verified independently by Python and checked in the page"
    )


def main():
    problems = []
    with sync_playwright() as pw, tempfile.TemporaryDirectory() as tmp:
        browser = pw.chromium.launch(
            executable_path=os.getenv("CHROMIUM"),
            args=["--disable-dev-shm-usage", "--disable-gpu"],
        )
        print(
            platform.system(),
            platform.machine(),
            "Chromium",
            browser.version,
            "Python",
            platform.python_version(),
        )
        context = browser.new_context(offline=True)
        page = context.new_page()
        page.on("pageerror", lambda err: problems.append(str(err)))
        page.on(
            "console", lambda m: problems.append(m.text) if m.type == "error" else None
        )
        page.on(
            "request",
            lambda r: (
                problems.append(r.url[:200])
                if not r.url.startswith(("file:", "data:", "blob:"))
                else None
            ),
        )
        page.goto(URI)
        parity(page)
        bounds(page, Path(tmp))
        ui(page, Path(tmp))
        browser.close()
    require(not problems, problems)
    print("PASS offline file page, no remote requests or console errors observed")


if __name__ == "__main__":
    main()
