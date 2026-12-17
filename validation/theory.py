"""Generate quantifier-free checks for the CR-10 effect table, with separate controls."""

import hashlib
import json
import math
import sys
from pathlib import Path

from envelope import MAX, edge, profile

D = Path(__file__).resolve().parent
ROOT = D.parent
sys.path.insert(0, str(ROOT / "verification"))


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(obj):
    return (json.dumps(obj, sort_keys=True, indent=2) + "\n").encode()


def need(ok, reason):
    if not ok:
        raise ValueError(reason)


def join(op, args):
    args = list(args)
    if not args:
        return {"+": "0", "and": "true", "or": "false"}[op]
    return args[0] if len(args) == 1 else f"({op} {' '.join(args)})"


def subsets(k):
    return (j for j in range(k) if k & j == j)


def expr(n, broken=False):
    size = 1 << n
    rows = [f"v{i}" for i in range(size)]
    code = ["(set-logic QF_LIA)"] + [f"(declare-const {x} Int)" for x in rows]
    for i in range(n):
        for k in range(size):
            if k & (1 << i):
                name = f"m{i}_{k}"
                op = "+" if broken and i == 0 else "-"
                code.append(
                    f"(define-fun {name} () Int ({op} {rows[k]} {rows[k ^ (1 << i)]}))"
                )
                rows[k] = name
    denom = math.lcm(*range(1, n + 1))
    for i in range(n):
        terms = [
            f"(* {denom // k.bit_count()} {rows[k]})"
            for k in range(size)
            if k & (1 << i)
        ]
        code.append(f"(define-fun s{i} () Int {join('+', terms)})")
    return "\n".join(code) + "\n", rows, denom


def minimal(n, broken=False):
    # Any good/bad labeling is allowed. No monotonicity or output-scale assumption.
    code = ["(set-logic QF_LIA)"]
    equal = []
    for k in range(1 << n):
        code.append(f"(declare-const ok{k} Bool)")
        all_lower = list(subsets(k))
        seen = [j for j in all_lower if not broken or (j ^ k).bit_count() == 1]
        prior = join("or", (f"pick{j}" for j in seen))
        code.append(f"(define-fun pick{k} () Bool (and ok{k} (not {prior})))")
        any_lower = join("or", (f"ok{j}" for j in all_lower))
        equal.append(f"(= pick{k} (and ok{k} (not {any_lower})))")
    return "\n".join(code) + "\n", join("and", equal)


def signed(v):
    return f"(- {-v})" if v < 0 else str(v)


def radii():
    for n in range(9):
        p = profile(n)
        vec = p["coefficients"]
        axes = [i for i, c in enumerate(vec) if c]
        pre = "(set-logic QF_LIA)\n" + "".join(
            f"(declare-const x{i} Int)\n" for i in axes
        )
        linear = join("+", (f"(* {signed(vec[i])} x{i})" for i in axes))
        bound = p["bound"]
        premise = join("and", (f"(<= (- {bound}) x{i} {bound})" for i in axes))
        goal = f"(<= (- {MAX + 1}) {linear} {MAX})"
        yield "safe_extreme", n, pre, premise, goal, False
        if n:
            witness = edge(p, 1)
            pin = join("and", (f"(= x{i} {signed(witness[i])})" for i in axes))
            yield "one_beyond", n, pre, pin, goal, True


def problems():
    yield from radii()
    for n in range(9):
        pre, d, den = expr(n)
        size = 1 << n
        inversion = []
        for k in range(size):
            recovered = join("+", [d[k]] + [d[j] for j in subsets(k)])
            inversion.append(f"(= {recovered} v{k})")
        yield "inversion", n, pre, "true", join("and", inversion), False
        total = join("+", (f"s{i}" for i in range(n)))
        yield (
            "efficiency",
            n,
            pre,
            "true",
            f"(= {total} (* {den} (- v{size - 1} v0)))",
            False,
        )
        b, goal = minimal(n)
        yield "minimality", n, b, "true", goal, False
        if n == 0:
            continue
        formula = []
        for i in range(n):
            # Group permutations by predecessor set. Cross multiply without rounding.
            terms = []
            for k in range(size):
                if k & (1 << i):
                    continue
                weight = math.factorial(k.bit_count()) * math.factorial(
                    n - k.bit_count() - 1
                )
                terms.append(f"(* {weight} (- v{k | (1 << i)} v{k}))")
            formula.append(
                f"(= (* {math.factorial(n)} s{i}) (* {den} {join('+', terms)}))"
            )
        yield "order_average", n, pre, "true", join("and", formula), False
        dummy = join("and", (f"(= v{k} v{k + 1})" for k in range(0, size, 2)))
        yield "dummy", n, pre, dummy, "(= s0 0)", False
        if n >= 2:
            symmetric = join(
                "and", (f"(= v{k + 1} v{k + 2})" for k in range(0, size, 4))
            )
            yield "symmetry", n, pre, symmetric, "(= s0 s1)", False
    pre, d, den = expr(2, True)
    yield (
        "wrong_sign",
        2,
        pre,
        "(and (= v0 1) (= v1 2) (= v2 3) (= v3 4))",
        f"(= {join('+', d)} v3)",
        True,
    )
    pre, d, den = expr(2)
    yield (
        "lost_interaction",
        2,
        pre,
        "(and (= v0 0) (= v1 0) (= v2 0) (= v3 1))",
        "(= (+ (- v1 v0) (- v2 v0)) (- v3 v0))",
        True,
    )
    pre, goal = minimal(3, True)
    yield (
        "neighbors_only",
        3,
        pre,
        "(and (not ok0) ok1 (not ok2) (not ok3) (not ok4) (not ok5) (not ok6) ok7)",
        goal,
        True,
    )


def audit(solve_now=False, write=False):
    if solve_now:
        import cvc5, z3
        from formal import solve

        need(
            z3.get_version_string() == "4.15.4" and cvc5.__version__ == "1.3.2",
            "use verification/requirements.txt",
        )
    rows = []
    for prop, n, pre, assume, goal, control in problems():
        key = f"{prop}-{n}"
        prefix = pre + f"(assert {assume})\n"
        neg = f"(assert (not {goal}))\n"
        raw = (prefix + neg + "(check-sat)\n").encode("ascii")
        path = D / "smt" / (key + ".smt2")
        if write:
            need(solve_now, "freeze requires real solvers")
            path.write_bytes(raw)
        need(path.read_bytes() == raw, key + " formula drift")
        expected = "sat" if control else "unsat"
        if solve_now:
            premise = solve(prefix)
            result = solve(prefix + neg)
            print(key, premise, result, flush=True)
            need(
                premise == ("sat", "sat") and result == (expected, expected),
                key + " solver disagreement",
            )
        else:
            premise = ["sat", "sat"]
            result = [expected, expected]
        rows.append(
            dict(
                id=key,
                property=prop,
                n=n,
                control=control,
                premise=list(premise),
                negation=list(result),
                sha256=sha(raw),
            )
        )
    need(
        {p.stem for p in (D / "smt").glob("*.smt2")} == {r["id"] for r in rows},
        "file coverage",
    )
    record = {
        "format": "cr11-smt/1",
        "solvers": ["Z3 4.15.4", "cvc5 1.3.2"],
        "claims": rows,
        "radii": [profile(n) for n in range(9)],
    }
    path = D / "results/formal.json"
    if write:
        path.write_bytes(canonical(record))
    need(path.read_bytes() == canonical(record), "solver archive drift")
    print(
        "PASS",
        "dual execution" if solve_now else "archived checks only",
        len(rows) - 11,
        "claims and 11 controls",
    )
    return record


if __name__ == "__main__":
    audit(True, "--freeze" in sys.argv)
