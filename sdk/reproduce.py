"""Audit the portable Phase 7 evidence. Use flags for the actual runtime checks."""

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

import build

D = Path(__file__).resolve().parent
ROOT = D.parent


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for flag in ["native", "browser", "all"]:
        parser.add_argument("--" + flag, action="store_true")
    flags = parser.parse_args()

    def run(*args):
        subprocess.run(args, cwd=ROOT, check=True)

    run(sys.executable, "scripts/site.py")
    run(sys.executable, "sdk/benchmarks/run.py")
    run(sys.executable, "verification/reproduce.py")
    if build.browser_bytes() != (ROOT / "public/assets/batch-engine.js").read_bytes():
        raise ValueError("SDK bundle drift")
    if flags.native or flags.all:

        def cargo(*args):
            return subprocess.check_output(
                [
                    "cargo",
                    *args,
                    "--manifest-path",
                    "sdk/Cargo.toml",
                    "--locked",
                    "--offline",
                ],
                cwd=ROOT,
            )

        print(cargo("test", "--release").decode(), flush=True)
        cargo("build", "--bin", "crbatch", "--release")
        worker = (
            Path(
                json.loads(cargo("metadata", "--format-version", "1"))[
                    "target_directory"
                ]
            )
            / "release"
            / ("crbatch.exe" if os.name == "nt" else "crbatch")
        )
        expected = "E1 1000\nE2 1200\nE3 1100\n"
        examples = [cargo("run", "--release", "--example", "replay").decode()]
        for cmd in [
            [sys.executable, "sdk/examples/replay.py", worker],
            ["node", "sdk/examples/replay.mjs"],
        ]:
            examples.append(subprocess.check_output(cmd, cwd=ROOT, text=True))
        if any(s.replace("\r\n", "\n") != expected for s in examples):
            raise ValueError("SDK example drift")
        print("PASS Rust, Python, Node examples", flush=True)
        run(sys.executable, "sdk/tests/parity.py", worker)
    if flags.browser or flags.all:
        run(sys.executable, "sdk/tests/web.py")
    print("PASS requested Phase 7 checks")


if __name__ == "__main__":
    main()
