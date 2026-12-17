"""Offline reference suite with optional Rust, Chromium and detached signature checks."""

import argparse
import base64
import datetime as dt
import hashlib
import json
import os
import subprocess as sp
import tempfile
from pathlib import Path

from reference import check_registry as cr
from reference.check_registry import need
from study.analyze import study
from study.pairs import crossed

D = Path(__file__).resolve().parent
EX = D / "examples"
text = (EX / "award.crp").read_bytes().decode()
ledger = (EX / "award.csv").read_bytes().decode()
query = (ledger, "demo", "2026-02-15", "2026-03-03")
claim = (EX / "award.json").read_bytes()


def corpus():
    hist = cr.parse(text)
    need(cr.run(hist, *query) == claim, "award drift")
    need(cr.changes(hist) == (EX / "changes.json").read_bytes(), "change drift")
    prefix = cr.parse(text.split("edition E2")[0])
    cases = []
    for i in range(100):
        date = (dt.date(2026, 1, 1) + dt.timedelta(days=i)).isoformat()
        for cut in ("2026-03-02", "2026-03-03", "2026-03-31", "2026-04-01"):
            q = (ledger, "demo", date, cut)
            raw = cr.run(hist, *q)
            if cut < "2026-03-03":
                need(raw == cr.run(prefix, *q), "future leakage")
            value = 1200 if cut >= "2026-03-03" and date < "2026-03-01" else 1000
            if cut >= "2026-04-01" and date >= "2026-02-01":
                value = min(1100, value)
            need(
                json.loads(raw)["outputs"][0]["value"] == str(value), "calendar oracle"
            )
            cases.append((text, q, raw))
    diamond = (EX / "diamond.crp").read_text()
    cases.append((diamond, query, cr.run(cr.parse(diamond), *query)))
    for delta in ["q2,quantity,2026-01-01,,2026-03-04,,999,count,unknown\n", ""]:
        q = (ledger.replace("01,,10000", "01,2026-03-04,10000") + delta, *query[1:])
        need(cr.run(hist, *q) == claim, "future facts")
        cases.append((text, q, claim))
    for old, new, e in [
        ("rate1200", "rate1000", "revision_reused"),
        ("earned gross", "earned award", "cycle"),
        ("gross credits", "gross bad", "missing_output"),
        ("earned gross", "earned absent", "missing_node"),
        ("edition E2", "edition E1", "edition_order"),
        ("2026-03-03", "2026-01-01", "edition_order"),
        ("2026-03-03", "2026-02-29", "invalid_day"),
        ("2026-01-01 2026-03-01", "2026-01-01 2026-03-02", "overlap"),
        ("2026-01-01 2026-03-01", "2026-01-01 2026-02-26", "missing_node"),
        ("use earned", "use missing", "unknown_link"),
        ("use earned", "use earned gross credits\nuse earned", "duplicate_link"),
        ("earned count", "earned credit", "unit_mismatch"),
        ("registry credits", "registry  credits", "syntax"),
        ("\n", "\r\n", "syntax"),
        ("2026-01-01 2026-03-01", "2026-01-01 2026-01-01", "invalid_interval"),
    ]:
        cases.append((text.replace(old, new), query, e))
    for q, e in [
        ((ledger.replace("quantity", "earned"), *query[1:]), "unknown_key"),
        ((ledger.replace("q1", "link.q1"), *query[1:]), "unknown_key"),
        ((ledger.replace("count", "credit"), *query[1:]), "unit_mismatch"),
        ((ledger + ledger.splitlines(True)[1], *query[1:]), "duplicate_id"),
        ((ledger.replace("10000", "-1"), *query[1:]), "invalid_value"),
        ((ledger, "demo", "2025-12-31", "2026-02-03"), "no_rule"),
        ((ledger, "demo", "2026-01-01", "2025-12-31"), "no_edition"),
        ((ledger, "demo", "2026-02-29", "2026-03-03"), "invalid_day"),
    ]:
        cases.append((text, q, e))
    for spec, q, e in cases:
        if isinstance(e, str):
            try:
                cr.run(cr.parse(spec), *q)
            except ValueError as err:
                need(str(err) == e, f"{err} != {e}")
            else:
                raise ValueError("accepted " + e)
    atlas, checks = study()
    checks.extend(crossed(atlas))
    cases.extend((atlas, q, r) for q, r in checks)
    for spec in [text, diamond, atlas]:
        cases.append((spec, (), cr.changes(cr.parse(spec))))
    print(
        "Reference",
        len(cases),
        "cases including",
        sum(isinstance(c[2], str) for c in cases),
        "rejections",
        flush=True,
    )
    return cases


def native(cases, tmp):
    def cargo(*args):
        return sp.check_output(["cargo", *args, "--locked", "--offline"], cwd=D)

    print(cargo("test").decode().strip())
    cargo("build", "--release", "--bin", "crpolicy")
    binary = (
        Path(json.loads(cargo("metadata", "--format-version", "1"))["target_directory"])
        / "release"
        / ("crpolicy.exe" if os.name == "nt" else "crpolicy")
    )
    pkg = tmp / "policy"
    csv = tmp / "facts"
    last = None
    for i, (spec, q, e) in enumerate(cases):
        if spec != last:
            pkg.write_bytes(spec.encode())
        last = spec
        if q:
            csv.write_bytes(q[0].encode())
        args = ["run", pkg, csv, *q[1:]] if q else ["changes", pkg]
        res = sp.run([binary, *args], check=False, capture_output=True)
        if isinstance(e, str):
            need(
                res.returncode == 2 and res.stderr.decode().strip() == "ERROR " + e,
                f"{i} {res.stderr} {e}",
            )
        else:
            need(res.returncode == 0 and res.stdout == e, f"native mismatch {i}")
    for raw in (
        claim,
        claim[:-1],
        claim.replace(b"rate1200", b"rate1000"),
        claim.replace(b'"1200"', b'"1000"'),
        claim + b" ",
    ):
        path = tmp / "receipt"
        path.write_bytes(raw)
        r = sp.run(
            [binary, "verify", EX / "award.crp", EX / "award.csv", *query[1:], path],
            check=False,
            capture_output=True,
        )
        need(r.returncode == (0 if raw == claim else 2), "claim tampering")
    print("PASS Rust parity", len(cases), "and exact claim verification")


def browser(cases, rebuilt=False):
    from playwright.sync_api import sync_playwright

    with sync_playwright() as pw:
        b = pw.chromium.launch(executable_path=os.environ.get("CHROMIUM"))
        p = b.new_page(offline=True)
        errors = []
        p.on("pageerror", lambda e: errors.append(str(e)))
        p.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
        p.on(
            "request",
            lambda r: errors.append(r.url) if r.url.startswith("http") else None,
        )
        site = D.parent / "public"
        if rebuilt:
            meta = sp.check_output(
                ["cargo", "metadata", "--locked", "--offline", "--format-version", "1"],
                cwd=D,
            )
            site = Path(json.loads(meta)["target_directory"]) / "registry-site"
        p.goto((site / "index.html").as_uri())
        p.get_by_role("link", name="Registry", exact=True).click()
        p.wait_for_url("**/registry.html", wait_until="load")
        p.wait_for_function("window.RegistryEngine !== undefined")
        binary = base64.b64decode(p.evaluate("REGISTRY_DATA.wasm"))
        need(
            hashlib.sha256(binary).hexdigest() == p.evaluate("RegistryEngine.sha256"),
            "wasm hash",
        )
        print("Chromium", b.version, "Wasm SHA-256", hashlib.sha256(binary).hexdigest())
        for i in range(0, len(cases), 40):
            batch = cases[i : i + 40]
            actual = p.evaluate(
                """rows=>rows.map(([s,q])=>{try{return q.length?RegistryEngine.run(s,...q):RegistryEngine.changes(s)}catch(e){return 'ERROR '+e.message}})""",
                [[s, q] for s, q, _ in batch],
            )
            for j, (_, _, expected) in enumerate(batch):
                need(
                    actual[j]
                    == (
                        "ERROR " + expected
                        if isinstance(expected, str)
                        else expected.decode()
                    ),
                    f"browser mismatch {i + j}",
                )

        def export():
            with p.expect_download() as info:
                p.click("#save")
            return info.value.path().read_bytes()

        def widths():
            for width in (320, 390, 768, 830, 960, 1024, 1440):
                p.set_viewport_size({"width": width, "height": 800})
                need(
                    p.evaluate("document.documentElement.scrollWidth") <= width,
                    f"width {width}",
                )

        widths()
        bundled = p.evaluate("RegistryEngine.files")
        for key, value in bundled.items():
            path = EX / key if (EX / key).exists() else D / "study" / key
            need(
                path.read_bytes() == value.encode("ascii"),
                "browser fixture drift " + key,
            )
        need(export() == claim, "browser export")
        p.fill("#cut", "2026-04-01")
        need("1,100" in p.inner_text("#metrics"), "cap")
        p.fill("#cut", "2026-03-01")
        need(p.is_disabled("#save") and p.is_hidden("#view"), "stale result")
        p.select_option("#case", "atlas")
        widths()
        need("Different group" in p.inner_text("#metrics"), "disagreement")
        from study.analyze import case

        need(
            export()
            == cr.run(
                cr.parse((D / "study/atlas.crp").read_text()),
                *case("GIN", "2021", 1120),
            ),
            "atlas receipt",
        )
        p.select_option("#year", "2024")
        p.select_option("#filter", "")
        p.select_option("#economy", "CHN")
        need(
            "Income only · High" in p.inner_text("#corners")
            and "Later · Upper middle" in p.inner_text("#corners"),
            "counterfactuals",
        )
        p.select_option("#filter", "missing")
        p.select_option("#economy", "TWN")
        need(p.is_disabled("#save"), "missing GNI")
        p.click("#reset")
        need(export() == claim, "reset")
        need(not errors, str(errors))
        b.close()
        print(
            "PASS offline Wasm",
            len(cases),
            "cases, two views at seven widths, exports and invalidation",
        )


def signatures(tmp):
    from sign import openssl, signed

    pub = EX / "demo.pem"
    sig = EX / "award.sig"
    pkg = EX / "award.crp"
    need(
        signed("verified-run", pub, pkg, sig, EX / "award.csv", *query[1:]) == claim,
        "signature",
    )
    base = tmp / "base"
    base.write_bytes(text.split("edition E2")[0].encode())
    need(signed("verify-update", pub, pkg, sig, base) == b"EXTENDED\n", "update")
    bad = tmp / "changed"
    bad.write_bytes(text.replace("demo.start", "demo.other").encode())
    key = tmp / "private"
    other = tmp / "public"
    openssl("genpkey", "-algorithm", "Ed25519", "-out", key)
    openssl("pkey", "-in", key, "-pubout", "-out", other)
    fresh = tmp / "fresh"
    signed("sign", key, bad, fresh)
    signed("verify", other, bad, fresh)
    forged = tmp / "altered"
    forged.write_bytes(bytes([sig.read_bytes()[0] ^ 1]) + sig.read_bytes()[1:])
    for args in [
        ("verify", other, pkg, sig),
        ("verify", pub, bad, sig),
        ("verify", pub, pkg, forged),
        ("verify-update", pub, pkg, sig, pkg),
        ("verify-update", other, bad, fresh, base),
    ]:
        try:
            signed(*args)
        except (ValueError, sp.CalledProcessError):
            continue
        raise ValueError("signature gate")
    print(
        "PASS signed replay, strict extension and signing round trip, five negative checks"
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for opt in ["native", "browser", "signatures", "rebuilt"]:
        parser.add_argument("--" + opt, action="store_true")
    flags = parser.parse_args()
    cases = corpus()
    with tempfile.TemporaryDirectory() as d:
        if flags.signatures:
            signatures(Path(d))
        if flags.native:
            native(cases, Path(d))
        if flags.browser or flags.rebuilt:
            browser(cases, flags.rebuilt)
    print("PASS requested Phase 5 checks")
