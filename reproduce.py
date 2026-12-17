"""Portable offline run. Prepare the Rust toolchain and cargo fetch --locked once."""

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

root = Path(__file__).resolve().parent


def run(*args):
    print("+", *args, flush=True)
    subprocess.run(args, cwd=root, check=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--report", type=Path, help="New directory for native output evidence"
    )
    args = parser.parse_args()
    py = sys.executable
    run("rustc", "--version")
    run("cargo", "--version")
    run(py, "--version")
    run(py, "demo.py")
    run(py, "rfc/check.py")
    run(py, "scripts/inventory.py")
    run("cargo", "fmt", "--all", "--check")
    run("cargo", "test", "--workspace", "--locked", "--offline")
    run("cargo", "build", "--workspace", "--locked", "--offline", "--release")
    metadata = json.loads(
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
            cwd=root,
        )
    )
    cli = (
        Path(metadata["target_directory"])
        / "release"
        / ("chronorule.exe" if os.name == "nt" else "chronorule")
    )
    run(py, "tests/conformance.py", cli)
    run(py, "tests/history_matrix.py", cli)
    run(py, "tests/archive.py")
    run(
        "cargo",
        "build",
        "--locked",
        "--offline",
        "--release",
        "-p",
        "chronorule-core",
        "--example",
        "probe",
    )
    run(
        py,
        "tests/numeric.py",
        cli.parent / "examples" / ("probe.exe" if os.name == "nt" else "probe"),
    )
    run(py, "scripts/benchmark.py", "--check", "evidence/benchmark")
    if args.report is not None:
        from scripts.platforms import capture

        capture(cli, args.report)


if __name__ == "__main__":
    main()
