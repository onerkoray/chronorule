"""Reconstruct historical classifications using one later snapshot of Atlas GNI."""

import csv
import hashlib
import json
import sys
from collections import Counter
from pathlib import Path

D = Path(__file__).resolve().parent
sys.path.insert(0, str(D.parent))
from reference import check_registry as cr

CUT = "2026-12-16"
GROUPS = ["L", "LM", "UM", "H"]


def rows(name):
    with (D / (name + ".csv")).open(encoding="ascii") as f:
        return list(csv.DictReader(f))


def bounds(t):
    return [int(t[k]) for k in ["low", "lower_middle", "upper_middle"]]


def package(thresholds):
    text = "registry atlas income\n"
    schedule = ""
    for year, t in thresholds.items():
        fy = t["edition"]
        date = t["effective"]
        a, b, c = bounds(t)
        schedule += f"""node income {fy} {date} {int(year) + 2}-07-01
rule atlas_band
input atlas_usd count
const lm_floor count {a + 1}
const um_floor count {b + 1}
const h_floor count {c + 1}
const low count 1
const lm count 2
const um count 3
const high count 4
choose_ge first atlas_usd lm_floor lm low
choose_ge second atlas_usd um_floor um first
choose_ge band atlas_usd h_floor high second
emit band
end
"""
        text += f"edition {fy} {date} WB.DR0095334.{fy}\n" + schedule
    return text


def case(code, year, value):
    date = f"{int(year) + 1}-07-01"
    csv = (
        cr.HEADER
        + f"\n{code}.{year},atlas_usd,{date},{int(year) + 2}-07-01,{CUT},,{value},count,WDI.NY.GNP.PCAP.CD\n"
    )
    return csv, f"{code}.{year}", date, CUT


def study(write=False):
    def freeze(name, data):
        path = D / name
        if write:
            path.write_bytes(data)
        cr.need(path.read_bytes() == data, "drift " + name)

    thresholds = {t["gni_year"]: t for t in rows("thresholds")}
    spec = package(thresholds)
    freeze("atlas.crp", spec.encode())
    pkg = cr.parse(spec)
    cr.need(not json.loads(cr.changes(pkg))["changes"], "prospective schedule")
    headers = rows("oecd")
    cr.need(
        len(headers) == 2
        and all(bounds(h) == bounds(thresholds[h["gni_year"]]) for h in headers),
        "DAC header",
    )
    cases = []
    for year, t in thresholds.items():
        for n in bounds(t):
            for v in (n - 1, n, n + 1):
                args = case("TEST", year, v)
                rec = cr.run(pkg, *args)
                cr.need(
                    int(json.loads(rec)["outputs"][0]["value"])
                    == 1 + sum(v > x for x in bounds(t)),
                    "boundary",
                )
                cases.append((args, rec))
    counts = Counter()
    by_year = {y: Counter() for y in thresholds}
    matrix = {g: dict.fromkeys(GROUPS, 0) for g in GROUPS}
    seen = set()
    table = ["economy,gni_year,edition,atlas_usd,recorded,replay,result,receipt_sha256"]
    for row in rows("observations"):
        code, y, x, g = [
            row[k] for k in ("economy", "gni_year", "atlas_usd", "recorded")
        ]
        cr.need((code, y) not in seen, "duplicate observation")
        seen.add((code, y))
        h = band = ""
        t = thresholds[y]
        if x:
            args = case(code, y, x)
            rec = cr.run(pkg, *args)
            cases.append((args, rec))
            h = hashlib.sha256(rec).hexdigest()
            band = GROUPS[int(json.loads(rec)["outputs"][0]["value"]) - 1]
            cr.need(
                band == GROUPS[sum(int(x) > u for u in bounds(t))],
                "threshold disagreement",
            )
            if g:
                matrix[g][band] += 1
        status = (
            ("match" if g == band else "different")
            if x and g
            else "missing_both"
            if not x and not g
            else "missing_group"
            if not g
            else "missing_gni"
        )
        counts[status] += 1
        by_year[y][status] += 1
        table.append(",".join([code, y, t["edition"], x, g, band, status, h]))
    cr.need(
        len(seen) == 1090
        and all(sum(vals.values()) == 218 for vals in by_year.values()),
        "panel",
    )
    freeze("results.csv", ("\n".join(table) + "\n").encode())
    summary = {
        "cut": CUT,
        "rows": len(seen),
        "counts": counts,
        "years": by_year,
        "recorded_by_replay": matrix,
        "threshold_checks": 45,
        "dac_headers": len(headers),
        "comparable": counts["match"] + counts["different"],
    }
    freeze(
        "summary.json", (json.dumps(summary, sort_keys=True, indent=2) + "\n").encode()
    )
    print("Historical groups", dict(counts), "comparable", summary["comparable"])
    return spec, cases


if __name__ == "__main__":
    study("--write" in sys.argv)
