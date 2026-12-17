"""Recheck the CR15 refinement boundary. Run from the distribution root."""

import argparse
import json
import math
import os
import re
import runpy
import subprocess
import tempfile
from fractions import Fraction
from pathlib import Path

import correspondence as b
import extract
import kernel as k
from kernel import D, need, sha

R = D / "Refinement"
ROOT = D.parent
RESULT = D / "results/refinement.json"
LIB = ("Generated", "Arithmetic", "Bounded")
FILES = (*LIB, "Replay")


def stream_vectors():
    cases = runpy.run_path(str(ROOT / "tests/numeric.py"))
    for i in range(cases["COUNT"]):
        args = cases["vector"](i)
        if args[0] == 0:
            _, x, d = args
            yield (
                f"C {x} {d}",
                "invalid_divisor" if d <= 0 else str(round(Fraction(x, d))),
            )
    for _, line, _, want in b.multiplies():
        yield line, want
    for _, values, e in b.effect_cases():
        n = len(values).bit_length() - 1
        row = " ".join(["A", str(n), *map(str, values)])
        if e is None:
            yield row, "effect_overflow"
        else:
            scale = math.lcm(*range(1, n + 1))
            ss = [Fraction(int(a) * scale, int(den)) for a, den in e["shapley"]]
            need(all(s.denominator == 1 for s in ss), "invalid share scale")
            yield row, ",".join(e["dividends"]) + "|" + ",".join(map(str, ss))


def rust_core(rows, answers):
    subprocess.run(
        [
            "cargo",
            "build",
            "--release",
            "--offline",
            "--locked",
            "-p",
            "chronorule-core",
            "--example",
            "probe",
        ],
        cwd=ROOT,
        check=True,
    )
    meta = json.loads(
        subprocess.check_output(
            [
                "cargo",
                "metadata",
                "--offline",
                "--locked",
                "--format-version",
                "1",
                "--no-deps",
            ],
            cwd=ROOT,
        )
    )
    exe = (
        Path(meta["target_directory"])
        / "release/examples"
        / ("probe.exe" if os.name == "nt" else "probe")
    )
    b.compare(
        b.stream(["0" + s[1:] for s in rows]),
        b.stream(answers),
        [exe],
        "Rust CR1 rounding",
    )


def mutations(work):
    # Compile the exact modified Rust bodies and assert disagreement with the witness.
    rust = ["#[derive(Debug)] enum Error { InvalidDivisor, Overflow }", "fn main() {"]
    args = [
        '5,2,"even"',
        '7,4,"even"',
        '-3,2,"away"',
        '-1,3,"floor"',
        "5,2",
        "3,2",
        "-3,2",
        "1,1",
    ]
    tests = list(extract.controls())
    need(len(tests) == 8, "mutation coverage")
    check = "import Refinement.Generated\nset_option maxRecDepth 8000\nopen ChronoRule ChronoRule.Refinement\n"
    check += "".join(f"example : {c} := by decide\n" for _, c, _ in tests)
    (work / "Witness.lean").write_bytes(check.encode())
    k.invoke(work, "lake", "env", "lean", "Witness.lean")
    for i, (source, claim, rs) in enumerate(tests):
        name = "rounded" if i < 4 else "round_even"
        start = rs.index("fn " + name + "(")
        body = rs[start : rs.index("\n}", start) + 2]
        call = f"{name}({args[i]})" + ("" if i < 4 else ".ok()")
        want = claim.split()[-1].strip("()")
        if i >= 4:
            want = f"Some({want})"
        rust.append("{\n" + body + f"\nassert_ne!({call},{want});\n" + "}")
        example = (
            "\nset_option maxRecDepth 8000\nopen ChronoRule ChronoRule.Refinement\nexample : "
            + claim
            + " := by decide\n"
        )
        dst = work / "Fault.lean"
        dst.write_bytes((source + example).encode())
        log = k.invoke(work, "lake", "env", "lean", "Fault.lean", negative=True)
        need(
            log.count("error:") == 1
            and "tactic 'decide' proved that the proposition" in log
            and "is false" in log,
            log,
        )
    rust.append("}")
    (work / "fault.rs").write_bytes("\n".join(rust).encode())
    exe = work / ("fault.exe" if os.name == "nt" else "fault")
    k.invoke(work, "rustc", "--edition=2024", "-Dwarnings", "fault.rs", "-o", str(exe))
    k.invoke(work, str(exe))
    print(
        "PASS 8 altered Rust bodies and 8 corresponding rejected Lean claims",
        flush=True,
    )


def obligations():
    result = {}
    for name in FILES:
        body = (R / (name + ".lean")).read_text(encoding="utf-8")
        need(
            not re.search(
                r"\b(sorry|admit|native_decide|axiom|unsafe|implemented_by)\b", body
            ),
            name,
        )
        for m in re.finditer(r"^theorem (\w+)\b", body, re.MULTILINE):
            need(m[1] not in result, "duplicate")
            result[m[1]] = {
                "module": name,
                "line": body.count("\n", 0, m.start()) + 1,
                "statement": body[m.start() : body.index(" :=", m.start())],
            }
    need(len(result) == 15, "coverage")
    return result


def fresh(work, names):
    k.audit(work)
    target = work / "Refinement"
    target.mkdir()
    dest = work / ".lake/build/lib/lean/Refinement"
    dest.mkdir(parents=True, exist_ok=True)
    for name in FILES:
        file = name + ".lean"
        (target / file).write_bytes((R / file).read_bytes())
        if name in LIB:
            k.invoke(
                work,
                "lake",
                "env",
                "lean",
                "-o",
                str(dest / (name + ".olean")),
                "Refinement/" + file,
            )
    header = "import Refinement.Bounded\n"
    (work / "Review.lean").write_bytes(
        (
            header
            + "".join("#print axioms ChronoRule.Refinement." + s + "\n" for s in names)
        ).encode()
    )
    log = k.invoke(work, "lake", "env", "lean", "Review.lean")
    for line, key in zip(log.splitlines(), names, strict=True):
        prefix = f"'ChronoRule.Refinement.{key}' depends on axioms: ["
        need(line.startswith(prefix) and line.endswith("]"), line)
        axioms = line[len(prefix) : -1].split(", ")
        need(set(axioms) <= k.ALLOWED, line)
        names[key]["axioms"] = axioms
    print("PASS 15 refinement theorems and assumption reports", flush=True)
    mutations(work)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument(
        "--all", action="store_true", help="execute Lean, Rust and the fault tests"
    )
    p.add_argument("--freeze", action="store_true")
    a = p.parse_args()
    need(not a.freeze or a.all, "--freeze requires --all")
    need(
        (R / "Generated.lean").read_bytes()
        == extract.generate(*extract.sources()).encode(),
        "translation drift",
    )
    names = obligations()
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        if a.all:
            fresh(work, names)
        else:
            k.audit()
            old = json.loads(RESULT.read_bytes())
            for key in names:
                axioms = old["theorems"][key]["axioms"]
                need(set(axioms) <= k.ALLOWED, key)
                names[key]["axioms"] = axioms
        # Bind the CR2 product vectors and effect table expectations to full Rust outputs.
        bridge = b.audit(a.all, a.all, work)
        need(
            k.encode(bridge) == (D / "results/bridge.json").read_bytes(), "CR14 streams"
        )
        lines, results = zip(*stream_vectors(), strict=True)
        counts = {tag: sum(x.startswith(tag + " ") for x in lines) for tag in "CMA"}
        need(
            counts == {"C": 24576, "M": 726, "A": 3233}
            and results.count("effect_overflow") == 9,
            "coverage",
        )
        inp, out = b.stream(lines), b.stream(results)
        if a.all:
            rust_core(lines[: counts["C"]], results[: counts["C"]])
            b.compare(
                inp,
                out,
                ["lake", "env", "lean", "--run", "Refinement/Replay.lean"],
                "Lean bounded projections",
                work,
            )
    files = [
        *extract.FILES,
        "tests/numeric.py",
        "proofs/extract.py",
        "proofs/refinement.py",
        "proofs/results/theorems.json",
        "proofs/results/bridge.json",
        *[f"proofs/Refinement/{name}.lean" for name in FILES],
    ]
    report = {
        "format": "cr15-refinement/1",
        "theorems": names,
        "toolchain": k.VERSION,
        "sha256": {s: sha((ROOT / s).read_bytes()) for s in files},
        "rows": counts,
        "effect_overflows": results.count("effect_overflow"),
        "mutants": 8,
        "requests": sha(inp),
        "responses": sha(out),
    }
    js = ROOT / "public/assets/refinement-data.js"
    obj = {
        "record": k.encode(report).decode(),
        "sources": {
            name: (R / (name + ".lean")).read_text(encoding="utf8") for name in LIB
        },
    }
    data = ("globalThis.CR15 = " + json.dumps(obj, sort_keys=True) + ";\n").encode()
    if a.freeze:
        js.write_bytes(data)
        RESULT.write_bytes(k.encode(report))
    need(js.read_bytes() == data, "proof viewer drift")
    need(RESULT.read_bytes() == k.encode(report), "refinement record drift")
    print(
        "PASS CR15",
        len(lines),
        "vectors including nine checked effect overflows",
        "executed" if a.all else "archive only",
    )


if __name__ == "__main__":
    main()
