"""Build the Rust program and compare its boundaries with explicit CR2 enumeration."""

import hashlib
import io
import json
import os
import subprocess
import sys
import tomllib
from pathlib import Path

from check import D, cr, need, verify, verify_stream

DAY = "2026-01-01"
ISLAND = """const a count 11
const b count 12
const z count 0
choose_ge flag x a a z
choose_ge out x b z flag"""


def query(body, x):
    spec = f"rule sample\ninput x count\n{body}\nemit out\n"
    csv = f"{cr.HEAD}\na,x,{DAY},,{DAY},,{x},count,example\n"
    return [spec, csv, "sample", DAY, DAY, "x", "out", "0", "32"]


def programs():
    yield ISLAND
    yield "sub out x x"
    yield "const cap count 14\nconst floor count 6\nmin mid x cap\nmax out mid floor"
    yield "const t count 16\nsub r t x\nsub s x t\nmax out r s"
    for t in range(1, 32):
        yield f"const k count {t}\nconst z count 0\nadd double x x\nchoose_ge out double k z k"
    for rate in (1, 1000, 1250, 2500, 3333, 5000, 9999, 10000, 15000, 19999):
        for mode in ("floor", "even", "away"):
            yield f"const rate bps {rate}\nconst k count 16\nsub net x k\nmul out net rate {mode}"
            yield f"const rate bps {rate}\nconst k count 3\nmul gross rate x {mode}\nmin out k gross"
    # The two correlated operands of max are mathematically equal.
    yield "const rate bps 10000\nconst k count 16\nsub mid x k\nmul scaled mid rate even\nmax out mid scaled"


def build():
    def dependencies(d):
        return {
            (p["name"], p["version"], p.get("checksum"))
            for p in tomllib.loads((d / "Cargo.lock").read_text())["package"]
            if "source" in p
        }

    need(dependencies(D) == dependencies(D.parent / "rules"), "dependency drift")

    def cargo(*args):
        return subprocess.check_output(["cargo", *args, "--locked", "--offline"], cwd=D)

    subprocess.run(["cargo", "fmt", "--check"], cwd=D, check=True)
    cargo("test")
    cargo("build", "--release")
    path = Path(
        json.loads(cargo("metadata", "--format-version", "1"))["target_directory"]
    )
    return path / "release" / ("crmargin.exe" if os.name == "nt" else "crmargin")


def run(binary, queries):
    stream = b"".join(cr.canonical(q) for q in queries)
    out = subprocess.check_output([binary], input=stream).splitlines(keepends=True)
    need(len(out) == len(queries), "row count")
    return out


def test(binary, freeze=False):
    queries = [query(body, x) for body in programs() for x in range(33)]
    answers = run(binary, queries)
    for start in range(0, len(queries), 33):
        group = queries[start : start + 33]
        ys = [json.loads(cr.replay(*q[:5]))["outputs"][0]["value"] for q in group]
        for x, q in enumerate(group):
            left = next((k + 1 for k in range(x - 1, -1, -1) if ys[k] != ys[x]), 0)
            right = next((k - 1 for k in range(x + 1, 33) if ys[k] != ys[x]), 32)
            obj = verify(q, answers[start + x])
            need(obj["stable"] == [str(left), str(right)], "enumeration mismatch")
    q = queries[4]
    c = answers[4]
    forgery = dict(json.loads(c), stable=["0", "32"], above=None)
    # Both claimed extremes match the factual result. The interior contains a single spike.
    try:
        verify(q, cr.canonical(forgery))
    except ValueError as e:
        need(str(e) == "interior", "wrong rejection")
    else:
        raise ValueError("interior change accepted")
    tampered = [c[:-1], c + b"\n", b"[]", b"{" * 4097, b'{"x":"1",' + c[1:]]
    for k in json.loads(c):
        tampered.append(cr.canonical(dict(json.loads(c), **{k: False})))
    for claim in tampered:
        try:
            verify(q, claim)
        except ValueError:
            pass
        else:
            raise ValueError("accepted altered claim")
    packed = cr.canonical(q)
    need(verify_stream(io.BytesIO(packed), io.BytesIO(c)) == 1, "stream")
    for qs, cs in [
        (b"", b""),
        (packed, c + c),
        (packed + packed, c),
        (packed, answers[5]),
        (packed, c[:-1]),
        (packed[:-1], c),
    ]:
        try:
            verify_stream(io.BytesIO(qs), io.BytesIO(cs))
        except ValueError:
            pass
        else:
            raise ValueError("accepted incomplete or mismatched stream")
    invalid = subprocess.run(
        [binary], input=b"[]\n" + cr.canonical(q), capture_output=True, check=True
    )
    need(invalid.stdout == b'{"error":"frame"}\n' + c, "framing")
    for data in (b"[]", b" " * 1048576 + b"\n"):
        bad = subprocess.run([binary], input=data, capture_output=True, check=False)
        need(bad.returncode != 0 and bad.stdout == b"", "oversize or incomplete frame")
    summary = {
        "programs": len(queries) // 33,
        "cases": len(queries),
        "rejected_claims": len(tampered) + 1,
        "stream_sha256": hashlib.sha256(b"".join(answers)).hexdigest(),
    }
    for name, data in [
        ("example.query.json", cr.canonical(q)),
        ("example.claim.json", c),
        ("summary.json", cr.canonical(summary)),
    ]:
        path = D / "examples" / name
        if freeze:
            path.write_bytes(data)
        need(path.read_bytes() == data, "fixture drift")
    print("PASS exhaustive CR2 comparison", summary)


if __name__ == "__main__":
    test(build(), sys.argv[1:] == ["--freeze"])
