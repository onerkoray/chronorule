"""Deterministic numbers, error labels, and native verification under a trusted query."""

import hashlib
import json
import subprocess
import sys
import tempfile
from pathlib import Path

D = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(D))
from reference import check_rule as ref
from reference.check_rule import need

ON = "2022-07-01"
CUT = "2024-01-12"
ARGS = ["demo", ON, CUT]


def fixtures():
    spec = (D / "examples/crop.rule").read_text()
    csv = (D / "examples/crop.csv").read_text()

    def swap(x, y):
        return spec.replace(x, y), csv

    def data(x, y):
        return spec, csv.replace(x, y)

    yield spec, csv
    yield spec.replace(" ", "\t"), csv.replace("\n", "\r\n")
    for x, y in [
        ("even", "unknown"),
        ("kac", "acre"),
        ("area yield", "area area"),
        ("input area", "input yield"),
        ("area yield", "area missing"),
        ("emit production remainder", "emit production"),
        ("mul production", "sub production"),
        ("harvest_v1", "123"),
        ("emit production remainder", "emit absent"),
        ("sub remainder published production", "add remainder published production"),
    ]:
        yield swap(x, y)
    for x, y in [
        ("id,key", "row,key"),
        ("86174", "00"),
        ("86174", "-1"),
        ("kac", "wh"),
        ("a.cropan24", "a.cropan23"),
        ("2023-01-12,2024-01-12", "2023-01-12,"),
        ("2024-01-12", "2024-01-13"),
        ("2022-01-01", "2023-01-01"),
        ("2022-01-01", "2022-02-29"),
        ("2024-01-12,,86174", "2024-01-12,2024-01-12,86174"),
        ("86174", str(2**127 - 1)),
        ("86174", str(2**127)),
        ("cropan24.L2512", "<bad>"),
        ("cropan24.L2512", "changed"),
    ]:
        yield data(x, y)
    for k in ("credit", "cap"):
        yield (
            (D / f"examples/{k}.rule").read_text(),
            (D.parent / "browser/quarter.csv").read_text().replace("2026", "2022"),
        )
    yield (
        (D / "examples/energy.rule").read_text(),
        (D / "examples/energy.csv").read_text().replace("2026", "2022"),
    )
    for i in range(128):
        for mode in ["even", "floor", "away"]:
            sign = "x z" if i % 2 else "z x"
            n = (i * 3351 + 5) % 10009
            bps = (5000, 2500, 3333, 1, 9999, 15000, 0, 10000)[i % 8]
            yield (
                f"rule delta\ninput x count\nconst z count 0\nsub d {sign}\nconst b bps {bps}\nmul q d b {mode}\nadd t d q\nmin a t q\nmax c t q\nchoose_ge v q z a c\nemit v q",
                f"{ref.HEAD}\na,x,2022-01-01,,2022-01-01,,{n},count,src\n",
            )


def expected(s, c):
    try:
        return ref.replay(s, c, *ARGS)
    except ValueError as e:
        return ("ERROR " + str(e) + "\n").encode()


def check(binary=None):
    digest = hashlib.sha256()
    errors = 0
    with tempfile.TemporaryDirectory() as folder:
        spec, csv, claim = [
            Path(folder) / s for s in ["program.rule", "ledger.csv", "claim.json"]
        ]
        for i, (s, c) in enumerate(fixtures(), 1):
            answer = expected(s, c)
            fail = answer.startswith(b"ERROR ")
            errors += fail
            digest.update(answer)
            if binary:
                spec.write_bytes(s.encode())
                csv.write_bytes(c.encode())
                r = subprocess.run(
                    [binary, "run", spec, csv, *ARGS],
                    capture_output=True,
                    timeout=15,
                    check=False,
                )
                need(
                    (r.returncode, r.stdout, r.stderr)
                    == ((2, b"", answer) if fail else (0, answer, b"")),
                    (i, r.stderr, answer[:80]),
                )
                if i == 1:
                    command = [binary, "verify", spec, csv, *ARGS, claim]
                    claim.write_bytes(answer)
                    need(
                        subprocess.check_output(command, timeout=10) == b"VERIFIED\n",
                        "Valid claim",
                    )
                    for n in range(9):
                        x = json.loads(answer)
                        if n == 0:
                            x["rule_sha256"] = "f" * 64
                        if n == 1:
                            x["nodes"][2]["version"] = "wrong"
                        if n == 2:
                            x["nodes"][3]["round"] = "floor"
                        if n == 3:
                            x["nodes"][0]["unit"] = "wh"
                        if n == 4:
                            x["engine"] = "0.1.0-alpha.3"
                        if n == 5:
                            x["outputs"][1]["value"] = "0"
                        if n == 6:
                            x["decision"] = "other"
                        if n == 7:
                            x["nodes"].reverse()
                        altered = ref.canonical(x) if n != 8 else answer.rstrip()
                        claim.write_bytes(altered)
                        r = subprocess.run(
                            command, timeout=10, capture_output=True, check=False
                        )
                        need(
                            r.returncode == 2
                            and r.stderr == b"ERROR receipt_mismatch\n",
                            n,
                        )
                        try:
                            ref.verify(s, c, *ARGS, altered)
                        except ValueError as e:
                            need(str(e) == "receipt_mismatch", n)
                        else:
                            raise AssertionError(n)
    need(digest.hexdigest() == (D / "cases.sha256").read_text().strip(), "Case drift")
    print("PASS", i, "cases,", errors, "rejections,", digest.hexdigest())
    if binary:
        print("PASS native run and verify, 9 modified claims rejected by both checkers")


if __name__ == "__main__":
    check(Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else None)
