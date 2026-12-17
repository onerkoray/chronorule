"""Independent CR2 preview checker. Python standard library only."""

import argparse
import datetime as dt
import hashlib
import json
import re
import sys
from fractions import Fraction
from itertools import combinations
from pathlib import Path

VERSION = "0.4.0-preview.1"
HEAD = "id,key,valid_from,valid_until,known_from,known_until,value,unit,source"
UNITS = {"kac", "dbu_per_ac", "kbu", "credit", "bps", "count", "wh", "watt", "hour"}
PAIRS = {
    frozenset(k.split()): v
    for k, v in [
        ("bps credit", ("credit", 10000)),
        ("bps count", ("count", 10000)),
        ("hour watt", ("wh", 1)),
        ("kac dbu_per_ac", ("kbu", 10)),
    ]
}


def need(ok, reason):
    if not ok:
        raise ValueError(reason)


def digest(text):
    return hashlib.sha256(text.encode("ascii")).hexdigest()


def canonical(record):
    return (json.dumps(record, separators=(",", ":"), sort_keys=True) + "\n").encode(
        "ascii"
    )


def day(s):
    try:
        d = dt.date.fromisoformat(s)
    except ValueError:
        raise ValueError("invalid_day") from None
    need(d.isoformat() == s, "invalid_day")
    return d.toordinal()


def token(s):
    need(re.fullmatch(r"[A-Za-z0-9._-]{1,64}", s), "invalid_token")


def symbol(s):
    need(re.fullmatch(r"[a-z][a-z0-9_]{0,31}", s), "invalid_name")


def integer(s):
    need(re.fullmatch(r"0|[1-9][0-9]{0,38}", s) and int(s) < 2**127, "invalid_value")
    return int(s)


def checked(n):
    need(-(2**127) <= n < 2**127, "overflow")
    return n


def lines(text):
    # Match Rust str::lines, including a bare CR at the end of a final line.
    chunks = text.split("\n")
    return [s.removesuffix("\r") for s in chunks[:-1]] + (
        [chunks[-1]] if chunks[-1] else []
    )


def compile_rule(spec):
    need(len(spec.encode()) <= 8192, "too_large")
    need(spec.isascii(), "syntax")
    rows = [re.findall(r"[^ \t\r\f]+", ln) for ln in lines(spec)]
    need(3 <= len(rows) <= 66, "program_size")
    need(len(rows[0]) == 2 and rows[0][0] == "rule", "syntax")
    symbol(rows[0][1])
    plan = {}
    schema = {}

    def ref(name):
        need(name in plan, "undefined")
        return plan[name]["unit"]

    for row in rows[1:-1]:
        need(len(row) >= 2, "syntax")
        op, name, *args = row
        symbol(name)
        need(name not in plan, "duplicate_name")
        node = {"op": op, "id": name, "args": []}
        if (op, len(args)) in (("input", 1), ("const", 2)):
            unit = args[0]
            need(unit in UNITS, "unknown_unit")
            if op == "input":
                schema[name] = unit
            else:
                node["value"] = str(integer(args[1]))
        elif op == "mul" and len(args) == 3:
            x, y, mode = args
            dims = frozenset([ref(x), ref(y)])
            need(dims in PAIRS, "unit_mismatch")
            unit, d = PAIRS[dims]
            need(mode in ("floor", "even", "away"), "rounding")
            node.update(args=[x, y], divisor=str(d), round=mode)
        elif (op in ("add", "sub", "min", "max") and len(args) == 2) or (
            op == "choose_ge" and len(args) == 4
        ):
            dims = list(map(ref, args))
            need(dims[0] == dims[1] and dims[-1] == dims[-2], "unit_mismatch")
            unit = dims[-1]
            node["args"] = args
        else:
            raise ValueError("syntax")
        node["unit"] = unit
        plan[name] = node
    end = rows[-1]
    need(2 <= len(end) <= 9 and end[0] == "emit" and schema, "outputs")
    names = end[1:]
    for k in names:
        ref(k)
    need(len(set(names)) == len(names), "outputs")
    reachable = set(names)
    for k in reversed(plan):
        if k in reachable:
            reachable.update(plan[k]["args"])
    need(len(plan) == len(reachable), "unused")
    return (
        rows[0][1],
        digest("".join(" ".join(r) + "\n" for r in rows)),
        plan,
        schema,
        names,
    )


def select(csv, schema, on, cut):
    need(len(csv.encode()) <= 524288, "too_large")
    rows = lines(csv)
    need(rows and rows[0] == HEAD, "header")
    admitted = {}
    boxes = []
    infinity = dt.date.max.toordinal() + 1
    for i, row in enumerate(rows[1:]):
        need(i < 1024, "too_many_rows")
        f = row.split(",")
        need(
            len(f) == 9
            and len(row) <= 320
            and row.isascii()
            and "\r" not in row
            and "\0" not in row,
            "row_format",
        )
        k = day(f[4])
        if k > cut:
            continue
        token(f[0])
        token(f[8])
        need(f[1] in schema, "unknown_key")
        need(f[7] == schema[f[1]], "unit_mismatch")
        v = day(f[2])
        ve = day(f[3]) if f[3] else infinity
        need(v < ve, "invalid_interval")
        ke = day(f[5]) if f[5] else infinity
        need(k < ke, "invalid_interval")
        if ke > cut:
            f[5] = ""
            ke = infinity
        integer(f[6])
        need(f[0] not in admitted, "duplicate_id")
        admitted[f[0]] = f
        boxes.append((f[1], v, ve, k, ke, f))
    need(admitted, "missing_input")
    for a, b in combinations(boxes, 2):
        if a[0] == b[0]:
            need(
                max(a[1], b[1]) >= min(a[2], b[2])
                or max(a[3], b[3]) >= min(a[4], b[4]),
                "overlap",
            )
    picked = {
        key: f for key, v, ve, k, ke, f in boxes if v <= on < ve and k <= cut < ke
    }
    view = HEAD + "\n" + "".join(",".join(admitted[k]) + "\n" for k in sorted(admitted))
    return digest(view), picked


def replay(spec, csv, decision, on, cut):
    rule, rule_hash, plan, schema, names = compile_rule(spec)
    token(decision)
    snap, picked = select(csv, schema, day(on), day(cut))
    for name, node in plan.items():
        args = node["args"]
        vals = [int(plan[k]["value"]) for k in args]
        op = node["op"]
        if op == "input":
            need(name in picked, "missing_input")
            f = picked[name]
            node.update(
                version=f[0], source=f[8], valid=f[2:4], known=f[4:6], value=f[6]
            )
        elif op == "mul":
            prod = checked(vals[0] * vals[1])
            q = Fraction(prod, int(node["divisor"]))
            if node["round"] == "even":
                result = round(q)
            elif node["round"] == "floor":
                result = q // 1
            else:
                result = (-1 if prod < 0 else 1) * ((abs(q) + Fraction(1, 2)) // 1)
            node.update(product=str(prod), value=str(result))
        elif op == "choose_ge":
            key = args[2 if vals[0] >= vals[1] else 3]
            node.update(selected=key, value=plan[key]["value"])
        elif op != "const":
            a, b = vals
            node["value"] = str(
                checked(
                    {"add": a + b, "sub": a - b, "min": min(a, b), "max": max(a, b)}[op]
                )
            )
    outputs = [{k: plan[name][k] for k in ("id", "unit", "value")} for name in names]
    return canonical(
        {
            "format": "cr2-preview/1",
            "engine": VERSION,
            "rule": rule,
            "rule_sha256": rule_hash,
            "snapshot_sha256": snap,
            "decision": decision,
            "on": on,
            "cut": cut,
            "nodes": list(plan.values()),
            "outputs": outputs,
        }
    )


def read(p, n):
    with Path(p).open("rb") as f:
        b = f.read(n + 1)
    need(len(b) <= n, "too_large")
    return b


def verify(spec, csv, decision, on, cut, claim):
    need(len(claim) <= 131072, "too_large")
    need(replay(spec, csv, decision, on, cut) == claim, "receipt_mismatch")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("spec", "ledger", "decision", "on", "cut", "claim"):
        parser.add_argument(name)
    a = parser.parse_args()
    try:
        verify(
            read(a.spec, 8192).decode(),
            read(a.ledger, 524288).decode(),
            a.decision,
            a.on,
            a.cut,
            read(a.claim, 131072),
        )
    except (OSError, ValueError) as exc:
        print("ERROR", exc, file=sys.stderr)
        return 2
    print("VERIFIED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
