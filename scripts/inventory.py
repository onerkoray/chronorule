"""Check locked third-party metadata, or explicitly update the inventory."""

import csv
import io
import json
import subprocess
import sys
import tomllib
from pathlib import Path

root = Path(__file__).resolve().parents[1]
meta = json.loads(
    subprocess.check_output(
        ["cargo", "metadata", "--format-version", "1", "--locked", "--offline"],
        cwd=root,
    )
)
lock = tomllib.loads((root / "Cargo.lock").read_text(encoding="utf8"))
checksums = {
    (p["name"], p["version"]): p["checksum"] for p in lock["package"] if "source" in p
}
out = io.StringIO()
w = csv.writer(out, lineterminator="\n")
w.writerow(["package", "version", "declared_license", "registry_sha256", "source"])
for p in sorted(meta["packages"], key=lambda p: p["id"]):
    if p["source"]:
        key = (p["name"], p["version"])
        w.writerow(
            [
                *key,
                p["license"],
                checksums.pop(key),
                "https://crates.io/crates/" + "/".join(key),
            ]
        )
if checksums:
    raise ValueError("Incomplete inventory")
path = root / "docs/dependencies.csv"
report = out.getvalue().encode()
if sys.argv[1:] == ["--write"]:
    path.write_bytes(report)
if report != path.read_bytes():
    raise ValueError("Inventory mismatch")
print("PASS locked dependency inventory", len(report.splitlines()) - 1)
