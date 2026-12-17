"""Audit the Lean library and rebuild it in a fresh directory without cached project files."""

import hashlib
import json
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

D = Path(__file__).resolve().parent
VERSION = "leanprover/lean4:v4.19.0"
MODULES = ("Temporal", "Execution", "Attribution")
FILES = [
    "ChronoRule.lean",
    "Audit.lean",
    "Probe.lean",
    "tests/Counterexamples.lean",
    "lakefile.toml",
    "lake-manifest.json",
    "lean-toolchain",
    *[f"ChronoRule/{m}.lean" for m in MODULES],
]
ALLOWED = {"propext", "Classical.choice", "Quot.sound"}


def need(ok, why):
    if not ok:
        raise ValueError(why)


def sha(b):
    return hashlib.sha256(b).hexdigest()


def encode(x):
    return (json.dumps(x, indent=2, sort_keys=True) + "\n").encode()


def invoke(folder, *args, negative=False):
    p = subprocess.run(
        args,
        cwd=folder,
        capture_output=True,
        text=True,
        timeout=180,
        check=False,
        encoding="utf-8",
    )
    body = p.stdout + p.stderr
    need(
        (p.returncode != 0) == negative and "warning:" not in body, (args, body[-1600:])
    )
    return body


def inventory():
    need((D / "lean-toolchain").read_text().strip() == VERSION, "toolchain")
    need(
        json.loads((D / "lake-manifest.json").read_bytes())["packages"] == [],
        "external packages",
    )
    names = {}
    for name in FILES:
        if not name.endswith(".lean"):
            continue
        code = (D / name).read_text(encoding="utf-8")
        need(
            not re.search(
                r"\b(sorry|admit|native_decide|axiom|unsafe|implemented_by)\b", code
            ),
            "unchecked declaration " + name,
        )
        for m in re.finditer(r"^theorem (\w+)\b", code, re.MULTILINE):
            need(m[1] not in names, "duplicate declaration")
            names[m[1]] = {
                "module": Path(name).stem,
                "line": code.count("\n", 0, m.start()) + 1,
                "statement": code[m.start() : code.index(" :=", m.start())],
            }
    keys = re.findall(
        r"^#print axioms ChronoRule\.(\w+)$",
        (D / "Audit.lean").read_text(),
        re.MULTILINE,
    )
    need(len(keys) == len(names) == 31 and set(keys) == names.keys(), "audit coverage")
    return names


def rebuild(folder):
    for name in FILES:
        target = folder / name
        target.parent.mkdir(exist_ok=True, parents=True)
        shutil.copyfile(D / name, target)
    need(
        "version 4.19.0," in invoke(folder, "lean", "--version"), "expected Lean 4.19.0"
    )
    invoke(folder, "lake", "build")
    log = invoke(folder, "lake", "env", "lean", "Audit.lean")
    invoke(folder, "lake", "env", "lean", "tests/Counterexamples.lean")
    bad = (
        (folder / "tests/Counterexamples.lean")
        .read_text(encoding="utf-8")
        .replace("example : ¬ (", "example : (")
    )
    badlines = [
        i for i, row in enumerate(bad.splitlines(), 1) if row.startswith("example : (")
    ]
    (folder / "Reject.lean").write_bytes(bad.encode())
    messages = invoke(folder, "lake", "env", "lean", "Reject.lean", negative=True)
    rejects = [
        int(n)
        for n in re.findall(
            r"Reject\.lean:(\d+):\d+: error: tactic 'decide' proved that the proposition",
            messages,
        )
    ]
    need(
        len(rejects) == messages.count("is false") == messages.count("error:") == 11
        and rejects == badlines,
        "rejection check",
    )
    print(
        "PASS fresh Lean build, 11 valid witnesses and 11 rejected false goals",
        flush=True,
    )
    return log.encode()


def audit(folder=None, write=False):
    names = inventory()
    path = D / "results/axioms.txt"
    if folder is not None:
        actual = rebuild(folder)
        if write:
            path.write_bytes(actual)
        need(path.read_bytes() == actual, "axiom report drift")
    rows = path.read_text(encoding="utf-8").splitlines()
    found = set()
    for row in rows:
        m = re.fullmatch(r"'ChronoRule\.(\w+)' depends on axioms: \[(.*)\]", row)
        need(m and m[1] in names and m[1] not in found, row)
        axioms = m[2].split(", ")
        need(set(axioms) <= ALLOWED, row)
        found.add(m[1])
        names[m[1]]["axioms"] = axioms
    need(found == names.keys(), "unchecked theorem")
    data = {
        "format": "cr14-lean/1",
        "toolchain": VERSION,
        "theorems": names,
        "negative_controls": 11,
        "digests": {
            s: sha((D / s).read_bytes()) for s in FILES + ["results/axioms.txt"]
        },
    }
    file = D / "results/theorems.json"
    if write:
        need(folder is not None, "fresh rebuild required")
        file.write_bytes(encode(data))
    need(file.read_bytes() == encode(data), "proof inventory drift")
    print(
        "PASS",
        len(names),
        "public theorems,",
        "fresh Lean audit" if folder else "archived inventory only",
        flush=True,
    )
    return data


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp:
        audit(Path(tmp))
