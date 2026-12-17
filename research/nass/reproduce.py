"""Offline Phase 3 entry point with optional primary file, native and browser checks."""

import argparse
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--native", type=Path, help="Compiled chronorule executable")
    parser.add_argument(
        "--browser", action="store_true", help="Requires Playwright and Chromium"
    )
    parser.add_argument(
        "--originals",
        type=Path,
        help="Cache of official PDFs and TXT files, requires pdftotext",
    )
    opts = parser.parse_args()

    def run(script, *args):
        print("+", script, flush=True)
        subprocess.run([sys.executable, "-u", str(ROOT / script), *args], check=True)

    if opts.originals:
        run("extract.py", opts.originals.resolve())
    run("tests/independent.py")
    run("tests/robustness.py")
    run("audit.py", *(["--native", opts.native.resolve()] if opts.native else []))
    if opts.browser:
        run("tests/browser.py")
    print("PASS requested study checks")


if __name__ == "__main__":
    main()
