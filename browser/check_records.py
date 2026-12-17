"""Validate the four actual WebAssembly exports without a browser or Rust."""

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "verifier"))
import check
import history


def main():
    start, end = "2026-01-15", "2026-04-15"
    context = ((HERE / "quarter.csv").read_bytes(), "demo", start)
    for name, verifier, dates in (
        ("early", check.verify, [start]),
        ("late", check.verify, [end]),
        ("diff", check.verify_diff, [start, end]),
        ("history", history.verify, [start, end]),
    ):
        claim = (HERE / "records" / f"{name}.json").read_bytes()
        verifier(*context, *dates, claim)
        print(f"PASS {name} ({len(claim)} bytes)")


if __name__ == "__main__":
    main()
