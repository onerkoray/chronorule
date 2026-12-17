"""Rebuild paired queries, audit every claim, and compare the two earlier studies."""

import argparse
import csv
import io
import json
import os
import subprocess
from collections import Counter
from fractions import Fraction
from pathlib import Path

from build import deps
from check import D, canonical, need, ref, sha, verify

ROOT = D.parent
DATA = D / "results"
EX = D / "examples"
AGR = ROOT / "research/nass/results"
WB = ROOT / "registry/study"
BANDS = ["L", "LM", "UM", "H"]


def rows(path):
    with path.open(encoding="ascii") as f:
        return list(csv.DictReader(f))


def sample():
    return [
        (EX / "award.crp").read_text(),
        (EX / "award.csv").read_text(),
        "demo",
        "2026-02-01",
        "2026-02-01",
        "2026-02-01",
        "2026-04-01",
        "total",
    ]


def cases():
    yield "example", "linked", sample(), None
    gap = (EX / "gap.crp").read_text()
    est = {(r["series"], r["doc"]): r for r in rows(AGR / "estimates.csv")}
    for t in rows(AGR / "transitions.csv"):
        key = t["series"]
        a, b = [est[key, t[k + "_doc"]] for k in ("from", "to")]
        on = t["year"] + "-07-01"
        ledger = ref.HEAD + "\n"
        for i, r in enumerate((a, b)):
            for k, field, unit in [
                ("area", "area_kac", "kac"),
                ("yield", "yield_tenths", "dbu_per_ac"),
                ("published", "published_kbu", "kbu"),
            ]:
                ledger += (
                    ",".join(
                        [
                            k + str(i),
                            k,
                            t["year"] + "-01-01",
                            str(int(t["year"]) + 1) + "-01-01",
                            r["cut"],
                            b["cut"] if i == 0 else "",
                            r[field],
                            unit,
                            r["doc"],
                        ]
                    )
                    + "\n"
                )
        need((a["cut"], b["cut"]) == (t["from_cut"], t["to_cut"]), "publication date")
        yield (
            "nass",
            t["panel"],
            [gap, ledger, key, on, a["cut"], on, b["cut"], "residual"],
            (a, b, t),
        )
    atlas = (WB / "atlas.crp").read_text()
    cut = "2026-12-16"
    for t in rows(WB / "pairs.csv"):
        k = t["economy"]
        ledger = ref.HEAD + "\n"
        dates = []
        for label in ("first", "second"):
            year = int(t[label + "_year"])
            on = f"{year + 1}-07-01"
            dates.append(on)
            ledger += f"{k}.{year},atlas_usd,{on},{year + 2}-07-01,{cut},,{t[label + '_usd']},count,WDI.NY.GNP.PCAP.CD\n"
        yield (
            "atlas",
            "economy",
            [atlas, ledger, k, dates[0], cut, dates[1], cut, "band"],
            t,
        )


def compare_legacy(family, c, source):
    v = list(map(int, c["values"]))
    ids = [f["id"] for f in c["factors"]]
    if family == "nass":
        a, b, t = source
        for m, actual in enumerate(v):

            def choose(k, field, m=m):
                tag = "fact/" + k
                return int(
                    (b if tag in ids and m & (1 << ids.index(tag)) else a)[field]
                )

            predicted = round(
                Fraction(
                    choose("area", "area_kac") * choose("yield", "yield_tenths"), 10
                )
            )
            need(
                actual == choose("published", "published_kbu") - predicted, "NASS cell"
            )
        mask = sum(1 << ids.index(f) for f in ["fact/area", "fact/yield"] if f in ids)
        interaction = (
            int(c["effects"]["dividends"][mask]) if mask.bit_count() == 2 else 0
        )
        need(
            c["effects"]["delta"] == t["residual_change"]
            and interaction == -int(t["interaction"]),
            "NASS reconciliation",
        )
    if family == "atlas":
        for mask, k in enumerate(["baseline", "income_only", "threshold_only", "both"]):
            which = sum(
                1 << ids.index(f)
                for j, f in enumerate(["fact/atlas_usd", "rule/income"])
                if f in ids and mask & (1 << j)
            )
            need(BANDS[v[which] - 1] == source[k], "income cross")
        need(
            (len(set(v)) == 1) == (source["pattern"] == "stable"),
            "income classification",
        )


def compile_native():
    need(deps(D) == deps(ROOT / "registry"), "dependency drift")

    def cargo(*cmd):
        return subprocess.check_output(["cargo", *cmd, "--locked", "--offline"], cwd=D)

    subprocess.run(["cargo", "fmt", "--check"], cwd=D, check=True)
    cargo("test")
    cargo("build", "--release")
    target = Path(
        json.loads(cargo("metadata", "--format-version", "1"))["target_directory"]
    )
    return (
        target / "release" / ("crcoalition.exe" if os.name == "nt" else "crcoalition")
    )


def summarize(table):
    return {
        "pairs": len(table),
        "series": len({r["decision"] for r in table}),
        "cells": sum(r["cells"] for r in table),
        "factors": dict(sorted(Counter(r["factors"] for r in table).items())),
        "classes": dict(sorted(Counter(r["pattern"] for r in table).items())),
        "interactions": sum(r["interaction"] for r in table),
        "multiple_targets": sum(r["target_sets"] > 1 for r in table),
    }


def audit(binary=None, freeze=False, export=None):
    items = list(cases())
    queries = b"".join(canonical(q) for _, _, q, _ in items)
    if binary:
        output = subprocess.check_output([binary], input=queries)
        answers = output.splitlines(keepends=True)
    else:
        need(not freeze, "--freeze requires --native")
        answers = [(EX / "award.claim.json").read_bytes()] + (
            DATA / "claims.jsonl"
        ).read_bytes().splitlines(keepends=True)
    need(len(answers) == len(items) == 2226, "panel size")
    browser = {"specs": {}, "cases": []}
    table = []
    for (family, panel, q, source), raw in zip(items, answers, strict=True):
        try:
            c = verify(q, raw)
        except ValueError as err:
            raise ValueError(f"{q[2]} at {q[4]}: {raw[:110]!r}") from err
        compare_legacy(family, c, source)
        e = c["effects"]
        v = c["values"]
        interaction = int(
            any(i.bit_count() >= 2 and d != "0" for i, d in enumerate(e["dividends"]))
        )
        pattern = (
            "changed" if v[0] != v[-1] else "offset" if len(set(v)) > 1 else "constant"
        )
        need(browser["specs"].setdefault(family, q[0]) == q[0], "unexpected program")
        browser["cases"].append([family, q[1:], sha(raw), pattern, interaction])
        if family == "example":
            continue
        table.append(
            {
                "study": family,
                "panel": panel,
                "decision": q[2],
                "on_a": q[3],
                "cut_a": q[4],
                "on_b": q[5],
                "cut_b": q[6],
                "output": q[7],
                "unit": c["unit"],
                "baseline": v[0],
                "revised": v[-1],
                "delta": e["delta"],
                "factors": len(c["factors"]),
                "cells": len(v),
                "pattern": pattern,
                "interaction": interaction,
                "target_sets": len(e["minimal_target"]),
                "claim_sha256": sha(raw),
            }
        )
    summary = {
        k: summarize([r for r in table if k in (r["panel"], r["study"])])
        for k in ["nass", "state", "national", "atlas"]
    }
    need(
        summary["nass"]["pairs"] == 1444 and summary["atlas"]["pairs"] == 781,
        "coverage",
    )
    out = io.StringIO()
    writer = csv.DictWriter(out, fieldnames=list(table[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(table)
    records = b"".join(answers[1:])
    paths = [
        WB / "pairs.csv",
        WB / "atlas.crp",
        AGR / "estimates.csv",
        AGR / "transitions.csv",
        EX / "gap.crp",
        EX / "award.crp",
        EX / "award.csv",
        D / "PROTOCOL.md",
    ]
    fingerprints = {p.relative_to(ROOT).as_posix(): sha(p.read_bytes()) for p in paths}
    fingerprints.update(
        {
            "stream_with_example": sha(queries),
            "claims.jsonl": sha(records),
            "panel.csv": sha(out.getvalue().encode()),
        }
    )
    files = {
        EX / "award.query.json": canonical(items[0][2]),
        EX / "award.claim.json": answers[0],
        DATA / "panel.csv": out.getvalue().encode(),
        DATA / "claims.jsonl": records,
        DATA / "summary.json": (
            json.dumps(summary, sort_keys=True, indent=2) + "\n"
        ).encode(),
        DATA / "fingerprints.json": canonical(fingerprints),
        ROOT / "public/assets/coalition-data.js": b"globalThis.CR_CASES="
        + canonical(browser).rstrip()
        + b";\n",
    }
    for path, data in files.items():
        if freeze:
            path.write_bytes(data)
        need(path.read_bytes() == data, "archive mismatch " + path.name)
    if export:
        export.mkdir(exist_ok=False, parents=True)
        (export / "queries.jsonl").write_bytes(queries.split(b"\n", 1)[1])
        (export / "claims.jsonl").write_bytes(records)
    print(
        "PASS 2225 research pairs and one synthetic example, independent permutation verification"
    )
    print(
        "PASS archived study cells",
        sum(r["cells"] for r in table),
        "stream",
        sha(records),
    )
    return summary


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--native", action="store_true")
    p.add_argument("--freeze", action="store_true")
    p.add_argument("--export", type=Path)
    args = p.parse_args()
    audit(compile_native() if args.native else None, args.freeze, args.export)
