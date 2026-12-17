"""Offline checks of archived evidence and deterministic statistics. No solver imports."""

import base64
import csv
import hashlib
import itertools
import json
import statistics
import sys
from pathlib import Path

import formal
import mutations

D = Path(__file__).resolve().parent
R = D / "results"
ROOT = D.parent
PATHS = ["registry", "typed", "jsonlogic", "events"]


def load(p):
    return json.loads(p.read_bytes())


def sha(b):
    return hashlib.sha256(b).hexdigest()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def lines(p):
    with p.open(encoding="ascii", newline="") as f:
        return list(csv.DictReader(f))


def workload():
    def panel(name):
        return lines(ROOT / "registry/study" / (name + ".csv"))

    thresholds = {
        r["gni_year"]: [int(r[k]) for k in ("low", "lower_middle", "upper_middle")]
        for r in panel("thresholds")
    }
    workload = [
        ("observation", r["gni_year"], int(r["atlas_usd"]))
        for r in panel("observations")
        if r["atlas_usd"]
    ]
    for y, v in thresholds.items():
        for n in v:
            workload.extend(("boundary", y, z) for z in (n - 1, n, n + 1))
    for r in panel("pairs"):
        workload.extend(
            [
                ("cross", r["first_year"], int(r["second_usd"])),
                ("cross", r["second_year"], int(r["first_usd"])),
            ]
        )
    fingerprint = sha("".join(f"{t},{y},{x}\n" for t, y, x in workload).encode())
    output = sha(bytes(1 + sum(n < x for n in thresholds[y]) for _, y, x in workload))
    data = load(R / "comparison.json")
    require(
        data["input_sha256"] == fingerprint and data["cases"] == len(workload) == 2589,
        "workload",
    )
    require(data["distinct"] == len({(y, x) for _, y, x in workload}), "distinct")
    require(data["outputs"] == dict.fromkeys(PATHS, output), "output drift")
    for key in PATHS[:2]:
        code = (ROOT / f"public/assets/{key}-data.js").read_text()
        bundle = json.loads(code.split("=", 1)[1].strip().removesuffix(";"))
        require(
            sha(base64.b64decode(bundle["wasm"], validate=True))
            == bundle["sha256"]
            == data["modules"][key],
            "Wasm drift",
        )
    return data


def summarize(folder):
    host = load(folder / "host.json")
    for f, k in [
        ("compare.cjs", "script"),
        ("PROTOCOL.md", "protocol"),
        ("package-lock.json", "lock"),
    ]:
        require(
            sha((D / "benchmarks" / f).read_bytes()) == host[k + "_sha256"],
            "benchmark file drift " + f,
        )
    require(
        host["input_sha256"] == load(R / "comparison.json")["input_sha256"], "host data"
    )
    raw = lines(folder / "timings.csv")
    require(len(raw) == 96, "missing or extra batches")
    seen = set()
    values = {name: [] for name in PATHS}
    for i, r in enumerate(raw):
        block, pos = divmod(i, 4)
        require(
            (int(r["block"]), int(r["position"])) == (block + 1, pos + 1), "block order"
        )
        require(
            r["path"] in PATHS
            and int(r["requests"]) == 128
            and int(r["elapsed_ns"]) > 0,
            "sample",
        )
        values[r["path"]].append((pos, int(r["elapsed_ns"]) / 128000))
        if pos == 3:
            seen.add(tuple(row["path"] for row in raw[i - 3 : i + 1]))
    require(seen == set(itertools.permutations(PATHS)), "unbalanced order")
    summary = {}
    for name, samples in values.items():
        data = [x for _, x in samples]
        q1, mid, q3 = statistics.quantiles(data, n=4, method="inclusive")
        med = [
            round(statistics.median(x for p, x in samples if p == k), 4)
            for k in range(4)
        ]
        summary[name] = {
            "batches": len(data),
            "q1_us": round(q1, 4),
            "median_us": round(mid, 4),
            "q3_us": round(q3, 4),
            "position_us": med,
        }
    return summary


def check_formal():
    report = load(R / "formal.json")
    queries = list(formal.obligations())
    require(len(queries) == len(report["claims"]) == 19, "claim count")
    for (name, pre, neg), claim in zip(queries, report["claims"], strict=True):
        raw = (D / "smt" / (name + ".smt2")).read_bytes()
        require(
            raw == (pre + neg + "(check-sat)\n").encode()
            and sha(raw) == claim["sha256"]
            and name == claim["id"],
            "formula identity",
        )
        require(
            claim["premises"] == ["sat", "sat"]
            and claim["counterexample"] == ["unsat", "unsat"],
            "proof statuses",
        )
    return report


def main(write=False):
    formal_report = check_formal()
    records = load(R / "mutations.json")
    mutations.audit(records)
    comparison = workload()
    stats = summarize(R)
    results = (json.dumps(stats, indent=2) + "\n").encode()
    payload = {
        "formal": formal_report,
        "examples": records,
        "statistics": stats,
        "comparison": comparison,
        "timings": (R / "timings.csv").read_text(),
        "host": load(R / "host.json"),
        "queries": {p.stem: p.read_text() for p in sorted((D / "smt").glob("*.smt2"))},
    }
    script = (
        "window.VERIFICATION=" + json.dumps(payload, separators=(",", ":")) + ";\n"
    ).encode()
    for target, data in [
        (R / "statistics.json", results),
        (ROOT / "public/assets/verification-data.js", script),
    ]:
        if write:
            target.write_bytes(data)
        require(target.read_bytes() == data, "derived evidence drift " + target.name)
    print(
        "PASS archived queries, Python witness replay, four output streams, timing design and site payload"
    )
    for name, v in stats.items():
        print(name, v["median_us"], "us / call (median batch mean)")


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--summarize":
        print(json.dumps(summarize(Path(sys.argv[2])), indent=2))
    else:
        main("--write" in sys.argv)
