"""Collect real CLI bytes after a passing run and compare three native runs.

These are reproducibility records. They are not signed attestations.
"""

import argparse
import hashlib
import json
import os
import platform
import sqlite3
import subprocess
import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
VERSION = tomllib.loads((ROOT / "Cargo.toml").read_text())["workspace"]["package"][
    "version"
]
PIN = tomllib.loads((ROOT / "rust-toolchain.toml").read_text())["toolchain"]["channel"]
PLATFORMS = {"Linux": "linux", "Darwin": "apple-darwin", "Windows": "windows"}
OUTPUTS = ("cases.bin", "examples.bin")


def ensure(condition, message):
    if not condition:
        raise ValueError(message)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def inputs():
    h = hashlib.sha256()
    for p in sorted(ROOT.rglob("*"), key=lambda x: x.relative_to(ROOT).as_posix()):
        rel = p.relative_to(ROOT)
        if (
            rel.parts[0]
            not in {
                "Cargo.lock",
                "Cargo.toml",
                "rust-toolchain.toml",
                "crates",
                "verifier",
                "tests",
                "reproduce.py",
                "rfc",
                "examples",
                "scripts",
                "archive",
                "demo.py",
            }
            or not p.is_file()
            or "__pycache__" in rel.parts
        ):
            continue
        h.update((rel.as_posix() + " " + sha(p.read_bytes()) + "\n").encode())
    return h.hexdigest()


def fixtures():
    files = []
    for p in sorted((ROOT / "examples").glob("*.csv")):
        for day in ("2026-01-15", "2026-03-03"):
            files.append(
                (
                    ["replay", p, "demo", "2026-01-15", day],
                    p.with_suffix("." + day + ".json"),
                )
            )
        for command, folder, start in [
            ("diff", "diffs", "2026-01-15"),
            ("history", "history", "2026-01-01"),
        ]:
            files.append(
                (
                    [command, p, "demo", "2026-01-15", start, "2026-03-03"],
                    p.parent / folder / (p.stem + ".json"),
                )
            )
    return files


def execute(cli, args, fail=False):
    p = subprocess.run(
        [cli, *args], cwd=ROOT, check=False, capture_output=True, timeout=30
    )
    if fail:
        ensure(p.returncode == 2 and not p.stdout, "expected a rejection")
        return p.stderr
    ensure(p.returncode == 0 and not p.stderr, "CLI failure")
    return p.stdout


def expected():
    return {
        "cases.bin": (ROOT / "tests/expected.sha256").read_text().strip(),
        "examples.bin": sha(b"".join(p.read_bytes() for _, p in fixtures())),
    }


def capture(cli, dest):
    outputs = []
    for c in json.loads((ROOT / "tests/cases.json").read_bytes()):
        outputs.append(
            execute(
                cli,
                ["replay", c["ledger"], "demo", c["on"], c["cut"]],
                not c["expected"].isdigit(),
            )
        )
    actual = {
        "cases.bin": b"".join(outputs),
        "examples.bin": b"".join(execute(cli, args) for args, _ in fixtures()),
    }
    hashes = {name: sha(raw) for name, raw in actual.items()}
    ensure(hashes == expected(), "raw release output differs from frozen bytes")
    rust = subprocess.check_output(["rustc", "-Vv"], cwd=ROOT, text=True)
    host = next(s[6:] for s in rust.splitlines() if s.startswith("host: "))
    row = {
        "format": "chronorule-platform/1",
        "version": VERSION,
        "source": inputs(),
        "os": platform.system(),
        "machine": platform.machine(),
        "python": platform.python_version(),
        "sqlite": sqlite3.sqlite_version,
        "rust_host": host,
        "rustc": rust.splitlines()[0],
        "outputs": hashes,
        "revision": os.environ.get("GITHUB_SHA", "local"),
    }
    validate(row)
    dest.mkdir(parents=True, exist_ok=False)
    for name, raw in actual.items():
        (dest / name).write_bytes(raw)
    (dest / "platform.json").write_bytes(
        (json.dumps(row, sort_keys=True, indent=2) + "\n").encode("ascii")
    )
    print("PASS platform evidence", row["os"], host)


def validate(row):
    ensure(
        row["format"] == "chronorule-platform/1" and row["version"] == VERSION,
        "version mismatch",
    )
    ensure(row["rustc"].startswith("rustc " + PIN + " "), "toolchain mismatch")
    ensure(
        row["os"] in PLATFORMS and PLATFORMS[row["os"]] in row["rust_host"],
        "host mismatch",
    )
    ensure(row["outputs"] == expected(), "output mismatch")
    ensure(row["source"] == inputs(), "different source tree")


def compare(root):
    seen = set()
    base = None
    revisions = set()
    for path in sorted(root.rglob("platform.json")):
        record = json.loads(path.read_bytes())
        validate(record)
        system = record["os"]
        ensure(system not in seen, "duplicate system")
        seen.add(system)
        revisions.add(record["revision"])
        blobs = {name: (path.parent / name).read_bytes() for name in OUTPUTS}
        ensure(
            {k: sha(b) for k, b in blobs.items()} == expected(),
            "corrupt platform record",
        )
        if base is not None:
            ensure(blobs == base, "different bytes")
        base = blobs
    ensure(
        seen == set(PLATFORMS),
        "missing platforms " + str(sorted(set(PLATFORMS) - seen)),
    )
    ensure(len(revisions) == 1, "different revisions")
    print("PASS Linux, Windows and macOS returned identical bytes on the same source")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("directory", type=Path)
    a = p.parse_args()
    try:
        compare(a.directory)
    except (ValueError, KeyError, OSError) as exc:
        print("INCOMPLETE", exc, file=sys.stderr)
        sys.exit(2)
