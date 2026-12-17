"""Reconstruct the frozen table tokens from both formats of each USDA publication."""

import argparse
import hashlib
import json
import re
import subprocess
import urllib.request
from datetime import date
from pathlib import Path

HERE = Path(__file__).resolve().parent
SRC = HERE / "sources"
BASE = "https://release.nass.usda.gov/reports/"
YEARS = range(2021, 2025)
CROPS = {
    "corn": (
        "Corn for Grain Area Harvested, Yield",
        "Corn Area Planted for All Purposes and Harvested for Grain, Yield",
    ),
    "soybeans": (
        "Soybeans for Beans Area Harvested, Yield",
        "Soybeans for Beans Area Planted and Harvested, Yield",
    ),
}
MONTHS = [
    "January",
    "February",
    "March",
    "April",
    "May",
    "June",
    "July",
    "August",
    "September",
    "October",
    "November",
    "December",
]
FILES = sorted(
    [f"crop{m:02}{y % 100}" for y in YEARS for m in range(8, 12)]
    + [f"cropan{y}" for y in range(22, 27)]
)


def need(cond, msg):
    if not cond:
        raise ValueError(msg)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def issued(s, annual):
    match = re.search(
        r"(?:This report was approved on |Released )([A-Z][a-z]+) (\d+), (\d{4})", s
    )
    need(match, "No issue date")
    m, d, y = match.groups()
    dt = date(int(y), MONTHS.index(m) + 1, int(d))
    need((dt.month == 1) == annual, "Unexpected month")
    return dt


def parse(lines, title, count, pdf):
    starts = [
        i
        for i, line in enumerate(lines)
        if line.strip().startswith(title)
        and any(a.strip().startswith("Alabama ") for a in lines[i : i + 18])
    ]
    need(len(starts) == count, (title, pdf, starts))
    for pos in starts:
        group = {}
        for idx in range(pos + 1, min(pos + 90, len(lines))):
            line = lines[idx].strip()
            if not group and not line.startswith("Alabama "):
                continue
            if not line.strip(" :"):
                continue
            if pdf:
                parts = re.split(r"\.{2,}\s*|\s{2,}(?=[\d(])", line, maxsplit=1)
            else:
                parts = line.split(":", 1)
            need(len(parts) == 2, (title, line))
            place = re.sub(r"\s+\d+/?$", "", parts[0].strip(". ").strip())
            cells = parts[1].split()
            need(
                re.fullmatch(r"[A-Za-z ]+", place) and place not in group,
                (title, line, place),
            )
            need(
                len(cells) in {6, 7}
                and all(
                    re.fullmatch(r"(?:\d[\d,]*(?:\.\d)?|\(NA\))", x) for x in cells
                ),
                (title, idx + 1, line, cells),
            )
            group[place] = (idx + 1, cells)
            if place == "United States":
                break
        need("United States" in group and len(group) > 20, title)
        yield group


def extract(folder):
    register = []
    stats = []
    for doc in FILES:
        annual = "an" in doc
        txt = (folder / (doc + ".txt")).read_bytes()
        pdf = (folder / (doc + ".pdf")).read_bytes()
        string = txt.decode("latin1")
        layout = subprocess.check_output(
            ["pdftotext", "-layout", str(folder / (doc + ".pdf")), "-"]
        ).decode("utf8")
        issued_on = issued(string, annual)
        need(
            issued_on == issued(layout, annual)
            and doc.endswith(f"{issued_on.year % 100}")
            and (annual or int(doc[4:6]) == issued_on.month),
            doc,
        )
        register.append(
            {
                "id": doc,
                "edition": issued_on.isoformat(),
                "date_basis": "approval" if annual else "release",
                "title": f"Crop Production {issued_on.year - 1} Summary"
                if annual
                else "Crop Production",
                "files": {
                    ext: {
                        "url": BASE + doc + "." + ext,
                        "sha256": sha(b),
                        "bytes": len(b),
                    }
                    for ext, b in [("txt", txt), ("pdf", pdf)]
                },
            }
        )
        lines = layout.split("\n")
        for crop, titles in CROPS.items():
            title = titles[int(annual)]
            n = 1 + int(annual)
            groups = list(parse(string.split("\n"), title, n, False))
            for k, (block, second) in enumerate(
                zip(groups, parse(lines, title, n, True), strict=True)
            ):
                need(
                    block.keys() == second.keys(),
                    (doc, crop, block.keys() ^ second.keys()),
                )
                for geo, (lineno, cells) in block.items():
                    no2, other = second[geo]
                    page = 1 + sum(x.count("\f") for x in lines[:no2])
                    need(cells == other, (doc, crop, geo, cells, other))
                    need(
                        len(cells) == (6 if annual or issued_on.month == 8 else 7),
                        (doc, geo, cells),
                    )
                    stats.append(
                        [
                            doc,
                            crop,
                            ["harvest", "output"][k] if annual else "forecast",
                            geo,
                            lineno,
                            page,
                            cells,
                        ]
                    )
            need(len(groups) == 1 or groups[0].keys() == groups[1].keys(), (doc, crop))
    return register, stats


def encoded(reg, stats):
    return {
        "editions.json": (json.dumps(reg, indent=2) + "\n").encode(),
        "cells.jsonl": "".join(
            json.dumps(s, separators=(",", ":")) + "\n" for s in stats
        ).encode(),
    }


def main():
    arg = argparse.ArgumentParser(description=__doc__)
    arg.add_argument("folder", type=Path)
    arg.add_argument("--download", action="store_true")
    arg.add_argument(
        "--candidate",
        type=Path,
        help="Write a proposed extract to a new directory instead of checking the frozen files",
    )
    opts = arg.parse_args()
    if opts.download:
        opts.folder.mkdir(exist_ok=True, parents=True)
        for rec in json.loads((SRC / "editions.json").read_bytes()):
            for ext, info in rec["files"].items():
                path = opts.folder / (rec["id"] + "." + ext)
                need(
                    info["url"] == BASE + path.name
                    and rec["id"] in FILES
                    and ext in ("txt", "pdf"),
                    "URL",
                )
                if not path.exists():
                    with urllib.request.urlopen(info["url"], timeout=60) as response:
                        blob = response.read(10000000)
                    need(sha(blob) == info["sha256"], f"Source drift at {path}")
                    with path.open("xb") as f:
                        f.write(blob)
                need(
                    sha(path.read_bytes()) == info["sha256"],
                    f"Cached bytes differ at {path}",
                )
    reg, stats = extract(opts.folder)
    if opts.candidate:
        opts.candidate.mkdir()
    for name, b in encoded(reg, stats).items():
        if opts.candidate:
            (opts.candidate / name).write_bytes(b)
        else:
            need(b == (SRC / name).read_bytes(), f"Extract drift in {name}")
    print(
        f"PASS {len(reg)} editions, {len(reg) * 2} files, {len(stats)} pairs of table rows, {sum(len(r[-1]) for r in stats)} matched cell tokens"
    )


if __name__ == "__main__":
    main()
