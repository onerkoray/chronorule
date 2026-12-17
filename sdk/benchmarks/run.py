"""Collect new measurements in a separate directory, or check a stored run."""

import csv
import hashlib
import itertools
import json
import platform
import statistics
import subprocess
import sys
from pathlib import Path

D = Path(__file__).resolve().parent
PATHS = ("original", "prepared", "batch")


def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def meta():
    return {
        p.relative_to(D.parent.parent).as_posix(): digest(p)
        for p in (
            D / "paired.mjs",
            D.parent / "chronorule_sdk.wasm",
            D.parent / "typescript/dist/index.js",
            D.parents[1] / "public/assets/registry-data.js",
        )
    }


def measure(out):
    out.mkdir(parents=True, exist_ok=False)
    info = {
        "os": platform.system(),
        "arch": platform.machine(),
        "node": subprocess.check_output(["node", "-v"], text=True).strip(),
        "checksums": meta(),
    }
    (out / "host.json").write_text(json.dumps(info, indent=2) + "\n", encoding="ascii")
    with (out / "samples.csv").open("wb") as f:
        f.write(
            b"process,block,position,path,requests,elapsed_ns,prepare_ns,workload_sha256\n"
        )
        for i in range(5):
            f.write(subprocess.check_output(["node", D / "paired.mjs", str(i)]))


def check(test):
    if not test:
        raise ValueError("measurement drift")


def analyze(out):
    check(json.loads((out / "host.json").read_bytes())["checksums"] == meta())
    with (out / "samples.csv").open(encoding="ascii") as f:
        rows = list(csv.DictReader(f))
    with (D.parents[1] / "registry/study/results.csv").open(encoding="ascii") as f:
        hashes = [r["receipt_sha256"] for r in csv.DictReader(f) if r["atlas_usd"]]
    check(len(rows) == 90 and len(hashes) == 982)
    stats = {k: [] for k in PATHS}
    init = []
    for p in range(5):
        orders = set()
        samples = {k: [] for k in PATHS}
        part = rows[p * 18 : (p + 1) * 18]
        check(len({r["prepare_ns"] for r in part}) == 1)
        init.append(int(part[0]["prepare_ns"]) / 1000)
        for b in range(6):
            block = part[3 * b : 3 * b + 3]
            orders.add(tuple(r["path"] for r in block))
            expected = "\n".join(
                hashes[(j * 982 // 64 + 17 * (b + 3) + p * 71) % 982] for j in range(64)
            )
            for pos, r in enumerate(block, 1):
                check(
                    (p, b + 1, pos, 64)
                    == tuple(
                        int(r[k]) for k in ("process", "block", "position", "requests")
                    )
                )
                check(
                    hashlib.sha256(expected.encode()).hexdigest()
                    == r["workload_sha256"]
                    and int(r["elapsed_ns"]) > 0
                )
                samples[r["path"]].append(int(r["elapsed_ns"]) / 64000)
        check(orders == set(itertools.permutations(PATHS)))
        for k in PATHS:
            stats[k].append(statistics.median(samples[k]))
    result = {}
    for k, x in {**stats, "initialization": init}.items():
        result[k] = {
            "process_medians_us": [round(v, 4) for v in x],
            "median_us": round(statistics.median(x), 4),
        }
    result["paired_ratios"] = {
        k: round(
            statistics.median(
                a / b for a, b in zip(stats["original"], stats[k], strict=True)
            ),
            3,
        )
        for k in PATHS[1:]
    }
    return (json.dumps(result, indent=2) + "\n").encode()


if __name__ == "__main__":
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else D.parent / "results" / "paired"
    if len(sys.argv) > 1:
        measure(out)
    data = analyze(out)
    if len(sys.argv) > 1:
        (out / "summary.json").write_bytes(data)
    check((out / "summary.json").read_bytes() == data)
    print(data.decode())
