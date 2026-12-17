"""Independent CR-Coalition checker. No Rust, WebAssembly or browser required."""

import hashlib
import json
import math
import sys
from fractions import Fraction
from itertools import permutations
from pathlib import Path

D = Path(__file__).resolve().parent
sys.path.insert(0, str(D.parent / "registry/reference"))
import check_registry as registry
from check_registry import canonical, need, ref


def sha(data):
    return hashlib.sha256(data).hexdigest()


def active(pkg, on, cut):
    ed = next((e for e in reversed(pkg[2]) if e["admitted"] <= cut), None)
    need(ed, "no_edition")
    return {n["key"]: n for n in registry.schedule(ed, on, pkg[1])}


def endpoint(pkg, ledger, identity, on, cut):
    rules = active(pkg, on, cut)
    raw = registry.run(pkg, ledger, identity, on, cut)
    receipt = json.loads(raw)
    facts = {}
    for node in receipt["graph"]:
        for item in node["receipt"]["nodes"]:
            if item["op"] == "input" and item["id"] not in node["links"]:
                facts[item["id"]] = item["value"]
    return (
        {"on": on, "cut": cut, "sha256": sha(raw)},
        rules,
        facts,
        {o["id"]: o for o in receipt["outputs"]},
    )


def evaluate(rule_set, facts, target):
    # Use the Python CR2 interpreter directly. All imported arguments are recomputed.
    outputs = {}
    for key, node in rule_set.items():
        rows = [ref.HEAD]
        for i, (name, unit) in enumerate(node["schema"].items()):
            if name in node["links"]:
                value = outputs[tuple(node["links"][name])]
            else:
                value = facts[name]
            rows.append(f"a{i},{name},2000-01-01,,2000-01-01,,{value},{unit},test")
        claim = ref.replay(
            node["spec"], "\n".join(rows) + "\n", "test", "2000-01-01", "2000-01-01"
        )
        for o in json.loads(claim)["outputs"]:
            outputs[key, o["id"]] = o["value"]
    return int(outputs[next(reversed(rule_set)), target])


def effects(v, n):
    # Explicit order averaging, distinct from the Rust subset transform.
    sums = [0] * n
    for order in permutations(range(n)):
        mask = 0
        for j in order:
            new = mask | (1 << j)
            sums[j] += v[new] - v[mask]
            mask = new
    shares = [Fraction(s, math.factorial(n)) for s in sums]
    need(sum(shares) == v[-1] - v[0], "efficiency")

    # Direct inclusion-exclusion over all subsets, including the empty one.
    def dividend(k):
        return sum(
            x * (-1) ** ((k ^ m).bit_count()) for m, x in enumerate(v) if k & m == m
        )

    # Check the producer's signed range separately from our unbounded arithmetic.
    # For each intermediate difference, hold higher bits fixed and use inclusion-exclusion.
    delta = ref.checked(v[-1] - v[0])
    d = [ref.checked(dividend(k)) for k in range(len(v))]
    for bit in range(n - 1):
        for mask in range(len(v)):
            if not mask & (1 << bit):
                continue
            bits = mask & ((1 << (bit + 1)) - 1)
            ref.checked(
                sum(
                    v[mask ^ subset] * (-1) ** subset.bit_count()
                    for subset in range(bits + 1)
                    if subset & bits == subset
                )
            )
    scale = math.lcm(*range(1, n + 1))
    scaled = [0] * n
    for mask, value in enumerate(d[1:], 1):
        piece = ref.checked(value * (scale // mask.bit_count()))
        for j in range(n):
            if mask & (1 << j):
                scaled[j] = ref.checked(scaled[j] + piece)
    total = 0
    for j, part in enumerate(scaled):
        need(Fraction(part, scale) == shares[j], "allocation")
        total = ref.checked(total + part)
    need(total == ref.checked(delta * scale), "efficiency")

    def minimal(s):
        return [k for k in sorted(s) if not any(m != k and m & k == m for m in s)]

    return {
        "delta": str(v[-1] - v[0]),
        "dividends": list(map(str, d)),
        "shapley": [[str(s.numerator), str(s.denominator)] for s in shares],
        "minimal_change": minimal({i for i, x in enumerate(v) if x != v[0]}),
        "minimal_target": minimal({i for i, x in enumerate(v) if x == v[-1]}),
    }


def expected(query):
    need(
        isinstance(query, (list, tuple))
        and len(query) == 8
        and all(isinstance(s, str) and s.isascii() for s in query),
        "frame",
    )
    spec, ledger, decision, oa, ca, ob, cb, target = query
    need(ca <= cb, "cut_order")
    pkg = registry.parse(spec)
    a, ra, xa, ya = endpoint(pkg, ledger, decision, oa, ca)
    b, rb, xb, yb = endpoint(pkg, ledger, decision, ob, cb)
    need(target in ya and target in yb, "unknown_output")
    need(ra.keys() == rb.keys() and xa.keys() == xb.keys(), "incompatible_graph")
    units = {}
    for key, node in ra.items():
        need(
            all(node[k] == rb[key][k] for k in ["schema", "outputs", "links"]),
            "incompatible_graph",
        )
        units.update(
            {k: u for k, u in node["schema"].items() if k not in node["links"]}
        )
    factors = []
    for k in sorted(xa):
        if xa[k] != xb[k]:
            factors.append(
                {"id": "fact/" + k, "from": xa[k], "to": xb[k], "unit": units[k]}
            )
    for k in sorted(ra):
        if ra[k]["rev"] != rb[k]["rev"]:
            factors.append(
                {
                    "id": "rule/" + k,
                    "from": ra[k]["rev"],
                    "to": rb[k]["rev"],
                    "unit": None,
                }
            )
    n = len(factors)
    need(n <= 8, "too_many_factors")
    values = []
    for mask in range(2**n):
        rules = ra.copy()
        facts = xa.copy()
        for i, f in enumerate(factors):
            if mask & (1 << i):
                kind, k = f["id"].split("/")
                if kind == "fact":
                    facts[k] = xb[k]
                else:
                    rules[k] = rb[k]
        values.append(evaluate(rules, facts, target))
    need(
        values[0] == int(ya[target]["value"])
        and values[-1] == int(yb[target]["value"]),
        "endpoint_mismatch",
    )
    return {
        "format": "cr-coalition/1",
        "decision": decision,
        "output": target,
        "unit": ya[target]["unit"],
        "endpoints": [a, b],
        "factors": factors,
        "values": list(map(str, values)),
        "effects": effects(values, n),
    }


def verify(query, claim):
    need(len(claim) <= 65536, "too_large")
    record = expected(query)
    need(canonical(record) == claim, "certificate_mismatch")
    return record


def stream(qs, cs):
    i = 0
    while True:
        q, c = qs.readline(1048577), cs.readline(65537)
        if not q and not c:
            break
        i += 1
        try:
            need(
                len(q) <= 1048576 and q.endswith(b"\n") and c.endswith(b"\n"), "framing"
            )
            verify(json.loads(q), c)
        except (ValueError, RecursionError) as err:
            raise ValueError(f"row {i}: {err}") from err
    need(i > 0, "empty")
    return i


if __name__ == "__main__":
    try:
        if len(sys.argv) == 4 and sys.argv[1] == "--stream":
            with open(sys.argv[2], "rb") as q, open(sys.argv[3], "rb") as c:
                print("PASS cr-coalition/1 rows", stream(q, c))
        elif len(sys.argv) == 3:
            verify(
                json.loads(ref.read(sys.argv[1], 1048576)), ref.read(sys.argv[2], 65536)
            )
            print("PASS cr-coalition/1")
        else:
            sys.exit("Usage: python coalitions/check.py [--stream] QUERY CLAIM")
    except (OSError, RecursionError, ValueError) as err:
        sys.exit("Rejected: " + str(err))
