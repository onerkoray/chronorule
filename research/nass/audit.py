"""Independent CR1 reconstruction, optional native CLI parity and external claim checking."""

import argparse
import hashlib
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from study import HERE, RESULTS, analyze, compare, json_bytes, need, product

ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "verifier"))
import check
import history

FORMAT = "crop-replay/1"
SAMPLE = "soybeans.2022.united_states"
LIMIT = 100000


def encode_input(rows):
    lines = [check.HEAD]
    for i, r in enumerate(rows):
        start = r["cut"]
        end = rows[i + 1]["cut"] if i + 1 < len(rows) else ""
        year = r["year"]
        for tag, name, number, unit, loc in (
            ("y", "rate", r["yield_tenths"] * 1000, "bps", r["output_line"]),
            ("a", "basis", r["area_kac"], "credit", r["area_line"]),
        ):
            lines.append(
                f"{tag}.{r['doc']},{name},{year}-01-01,{year + 1}-01-01,{start},{end},{number},{unit},{r['doc']}.L{loc}"
            )
    return ("\n".join(lines) + "\n").encode("ascii")


def native_run(binary, file, op, *args):
    return subprocess.check_output([binary, op, file, *args], timeout=15)


def envelope(key, rows, binary=None, work=None):
    raw = encode_input(rows)
    on = f"{rows[0]['year']}-07-01"
    args = (key, on, rows[0]["cut"], rows[-1]["cut"])
    ledger = work / "input.csv" if binary else None
    if binary:
        ledger.write_bytes(raw)
    timeline = history.reconstruct(raw, *args)
    need(len(timeline["states"]) == len(rows), "Missing version")
    if binary:
        h = native_run(binary, ledger, "history", *args)
        history.verify(raw, *args, h)
        need(h == history.encode(timeline), "History bytes")
    revisions = []
    for i, (r, state) in enumerate(zip(rows, timeline["states"], strict=True)):
        cut = r["cut"]
        query = (key, on, cut)
        expected = check.replay(raw, *query)
        q = product(r["area_kac"], r["yield_tenths"])
        need(
            state
            == {
                "rate": "y." + r["doc"],
                "basis": "a." + r["doc"],
                "from": cut,
                "result": str(q),
                "status": "ok",
            },
            (key, cut),
        )
        prefix = encode_input(rows[: i + 1])
        need(check.replay(prefix, *query) == expected, "Future leakage")
        need(expected["result"] == str(q), "Receipt product")
        if binary:
            only = work / "prefix.csv"
            only.write_bytes(prefix)
            received = native_run(binary, ledger, "replay", *query)
            check.verify(raw, *query, received)
            need(
                received == native_run(binary, only, "replay", *query), "Native prefix"
            )
        if i:
            args = (key, on, rows[i - 1]["cut"], cut)
            pair = check.comparison(raw, *args)
            if binary:
                check.verify_diff(raw, *args, native_run(binary, ledger, "diff", *args))
            revisions.append(pair)
    return json_bytes(
        {
            "format": FORMAT,
            "series": key,
            "observations": rows,
            "history": timeline,
            "diffs": revisions,
        }
    )


def verify_external(series, key, file):
    need(key in series, "Unknown series")
    with file.open("rb") as f:
        supplied = f.read(LIMIT + 1)
    need(len(supplied) <= LIMIT, "Oversize claim")
    need(
        supplied == envelope(key, series[key]),
        "Claim does not match selected series and trusted tables",
    )
    print("VERIFIED", key)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--native", type=Path, help="Path to native chronorule binary")
    group.add_argument("--verify", nargs=2, metavar=("SERIES", "JSON"))
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    files, series = analyze()
    compare(files)
    if args.verify:
        verify_external(series, args.verify[0], Path(args.verify[1]))
        return
    binary = args.native.resolve() if args.native else None
    digest = hashlib.sha256()
    example = None
    index = []
    with TemporaryDirectory() as folder:
        for k, rows in series.items():
            b = envelope(k, rows, binary, Path(folder))
            need(len(b) <= LIMIT, "Envelope size")
            if k == SAMPLE:
                example = b
            index.append(hashlib.sha256(b).hexdigest() + "  " + k)
            digest.update(b)
    need(example is not None, "Example missing")
    results = {
        RESULTS / "series.sha256": ("\n".join(index) + "\n").encode(),
        RESULTS / "panel.sha256": (digest.hexdigest() + "\n").encode(),
        RESULTS / "example.json": example,
    }
    compare(results, args.write)
    print(
        "PASS",
        "Rust CLI and Python" if binary else "Python",
        len(series),
        "series",
        digest.hexdigest(),
    )


if __name__ == "__main__":
    main()
