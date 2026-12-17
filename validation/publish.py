"""Create a local-file evidence bundle for the Effects page."""

import base64, io, json, sys, zipfile
from theory import D, ROOT, need
from timing import ARCHIVE


def kit():
    dst = io.BytesIO()
    with zipfile.ZipFile(dst, "w") as z:
        for name in (
            "LICENSE",
            "README.md",
            "expected.jsonl",
            "manifest.json",
            "queries.jsonl",
            "runner.py",
        ):
            info = zipfile.ZipInfo("cr11-suite/" + name, (2026, 12, 17, 0, 0, 0))
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            z.writestr(info, (D / "suite" / name).read_bytes())
    return dst.getvalue()


def audit(write=False):
    formal = json.loads((D / "results/formal.json").read_bytes())
    data = {
        "claims": formal["claims"],
        "radii": [
            {k: v for k, v in p.items() if k != "coefficients"} for p in formal["radii"]
        ],
        "cells": json.loads((ARCHIVE / "summary.json").read_bytes())["cells"],
        "bridge": json.loads((D / "results/bridge.json").read_bytes())["total"],
        "raw": (ARCHIVE / "raw.csv").read_bytes().decode("ascii"),
        "kit": base64.b64encode(kit()).decode("ascii"),
        "formula": {
            r["id"]: (D / "smt" / (r["id"] + ".smt2")).read_text("ascii")
            for r in formal["claims"]
        },
    }
    js = (
        "globalThis.CR11 = "
        + json.dumps(data, sort_keys=True, separators=(",", ":"))
        + ";\n"
    ).encode()
    asset = ROOT / "public/assets/validation-data.js"
    if write:
        asset.write_bytes(js)
    need(asset.read_bytes() == js, "offline evidence mismatch")
    print("PASS offline evidence, formulas and comparison ZIP")


if __name__ == "__main__":
    audit("--write" in sys.argv)
