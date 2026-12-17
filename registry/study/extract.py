"""Optional source audit. Read four original files only after verifying their SHA-256."""

import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

import openpyxl

D = Path(__file__).resolve().parent


def check(ok):
    if not ok:
        raise ValueError("Unexpected source version or structure")


def extract(folder):
    for file, info in json.loads((D / "sources.json").read_bytes()).items():
        check(
            hashlib.sha256((folder / file).read_bytes()).hexdigest() == info["sha256"]
        )
    wb = openpyxl.load_workbook(
        folder / "historical.xlsx", data_only=True, read_only=True
    )
    t = list(wb["Thresholds"].values)
    s = list(wb["Country Analytical History"].values)
    meta, rows = json.loads((folder / "gni").read_bytes())
    lookup = {
        (x["countryiso3code"], int(x["date"])): x["value"]
        for x in rows
        if x["countryiso3code"]
    }
    check(
        meta["lastupdated"] == "2026-11-11"
        and meta["total"] == len(rows) == len(lookup) + 25
    )
    panel = ["economy,gni_year,sheet_row,atlas_usd,recorded,status"]
    thresholds = ["gni_year,edition,effective,low,lower_middle,upper_middle"]
    for j in range(5):
        i = 49 + j
        year = 2021 + j
        check(t[6][i] == s[5][36 + j] == year)
        bounds = [
            [int(n.replace(",", "")) for n in re.findall(r"[0-9,]+", t[z][i])]
            for z in range(20, 24)
        ]
        a, b, c = [r[-1] for r in bounds[:3]]
        check(bounds == [[a], [a + 1, b], [b + 1, c], [c]])
        thresholds.append(f"{year},{t[5][i]},{t[4][i].date()},{a},{b},{c}")
        for idx, row in enumerate(s[6:224], 7):
            code = row[0]
            v = lookup.get((code, year))
            group = row[36 + j]
            check(
                group in ("L", "LM", "UM", "H", None) and (v is None or type(v) is int)
            )
            status = (
                "absent"
                if (code, year) not in lookup
                else "null"
                if v is None
                else "observed"
            )
            panel.append(
                f"{code},{year},{idx},{'' if v is None else v},{group or ''},{status}"
            )
    headers = ["flow_year,gni_year,low,lower_middle,upper_middle"]
    for flow, pdf in [(2024, "o24.pdf"), (2025, "o2025.pdf")]:
        text = subprocess.check_output(
            ["pdftotext", "-layout", str(folder / pdf), "-"]
        ).decode()
        top = " ".join(text.splitlines()[:8])
        check(str(flow) + " flows" in top and "in 2022" in top)
        nums = sorted(int(a + b) for a, b in re.findall(r"\$\s*(\d+)\s+(\d{3})", top))
        check(len(nums) == 5 and nums[1] == nums[0] + 1 and nums[3] == nums[2] + 1)
        headers.append(f"{flow},2022,{nums[0]},{nums[2]},{nums[4]}")
    for name, lines in [
        ("observations", panel),
        ("thresholds", thresholds),
        ("oecd", headers),
    ]:
        data = ("\n".join(lines) + "\n").encode("ascii")
        target = D / (name + ".csv")
        if "--write" in sys.argv:
            target.write_bytes(data)
        check(target.read_bytes() == data)
        print("Verified", target.name, len(lines) - 1)


if __name__ == "__main__":
    extract(Path(sys.argv[1]))
