"""Offline replay, claim comparison and evidence round-trip through Node."""

import json, os, sys, subprocess, tempfile
from pathlib import Path
from playwright.sync_api import expect, sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from vectors import ROOT, D, need, sha

with sync_playwright() as pw, tempfile.TemporaryDirectory() as tmp:
    b = pw.chromium.launch(executable_path=os.environ.get("CHROMIUM"))
    p = b.new_page(offline=True)
    p.set_default_timeout(8000)
    problems = []
    p.on("pageerror", lambda err: problems.append(str(err)))
    p.on("console", lambda m: problems.append(m.text) if m.type == "error" else None)
    p.on(
        "request",
        lambda r: (
            problems.append(r.url) if r.url.startswith(("http:", "https:")) else None
        ),
    )
    p.goto((ROOT / "public/effects.html").as_uri())
    state = p.locator("#state13")
    button = p.locator("#report13")
    expect(state).to_contain_text("Generated certificate verified")

    def get(id):
        with p.expect_download() as d:
            p.click("#" + id)
        dest = Path(tmp) / d.value.suggested_filename
        d.value.save_as(dest)
        return dest

    def upload(data):
        p.set_input_files(
            "#upload13",
            dict(name="test.json", mimeType="application/json", buffer=data),
        )

    p.click("#recheck13 summary")
    q, c, r = [get(k) for k in ("query", "save", "report13")]
    raw = c.read_bytes()
    need(json.loads(r.read_bytes())["certificate_sha256"] == sha(raw), "claim digest")
    need(
        subprocess.check_output(["node", D / "cli.mjs", "check", q, c, r])
        == r.read_bytes(),
        "portable check",
    )
    kit = get("kit13")
    need(kit.read_bytes() == (ROOT / "public/assets/cr13-kit.zip").read_bytes(), "kit")
    for v in [
        raw[:-1],
        b"\xef\xbb\xbf" + raw,
        b"x" * 65537,
        raw.replace(b'"1200"', b'"1250"', 1),
        b'{"error":"mismatch"}\n',
    ]:
        upload(v)
        expect(state).to_contain_text("Rejected")
        expect(button).to_be_disabled()
        expect(p.locator("#hashc13")).to_have_text("")
        p.click("#reset13")
        expect(button).to_be_enabled()
    upload(raw)
    expect(state).to_contain_text("Uploaded certificate matches")
    p.select_option("#source", "policy")
    expect(state).to_contain_text("Generated certificate verified")
    upload(raw)
    expect(state).to_contain_text("Rejected")
    expect(button).to_be_disabled()
    p.click("#reset13")
    for width in [320, 375, 600, 760, 900, 1024, 1440]:
        p.set_viewport_size({"width": width, "height": 900})
        p.click("#theme")
        need(
            p.evaluate("document.documentElement.scrollWidth<=innerWidth"),
            ("overflow", width),
        )
    # A stale verification must not unlock downloads for a different query.
    p.evaluate("""() => {const original=window.CR13;
    let started; window.checkStarted=new Promise(resolve=>{started=resolve});
    window.CR13={...original, verify: async (q,data)=>{
      if(typeof data!=='string') await new Promise(resolve=>{window.resumeCheck=resolve;started()});
      return original.verify(q,data)
    }};}""")
    upload(raw)
    p.evaluate("() => window.checkStarted")
    p.select_option("#source", "example")
    expect(state).to_contain_text("Generated certificate verified")
    p.evaluate("window.resumeCheck()")
    expect(p.locator("#hashc13")).to_have_text(sha(raw))
    # Alter the producer reply with no archive hash (local input). Fail closed.
    p.evaluate(
        """()=>{const api=window.CR10;window.CR10={run:q=>api.run(q).replace('"1200"','"999"')}}"""
    )
    p.set_input_files("#file", q)
    expect(p.locator("#check")).to_contain_text("certificate_mismatch")
    expect(p.locator("#save")).to_be_disabled()
    expect(button).to_be_disabled()
    expect(p.locator("#results")).to_be_hidden()
    need(not problems, problems)
    print(
        "PASS Chromium",
        b.version,
        "offline round trip, malformed claims, stale state, faulty producer, 7 widths",
    )
    b.close()
