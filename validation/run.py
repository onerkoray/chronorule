"""Validate CR11 archived evidence and optionally execute the real producers."""

import argparse, asyncio, subprocess, sys
from theory import ROOT, audit
import dataset
import bridge
import timing
import publish


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--solvers", action="store_true", help="run the two pinned SMT solvers"
    )
    parser.add_argument(
        "--native",
        action="store_true",
        help="test Rust and compare Rust, Node Wasm and Python",
    )
    parser.add_argument(
        "--browser", action="store_true", help="run offline Chromium tests"
    )
    parser.add_argument(
        "--all", action="store_true", help="enable all three execution options"
    )
    args = parser.parse_args()

    def test(file):
        subprocess.run([sys.executable, str(ROOT / file)], check=True, cwd=ROOT)

    audit(args.solvers or args.all)
    cli, probe = bridge.native() if args.native or args.all else (None, None)
    bridge.audit(probe)
    dataset.audit()
    if cli:
        asyncio.run(timing.qualify(timing.commands(cli)))
    timing.audit()
    publish.audit()
    test("validation/tests/controls.py")
    test("scripts/site.py")
    if args.browser or args.all:
        test("validation/tests/web.py")
        test("coalitions/tests/web.py")
    print("PASS CR11. Timings were audited without remeasurement.")


if __name__ == "__main__":
    main()
