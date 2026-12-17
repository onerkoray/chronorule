"""Verify both formats offline, with optional native Rust and browser execution."""

import argparse
import subprocess
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parent
ROOT = BASE.parent


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--native",
        action="store_true",
        help="Run the locked Rust suite and compare CLI results",
    )
    parser.add_argument(
        "--browser",
        action="store_true",
        help="Run the offline page with Playwright Chromium",
    )
    args = parser.parse_args()

    def run(*command):
        print(
            "+",
            str(command[1])
            if command[0] == sys.executable
            else "cargo " + str(command[1]),
            flush=True,
        )
        subprocess.run(command, cwd=ROOT, check=True)

    run(sys.executable, "browser/check_records.py")
    run(sys.executable, "research/nass/reproduce.py")
    run(
        sys.executable,
        "rules/reference/check_rule.py",
        "rules/examples/crop.rule",
        "rules/examples/crop.csv",
        "demo",
        "2022-07-01",
        "2024-01-12",
        "rules/examples/crop.json",
    )
    binary = []
    if args.native:
        import json

        flags = ["--manifest-path", "rules/Cargo.toml", "--offline", "--locked"]
        run("cargo", "test", *flags)
        run("cargo", "build", *flags, "--release", "--bin", "crule")
        meta = json.loads(
            subprocess.check_output(
                ["cargo", "metadata", *flags, "--format-version", "1"], cwd=ROOT
            )
        )
        binary = [
            Path(meta["target_directory"])
            / "release"
            / ("crule.exe" if sys.platform == "win32" else "crule")
        ]
    run(sys.executable, "rules/tests/parity.py", *binary)
    run(sys.executable, "rules/migrate.py", *(["--native", *binary] if binary else []))
    if args.browser:
        run(sys.executable, "rules/tests/web.py")
        run(sys.executable, "research/nass/tests/browser.py")
    print("PASS requested Phase 4 checks")


if __name__ == "__main__":
    main()
