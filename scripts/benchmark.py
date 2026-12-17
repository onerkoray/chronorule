"""Paired, in-process release benchmark. Writes to a new directory only."""

import argparse
import csv
import json
import os
import platform
import statistics
import subprocess
from collections import defaultdict
from hashlib import sha256
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FIELDS = ["shape", "rows", "states", "batch", "pair", "first", "scan_ns", "sweep_ns"]


def write(path, fields, rows):
    with path.open("x", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(fields)
        w.writerows(rows)


def summary(raw):
    pairs = defaultdict(dict)
    for shape, n, states, batch, i, order, old, new in raw:
        n, states, batch, i, old, new = map(int, (n, states, batch, i, old, new))
        if n not in (16, 128, 512, 1024) or shape not in (
            "sparse",
            "gapped",
            "adjacent",
        ):
            raise ValueError("workload")
        if (
            order != ("scan" if i % 2 == 0 else "sweep")
            or min(old, new, batch, states) <= 0
        ):
            raise ValueError("timing")
        group = pairs[(shape, n, states, batch)]
        if i in group:
            raise ValueError("duplicate pair")
        group[i] = (old / batch / 1000, new / batch / 1000, old / new)
    if len(pairs) != 12 or len({k[:2] for k in pairs}) != 12:
        raise ValueError("workload count")
    for (shape, n, states, batch), group in sorted(pairs.items()):
        if set(group) != set(range(24)):
            raise ValueError("pair count")
        samples = list(group.values())

        def stats(axis, samples=samples):
            x = sorted(s[axis] for s in samples)
            return [f"{v:.3f}" for v in (statistics.median(x), x[22])]

        yield [
            shape,
            n,
            states,
            batch,
            24,
            *stats(0),
            *stats(1),
            f"{statistics.median(s[2] for s in samples):.4f}",
            sum(s[2] > 1 for s in samples),
        ]


def run(dest):
    cmd = [
        "cargo",
        "test",
        "--release",
        "--offline",
        "--locked",
        "-p",
        "chronorule-asof",
        "--lib",
        "comparison::paired_timings",
        "--",
        "--exact",
        "--ignored",
        "--nocapture",
        "--test-threads=1",
    ]
    r = subprocess.run(cmd, check=True, cwd=ROOT, capture_output=True, text=True)
    samples = [
        line.split("CRBENCH,", 1)[1].split(",")
        for line in r.stdout.splitlines()
        if "CRBENCH," in line
    ]
    rows = list(summary(samples))
    dest.mkdir(parents=True, exist_ok=False)
    write(dest / "pairs.csv", FIELDS, samples)
    write(
        dest / "summary.csv",
        [
            "shape",
            "rows",
            "states",
            "batch",
            "pairs",
            "scan_median_us",
            "scan_p95_us",
            "sweep_median_us",
            "sweep_p95_us",
            "median_paired_ratio",
            "sweep_faster",
        ],
        rows,
    )
    machine = {
        "command": cmd,
        "platform": platform.system(),
        "machine": platform.machine(),
        "kernel": platform.release(),
        "cpu_count": os.cpu_count(),
        "rustc": subprocess.check_output(["rustc", "-Vv"], cwd=ROOT, text=True).strip(),
        "lock": sha256((ROOT / "Cargo.lock").read_bytes()).hexdigest(),
        "sources": {
            p.name: sha256(p.read_bytes()).hexdigest()
            for p in sorted((ROOT / "crates/asof/src").glob("*.rs"))
        },
    }
    (dest / "environment.json").write_text(
        json.dumps(machine, indent=2) + "\n", encoding="utf8"
    )
    print("PASS", len(samples), "pairs in", dest)


def check(dest):
    with (dest / "pairs.csv").open(encoding="utf-8") as f:
        raw = list(csv.reader(f))
    with (dest / "summary.csv").open(encoding="utf-8") as f:
        observed = list(csv.reader(f))
    if raw[0] != FIELDS or observed[1:] != [
        list(map(str, x)) for x in summary(raw[1:])
    ]:
        raise ValueError("benchmark drift")
    env = json.loads((dest / "environment.json").read_bytes())
    for name, digest in env["sources"].items():
        if sha256((ROOT / "crates/asof/src" / name).read_bytes()).hexdigest() != digest:
            raise ValueError("benchmark source changed")
    if sha256((ROOT / "Cargo.lock").read_bytes()).hexdigest() != env["lock"]:
        raise ValueError("benchmark lock changed")
    print("PASS published timing summaries rebuilt from 288 pairs")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("directory", type=Path)
    p.add_argument("--check", action="store_true")
    a = p.parse_args()
    (check if a.check else run)(a.directory)
