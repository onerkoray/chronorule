"""Independent finite calendar check. Every generated date cell is checked."""

import copy
import hashlib
import json
import subprocess
import sys
from datetime import date, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "verifier"))
import itertools

import check
import history

BIN = Path(sys.argv[1]).resolve()
ON = "2026-01-15"
START = "2026-01-01"
END = "2026-03-03"


def ensure(condition, label):
    if not condition:
        raise AssertionError(label)


def cli(*args, error=None):
    r = subprocess.run([BIN, *args], capture_output=True, timeout=30, check=False)
    if error:
        ensure(
            r.returncode == 2
            and not r.stdout
            and r.stderr.decode().strip() == "ERROR " + error,
            (args, r.stderr),
        )
    else:
        ensure(r.returncode == 0 and not r.stderr, (args, r.stderr))
    return r.stdout


def compare(ledger, on, start, end):
    raw = ledger.read_bytes()
    claim = cli("history", ledger, "demo", on, start, end)
    history.verify(raw, "demo", on, start, end, claim)
    return claim


def fixed(tmp):
    for path in sorted((ROOT / "examples").glob("*.csv")):
        expected = path.parent / "history" / (path.stem + ".json")
        claim = compare(path, ON, START, END)
        ensure(claim == expected.read_bytes(), path)
        cli("verify-history", path, "demo", ON, START, END, expected)
    path = ROOT / "examples/unchanged-result.csv"
    args = [path, "demo", ON, START, END]
    original = json.loads(compare(path, ON, START, END))
    ensure(
        [x["result"] for x in original["states"]] == [None, "1000", "800", "1000"],
        "transient",
    )
    claim = tmp / "forged.json"
    for n in range(10):
        r = copy.deepcopy(original)
        cells = r["states"]
        if n == 0:
            cells.pop(2)
        if n == 1:
            cells[1]["rate"] = "r2"
        if n == 2:
            cells[0]["result"] = "0"
        if n == 3:
            cells[2]["from"] = "2026-02-11"
        if n == 4:
            cells[0]["status"] = "ok"
        if n == 5:
            r["snapshot_sha256"] = "0" * 64
        if n == 6:
            cells.insert(2, cells[1])
        if n == 7:
            r["through"] = "2026-03-04"
        if n == 8:
            cells[2]["basis"] = "f1"
        if n == 9:
            cells.reverse()
        payload = history.encode(r)
        claim.write_bytes(payload)
        cli("verify-history", *args, claim, error="receipt_mismatch")
        try:
            history.verify(path.read_bytes(), *args[1:], payload)
        except ValueError as exc:
            ensure(str(exc) == "receipt_mismatch", n)
        else:
            raise AssertionError("forgery accepted")
    cli("history", path, "demo", ON, END, START, error="invalid_comparison")
    single = json.loads(compare(path, ON, ON, ON))
    ensure(
        len(single["states"]) == 1 and single["states"][0]["result"] == "1000",
        "one day",
    )
    empty = json.loads(compare(path, ON, "0001-01-01", "0001-01-01"))
    ensure(empty["states"][0]["status"] == "missing_rate", "no admission")
    compare(path, ON, "9999-12-31", "9999-12-31")
    print(
        "PASS four historical ledgers, ten altered histories per verifier and calendar extremes"
    )


def malformed():
    for case in json.loads((ROOT / "tests/cases.json").read_bytes()):
        ledger = ROOT / case["ledger"]
        error = case["expected"]
        if error.isdigit() or error in ["missing_basis", "missing_rate", "overflow"]:
            continue
        cli(
            "history", ledger, "demo", case["on"], case["cut"], case["cut"], error=error
        )
        try:
            history.reconstruct(
                ledger.read_bytes(), "demo", case["on"], case["cut"], case["cut"]
            )
        except ValueError as exc:
            ensure(str(exc) == error, case)
        else:
            raise AssertionError(case)


def at(n):
    return (date(2024, 2, 23) + timedelta(days=n)).isoformat()


def make(seed):
    # Construct rectangular cells directly, so the expected IDs and values
    # can be read without parsing the ledger or calling a temporal function.
    rows = []
    truth = {}
    for axis, key in enumerate(["rate", "basis"]):
        values = (
            [0, 1, 5000, 9999, 10000, 12000, 23000]
            if axis == 0
            else [0, 1, 3, 5, 42, 10000, 2**126]
        )
        cuts = [1 + axis, 5, 10 + seed % 3, 15, 20, 25]
        for epoch, (lo, hi) in enumerate(itertools.pairwise(cuts)):
            split = 1 + (epoch * 3 + seed + axis) % 9
            for part, (a, b) in enumerate([(0, split), (split, 10)]):
                choice = epoch * 7 + seed * 3 + part + axis * 2
                if choice % 9 == 0:
                    continue
                name = f"x{seed}_{axis}_{epoch}_{part}"
                value = values[(choice + epoch * 2) % len(values)]
                unit = "bps" if not axis else "credit"
                rows.append(
                    [
                        name,
                        key,
                        at(a),
                        at(b),
                        at(lo),
                        at(hi) if hi < 25 else "",
                        str(value),
                        unit,
                        "synthetic",
                    ]
                )
                for v in range(a, b):
                    for k in range(lo, hi):
                        truth[axis, v, k] = (name, value)
    return rows, truth


def materialize(rows):
    return (history.HEADER + "\n" + "".join(",".join(r) + "\n" for r in rows)).encode()


def relative_expected(truth, v, k):
    r, x = truth.get((0, v, k), (None, None))
    f, y = truth.get((1, v, k), (None, None))
    out = None
    if r is None:
        status = "missing_rate"
    elif f is None:
        status = "missing_basis"
    elif (x * y).bit_length() > 127:
        status = "overflow"
    else:
        status = "ok"
        # Independent nearest integer by minimizing distance, then oddness.
        n = x * y
        lower = n // 10000
        out = str(min([lower, lower + 1], key=lambda q: (abs(n - q * 10000), q % 2)))
    return r, f, status, out


def grid(tmp):
    sha = hashlib.sha256()
    histogram = {}
    seen = 0
    p = tmp / "history.csv"
    for seed in range(8):
        rows, truth = make(seed)
        raw = materialize(list(reversed(rows)))
        p.write_bytes(raw)
        for v in range(-1, 11):
            claim = compare(p, at(v), at(0), at(24))
            sha.update(claim)
            states = json.loads(claim)["states"]
            starts = [s["from"] for s in states]
            expected_starts = []
            last = None
            for k in range(25):
                target = relative_expected(truth, v, k)
                if target != last:
                    expected_starts.append(at(k))
                last = target
                active = [s for s in states if s["from"] <= at(k)][-1]
                got = tuple(
                    active[key] for key in ("rate", "basis", "status", "result")
                )
                ensure(got == target, (seed, v, k, got, target))
                try:
                    s = check.replay(raw, "demo", at(v), at(k))
                    ids = [n["version"] for n in s["computation"]["nodes"][:2]]
                    ensure((*ids, "ok", s["result"]) == target, (seed, v, k))
                except ValueError as exc:
                    ensure(str(exc) == target[2], (v, k, exc, target))
                histogram[target[2]] = histogram.get(target[2], 0) + 1
                seen += 1
            ensure(starts == expected_starts, (seed, v, "nonminimal history"))
        for k in [0, 4, 9, 10, 13, 17, 19, 20]:
            clipped = []
            for row in rows:
                if row[4] > at(k):
                    continue
                r = row.copy()
                if r[5] > at(k):
                    r[5] = ""
                clipped.append(r)
            other = tmp / "prefix.csv"
            other.write_bytes(materialize(clipped))
            ensure(
                compare(p, at(seed), at(0), at(k))
                == compare(other, at(seed), at(0), at(k)),
                "future disclosure",
            )
    ensure(seen == 2400 and len(histogram) == 4, histogram)
    digest = sha.hexdigest()
    print("PASS 96 histories, 2400 calendar cells, 64 prefix comparisons", histogram)
    print("History matrix digest", digest)
    ensure(
        digest == (ROOT / "tests/history.sha256").read_text().strip(),
        "history matrix drift",
    )


def bounds(tmp):
    path = tmp / "long.csv"
    rows = []
    for i in range(1024):
        t = 2 * i
        rows.append([f"r{i}", "rate", at(0), "", at(t), at(t + 1), "1", "bps", "src"])
    path.write_bytes(materialize(rows))
    states = json.loads(compare(path, at(0), at(-1), at(2048)))["states"]
    ensure(len(states) == 2049, "lost knowledge boundaries")
    path.write_bytes(materialize(rows + [rows[0]]))
    cli("history", path, "demo", at(0), at(-1), at(2048), error="too_many_rows")
    print("PASS maximum ledger and one-row excess")


if __name__ == "__main__":
    with TemporaryDirectory() as d:
        folder = Path(d)
        fixed(folder)
        malformed()
        bounds(folder)
        grid(folder)
