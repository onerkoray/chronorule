"""Black-box conformance checks against a compiled CLI. No network or pip required."""

import copy
import hashlib
import json
import random
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "verifier"))
import check as oracle

DAY = "2026-01-15"
LATE = "2026-03-03"
BIN = Path(sys.argv[1]).resolve()
need = oracle.need


def run(*args, fail=None):
    p = subprocess.run(
        [BIN, *map(str, args)], capture_output=True, cwd=ROOT, timeout=15, check=False
    )
    if fail:
        need(
            p.returncode == 2
            and not p.stdout
            and p.stderr.decode().strip() == "ERROR " + fail,
            (args, fail, p.stderr),
        )
    else:
        need(p.returncode == 0 and not p.stderr, (args, p.stderr))
    return p.stdout


def parity(path, on, cut, expected=None):
    try:
        receipt = oracle.replay(path.read_bytes(), "demo", on, cut)
    except ValueError as e:
        result = str(e)
        run("replay", path, "demo", on, cut, fail=result)
        out = b"ERROR " + result.encode() + b"\n"
    else:
        result = receipt["result"]
        out = run("replay", path, "demo", on, cut)
        need(out == oracle.canonical(receipt), (path, on, cut, "receipt drift"))
        view = oracle.selection(path.read_bytes(), on, cut)[1]
        need(view == run("view", path, "demo", on, cut), "view drift")
    need(expected is None or expected == result, (path, on, cut, expected, result))
    return out


def frozen():
    cases = json.loads((ROOT / "tests/cases.json").read_bytes())
    need(len(cases) == 80, "unexpected corpus size")
    outputs = []
    for c in cases:
        outputs.append(parity(ROOT / c["ledger"], c["on"], c["cut"], c["expected"]))
    digest = hashlib.sha256(b"".join(outputs)).hexdigest()
    need(
        digest == (ROOT / "tests/expected.sha256").read_text().strip(),
        "aggregate digest",
    )
    print("PASS 80 fixed cases, digest", digest)
    for path in sorted((ROOT / "examples").glob("*.json")):
        name, cut, _ = path.name.split(".")
        ledger = path.with_name(name + ".csv")
        need(
            path.read_bytes() == run("replay", ledger, "demo", DAY, cut),
            "golden receipt",
        )
        run("verify", ledger, "demo", DAY, cut, path)
        oracle.verify(ledger.read_bytes(), "demo", DAY, cut, path.read_bytes())
    print("PASS 8 canonical receipts and both verifiers")


def diffs(tmp):
    for name, terms in [
        ("retroactive-credit", (200, 250, 50)),
        ("unchanged-result", (250, -200, -50)),
        ("rule-only", (200, 0, 0)),
        ("mixed-overflow", None),
        ("source-only", (0, 0, 0)),
    ]:
        path = (
            ROOT
            / ("tests/fixtures" if name == "source-only" else "examples")
            / (name + ".csv")
        )
        payload = run("diff", path, "demo", DAY, DAY, LATE)
        claim = tmp / "diff.json"
        claim.write_bytes(payload)
        run("verify-diff", path, "demo", DAY, DAY, LATE, claim)
        oracle.verify_diff(path.read_bytes(), "demo", DAY, DAY, LATE, payload)
        r = json.loads(payload)
        forged = copy.deepcopy(r)
        if terms:
            # Keep the endpoints AND total unchanged while shifting attribution.
            forged["terms"]["rule"] = str(terms[0] + 1)
            forged["terms"]["fact"] = str(terms[1] - 1)
        else:
            forged["terms"]["status"] = "ok"
        claim.write_bytes(oracle.canonical(forged))
        run("verify-diff", path, "demo", DAY, DAY, LATE, claim, fail="receipt_mismatch")
        try:
            oracle.verify_diff(
                path.read_bytes(), "demo", DAY, DAY, LATE, claim.read_bytes()
            )
        except ValueError as e:
            need(str(e) == "receipt_mismatch", "wrong rejection")
        else:
            raise ValueError("accepted forged explanation")
        for side, cut in [("earlier", DAY), ("later", LATE)]:
            need(
                r[side] == oracle.replay(path.read_bytes(), "demo", DAY, cut),
                "diff endpoints",
            )
        if terms:
            got = tuple(int(r["terms"][k]) for k in ("rule", "fact", "interaction"))
            need(got == terms and sum(got) == int(r["delta"]), name)
            need(r["changes"]["result"] == (sum(got) != 0), name)
            need(r["changes"]["rate"]["version"], name)
        else:
            need(
                r["terms"] == {"status": "unsupported_mixed_cell"}
                and r["mixed"]["old_rule_new_fact"] == {"error": "overflow"}
                and r["mixed"]["new_rule_old_fact"] == {"value": "0"},
                name,
            )
    run("diff", path, "demo", DAY, LATE, DAY, fail="invalid_comparison")
    print(
        "PASS 5 comparisons and 5 forged explanations per verifier, including unchanged totals"
    )


def leakage(tmp):
    p = ROOT / "examples/retroactive-credit.csv"
    path = tmp / "ledger.csv"
    original = p.read_bytes()
    h, *rows = original.decode().splitlines()
    earlier = run("view", p, "demo", DAY, DAY)
    need(b"2026-02-10" not in earlier and LATE.encode() not in earlier, "closure leak")
    expected = run("replay", p, "demo", DAY, DAY)
    # Independently construct an open-ended prefix with neither later version.
    prefix = [h, rows[0].replace(LATE, ""), rows[2].replace("2026-02-10", "")]
    path.write_bytes(("\n".join(prefix) + "\n").encode())
    need(run("replay", path, "demo", DAY, DAY) == expected, "future leak")
    need(run("view", path, "demo", DAY, DAY) == earlier, "prefix differs")
    rng = random.Random(1729)
    for _ in range(20):
        rng.shuffle(rows)
        path.write_bytes(("\r\n".join([h] + rows) + "\r\n").encode())
        need(run("replay", path, "demo", DAY, DAY) == expected, "storage order")
    newer = json.loads(run("replay", p, "demo", DAY, "2026-01-16"))
    need(
        newer["computation_sha256"] == json.loads(expected)["computation_sha256"],
        "envelope",
    )
    print(
        "PASS append invariance, closure redaction, 20 input permutations and stable computation ID"
    )


def mutations(tmp):
    ledger = ROOT / "examples/retroactive-credit.csv"
    raw = ledger.read_bytes()
    r = oracle.replay(raw, "demo", DAY, DAY)
    cases = []
    for field in [
        "decision",
        "cut",
        "on",
        "snapshot_sha256",
        "computation_sha256",
        "result",
        "engine",
        "format",
    ]:
        changed = copy.deepcopy(r)
        changed[field] = "altered"
        cases.append(oracle.canonical(changed))
    for i, k, value in [
        (0, "version", "r2"),
        (1, "version", "f2"),
        (1, "source", "other"),
        (0, "unit", "credit"),
        (0, "value", "900"),
        (2, "args", ["basis", "basis"]),
        (2, "value", "0"),
        (3, "round", "floor"),
        (3, "denominator", "0"),
        (3, "value", "1"),
    ]:
        changed = copy.deepcopy(r)
        changed["computation"]["nodes"][i][k] = value
        # Rehash the malicious proposal. A self-consistent digest alone is insufficient.
        changed["computation_sha256"] = hashlib.sha256(
            oracle.canonical(changed["computation"])
        ).hexdigest()
        cases.append(oracle.canonical(changed))
    legit = oracle.canonical(r)
    cases.extend(
        [
            legit[:-1],
            b'{"extra":"1",' + legit[1:],
            b'{"cut":"2026-01-15",' + legit[1:],
            legit.replace(b"\n", b"\r\n"),
        ]
    )
    claim = tmp / "claim.json"
    for data in cases:
        claim.write_bytes(data)
        run("verify", ledger, "demo", DAY, DAY, claim, fail="receipt_mismatch")
        try:
            oracle.verify(raw, "demo", DAY, DAY, data)
        except ValueError as e:
            need(str(e) == "receipt_mismatch", "wrong rejection")
        else:
            raise ValueError("accepted mutation")
    claim.write_bytes(legit)
    run("verify", ledger, "demo", DAY, LATE, claim, fail="receipt_mismatch")
    run("verify", ledger, "different", DAY, DAY, claim, fail="receipt_mismatch")
    altered = tmp / "altered.csv"
    altered.write_bytes(raw.replace(b"1000,bps", b"900,bps"))
    run("verify", altered, "demo", DAY, DAY, claim, fail="receipt_mismatch")
    run("replay", ledger, "demo", DAY, DAY, claim, fail="output_io")
    need(claim.read_bytes() == legit, "overwrote existing file")
    claim.write_bytes(b"x" * 16385)
    run("verify", ledger, "demo", DAY, DAY, claim, fail="too_large")
    altered.write_bytes(b"x" * 524289)
    run("replay", altered, "demo", DAY, DAY, fail="too_large")
    print(
        "PASS",
        len(cases),
        "mutations per verifier, trusted context, output protection and limits",
    )


def generated(tmp):
    rng = random.Random(230719)
    p = tmp / "grid.csv"
    for i in range(128):
        rate = rng.choice([0, 1, 5000, 10000, rng.randrange(1, 200000)])
        basis = rng.choice(
            [2 * i + 1, rng.randrange(0, 2**70), rng.randrange(0, 2**125)]
        )
        p.write_bytes(
            (
                oracle.HEAD
                + f"\nr,rate,{DAY},,{DAY},,{rate},bps,a\nf,basis,{DAY},,{DAY},,{basis},credit,b\n"
            ).encode()
        )
        parity(p, DAY, DAY)
    print("PASS 128 reproducible arithmetic probes against fractions.Fraction")


if __name__ == "__main__":
    frozen()
    with TemporaryDirectory() as d:
        tmp = Path(d)
        diffs(tmp)
        leakage(tmp)
        mutations(tmp)
        generated(tmp)
    print("CONFORMANCE PASS")
