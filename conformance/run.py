"""Reproduce CR13 evidence. Python and Node are required, Rust and Chromium are optional."""

import argparse, json, os, subprocess, sys, tempfile
from pathlib import Path
from vectors import D, ROOT, need, canonical, sha, verify, study, build, compare
import adversarial
import bridge
import pack


def native():
    cwd = ROOT / "coalitions"

    def cargo(*args):
        return subprocess.check_output(
            ["cargo", *args, "--locked", "--offline"], cwd=cwd
        )

    subprocess.run(["cargo", "fmt", "--check"], cwd=cwd, check=True)
    cargo("test")
    cargo("build", "--release", "--bin", "crcoalition", "--example", "cr13_verify")
    wd = (
        Path(json.loads(cargo("metadata", "--format-version", "1"))["target_directory"])
        / "release"
    )
    ext = ".exe" if os.name == "nt" else ""
    return wd / ("crcoalition" + ext), wd / "examples" / ("cr13_verify" + ext)


def cli(*args, input=None, bad=False):
    p = subprocess.run(
        ["node", str(D / "cli.mjs"), *map(str, args)],
        input=input,
        capture_output=True,
        timeout=180,
    )
    if bad:
        need(
            p.returncode != 0 and not p.stdout and b"FAIL" in p.stderr,
            ("unexpected pass", args),
        )
    else:
        need(p.returncode == 0, ("failed", args, p.stderr[:200]))
    return p.stdout


def report(q, a, profile="cr-coalition/1", manifest=None):
    rows = list(
        zip(q.splitlines(keepends=True), a.splitlines(keepends=True), strict=True)
    )
    pairs = b"".join(canonical([i, sha(x), sha(y)]) for i, (x, y) in enumerate(rows, 1))
    errors = sum("error" in json.loads(y) for _, y in rows)
    out = dict(
        format="cr13-report/1",
        profile=profile,
        rows=len(rows),
        certificates=len(rows) - errors,
        expected_errors=errors,
        queries_sha256=sha(q),
        replies_sha256=sha(a),
        pairs_sha256=sha(pairs),
        checker_sha256=sha((ROOT / "public/assets/independent.js").read_bytes()),
    )
    if manifest:
        out["manifest_sha256"] = sha(manifest)
    return canonical(out)


def failures(wd):
    q = wd / "x"
    a = wd / "y"
    r = wd / "z"
    case = (ROOT / "coalitions/examples/award.query.json").read_bytes()
    claim = (ROOT / "coalitions/examples/award.claim.json").read_bytes()
    q.write_bytes(case)
    a.write_bytes(claim)
    r.write_bytes(cli("check", q, a))
    need(cli("check", q, a, r) == r.read_bytes(), "single-check")
    r.write_bytes(r.read_bytes() + b"\n")
    cli("check", q, a, r, bad=True)
    r.write_bytes(cli("verify", q, a).replace(b'"rows":1', b'"rows":2'))
    cli("audit", q, a, r, bad=True)
    for x, y in [
        (b"", b""),
        (case + case, claim),
        (case, claim + claim),
        (case, claim[:-1]),
        (case[:-1], claim),
        (case, b"x" * 65536 + b"\n"),
        (case, b"\xff\n"),
        (b"[]\n", b'{"error":"frame"}\n'),
    ]:
        q.write_bytes(x)
        a.write_bytes(y)
        cli("verify", q, a, bad=True)
    for raw in [b"[]", b" " * 1048576 + b"\n"]:
        cli("produce", input=raw, bad=True)
    need(
        cli("produce", input=b"!\n" + case) == b'{"error":"frame"}\n' + claim,
        "recovery",
    )
    a.write_bytes(
        (D / "fixtures/replies.jsonl").read_bytes().replace(b'"format"', b'"broken"', 1)
    )
    cli("compare", a, bad=True)
    print("PASS stream failures, altered evidence and recovery")


def audit(args):
    if args.freeze:
        need(args.native or args.all, "freeze requires native cross-check")
    prod, checker = native() if args.native or args.all else (None, None)
    results = {}
    q, a, m = build()
    for name, raw in [("queries.jsonl", q), ("replies.jsonl", a), ("manifest.json", m)]:
        need((D / "fixtures" / name).read_bytes() == raw, name)
    if prod:
        compare([str(prod)], q, a)
    compare(["node", str(ROOT / "validation/wasm_worker.mjs")], q, a)
    compare(["node", str(D / "cli.mjs"), "produce"], q, a)
    suite = report(q, a, "cr13-synthetic/1", m)
    need(
        cli("suite") == suite == cli("compare", D / "fixtures/replies.jsonl"),
        "suite report",
    )
    results["synthetic.json"] = suite
    results["controls.json"] = adversarial.run(checker)
    # Additional direct kernel checks include basis vectors and i128 envelope witnesses.
    tables = list(bridge.tables())
    raw = b"".join(canonical([n, list(map(str, v))]) for _, n, _, v in tables)
    out = subprocess.check_output(
        ["node", str(D / "tests/controls.mjs"), "effects"], input=raw
    )
    record = json.loads((ROOT / "validation/results/bridge.json").read_bytes())
    need(
        record["inputs"]
        == sha(b"".join(canonical(list(map(str, v))) for _, n, _, v in tables))
        and record["outputs"] == sha(out),
        "direct effects",
    )
    print("PASS", len(tables), "kernel replies against CR11 bridge")
    with tempfile.TemporaryDirectory() as folder:
        wd = Path(folder)
        original = b"".join(
            canonical(r) for family, _, r, _ in study() if family != "example"
        )
        if args.export:
            args.export.mkdir(parents=True, exist_ok=False)
        for name, qs, answers in [
            (
                "research",
                original,
                (ROOT / "coalitions/results/claims.jsonl").read_bytes(),
            ),
            (
                "policy",
                (ROOT / "policy/results/queries.jsonl").read_bytes(),
                (ROOT / "policy/results/claims.jsonl").read_bytes(),
            ),
        ]:
            for row, ans in zip(
                qs.splitlines(), answers.splitlines(keepends=True), strict=True
            ):
                verify(json.loads(row), ans)
            query = wd / (name + ".queries.jsonl")
            claim = wd / (name + ".claims.jsonl")
            ref = wd / (name + ".json")
            query.write_bytes(qs)
            claim.write_bytes(answers)
            expected = report(qs, answers)
            ref.write_bytes(expected)
            need(cli("audit", query, claim, ref) == expected, name)
            results[name + ".json"] = expected
            print(
                "PASS", name, len(qs.splitlines()), "complete certificates", flush=True
            )
            if args.export:
                for path in [query, claim, ref]:
                    (args.export / path.name).write_bytes(path.read_bytes())
        failures(wd)
    for name, content in results.items():
        dest = D / "results" / name
        if args.freeze:
            dest.write_bytes(content)
        need(dest.read_bytes() == content, name + " drift")
    if not args.freeze:
        pack.audit()
    if args.browser or args.all:
        subprocess.run([sys.executable, str(D / "tests/web.py")], check=True, cwd=ROOT)
    print("PASS CR13")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for flag in ["all", "browser", "native", "freeze"]:
        parser.add_argument("--" + flag, action="store_true")
    parser.add_argument("--export", type=Path)
    audit(parser.parse_args())
