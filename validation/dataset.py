"""Deterministic, synthetic-only conformance and scaling corpus."""

import sys
from theory import ROOT, D, canonical, need, sha

sys.path.insert(0, str(ROOT / "coalitions"))
sys.path.insert(1, str(ROOT / "coalitions/tests"))
from check import expected, ref, canonical as line
from conformance import summed, query, truth
from reproduce import sample

LINKED = """registry scaling award
edition e 2020-01-01 example
node base v1 2020-01-01 -
rule subtotal
input x0 count
input x1 count
input x2 count
input x3 count
add left x0 x1
add right x2 x3
add subtotal left right
emit subtotal
end
node pct v1 2020-01-01 -
use sub base subtotal
rule scaled
input sub count
input x4 bps
mul scaled sub x4 even
emit scaled
end
node floor v1 2020-01-01 -
use sub base subtotal
rule protected
input sub count
input x5 count
max protected sub x5
emit protected
end
node award v1 2020-01-01 -
use protected floor protected
use scaled pct scaled
rule award
input protected count
input scaled count
input x6 count
input x7 count
add combined protected scaled
min capped combined x6
add award capped x7
emit award
end
"""


def scaling(graph, n, variant):
    order = [0, 4, 5, 7, 6, 3, 1, 2]
    base = [1110, 1340, 1080, 1370, 2100, 4980, 6520, 1570]
    revised = [1630, 1230, 1270, 1050, 2875, 5410, 5890, 1460]
    spec = LINKED if graph == "diamond" else summed(8)[0]
    csv = ref.HEAD + "\n"
    for i, (x, y) in enumerate(zip(base, revised, strict=True)):
        x += variant * 7
        y -= variant * 9
        u = "bps" if graph == "diamond" and i == 4 else "count"
        for label, start, end, value in [
            ("a", "2026-01-01", "2026-04-01", x),
            ("b", "2026-04-01", "", y if i in order[:n] else x),
        ]:
            csv += f"{label}{i},x{i},2026-01-01,,{start},{end},{value},{u},example\n"
    return [
        spec,
        csv,
        "scaling",
        "2026-02-01",
        "2026-02-01",
        "2026-02-01",
        "2026-04-01",
        "award" if graph == "diamond" else "y7",
    ]


def corpus():
    for graph in ["flat", "diamond"]:
        for n in range(9):
            for variant in range(3):
                yield (
                    f"{graph}-{n}-{variant}",
                    graph,
                    n,
                    scaling(graph, n, variant),
                    None,
                )
    for bits in [0, 1, 22, 60, 96, 105, 126, 128, 129, 150, 231, 255]:
        yield f"bool-{bits:03d}", "logic", 3, truth(bits), None
    q = sample()
    yield "award", "history", 4, q, None
    perm = q.copy()
    perm[1] = ref.HEAD + "\n" + "\n".join(reversed(q[1].splitlines()[1:])) + "\n"
    yield "permuted", "history", 4, perm, None
    future = q.copy()
    future[0] += q[0][q[0].index("edition B") :].replace(
        "edition B 2026-04-01", "edition C 2026-06-01"
    )
    yield "future", "history", 4, future, None
    bad = q.copy()
    bad[0] = q[0].replace("emit total\n", "emit total gross_total\n", 1)
    too_big = query(
        "input x count\ninput y count\nadd z x y",
        [("x", 2**127 - 1, 0), ("y", 0, 2**127 - 1)],
        "z",
    )
    for code, r in [
        ("frame", []),
        ("unknown_output", q[:-1] + ["missing"]),
        ("too_many_factors", summed(9)),
        ("cut_order", q[:4] + [q[6], q[5], q[4], q[7]]),
        ("no_edition", q[:4] + ["2019-01-01"] + q[5:]),
        ("invalid_day", q[:3] + ["2026-02-30"] + q[4:]),
        ("incompatible_graph", bad),
        ("overflow", too_big),
    ]:
        yield code, "negative", None, r, code
    yield "recovery", "history", 4, q, None


def audit(write=False):
    requests = []
    answers = []
    cases = []
    for key, group, n, q, error in corpus():
        try:
            ans = expected(q)
            need(error is None and len(ans["factors"]) == n, "factors")
        except ValueError as exc:
            need(error is not None and str(exc) == error, (key, exc))
            ans = {"error": error}
        a, b = line(q), line(ans)
        cases.append(
            {"id": key, "group": group, "n": n, "request": sha(a), "response": sha(b)}
        )
        requests.append(a)
        answers.append(b)
    for key in ("flat", "diamond"):
        lengths = {
            len(row)
            for row, c in zip(requests, cases, strict=True)
            if c["group"] == key
        }
        need(len(lengths) == 1, "variable frame length")
    need(len({c["id"] for c in cases}) == len(cases), "case identity")
    manifest = {
        "format": "cr11-suite/1",
        "cases": cases,
        "queries": sha(b"".join(requests)),
        "expected": sha(b"".join(answers)),
    }
    for name, data in [
        ("queries.jsonl", b"".join(requests)),
        ("expected.jsonl", b"".join(answers)),
        ("manifest.json", canonical(manifest)),
    ]:
        p = D / "suite" / name
        if write:
            p.write_bytes(data)
        need(p.read_bytes() == data, "suite mismatch " + name)
    print("PASS synthetic fixtures", len(cases))
    return manifest


if __name__ == "__main__":
    audit("--freeze" in sys.argv)
