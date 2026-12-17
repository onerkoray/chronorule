"""Independent verifier. Takes a trusted nine-field query and one untrusted CR-Margin claim."""

import hashlib
import json
import re
import sys
from fractions import Fraction
from itertools import product
from pathlib import Path

D = Path(__file__).resolve().parent
sys.path.insert(0, str(D.parent / "rules/reference"))
import check_rule as cr
from check_rule import need


def number(s):
    need(isinstance(s, str) and re.fullmatch(r"0|[1-9][0-9]{0,38}", s), "integer")
    return cr.checked(int(s))


def scaled(p, n):
    v = Fraction(p, int(n["divisor"]))
    if n["round"] == "even":
        return round(v)
    if n["round"] == "floor":
        return v // 1
    return (-1 if v < 0 else 1) * ((abs(v) + Fraction(1, 2)) // 1)


def enclosure(nodes, changed, target, pair):
    # Candidate extrema at corners. For an uncertain comparison include both branches.
    bounds = {}
    for n in nodes:
        key = n["id"]
        op = n["op"]
        args = [bounds[i] for i in n["args"]]
        if key == changed:
            values = pair
        elif op in ("const", "input"):
            values = [int(n["value"])]
        elif op == "choose_ge":
            a, b, t, f = args
            values = list(t if max(a) >= min(b) else ()) + list(
                f if min(a) < max(b) else ()
            )
        else:
            values = []
            for a, b in product(*args):
                if op == "mul":
                    raw = a * b
                    if not -(1 << 127) <= raw < 1 << 127:
                        return None
                    v = scaled(raw, n)
                else:
                    v = {
                        "min": min(a, b),
                        "max": max(a, b),
                        "sub": a - b,
                        "add": a + b,
                    }[op]
                if not -(1 << 127) <= v < 1 << 127:
                    return None
                values.append(v)
        bounds[key] = min(values), max(values)
    return bounds[target]


def verify(query, claim):
    need(
        isinstance(query, (list, tuple))
        and len(query) == 9
        and all(isinstance(q, str) for q in query),
        "query",
    )
    need(len(claim) <= 4096, "size")
    try:
        obj = json.loads(claim)
    except (ValueError, RecursionError) as exc:
        raise ValueError("claim") from exc
    need(
        isinstance(obj, dict)
        and isinstance(obj.get("stable"), list)
        and len(obj["stable"]) == 2,
        "shape",
    )
    low, high = map(number, obj["stable"])
    changed, target = query[5:7]
    a, b = map(number, query[7:])
    raw = cr.replay(*query[:5])
    r = json.loads(raw)
    facts = {n["id"]: int(n["value"]) for n in r["nodes"] if n["op"] == "input"}
    outputs = {n["id"]: int(n["value"]) for n in r["outputs"]}
    need(changed in facts and target in outputs, "port")
    x, y = facts[changed], outputs[target]
    need(a <= low <= x <= high <= b, "containment")

    def bounds(l, h):
        return enclosure(r["nodes"], changed, target, (l, h))

    def adjacent(z):
        if z < a or z > b:
            return None
        result = bounds(z, z)
        need(
            result is not None and result[0] == result[1] and result[0] != y, "boundary"
        )
        return {"x": str(z), "y": str(result[0])}

    expected = {
        "format": "cr-margin/1",
        "receipt_sha256": hashlib.sha256(raw).hexdigest(),
        "input": changed,
        "output": target,
        "x": str(x),
        "y": str(y),
        "domain": list(query[7:]),
        "stable": [str(low), str(high)],
        "below": adjacent(low - 1),
        "above": adjacent(high + 1),
    }
    need(cr.canonical(expected) == claim, "certificate_mismatch")
    # Verify the asserted interval as a whole. Do not search outward from x.
    todo = [(low, high)]
    for _ in range(32768):
        if not todo:
            return expected
        l, h = todo.pop()
        if bounds(l, h) == (y, y):
            continue
        need(l < h, "interior")
        width = (h - l + 3) // 3
        todo.extend((k, min(k + width - 1, h)) for k in range(l, h + 1, width))
    raise ValueError("inconclusive")


def verify_stream(requests, claims):
    count = 0
    while True:
        q = requests.readline(1048577)
        c = claims.readline(4097)
        if not q and not c:
            break
        count += 1
        try:
            need(
                len(q) <= 1048576 and q.endswith(b"\n") and c.endswith(b"\n"), "framing"
            )
            verify(json.loads(q), c)
        except (RecursionError, ValueError) as exc:
            raise ValueError(f"row {count}: {exc}") from exc
    need(count > 0, "empty stream")
    return count


if __name__ == "__main__":
    try:
        if len(sys.argv) == 4 and sys.argv[1] == "--stream":
            with open(sys.argv[2], "rb") as queries, open(sys.argv[3], "rb") as claims:
                print("PASS cr-margin/1 rows", verify_stream(queries, claims))
        elif len(sys.argv) == 3:
            verify(
                json.loads(cr.read(sys.argv[1], 1048576)), cr.read(sys.argv[2], 4096)
            )
            print("PASS cr-margin/1")
        else:
            sys.exit("Usage: python margins/check.py [--stream] QUERY CLAIM")
    except (OSError, ValueError, RecursionError) as exc:
        sys.exit("Rejected: " + str(exc))
