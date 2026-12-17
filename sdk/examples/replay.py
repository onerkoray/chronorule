"""Run against a locally compiled worker, optionally supplied as the first argument."""

import json
import sys
from pathlib import Path

SDK = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SDK / "python"))
from chronorule import Policy, Query

files = SDK.parent / "registry" / "examples"
cuts = ["2026-03-02", "2026-03-03", "2026-04-01"]
queries = [
    Query((files / "award.csv").read_text(), "demo", "2026-02-15", c) for c in cuts
]
with Policy(
    (files / "award.crp").read_bytes().decode("ascii"),
    binary=sys.argv[1] if len(sys.argv) > 1 else None,
) as policy:
    if not policy.verify(queries[1], (files / "award.json").read_bytes()):
        raise ValueError("claim mismatch")
    for result in policy.batch(queries):
        if result.error:
            raise ValueError(result.error)
        r = json.loads(result.receipt)
        print(r["edition"], r["outputs"][0]["value"])
