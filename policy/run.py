"""Audit archived records and optionally compare independent executables."""

import argparse, subprocess, sys
from model import ROOT
import replay, faults


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for flag in ("native", "javascript", "wasm", "browser", "all"):
        p.add_argument("--" + flag, action="store_true")
    args = p.parse_args()
    rust = args.native or args.all
    wasm = args.wasm or args.all
    for module in (replay, faults):
        module.audit(rust, wasm, javascript=args.javascript or args.all)
    todo = ["policy/tests/controls.py", "scripts/site.py"]
    if args.browser or args.all:
        todo += [
            "policy/tests/web.py",
            "coalitions/tests/web.py",
            "validation/tests/web.py",
        ]
    for script in todo:
        subprocess.run([sys.executable, str(ROOT / script)], check=True, cwd=ROOT)
    print("PASS CR12")


if __name__ == "__main__":
    main()
