"""Deterministic differential checks over the full signed i128 input range."""

import argparse
import json
import subprocess
from collections import Counter
from fractions import Fraction
from hashlib import sha256
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GOLD = ROOT / "tests/numeric.json"
L = -(1 << 127)
H = (1 << 127) - 1
EDGES = (
    L,
    L + 1,
    -H // 2,
    -10001,
    -10000,
    -5001,
    -5000,
    -4999,
    -3,
    -2,
    -1,
    0,
    1,
    2,
    3,
    4999,
    5000,
    5001,
    9999,
    10000,
    10001,
    H // 2,
    H - 1,
    H,
)
COUNT = 65536


def vector(i):
    def word(n):
        return int.from_bytes(sha256(f"CR3/{i}/{n}".encode()).digest()[:16], "big")

    x, y, z, t = [word(j) for j in range(4)]
    choose = lambda n: EDGES[n % len(EDGES)]
    k = i % 16
    if k == 0:
        return 0, choose(x), choose(y)
    if k == 1:
        return 0, L + x, L + y
    if k == 2:
        return 0, L + x, (y & H) or 1
    if k == 3:
        return 0, L + x, ((y % 10000) + 1)
    if k == 4:
        d = 2 * (1 + y % (1 << 60))
        return 0, (x % (1 << 62) - (1 << 61)) * d + d // 2 + z % 3 - 1, d
    if k == 5:
        return 0, choose(x), 1 + y % (1 << 126)
    if k == 6:
        return 1, L + x, L + y
    if k == 7:
        return 1, choose(x), choose(y)
    if k in (8, 9):
        f = 2 + y % (1 << 80)
        return 1, H // f + (k - 8), f
    if k == 10:
        return 1, x % (1 << 64), y % (1 << 64)
    if k == 11:
        return 1, 1, (y % (1 << 108)) * 10000 + 5000 + (z % 3 - 1)
    if k == 12:
        return 2, choose(x), choose(y), choose(z), choose(t)
    if k == 13:
        return 2, x % 20000, y % (1 << 96), z % 20000, t % (1 << 96)
    if k == 14:
        a, b = 2 + x % 80000, 1 + y % 80000
        return 2, a, H // a, b, H // b
    return 2, x % 5000, y % 20000, z % 5000, t % 20000


def value(r, f):
    if min(r, f) < 0:
        return "negative_input"
    product = r * f
    if product > H:
        return "overflow"
    return round(Fraction(product, 10000))


def expected(row):
    op, x, y, *extra = row
    if op == 0:
        return str(round(Fraction(x, y))) if y > 0 else "invalid_divisor"
    a = value(x, y)
    if op == 1 or isinstance(a, str):
        return str(a)
    z, t = extra
    d = value(z, t)
    if isinstance(d, str):
        return d
    b, c = value(x, t), value(z, y)
    terms = (
        "unavailable"
        if isinstance(b, str) or isinstance(c, str)
        else f"{c - a} {b - a} {d + a - b - c}"
    )
    return f"{a} {b} {c} {d} {d - a} {terms}"


def run(binary=None, one=None):
    lines = []
    wanted = []
    counts = Counter()
    for i in range(COUNT) if one is None else [one]:
        row = vector(i)
        answer = expected(row)
        lines.append(" ".join(map(str, row)))
        wanted.append(answer)
        status = (
            answer
            if answer in {"negative_input", "invalid_divisor", "overflow"}
            else "mixed_overflow"
            if answer.endswith("unavailable")
            else "ok"
        )
        counts[f"{('round', 'evaluate', 'compare')[row[0]]}.{status}"] += 1
    data = ("\n".join(lines) + "\n").encode()
    target = ("\n".join(wanted) + "\n").encode()
    if binary is not None:
        got = subprocess.run(
            [binary], input=data, capture_output=True, timeout=90, check=True
        ).stdout
        if got != target:
            for n, (a, b) in enumerate(
                zip(wanted, got.decode().splitlines(), strict=False)
            ):
                if a != b:
                    raise ValueError(
                        f"case {n if one is None else one}, input {lines[n]}, expected {a}, got {b}"
                    )
            raise ValueError("Different response length or line endings")
    if one is not None:
        print(lines[0], "->", wanted[0])
    return {
        "count": len(lines),
        "cases": dict(sorted(counts.items())),
        "input_sha256": sha256(data).hexdigest(),
        "answers_sha256": sha256(target).hexdigest(),
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("binary", type=Path)
    p.add_argument("--case", type=int)
    args = p.parse_args()
    if args.case is not None and not 0 <= args.case < COUNT:
        p.error("case must be in 0..65535")
    result = run(args.binary.resolve(), args.case)
    if args.case is None:
        if result != json.loads(GOLD.read_bytes()):
            raise ValueError("Numeric corpus changed")
        print("PASS", COUNT, "differential arithmetic probes", result["answers_sha256"])
