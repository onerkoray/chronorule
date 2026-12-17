"""Build synthetic profile data from analytical cases and the Python reference."""

import json, sys, hashlib, subprocess
from pathlib import Path
from collections import Counter

D = Path(__file__).resolve().parent
ROOT = D.parent
sys.path[:0] = [
    str(ROOT / "coalitions"),
    str(ROOT / "coalitions/tests"),
    str(ROOT / "validation"),
]
from check import canonical, expected, verify
from conformance import query, truth
from reproduce import cases as study


def need(ok, reason):
    if not ok:
        raise ValueError(reason)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def extra():
    # Supply small, hand-derived checks in addition to byte comparison.
    def one(body="input x count", a=5, b=7, target="x"):
        return query(body, [("x", a, b)], target)

    def change(q, k, before, after):
        need(before in q[k], before)
        return [v.replace(before, after) if i == k else v for i, v in enumerate(q)]

    for mode, values in [("even", [-2, -4]), ("away", [-3, -4]), ("floor", [-3, -4])]:
        body = f"input x count\nconst zero count 0\nsub debt zero x\nconst rate bps 5000\nmul z rate debt {mode}"
        yield "negative-" + mode, one(body, target="z"), values
    for u, w, t, d in [
        ("credit", "bps", 7500, [4, 5]),
        ("watt", "hour", 8, [40, 56]),
        ("kac", "dbu_per_ac", 15, [8, 10]),
    ]:
        q = one(f"input x {u}\nconst m {w} {t}\nmul z m x even", target="z")
        yield "units-" + u, change(q, 1, ",count,", "," + u + ","), d
    m = 2**127 - 1
    yield "above-js-safe", one(a=2**53, b=2**53 + 1), [2**53, 2**53 + 1]
    yield "upper-bound", one(a=m - 1, b=m), [m - 1, m]
    yield "same-amount-new-id", one(a=8, b=8), [8]
    q = one()
    yield "crlf-input", change(q, 1, "\n", "\r\n"), [5, 7]
    yield (
        "future-redaction",
        [q[0], q[1].split("\nbx,")[0] + "\n", *q[2:6], q[4], q[7]],
        [5],
    )
    yield "leap", q[:3] + ["2028-02-29", q[4], "2028-02-29", q[6], q[7]], [5, 7]
    yield (
        "multiple-outputs",
        one("input x count\nconst u count 1\nsub z x u", target="z x")[:-1] + ["z"],
        [4, 6],
    )
    yield "duplicate-id", change(q, 1, "bx,x", "ax,x"), "duplicate_id"
    yield "overlap", change(q, 1, "2026-04-01,5", ",5"), "overlap"
    yield "unknown-key", change(q, 1, "ax,x", "ax,w"), "unknown_key"
    yield "reserved", change(q, 1, "ax,x", "link.x,x"), "unknown_key"
    yield "bad-unit", change(q, 1, ",count,", ",hour,"), "unit_mismatch"
    yield "no-data", q[:1] + [q[1].splitlines()[0] + "\n"] + q[2:], "missing_input"
    yield "invalid-date", q[:3] + ["2100-02-29"] + q[4:], "invalid_day"
    yield "noncanonical", change(q, 1, ",5,count", ",05,count"), "invalid_value"
    yield "uint-overflow", one(a=m + 1), "invalid_value"
    yield (
        "bad-interval",
        change(q, 1, "2026-04-01,5", "2026-01-01,5"),
        "invalid_interval",
    )
    yield "too-early", q[:3] + ["2025-12-31"] + q[4:], "no_rule"
    yield "unused", one("input x count\nconst one count 1"), "unused"
    yield (
        "rounding-mode",
        one("input x count\nconst m bps 5000\nmul z x m up", target="z"),
        "rounding",
    )
    yield "cycle", change(q, 0, "rule test", "use x model x\nrule test"), "cycle"
    yield (
        "invalid-future",
        change(
            q,
            0,
            "end\n",
            "end\nedition z 2027-01-01 later\nnode model r 2027-01-01 -\nrule other\ninput x count\nemit x\nend\n",
        ),
        "revision_reused",
    )
    yield "recovery", one(a=9, b=10), [9, 10]


def cases():
    base = ROOT / "validation/suite"
    data = json.loads((base / "manifest.json").read_bytes())
    for c, b, a in zip(
        data["cases"],
        (base / "queries.jsonl").read_bytes().splitlines(),
        (base / "expected.jsonl").read_bytes().splitlines(),
        strict=True,
    ):
        if c["group"] == "logic":
            continue
        need(
            sha(b + b"\n") == c["request"] and sha(a + b"\n") == c["response"],
            "legacy fixture drift",
        )
        yield "history-" + c["id"], json.loads(b), json.loads(a).get("error"), a + b"\n"
    for f in range(256):
        yield f"logic-{f:03}", truth(f), [f >> m & 1 for m in range(8)], None
    for id, q, w in extra():
        yield "edge-" + id, q, w, None


def build():
    queries, replies, items = [], [], []
    for key, q, want, old in cases():
        try:
            result = expected(q)
        except ValueError as exc:
            need(str(exc) == want, (key, want, exc))
            result = {"error": want}
        else:
            need(not isinstance(want, str), key)
            if want is not None:
                need(list(map(int, result["values"])) == want, key)
        a, b = canonical(q), canonical(result)
        if old is not None:
            need(old == b, key)
        items.append(
            dict(id=key, error=result.get("error"), request=sha(a), response=sha(b))
        )
        queries.append(a)
        replies.append(b)
    qs, rs = b"".join(queries), b"".join(replies)
    manifest = dict(
        format="cr13-synthetic/1", cases=items, queries=sha(qs), replies=sha(rs)
    )
    return qs, rs, canonical(manifest)


def compare(cmd, q, a):
    out = subprocess.check_output(cmd, input=q, timeout=300)
    if out != a:
        for i, (x, y) in enumerate(zip(out.splitlines(), a.splitlines(), strict=True)):
            need(x == y, (cmd[0], i, x[:90], y[:90]))
        raise ValueError("byte mismatch")
    print(
        "PASS", Path(cmd[-1]).name, len(a.splitlines()), "exact responses", flush=True
    )


if __name__ == "__main__":
    q, a, m = build()
    for cmd in [
        [sys.argv[1]],
        ["node", str(ROOT / "validation/wasm_worker.mjs")],
        ["node", str(D / "cli.mjs"), "produce"],
    ]:
        compare(cmd, q, a)
    for f, b in zip(["queries.jsonl", "replies.jsonl", "manifest.json"], [q, a, m]):
        (D / "fixtures" / f).write_bytes(b)
    print(Counter(i["error"] for i in json.loads(m)["cases"]))
