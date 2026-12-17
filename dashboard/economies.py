"""Optional rebuild of the WDI label subset from the pinned response."""

import csv
import hashlib
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
source = json.loads((ROOT / "registry/study/sources.json").read_bytes())["gni"]
response = Path(sys.argv[1]).read_bytes()
if hashlib.sha256(response).hexdigest() != source["sha256"]:
    raise ValueError("WDI response differs from the study vintage")
with (ROOT / "coalitions/results/panel.csv").open(encoding="utf-8", newline="") as f:
    codes = {r["decision"] for r in csv.DictReader(f) if r["study"] == "atlas"}
names = {}
for row in json.loads(response)[1]:
    code = row["countryiso3code"]
    if code in codes:
        label = row["country"]["value"]
        if names.setdefault(code, label) != label:
            raise ValueError(code)
if set(names) != codes:
    raise ValueError("missing economy")
payload = (json.dumps(names, sort_keys=True, indent=2) + "\n").encode()
dest = HERE / "economies.json"
if sys.argv[2:] == ["--write"]:
    dest.write_bytes(payload)
if dest.read_bytes() != payload:
    raise ValueError("economy labels")
print("PASS", len(names), "WDI economy labels from pinned study input")
