"""Exhaust every three-factor Boolean response and exercise temporal failure modes."""

import io
import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from check import canonical, need, ref, stream, verify

from reproduce import ROOT, compile_native, sample

FIRST = "2026-01-01"
LAST = "2026-04-01"


def query(program, keys, output):
    spec = f"registry test model\nedition e {FIRST} example\nnode model r {FIRST} -\nrule test\n{program}\nemit {output}\nend\n"
    csv = ref.HEAD + "\n"
    for k, x, y in keys:
        csv += f"a{k},{k},{FIRST},,{FIRST},{LAST},{x},count,a\nb{k},{k},{FIRST},,{LAST},,{y},count,b\n"
    return [spec, csv, "test", FIRST, FIRST, FIRST, LAST, output]


def truth(bits):
    lines = [f"input {k} count" for k in "xyz"] + ["const one count 1"]
    level = []
    for i in range(8):
        lines.append(f"const t{i} count {bits >> i & 1}")
        level.append(f"t{i}")
    for k in "xyz":
        new = []
        for i in range(0, len(level), 2):
            lines.append(f"choose_ge {k}{i} {k} one {level[i + 1]} {level[i]}")
            new.append(k + str(i))
        level = new
    return query("\n".join(lines), [(k, 0, 1) for k in "xyz"], level[0])


def summed(n):
    lines = [f"input x{i} count" for i in range(n)]
    out = "x0"
    for i in range(1, n):
        lines.append(f"add y{i} {out} x{i}")
        out = f"y{i}"
    return query("\n".join(lines), [(f"x{i}", 0, 1) for i in range(n)], out)


def run(binary):
    def producer(qs):
        data = b"".join(canonical(q) for q in qs)
        return subprocess.check_output([binary], input=data).splitlines(keepends=True)

    games = list(map(truth, range(256)))
    for i, (q, r) in enumerate(zip(games, producer(games), strict=True)):
        c = verify(q, r)
        need(
            c["values"] == [str(i >> m & 1) for m in range(8)],
            "truth table orientation",
        )
        # Invert dividends and check exact reconstruction of every cell.
        d = list(map(int, c["effects"]["dividends"]))
        for m, v in enumerate(c["values"]):
            need(sum(x for j, x in enumerate(d) if j & m == j) == int(v), "inversion")
    q = sample()
    raw = producer([q])[0]
    obj = verify(q, raw)
    future = q.copy()
    future[0] += q[0][q[0].index("edition B") :].replace(
        "edition B 2026-04-01", "edition C 2026-06-01"
    )
    future[1] = (
        q[1].replace("2026-04-01,,12000", "2026-04-01,2026-05-01,12000")
        + f"z,quantity,{FIRST},,2026-05-01,,999,count,future\n"
    )
    need(producer([future])[0] == raw, "future leak")
    verify(future, raw)
    shuffled = q.copy()
    shuffled[1] = ref.HEAD + "\n" + "\n".join(reversed(q[1].splitlines()[1:])) + "\n"
    need(producer([shuffled])[0] == raw, "order")
    diamond = query("input quantity count", [("quantity", 5, 9)], "quantity")
    diamond[0] = (ROOT / "registry/examples/diamond.crp").read_text()
    diamond[-1] = "result"
    d = verify(diamond, producer([diamond])[0])
    need(len(d["factors"]) == 1 and d["values"] == ["13", "21"], "shared ancestor")
    top = summed(8)
    t = verify(top, producer([top])[0])
    need(
        len(t["values"]) == 256 and t["effects"]["shapley"] == [["1", "1"]] * 8,
        "max factors",
    )
    mismatch = q.copy()
    mismatch[0] = q[0].replace(
        "min total gross_total limit\nemit total\nend\n",
        "min total gross_total limit\nemit total gross_total\nend\n",
        1,
    )
    overflow = query(
        "input x count\ninput y count\nadd z x y",
        [("x", 2**127 - 1, 0), ("y", 0, 2**127 - 1)],
        "z",
    )
    reversed_cuts = q.copy()
    reversed_cuts[4], reversed_cuts[6] = q[6], q[4]
    bad = [
        ([], "frame"),
        (reversed_cuts, "cut_order"),
        (q[:-1] + ["no"], "unknown_output"),
        (mismatch, "incompatible_graph"),
        (overflow, "overflow"),
        (summed(9), "too_many_factors"),
    ]
    lines = producer([k for k, _ in bad] + [q])
    need(
        [json.loads(x)["error"] for x in lines[:-1]] == [e for _, e in bad]
        and lines[-1] == raw,
        "error isolation",
    )
    for bad_frame in (b"[]", b"x" * 1048576 + b"\n"):
        r = subprocess.run([binary], input=bad_frame, capture_output=True, check=False)
        need(r.returncode != 0 and r.stdout == b"", "framing")
    tampered = [raw[:-1], raw + b"\n", b'{"output":"total",' + raw[1:], b"0" * 65537]
    for key in obj:
        tampered.append(canonical(dict(obj, **{key: None})))
    for key in obj["effects"]:
        tampered.append(
            canonical(dict(obj, effects=dict(obj["effects"], **{key: None})))
        )
    for path in [
        ("values", 3),
        ("factors", 0, "from"),
        ("endpoints", 0, "sha256"),
        ("effects", "shapley", 0, 0),
    ]:
        changed = json.loads(raw)
        part = changed
        for k in path[:-1]:
            part = part[k]
        part[path[-1]] = "123456"
        tampered.append(canonical(changed))
    for item in tampered:
        try:
            verify(q, item)
        except ValueError:
            pass
        else:
            raise ValueError("tampered certificate")
    pairs = canonical(q)
    for qs, cs in [
        (b"", b""),
        (pairs, raw + raw),
        (pairs + pairs, raw),
        (pairs, raw[:-1]),
        (pairs[:-1], raw),
    ]:
        try:
            stream(io.BytesIO(qs), io.BytesIO(cs))
        except ValueError:
            pass
        else:
            raise ValueError("stream framing")
    print(
        "PASS 256 Boolean games, 2048 cells, 8-factor limit, diamond, future extension, permutation"
    )
    print(
        "PASS",
        len(tampered),
        "altered certificates, 6 rejected requests, 2 invalid frames, 5 invalid streams",
    )


if __name__ == "__main__":
    run(compile_native())
