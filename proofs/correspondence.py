"""Compare projections of ordinary Rust receipts and effect tables with Lean."""

import csv
import datetime as dt
import hashlib
import json
import os
import subprocess
import sys
from fractions import Fraction
from pathlib import Path

D = Path(__file__).resolve().parent
ROOT = D.parent
sys.path.insert(0, str(ROOT / "validation"))
import bridge
from check import canonical, ref
from check_registry import parse, run


def need(ok, label):
    if not ok:
        raise ValueError(label)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def stream(xs):
    return "".join(x + "\n" for x in xs).encode("ascii")


def native():
    wd = ROOT / "coalitions"

    def cargo(*args):
        return subprocess.check_output(
            ["cargo", *args, "--locked", "--offline"], cwd=wd
        )

    subprocess.run(["cargo", "fmt", "--check"], cwd=wd, check=True)
    cargo("build", "--release", "--example", "cr11_probe", "--example", "cr14_probe")
    dest = (
        Path(json.loads(cargo("metadata", "--format-version", "1"))["target_directory"])
        / "release/examples"
    )
    return [
        dest / (f"cr{i}_probe" + (".exe" if os.name == "nt" else "")) for i in [11, 14]
    ]


def compare(input, output, cmd, name, workdir=D):
    reply = subprocess.check_output(cmd, input=input, cwd=workdir, timeout=240)
    if reply != output:
        for i, (a, b) in enumerate(
            zip(reply.splitlines(), output.splitlines(), strict=True)
        ):
            need(a == b, (name, i, a[:120], b[:120]))
        raise ValueError("framing " + name)
    print("PASS", name, len(output.splitlines()), flush=True)


def group(records):
    for line in records.splitlines():
        item = json.loads(line)
        if "error" in item:
            continue
        yield list(map(int, item["values"])), item["effects"]


def effect_cases():
    for name, path in [
        ("synthetic", "conformance/fixtures/replies.jsonl"),
        ("policy", "policy/results/claims.jsonl"),
        ("research", "coalitions/results/claims.jsonl"),
    ]:
        for v, e in group((ROOT / path).read_bytes()):
            need(
                bridge.effects(v, len(v).bit_length() - 1) == e,
                "archived effect disagreement",
            )
            yield name, v, e
    for kind, n, seed, v in bridge.tables():
        if kind == "overflow":
            try:
                bridge.effects(v, n)
            except ValueError as err:
                need(str(err) == "overflow", str(err))
            else:
                raise ValueError("missing effect overflow")
            yield "overflow", v, None
        else:
            yield (
                "kernel",
                v,
                bridge.unit(n, seed) if kind == "basis" else bridge.effects(v, n),
            )


def ordinal(s):
    return str(dt.date.fromisoformat(s).toordinal()) if s not in ("", "-") else "-"


def policies():
    src = ROOT / "policy/results"
    with (src / "boundaries.csv").open(newline="") as f:
        for row in csv.DictReader(f):
            spec = (src / (row["event"] + ".crp")).read_text()
            prog = parse(spec)
            # The only external input is fixed at 10,000 so the levy equals the rate.
            ledger = (
                ref.HEAD + "\nbase,base,1900-01-01,,1900-01-01,,10000,count,synthetic\n"
            )
            days = [row["on"], row["cut"]]
            parts = ["P", *map(ordinal, days)]
            for ed in reversed(prog[2]):
                fields = [ordinal(ed["admitted"])]
                for i, node in enumerate(ed["rules"]):
                    rate = node["spec"].split("const rate bps ")[1].splitlines()[0]
                    fields.append(
                        ",".join(
                            [
                                str(i),
                                ordinal(node["start"]),
                                ordinal(node["end"]),
                                "0",
                                "-",
                                rate,
                            ]
                        )
                    )
                parts.append(";".join(fields))
            yield "policy-window", " ".join(parts), [spec, ledger, *days], row["result"]


def windows():
    spec = """registry sample levy
edition policy 2000-01-01 example
node levy base 2000-01-01 -
rule compute
input x count
const r bps 1250
mul result x r even
emit result
end
"""
    first = "2024-02-27"

    def date(i):
        return (
            (dt.date.fromisoformat(first) + dt.timedelta(days=i)).isoformat()
            if i is not None
            else ""
        )

    # A retroactive correction closes one vintage. A newer interval is adjacent in valid time.
    for mode in ("original", "future", "forward", "reverse"):
        rows = [
            (1, 1, 3, 1, None if mode == "original" else 3, 100),
            (2, 3, None, 1, None, 200),
        ]
        if mode in ("forward", "reverse"):
            rows.append((3, 1, 3, 3, None, 300))
        if mode == "reverse":
            rows.reverse()
        ledger = ref.HEAD + "\n"
        entries = []
        for k, a, b, c, d, x in rows:
            bounds = list(map(date, [a, b, c, d]))
            ledger += ",".join([str(k), "x", *bounds, str(x), "count", "test"]) + "\n"
            entries.append(",".join([str(k), *map(ordinal, bounds), str(x)]))
        for t in range(6):
            for cut in range(6):
                if mode == "future" and cut >= 3:
                    continue
                days = [date(t), date(cut)]
                active = [
                    (k, x)
                    for k, a, b, c, d, x in rows
                    if a <= t
                    and (b is None or t < b)
                    and c <= cut
                    and (d is None or cut < d)
                ]
                need(len(active) <= 1, "interval overlap")
                want = "missing_input"
                if active:
                    key, x = active[0]
                    want = f"{key},{x},{round(Fraction(x, 8))}"
                yield (
                    "ledger-" + mode,
                    " ".join(["T", *map(ordinal, days), *entries]),
                    [spec, ledger, *days],
                    want,
                )


def multiplies():
    for left, right, divisor, rates in [
        ("count", "bps", 10000, [1, 2, 5000, 10000]),
        ("credit", "bps", 10000, [2500, 7500]),
        ("kac", "dbu_per_ac", 10, [3, 5, 10]),
        ("watt", "hour", 1, [1, 2]),
    ]:
        for mode in ["floor", "away", "even"]:
            for x in [*range(-9, 10), 2**127 - 1, 2**126, -(2**126)]:
                for y in rates:
                    start = "2000-01-01"
                    spec = f"registry sample calc\nedition first {start} test\nnode calc v {start} -\nrule calc\ninput x {left}\n"
                    if x < 0:
                        spec += f"const zero {left} 0\nsub neg zero x\n"
                    spec += f"const rate {right} {y}\nmul result {'neg' if x < 0 else 'x'} rate {mode}\nemit result\nend\n"
                    ledger = (
                        ref.HEAD + f"\n1,x,{start},,{start},,{abs(x)},{left},test\n"
                    )
                    ratio = Fraction(x * y, divisor)
                    val = {
                        "even": round(ratio),
                        "floor": ratio // 1,
                        "away": (1 if x >= 0 else -1)
                        * ((abs(ratio) + Fraction(1, 2)) // 1),
                    }[mode]
                    want = str(val) if -(2**127) <= x * y < 2**127 else "overflow"
                    yield (
                        "round-" + mode,
                        f"M {x} {y} {divisor} {mode}",
                        [spec, ledger, start, start],
                        want,
                    )


def audit(lean=False, rust=False, workdir=D):
    from collections import Counter

    counts = Counter()
    raw, expected, inputs, answers = [], [], [], []
    for group_name, v, e in effect_cases():
        n = len(v).bit_length() - 1
        need(len(v) == 1 << n and n <= 8, "effect shape")
        raw.append(canonical(list(map(str, v))))
        expected.append(canonical(e or {"error": "effect_overflow"}))
        counts[group_name] += 1
        if e is None:
            continue
        xs = [Fraction(int(a) * 840, int(b)) for a, b in e["shapley"]]
        need(
            all(x.denominator == 1 for x in xs) and sum(xs) == 840 * (v[-1] - v[0]),
            "nonintegral shares",
        )
        inputs.append(" ".join(["A", str(n), *map(str, v)]))
        answers.append(",".join(e["dividends"]) + "|" + ",".join(map(str, xs)))
    raw_b = b"".join(raw)
    expect_b = b"".join(expected)
    if rust:
        effects, registry = native()
        compare(raw_b, expect_b, [effects], "Rust full effect records")
    queries, receipts = [], []
    for family, line, q, want in [*policies(), *windows(), *multiplies()]:
        spec, csv_text, on, cut = q
        try:
            receipt = run(parse(spec), csv_text, "test", on, cut)
            obj = json.loads(receipt)
            value = obj["outputs"][0]["value"]
            if family.startswith("ledger"):
                node = obj["graph"][0]["receipt"]["nodes"][0]
                value = f"{node['version']},{node['value']},{value}"
        except ValueError as err:
            value = str(err)
            receipt = canonical({"error": value})
        need(value == want, (family, line, value, want))
        counts[family] += 1
        counts["arithmetic_overflows"] += int(value == "overflow")
        inputs.append(line)
        answers.append(want)
        queries.append(canonical(q))
        receipts.append(receipt)
    qs, rs = b"".join(queries), b"".join(receipts)
    if rust:
        compare(qs, rs, [registry], "Rust complete registry replies")
    li, lo = stream(inputs), stream(answers)
    if lean:
        compare(
            li,
            lo,
            ["lake", "env", "lean", "--run", "Probe.lean"],
            "Lean projection",
            workdir,
        )
    else:
        print("PASS reconstructed bridge expectations only", len(answers))
    return {
        "counts": dict(counts),
        "effect_records": len(raw),
        "registry_records": len(queries),
        "lean_rows": len(inputs),
        "sha256": {
            "effect_requests": sha(raw_b),
            "effect_replies": sha(expect_b),
            "registry_requests": sha(qs),
            "registry_replies": sha(rs),
            "lean_requests": sha(li),
            "lean_replies": sha(lo),
        },
    }


if __name__ == "__main__":
    print(json.dumps(audit(True, True), indent=2))
