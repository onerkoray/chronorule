"""Offline reconstruction of the CR-AGR-01 panel and prespecified estimands."""

import argparse
import csv
import io
import json
from collections import defaultdict
from decimal import Decimal
from fractions import Fraction
from itertools import pairwise

from extract import HERE, SRC, YEARS, need, sha

RESULTS = HERE / "results"
US = "United States"
POOL = "Other States"
FIELDS = ("area_kac", "yield_tenths", "published_kbu")
STAGES = ("forecast_to_forecast", "forecast_to_annual", "annual_to_annual")
ALERTS = ("edition", "published", "operands", "product", "combined")
TARGETS = ("operands", "published", "either")


def freeze():
    for folder, name in [(HERE, "PROTOCOL.sha256"), (SRC, "SHA256SUMS")]:
        for line in (folder / name).read_text().splitlines():
            digest, file = line.split("  ")
            need(sha((folder / file).read_bytes()) == digest, "Changed input: " + file)


def value(s, times=1):
    if s == "(NA)":
        return None
    x = Decimal(s.replace(",", "")) * times
    need(x >= 0 and x == int(x), s)
    return int(x)


def area_output():
    freeze()
    sources = {r["id"]: r for r in json.loads((SRC / "editions.json").read_bytes())}
    areas = {}
    seen = set()
    for line in (SRC / "cells.jsonl").read_bytes().splitlines():
        doc, crop, kind, geo, loc, page, cells = json.loads(line)
        ident = (doc, crop, geo)
        need((*ident, kind) not in seen, ident)
        seen.add((*ident, kind))
        release = sources[doc]["edition"]
        year = int(release[:4])
        if kind == "harvest":
            areas[ident] = (loc, page, cells[3:])
            continue
        if kind == "output":
            aloc, apage, av = areas.pop(ident)
            slots = zip(range(year - 3, year), av, cells[:3], cells[3:], strict=True)
        else:
            need(kind == "forecast", kind)
            aloc, apage = loc, page
            slots = [(year, cells[1], cells[-3], cells[-1])]
        for y, a, b, c in slots:
            if y not in YEARS:
                continue
            yield {
                "crop": crop,
                "year": y,
                "geo": geo,
                "doc": doc,
                "cut": release,
                "phase": "forecast" if kind == "forecast" else "annual",
                "area_kac": value(a),
                "yield_tenths": value(b, 10),
                "published_kbu": value(c),
                "area_line": aloc,
                "output_line": loc,
                "area_page": apage,
                "output_page": page,
            }
    need(not areas, "Unpaired table")


def product(a, y):
    return round(Fraction(a * y, 10))


def key(r):
    return (r["crop"], r["year"], r["geo"])


def slug(k):
    return ".".join(str(x).lower().replace(" ", "_") for x in k)


def meta(r):
    return {
        "series": slug(key(r)),
        "panel": "national" if r["geo"] == US else "state",
        "crop": r["crop"],
        "year": r["year"],
        "geo": r["geo"],
    }


def partition(rows):
    series = defaultdict(list)
    for r in rows:
        series[key(r)].append(r)
    coverage = []
    valid = {}
    for k in sorted(series):
        rs = sorted(series[k], key=lambda x: x["cut"])
        crop, year, place = k
        scheduled = [f"crop{m:02}{year % 100}" for m in range(8, 12)] + [
            f"cropan{year % 100 + i + 1}" for i in range(min(3, 2026 - year))
        ]
        got = [r["doc"] for r in rs]
        need(len(set(got)) == len(got) and not set(got) - set(scheduled), k)
        missing = [d for d in scheduled if d not in got]
        na = [r["doc"] for r in rs if any(r[f] is None for f in FIELDS)]
        status = (
            "pool"
            if place == POOL
            else "unavailable"
            if na
            else "partial"
            if missing
            else "national"
            if place == US
            else "state"
        )
        coverage.append(
            {
                "series": slug(k),
                "crop": crop,
                "year": year,
                "geo": place,
                "status": status,
                "observed": len(rs),
                "expected": len(scheduled),
                "missing": "|".join(missing),
                "na": "|".join(na),
            }
        )
        if status in ("state", "national"):
            need(got == scheduled, k)
            valid[slug(k)] = rs
    need(sum(x["status"] == "national" for x in coverage) == 8, "national coverage")
    return coverage, valid


def evaluate(r):
    a, y, p = (r[f] for f in FIELDS)
    q = product(a, y)
    return {
        **meta(r),
        **r,
        "q": q,
        "half_up": (a * y + 5) // 10,
        "truncated": a * y // 10,
        "residual": q - p,
        "band": int(abs(2 * a * y - 20 * p) <= a + 10),
    }


def change(r, s):
    a, y, p = (r[f] for f in FIELDS)
    b, z, t = (s[f] for f in FIELDS)
    old, new = product(a, y), product(b, z)
    ye = product(a, z) - old
    ae = product(b, y) - old
    cross = new - old - ye - ae
    unexplained = (t - new) - (p - old)
    need(ye + ae + cross + unexplained == t - p, "Reconciliation")
    return {
        **meta(r),
        "from_doc": r["doc"],
        "to_doc": s["doc"],
        "stage": r["phase"] + "_to_" + s["phase"],
        "from_cut": r["cut"],
        "to_cut": s["cut"],
        "area_changed": int(a != b),
        "yield_changed": int(y != z),
        "published_delta": t - p,
        "q_delta": new - old,
        "yield_effect": ye,
        "area_effect": ae,
        "interaction": cross,
        "residual_change": unexplained,
    }


def label(c):
    op = bool(c["area_changed"] or c["yield_changed"])
    pub = c["published_delta"] != 0
    return [op, pub, op or pub], [True, pub, op, c["q_delta"] != 0, op or pub]


def ratio(n, d):
    return round(n / d, 8) if d else None


def matrices(data):
    labels = list(map(label, data))
    for i, target in enumerate(TARGETS):
        for j, alert in enumerate(ALERTS):
            tp, fp, fn, tn = (
                sum(t[i] == x and a[j] == y for t, a in labels)
                for x, y in [(1, 1), (0, 1), (1, 0), (0, 0)]
            )
            need(tp + fp + fn + tn == len(data), "Classification")
            yield {
                "target": target,
                "alert": alert,
                "tp": tp,
                "fp": fp,
                "fn": fn,
                "tn": tn,
                "precision": ratio(tp, tp + fp),
                "recall": ratio(tp, tp + fn),
            }


def summarize(data):
    labels = list(map(label, data))
    return {
        "n": len(data),
        "operand_changes": sum(x[0] for x, _ in labels),
        "published_changes": sum(x[1] for x, _ in labels),
        "hidden_inputs": sum(x[0] and not x[1] for x, _ in labels),
        "output_only": sum(x[1] and not x[0] for x, _ in labels),
        "identical": sum(not x[2] for x, _ in labels),
        "delta_matches": sum(c["q_delta"] == c["published_delta"] for c in data),
        "direction_reversals": sum(
            c["q_delta"] * c["published_delta"] < 0 for c in data
        ),
    }


def accuracy(data, k):
    diffs = [r[k] - r["published_kbu"] for r in data]
    return {
        "method": k,
        "n": len(diffs),
        "exact": diffs.count(0),
        "mean_error": ratio(sum(diffs), len(diffs)),
        "mae": ratio(sum(map(abs, diffs)), len(diffs)),
        "max_abs": max(map(abs, diffs), default=None),
    }


def composition(rows):
    groups = defaultdict(list)
    for r in rows:
        groups[(r["doc"], r["crop"], r["year"])].append(r)
    for _, group in sorted(groups.items()):
        (us,) = [x for x in group if x["geo"] == US]
        parts = [x for x in group if x["geo"] != US]
        usable = [x for x in parts if x["published_kbu"] is not None]
        total = sum(x["published_kbu"] for x in usable)
        yield {
            **meta(us),
            "doc": us["doc"],
            "components": len(parts),
            "missing": len(parts) - len(usable),
            "pool": int(any(x["geo"] == POOL for x in parts)),
            "published": us["published_kbu"],
            "sum_available": total,
            "gap": total - us["published_kbu"],
            "direct_gap": evaluate(us)["residual"],
        }


def endpoints(rows):
    totals = [r["published_kbu"] for r in rows]
    nz = [t - p for p, t in pairwise(totals) if t != p]
    return {
        **meta(rows[0]),
        "first": totals[0],
        "last": totals[-1],
        "reversal": int(any(x * y < 0 for x, y in pairwise(nz))),
        "return_to_start": int(totals[0] == totals[-1] and bool(nz)),
        "any_round_trip": int(
            any(
                totals[i] == totals[j] and len(set(totals[i : j + 1])) > 1
                for i in range(len(totals))
                for j in range(i + 2, len(totals))
            )
        ),
    }


def csv_bytes(rows):
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=list(rows[0]), lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    return buf.getvalue().encode()


def json_bytes(x):
    return (json.dumps(x, sort_keys=True, separators=(",", ":")) + "\n").encode()


def analyze():
    rows = sorted(area_output(), key=lambda r: (key(r), r["cut"]))
    coverage, series = partition(rows)
    calc = [evaluate(r) for v in series.values() for r in v]
    pairs = [change(a, b) for v in series.values() for a, b in pairwise(v)]
    ends = [
        dict(window=w, **endpoints(v[:n]))
        for w, n in [("full", None), ("first_annual", 5)]
        for v in series.values()
    ]
    conf = []
    summaries = []
    checks = []
    for panel in ("state", "national"):
        chosen = [r for r in calc if r["panel"] == panel]
        for crop in ("all", "corn", "soybeans"):
            subset = [r for r in chosen if crop == "all" or r["crop"] == crop]
            for method in ("q", "half_up", "truncated"):
                checks.append(
                    dict(
                        panel=panel,
                        crop=crop,
                        **accuracy(subset, method),
                        outside_band=sum(not r["band"] for r in subset),
                    )
                )
            matches = [
                p
                for p in pairs
                if p["panel"] == panel and (crop == "all" or p["crop"] == crop)
            ]
            for stage in ("all", "first_annual", *STAGES):
                sample = [
                    c
                    for c in matches
                    if stage == "all"
                    or c["stage"] == stage
                    or (stage == "first_annual" and c["stage"] != STAGES[-1])
                ]
                tags = {"panel": panel, "crop": crop, "stage": stage}
                conf.extend({**tags, **m} for m in matrices(sample))
                summaries.append({**tags, **summarize(sample)})
    tables = {
        "observations": rows,
        "coverage": coverage,
        "estimates": calc,
        "transitions": pairs,
        "endpoints": ends,
        "confusion": conf,
        "summary": summaries,
        "accuracy": checks,
        "composition": list(composition(rows)),
    }
    files = {
        RESULTS / (name + ".csv"): csv_bytes(table) for name, table in tables.items()
    }
    files[HERE.parents[1] / "public/assets/editions.js"] = (
        b"window.CROP_PANEL=" + json_bytes(series).rstrip() + b";\n"
    )
    print(
        "Panel",
        len(rows),
        "observations,",
        len(series),
        "complete series,",
        len(calc),
        "eligible cuts,",
        len(pairs),
        "adjacent pairs",
    )
    return files, series


def compare(files, write=False):
    for path, data in files.items():
        if write:
            path.write_bytes(data)
        else:
            need(path.read_bytes() == data, "Reproduction mismatch in " + path.name)
    print("WROTE" if write else "PASS", len(files), "artifacts")


if __name__ == "__main__":
    args = argparse.ArgumentParser()
    args.add_argument(
        "--write", action="store_true", help="Regenerate deterministic outputs"
    )
    compare(analyze()[0], args.parse_args().write)
