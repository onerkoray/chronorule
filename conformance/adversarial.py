"""Deterministic changes to claims and to their supplied context."""

import json, subprocess
from vectors import D, ROOT, need, sha, canonical, verify


def leaves(x, path=()):
    if isinstance(x, (dict, list)):
        for k, y in x.items() if isinstance(x, dict) else enumerate(x):
            yield from leaves(y, path + (k,))
    else:
        yield path


def trials():
    base = ROOT / "coalitions/examples"
    q = json.loads((base / "award.query.json").read_bytes())
    raw = (base / "award.claim.json").read_bytes()
    yield "positive", q, raw, True
    for path in leaves(json.loads(raw)):
        obj = json.loads(raw)
        node = obj
        for k in path[:-1]:
            node = node[k]
        v = node[path[-1]]
        node[path[-1]] = v + 1 if type(v) is int else "1" if v != "1" else "2"
        yield "leaf/" + "/".join(map(str, path)), q, canonical(obj), False
    t = json.loads(raw)
    t["effects"]["shapley"][0][0] = "-49"
    t["effects"]["shapley"][1][0] = "247"
    yield "unchanged-total", q, canonical(t), False
    t = json.loads(raw)
    t["effects"]["shapley"][0] = ["-100", "2"]
    yield "unreduced-fraction", q, canonical(t), False
    t = json.loads(raw)
    t["values"][3], t["values"][5] = t["values"][5], t["values"][3]
    yield "swapped-inner-cells", q, canonical(t), False
    t = json.loads(raw)
    t["effects"]["minimal_change"] = [1, 2, 3, 8]
    yield "nonminimal-superset", q, canonical(t), False
    for label, b in [
        ("duplicate-member", b'{"decision":"demo",' + raw[1:]),
        ("missing-lf", raw[:-1]),
        ("extra-lf", raw + b"\n"),
        ("crlf", raw[:-1] + b"\r\n"),
        ("bom", b"\xef\xbb\xbf" + raw),
        ("utf8", b"\xff" + raw),
        ("empty", b""),
        ("extra-space", b" " + raw),
        ("zero-byte", raw + b"\0"),
        ("size", b"x" * 65537),
    ]:
        yield label, q, b, False
    for label, key, a, b in [
        ("different-source", 1, "initial", "alternate"),
        ("different-prefix", 0, "example.first", "example.other"),
        ("other-day", 3, "02-01", "02-02"),
        ("later-cut", 6, "04-01", "04-02"),
    ]:
        altered = q.copy()
        need(a in q[key], label)
        altered[key] = q[key].replace(a, b)
        yield label, altered, raw, False
    reordered = q.copy()
    rows = q[1].splitlines()
    reordered[1] = "\n".join([rows[0], *reversed(rows[1:])]) + "\n"
    yield "row-order", reordered, raw, True
    future = q.copy()
    future[0] += q[0][q[0].index("edition B") :].replace(
        "edition B 2026-04-01", "edition C 2027-04-01"
    )
    yield "future-extension", future, raw, True
    yield "recovery", q, raw, True


def run(binary=None):
    requests = bytearray()
    expected = bytearray()
    records = []
    for name, q, b, want in trials():
        try:
            verify(q, b)
        except ValueError as e:
            need(str(e) in ("too_large", "certificate_mismatch"), str(e))
            ok = False
        else:
            ok = True
        need(ok == want, ("Python", name))
        requests += canonical([q, list(b)])
        expected += canonical(ok)
        records.append(
            dict(case=name, query=sha(canonical(q)), claim=sha(b), accept=ok)
        )
    for cmd in [["node", str(D / "tests/controls.mjs")]] + (
        [[str(binary)]] if binary else []
    ):
        r = subprocess.check_output(cmd, input=bytes(requests), timeout=90)
        need(r == expected, "rejection results " + cmd[0])
    print("PASS", len(records) - 4, "rejections and 4 acceptance controls", flush=True)
    return canonical(records)
