"""Enumerate coefficients of every checked linear form in effects::analyze."""

import hashlib
import math

MAX = (1 << 127) - 1


def forms(n):
    # Coordinates of each intermediate in the basis of mask-indexed table values.
    size = 1 << n
    denom = math.lcm(*range(1, n + 1))
    rows = [[int(i == j) for j in range(size)] for i in range(size)]

    def sub(x, y):
        return [a - b for a, b in zip(x, y, strict=True)]

    def add(x, y):
        return [a + b for a, b in zip(x, y, strict=True)]

    yield "input.0", rows[0]
    delta = sub(rows[-1], rows[0])
    yield "delta", delta
    for i in range(n):
        for mask in range(size):
            if mask & (1 << i):
                rows[mask] = sub(rows[mask], rows[mask ^ (1 << i)])
                yield f"difference.{i}.{mask}", rows[mask]
    shares = [[0] * size for _ in range(n)]
    for mask, row in enumerate(rows[1:], 1):
        piece = [c * (denom // mask.bit_count()) for c in row]
        yield f"scaled.{mask}", piece
        for i in range(n):
            if mask & (1 << i):
                shares[i] = add(shares[i], piece)
                yield f"share.{i}.{mask}", shares[i]
    total = [0] * size
    for i, row in enumerate(shares):
        total = add(total, row)
        yield f"sum.{i}", total
    final = [c * denom for c in delta]
    if total != final:
        raise ValueError("coefficient efficiency")
    yield "scaled_delta", final


def profile(n):
    largest = 0
    h = hashlib.sha256()
    for count, (label, vector) in enumerate(forms(n), 1):
        h.update((label + " " + ",".join(map(str, vector)) + "\n").encode())
        weight = sum(map(abs, vector))
        if weight > largest:
            largest = weight
            where = label
            coeff = vector
    return {
        "n": n,
        "forms": count,
        "largest_norm": largest,
        "first_maximum": where,
        "coefficients": coeff,
        "bound": str(MAX // largest),
        "forms_sha256": h.hexdigest(),
    }


def edge(p, extra=0):
    amplitude = int(p["bound"]) + extra
    return [amplitude * ((x > 0) - (x < 0)) for x in p["coefficients"]]
