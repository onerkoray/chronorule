"""Audit the release offline. Optional switches re-execute external implementations."""

import argparse
import subprocess
import sys
from pathlib import Path

import audit

D = Path(__file__).resolve().parent


def main():
    p = argparse.ArgumentParser(description=__doc__)
    features = ["solvers", "native", "mutations", "engines", "browser"]
    for name in features + ["all"]:
        p.add_argument("--" + name, action="store_true")
    flags = p.parse_args()

    def run(*cmd):
        print("+", *cmd[1:], flush=True)
        return subprocess.run(cmd, cwd=D, check=True)

    def want(name):
        return flags.all or getattr(flags, name)

    audit.main()
    run(sys.executable, "tests/evidence.py")
    if want("solvers"):
        run(sys.executable, "formal.py")
    if want("native"):
        cmd = [
            "cargo",
            "test",
            "--locked",
            "--offline",
            "--release",
            "--manifest-path",
            "../registry/Cargo.toml",
            "--test",
            "finite",
            "--",
            "--nocapture",
        ]
        out = subprocess.check_output(cmd, cwd=D, text=True)
        print(out, flush=True)
        for line in [
            "FINITE calendars=676 queries=10140 selected=5616 events=900",
            "ROUND probes=120159",
        ]:
            if line not in out:
                raise ValueError("unexpected Rust coverage")
    if want("mutations"):
        run(sys.executable, "mutations.py")
    if want("engines"):
        run("node", "benchmarks/compare.cjs")
    if want("browser"):
        run(sys.executable, "tests/web.py")
    print("PASS requested Phase 6 checks")


if __name__ == "__main__":
    main()
