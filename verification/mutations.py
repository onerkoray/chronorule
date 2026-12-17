"""Search small input families for distinguishing examples of actual Rust source mutations."""

import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

D = Path(__file__).resolve().parent
ROOT = D.parent
sys.path.insert(0, str(ROOT / "registry"))
from reference import check_registry as cr

CHANGES = [
    ("cut_exclusive", "registry", "e.admitted <= cut", "e.admitted < cut"),
    ("closed_end", "registry", "on < r.end", "on <= r.end"),
    (
        "discard_tail",
        "registry",
        "points.insert(b.admitted);",
        "// omitted clipping boundary",
    ),
    (
        "ignore_dependency",
        "registry",
        "if old == new {",
        "if old.get(self.root) == new.get(self.root) {",
    ),
    ("future_closure", "rules", "if end > cut {", "if end < cut {"),
    ("strict_branch", "rules", "v(0) >= v(1)", "v(0) > v(1)"),
    ("wrong_parity", "rules", "q % 2 != 0", "q % 2 == 0"),
    ("truncate_floor", "rules", "return x.div_euclid(d);", "return x / d;"),
    (
        "wrap_product",
        "rules",
        'v(0).checked_mul(v(1)).ok_or("overflow")?',
        "v(0).wrapping_mul(v(1))",
    ),
]
DATES = ["2024-02-27", "2024-02-28", "2024-02-29", "2024-03-01"]


def candidates(name):
    start = DATES[1]

    def spec(rev="a", num=1):
        return f"node p {rev} {start} 2024-03-01\nrule p\ninput x count\nconst k count {num}\nadd y x k\nemit y\nend\n"

    head = f"registry sample p\nedition A {start} demo\n"
    base = head + spec()

    def row(n, end=""):
        return cr.HEADER + f"\nx,x,{start},,{start},{end},{n},count,s\n"

    if name == "discard_tail":
        for date in DATES[2:]:
            yield base + f"edition B {date} demo\n" + spec("b", 2), ()
    elif name == "ignore_dependency":
        s = (ROOT / "registry/examples/award.crp").read_text()
        for tag in ["edition E2", "edition E3", "absent"]:
            yield s.split(tag)[0], ()
    elif name in ("cut_exclusive", "closed_end", "future_closure"):
        for cut in DATES:
            for date in DATES[1:]:
                yield base, (row(0, DATES[3]), "m", date, cut)
    else:
        body, domain = {
            "strict_branch": (
                "const k count 3\nconst z count 0\nchoose_ge y x k k z",
                range(9),
            ),
            "wrong_parity": ("const rate bps 1000\nmul y x rate even", range(16)),
            "truncate_floor": (
                "const z count 0\nsub diff z x\nconst rate bps 1000\nmul y diff rate floor",
                range(12),
            ),
            "wrap_product": (
                "const rate bps 2\nmul y x rate even",
                [0, 1, 2**126 - 1, 2**126, 2**127 - 1],
            ),
        }[name]
        for n in domain:
            yield (
                head
                + f"node p v {start} -\nrule p\ninput x count\n{body}\nemit y\nend\n",
                (row(n), "m", start, start),
            )


def reference(spec, args):
    try:
        pkg = cr.parse(spec)
        return cr.run(pkg, *args) if args else cr.changes(pkg)
    except ValueError as exc:
        return ("ERROR " + str(exc)).encode()


def describe(data):
    if data.startswith(b"ERROR"):
        return data.decode()
    obj = json.loads(data)
    if "changes" in obj:
        return (
            "1 change slice"
            if len(obj["changes"]) == 1
            else f"{len(obj['changes'])} change slices"
        )
    step = obj["graph"][0]["receipt"]["nodes"][0]
    return f"value {obj['outputs'][0]['value']}, known end {step['known'][1] or 'open'}"


def fingerprint(data):
    return hashlib.sha256(data).hexdigest()


def experiment(tmp):
    for unit in ("rules", "registry"):
        (tmp / unit).mkdir()
        for f in ("Cargo.lock", "Cargo.toml"):
            shutil.copy(ROOT / unit / f, tmp / unit / f)
        shutil.copytree(ROOT / unit / "src", tmp / unit / "src")
        (tmp / unit / "src/lib.rs").write_bytes(
            (ROOT / unit / "src/lib.rs").read_bytes()
        )
    env = dict(
        os.environ, CARGO_TARGET_DIR=str(tmp / "target"), CARGO_PROFILE_DEV_DEBUG="0"
    )

    def build():
        subprocess.run(
            ["cargo", "build", "--quiet", "--locked", "--offline", "--bin", "crpolicy"],
            cwd=tmp / "registry",
            env=env,
            check=True,
        )

    def actual(spec, args):
        package = tmp / "case.crp"
        ledger = tmp / "case.csv"
        package.write_bytes(spec.encode())
        if args:
            ledger.write_bytes(args[0].encode())
        query = ["run", package, ledger, *args[1:]] if args else ["changes", package]
        out = subprocess.run(
            [
                tmp
                / "target/debug"
                / ("crpolicy.exe" if os.name == "nt" else "crpolicy"),
                *query,
            ],
            capture_output=True,
            check=False,
        )
        if out.returncode == 0:
            return out.stdout
        if out.returncode == 2 and out.stderr.startswith(b"ERROR "):
            return out.stderr.strip()
        raise RuntimeError(out.stderr)

    build()
    cases = {}
    for name, *_ in CHANGES:
        cases[name] = []
        for spec, args in candidates(name):
            expected = reference(spec, args)
            cr.need(actual(spec, args) == expected, "baseline mismatch " + name)
            cases[name].append((spec, args, expected))
    records = []
    for name, unit, before, after in CHANGES:
        path = tmp / unit / "src/lib.rs"
        original = (ROOT / unit / "src/lib.rs").read_bytes()
        cr.need(original.count(before.encode()) == 1, "mutation target drift")
        path.write_bytes(original.replace(before.encode(), after.encode()))
        build()
        for rank, (spec, args, expected) in enumerate(cases[name], 1):
            observed = actual(spec, args)
            if observed != expected:
                records.append(
                    {
                        "id": name,
                        "unit": unit,
                        "original": before,
                        "mutant": after,
                        "index": rank,
                        "candidates": len(cases[name]),
                        "package": spec,
                        "arguments": list(args),
                        "expected": describe(expected),
                        "observed": describe(observed),
                        "baseline_sha256": fingerprint(expected),
                        "mutant_sha256": fingerprint(observed),
                    }
                )
                print(
                    "DETECTED",
                    name,
                    rank,
                    describe(expected),
                    "->",
                    describe(observed),
                    flush=True,
                )
                break
        else:
            raise ValueError("surviving mutant " + name)
        path.write_bytes(original)
    return records


def audit(records):
    cr.need([r["id"] for r in records] == [x[0] for x in CHANGES], "mutant list")
    for r, (name, unit, old, new) in zip(records, CHANGES, strict=True):
        cr.need((r["unit"], r["original"], r["mutant"]) == (unit, old, new), "identity")
        items = list(candidates(name))
        cr.need(1 <= r["index"] <= len(items) == r["candidates"], "rank")
        spec, args = items[r["index"] - 1]
        cr.need((spec, list(args)) == (r["package"], r["arguments"]), "example drift")
        raw = reference(spec, args)
        cr.need(
            fingerprint(raw) == r["baseline_sha256"] != r["mutant_sha256"]
            and describe(raw) == r["expected"],
            "baseline drift",
        )


def main(write=False):
    with tempfile.TemporaryDirectory() as tmp:
        records = experiment(Path(tmp))
    audit(records)
    data = (json.dumps(records, indent=2) + "\n").encode()
    dest = D / "results/mutations.json"
    if write:
        dest.write_bytes(data)
    cr.need(dest.read_bytes() == data, "mutation drift")


if __name__ == "__main__":
    main("--write" in sys.argv)
