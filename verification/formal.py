"""Portable linear-integer obligations, with satisfiable premises checked separately."""

import hashlib
import json
import sys
from pathlib import Path

D = Path(__file__).resolve().parent
LO = "(- 170141183460469231731687303715884105728)"
HI = "170141183460469231731687303715884105727"


def obligations():
    def query(name, variables, assume, goal, defs=""):
        header = "(set-logic QF_LIA)\n" + "".join(
            f"(declare-const {v} Int)\n" for v in variables.split()
        )
        pre = header + defs + f"(assert {assume})\n"
        return name, pre, f"(assert (not {goal}))\n"

    interval = (
        "(define-fun active ((a Int) (b Int) (t Int)) Bool (and (<= a t) (< t b)))\n"
    )
    yield query(
        "disjoint_selection",
        "a b c d t",
        "(and (< a b) (< c d) (or (<= b c) (<= d a)))",
        "(not (and (active a b t) (active c d t)))",
        interval,
    )
    yield query(
        "adjacent_coverage",
        "a b c t",
        "(and (< a b c) (<= a t) (< t c))",
        "(xor (active a b t) (active b c t))",
        interval,
    )
    yield query(
        "partition_constancy",
        "a b l h t",
        """(and (< a b) (<= l t) (< t h)
           (not (and (< l a) (< a h))) (not (and (< l b) (< b h))))""",
        "(= (active a b t) (active a b l))",
        interval,
    )
    yield query(
        "clip_before_admission",
        "l h admitted t",
        "(and (< l h) (< l admitted))",
        "(= (active l (ite (< h admitted) h admitted) t) (and (active l h t) (< t admitted)))",
        interval,
    )
    latest = (
        "(define-fun next ((prev Int) (a Int) (cut Int)) Int (ite (<= a cut) a prev))\n"
    )
    yield query(
        "latest_admitted",
        "a b c cut",
        "(and (<= 1 a) (< a b c) (<= a cut))",
        """(let ((r (next (next (next 0 a cut) b cut) c cut)))
        (and (<= r cut) (or (= r a) (= r b) (= r c))
          (>= r a) (=> (<= b cut) (>= r b)) (=> (<= c cut) (>= r c))))""",
        latest,
    )
    yield query(
        "future_append_step",
        "prior a cut",
        "(and (<= 0 prior cut) (< cut a))",
        "(= prior (next prior a cut))",
        latest,
    )
    yield query(
        "redacted_closure",
        "k e cut t",
        "(and (< k e) (<= k cut) (<= t cut))",
        "(= (active k e t) (and (<= k t) (or (> e cut) (< t e))))",
        interval,
    )
    yield query(
        "nonoverlapping_rectangles",
        "a b c d k l m n t cut",
        """(and (< a b) (< c d) (< k l) (< m n)
         (or (<= b c) (<= d a) (<= l m) (<= n k)))""",
        "(not (and (active a b t) (active c d t) (active k l cut) (active m n cut)))",
        interval,
    )
    band = """(define-fun band ((x Int) (a Int) (b Int) (c Int)) Int
        (ite (>= x (+ c 1)) 4 (ite (>= x (+ b 1)) 3 (ite (>= x (+ a 1)) 2 1))))
"""
    yield query(
        "income_equivalence",
        "x a b c",
        "(and (<= 0 a) (< a b c) (>= x 0))",
        "(= (band x a b c) (+ 1 (ite (> x a) 1 0) (ite (> x b) 1 0) (ite (> x c) 1 0)))",
        band,
    )
    yield query(
        "income_monotonicity",
        "x y a b c",
        "(and (<= 0 a) (< a b c) (<= 0 x y))",
        "(<= (band x a b c) (band y a b c))",
        band,
    )
    for d in (1, 10, 10000):
        # Model truncation toward zero via a positive divisor on the magnitude.
        defs = f"""(define-fun sign () Int (ite (< x 0) (- 1) 1))
(define-fun q () Int (ite (< x 0) (- (div (- x) {d})) (div x {d})))
(define-fun rem () Int (- x (* {d} q)))
(define-fun twice () Int (* 2 (ite (< rem 0) (- rem) rem)))
"""
        for mode in ("even", "away", "floor"):
            if mode == "floor":
                expr = "(ite (< rem 0) (- q 1) q)"
                prop = f"(and (<= (* {d} y) x) (< x (* {d} (+ y 1))))"
            else:
                flag = "true" if mode == "away" else "(= (mod q 2) 1)"
                expr = (
                    f"(ite (or (> twice {d}) (and (= twice {d}) {flag})) (+ q sign) q)"
                )
                tie = (
                    "(= (mod y 2) 0)"
                    if mode == "even"
                    else "(ite (< x 0) (> err 0) (< err 0))"
                )
                prop = f"""(let ((err (* 2 (- x (* {d} y)))))
                (and (<= (- {d}) err {d}) (=> (or (= err {d}) (= err (- {d}))) {tie})))"""
            yield query(
                f"round_{mode}_{d}",
                "x",
                f"(<= {LO} x {HI})",
                f"(and (<= {LO} y {HI}) {prop})",
                defs + f"(define-fun y () Int {expr})\n",
            )


def solve(smt):
    import cvc5
    import z3

    z = z3.Solver()
    z.set(timeout=10000)
    z.from_string(smt)
    first = str(z.check())
    s = cvc5.Solver()
    s.setOption("tlimit-per", "10000")
    parser = cvc5.InputParser(s)
    parser.setStringInput(
        cvc5.InputLanguage.SMT_LIB_2_6, smt + "\n(check-sat)\n", "query"
    )
    result = ""
    while True:
        cmd = parser.nextCommand()
        if cmd.isNull():
            break
        result += cmd.invoke(s, parser.getSymbolManager()).strip()
    return first, result


def main(write):
    import cvc5
    import z3

    record = {
        "z3": z3.get_version_string(),
        "cvc5": cvc5.__version__,
        "logic": "QF_LIA",
        "claims": [],
    }
    path = D / "smt"
    if write:
        path.mkdir(exist_ok=True)
    for name, pre, neg in obligations():
        raw = (pre + neg + "(check-sat)\n").encode("ascii")
        target = path / (name + ".smt2")
        if write:
            target.write_bytes(raw)
        if target.read_bytes() != raw:
            raise ValueError("formula drift " + name)
        a = solve(pre)
        b = solve(pre + neg)
        if a != ("sat", "sat") or b != ("unsat", "unsat"):
            raise RuntimeError((name, a, b))
        record["claims"].append(
            {
                "id": name,
                "sha256": hashlib.sha256(raw).hexdigest(),
                "premises": list(a),
                "counterexample": list(b),
            }
        )
        print("PASS", name, *a, *b, flush=True)
    output = D / "results" / "formal.json"
    data = (json.dumps(record, indent=2) + "\n").encode()
    if write:
        output.write_bytes(data)
    if output.read_bytes() != data:
        raise ValueError("solver evidence drift")
    print("PASS two solvers,", len(record["claims"]), "obligations")


if __name__ == "__main__":
    main("--write" in sys.argv)
