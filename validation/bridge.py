"""Compare the actual Rust effect kernel with independent finite table oracles."""

import json
import math
import os
import subprocess
import sys
from collections import Counter
from fractions import Fraction
from pathlib import Path

from envelope import MAX, edge, profile
from theory import D, ROOT, canonical, need, sha

C = ROOT / "coalitions"
sys.path.insert(0, str(C))
from check import effects, canonical as line


def native():
    def cargo(*args):
        return subprocess.check_output(["cargo", *args, "--locked", "--offline"], cwd=C)

    subprocess.run(["cargo", "fmt", "--check"], cwd=C, check=True)
    cargo("test")
    cargo("build", "--release", "--bin", "crcoalition", "--example", "cr11_probe")
    dest = (
        Path(json.loads(cargo("metadata", "--format-version", "1"))["target_directory"])
        / "release"
    )
    ext = ".exe" if os.name == "nt" else ""
    return dest / ("crcoalition" + ext), dest / "examples" / ("cr11_probe" + ext)


def unit(n, t):
    """Characteristic table at a single mask. Exact formulas without the production transform."""
    size = 1 << n
    k = t.bit_count()
    xs = []
    for j in range(n):
        contains = bool(t & (1 << j))
        r = k - int(contains)
        a = Fraction(1 if contains else -1, n * math.comb(n - 1, r))
        xs.append([str(a.numerator), str(a.denominator)])
    delta = int(t == size - 1) - int(t == 0)
    # If t=0 every nonempty mask is different. Otherwise only t differs.
    changed = [1 << i for i in range(n)] if t == 0 else [t]
    return {
        "delta": str(delta),
        "dividends": [
            str((-1) ** (j.bit_count() - k)) if j & t == t else "0" for j in range(size)
        ],
        "minimal_change": changed,
        "minimal_target": changed if delta else [0],
        "shapley": xs,
    }


def tables():
    for n in range(9):
        p = profile(n)
        for t in range(1 << n):
            yield "basis", n, t, [int(i == t) for i in range(1 << n)]
        yield "safe", n, 0, edge(p)
        yield "negative", n, 0, [-x for x in edge(p)]
        if n:
            yield "overflow", n, 0, edge(p, 1)
        for seed in range(12):
            v = []
            for i in range(1 << n):
                word = int(sha(f"CR-11/{n}/{seed}/{i}".encode())[:16], 16)
                v.append(word % 5 - 2 if seed < 6 else word - (1 << 63))
            yield "signed", n, seed, v
    yield "min_i128", 1, 0, [0, -MAX - 1]
    yield "min_i128", 0, 0, [-MAX - 1]
    yield "overflow", 1, 1, [-MAX - 1, MAX]


def audit(exe=None, freeze=False):
    items = list(tables())
    inputs = b"".join(line(list(map(str, v))) for _, _, _, v in items)
    if exe:
        got = subprocess.check_output([exe], input=inputs).splitlines(keepends=True)
        need(len(got) == len(items), "probe coverage")
    checks = []
    for i, (kind, n, seed, v) in enumerate(items):
        if kind == "basis":
            want = unit(n, seed)
        else:
            try:
                want = effects(v, n)
            except ValueError as e:
                need(str(e) == "overflow", str(e))
                want = {"error": "effect_overflow"}
        need(("error" in want) == (kind == "overflow"), (kind, n, seed))
        expected = line(want)
        if exe:
            need(got[i] == expected, ("bridge disagreement", kind, n, seed))
        checks.append(expected)
    record = {
        "total": len(items),
        "kinds": dict(Counter(x[0] for x in items)),
        "inputs": sha(inputs),
        "outputs": sha(b"".join(checks)),
        "source": sha((C / "src/effects.rs").read_bytes()),
        "probe": sha((C / "examples/cr11_probe.rs").read_bytes()),
    }
    path = D / "results/bridge.json"
    if freeze:
        need(exe, "require native probe")
        path.write_bytes(canonical(record))
    need(path.read_bytes() == canonical(record), "bridge evidence drift")
    print(
        "PASS",
        "Rust vs Python" if exe else "Python reference and archived digests",
        record["total"],
        "effect tables",
    )
    return record


if __name__ == "__main__":
    audit(native()[1], "--freeze" in sys.argv)
