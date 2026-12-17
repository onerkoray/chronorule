"""Independent CR1 checker. Python 3.11+, standard library only."""

import argparse
import json
import re
import sys
from datetime import date
from fractions import Fraction
from hashlib import sha256
from pathlib import Path

HEAD = "id,key,valid_from,valid_until,known_from,known_until,value,unit,source"
MAX = 2**127 - 1
TOKEN = re.compile(r"[a-zA-Z0-9_.-]{1,64}")
VERSION = "0.1.0-alpha.3"
LEGACY = "0.1.0-alpha.1"
PREVIOUS = "0.1.0-alpha.2"


def need(ok, reason):
    if not ok:
        raise ValueError(reason)


def read(path, limit):
    with Path(path).open("rb") as f:
        raw = f.read(limit + 1)
    need(len(raw) <= limit, "too_large")
    return raw


def day(text):
    need(re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", text), "invalid_day")
    try:
        return date.fromisoformat(text)
    except ValueError:
        raise ValueError("invalid_day") from None


def bounds(start, end):
    a, b = (
        day(start).toordinal(),
        day(end).toordinal() if end else date.max.toordinal() + 1,
    )
    need(a < b, "invalid_interval")
    return a, b


def overlap(a, b):
    return max(a[0], b[0]) < min(a[1], b[1])


def selection(raw, on, cut):
    need(len(raw) <= 524288, "too_large")
    t, k = day(on).toordinal(), day(cut).toordinal()
    lines = raw.decode("utf8").replace("\r\n", "\n").removesuffix("\n").split("\n")
    need(lines[0] == HEAD, "header")
    groups = {"rate": [], "basis": []}
    prefix = {}
    for i, line in enumerate(lines[1:]):
        need(i < 1024, "too_many_rows")
        cols = line.split(",")
        need(len(line) <= 320 and line.isascii() and len(cols) == 9, "row_format")
        ident, key, start, end, admit, retire, s, unit, source = cols
        if day(admit).toordinal() > k:
            continue
        need(TOKEN.fullmatch(ident) and TOKEN.fullmatch(source), "invalid_token")
        need(key in groups, "unknown_key")
        need(unit == {"rate": "bps", "basis": "credit"}[key], "unit_mismatch")
        v = bounds(start, end)
        h = bounds(admit, retire)
        if h[1] > k:
            cols[5] = ""
        need(re.fullmatch(r"0|[1-9][0-9]*", s) and int(s) <= MAX, "invalid_value")
        need(ident not in prefix, "duplicate_id")
        prefix[ident] = ",".join(cols)
        groups[key].append(
            (
                v,
                h,
                {
                    "id": key,
                    "version": ident,
                    "source": source,
                    "unit": unit,
                    "value": s,
                },
            )
        )
    for items in groups.values():
        for i, (v, h, _) in enumerate(items):
            for w, g, _ in items[:i]:
                need(not (overlap(v, w) and overlap(h, g)), "overlap")
    selected = []
    for key, items in groups.items():
        active = [leaf for v, h, leaf in items if v[0] <= t < v[1] and h[0] <= k < h[1]]
        need(len(active) == 1, "missing_" + key)
        selected.extend(active)
    view = "\n".join([HEAD] + [prefix[i] for i in sorted(prefix)]) + "\n"
    return selected, view.encode("ascii")


def canonical(obj):
    return (
        json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True) + "\n"
    ).encode("ascii")


def replay(raw, decision, on, cut, *, engine=VERSION):
    need(engine in (VERSION, PREVIOUS, LEGACY), "unknown_engine")
    need(TOKEN.fullmatch(decision), "invalid_token")
    leaves, view = selection(raw, on, cut)
    product = int(leaves[0]["value"]) * int(leaves[1]["value"])
    need(product <= MAX, "overflow")
    result = str(round(Fraction(product, 10000)))
    graph = {
        "profile": "service-credit/1",
        "nodes": leaves
        + [
            {
                "id": "product",
                "op": "multiply",
                "args": ["rate", "basis"],
                "unit": "bps.credit",
                "value": str(product),
            },
            {
                "id": "result",
                "op": "divide",
                "args": ["product"],
                "denominator": "10000",
                "round": "nearest_even",
                "unit": "credit",
                "value": result,
            },
        ],
    }
    return {
        "format": "cr1",
        "engine": engine,
        "decision": decision,
        "on": on,
        "cut": cut,
        "snapshot_sha256": sha256(view).hexdigest(),
        "computation_sha256": sha256(canonical(graph)).hexdigest(),
        "computation": graph,
        "result": result,
    }


def verify(raw, decision, on, cut, claim, *, engine=VERSION):
    need(len(claim) <= 16384, "too_large")
    need(
        claim == canonical(replay(raw, decision, on, cut, engine=engine)),
        "receipt_mismatch",
    )


def comparison(raw, decision, on, early, late, *, engine=VERSION):
    a, b = [replay(raw, decision, on, k, engine=engine) for k in (early, late)]
    need(day(early) < day(late), "invalid_comparison")
    ar, af = a["computation"]["nodes"][:2]
    br, bf = b["computation"]["nodes"][:2]

    def cross(x, y):
        product = int(x["value"]) * int(y["value"])
        return (
            {"value": str(round(Fraction(product, 10000)))}
            if product <= MAX
            else {"error": "overflow"}
        )

    def changed(x, y):
        return {key: x[key] != y[key] for key in ("version", "value", "source")}

    u, v = cross(ar, bf), cross(br, af)
    base = int(a["result"])
    delta = int(b["result"]) - base
    if "error" in u or "error" in v:
        terms = {"status": "unsupported_mixed_cell"}
    else:
        rule, fact = int(v["value"]) - base, int(u["value"]) - base
        terms = {
            "status": "ok",
            "rule": str(rule),
            "fact": str(fact),
            "interaction": str(delta - rule - fact),
        }
    return {
        "format": "cr1-diff",
        "earlier": a,
        "later": b,
        "delta": str(delta),
        "terms": terms,
        "mixed": {"old_rule_new_fact": u, "new_rule_old_fact": v},
        "changes": {
            "rate": changed(ar, br),
            "basis": changed(af, bf),
            "result": delta != 0,
        },
    }


def verify_diff(raw, decision, on, early, late, claim, *, engine=VERSION):
    need(len(claim) <= 16384, "too_large")
    need(
        claim == canonical(comparison(raw, decision, on, early, late, engine=engine)),
        "receipt_mismatch",
    )


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for field in ("ledger", "decision", "on", "cut", "receipt"):
        p.add_argument(field)
    p.add_argument("--later", help="Later cut for a full CR1 diff")
    p.add_argument(
        "--engine",
        choices=(VERSION, PREVIOUS, LEGACY),
        default=VERSION,
        help="Expected producer version supplied by the reviewer",
    )
    a = p.parse_args()
    try:
        args = read(a.ledger, 524288), a.decision, a.on, a.cut
        claim = read(a.receipt, 16384)
        if a.later is None:
            verify(*args, claim, engine=a.engine)
        else:
            verify_diff(*args, a.later, claim, engine=a.engine)
    except (ValueError, OSError) as e:
        print("ERROR", str(e) if type(e) is ValueError else "input_io", file=sys.stderr)
        return 2
    print("VERIFIED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
