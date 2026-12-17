"""Offline CR-09 archive audit. With --native also rebuild the complete Rust stream."""

import argparse
import csv
import hashlib
import io
import json
import sqlite3
import sys
from collections import Counter
from pathlib import Path

D = Path(__file__).resolve().parent
ROOT = D.parent
STUDY = ROOT / "registry/study"
OUT = D / "results"
sys.path[:0] = [str(ROOT / "margins"), str(STUDY)]
from importlib.util import module_from_spec, spec_from_file_location

import analyze as old
from check import cr, need, verify


def native():
    spec = spec_from_file_location("margin_runner", ROOT / "margins/reproduce.py")
    runner = module_from_spec(spec)
    spec.loader.exec_module(runner)
    exe = runner.build()
    runner.test(exe)
    return lambda q: runner.run(exe, q)


BUDGETS = [50, 100, 200, 500, 1000]
BANDS = old.GROUPS


def sha(data):
    return hashlib.sha256(data).hexdigest()


def file_rows(rows):
    out = io.StringIO()
    w = csv.DictWriter(out, fieldnames=list(rows[0]), lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    return out.getvalue()


def reference(obs, cuts):
    db = sqlite3.connect(":memory:")
    try:
        db.execute(
            "CREATE TABLE cuts(y TEXT PRIMARY KEY,a INTEGER,b INTEGER,c INTEGER)"
        )
        db.execute(
            "CREATE TABLE panel(code TEXT,y TEXT,x INTEGER,recorded TEXT, PRIMARY KEY(code,y))"
        )
        db.executemany(
            "INSERT INTO cuts VALUES (?,?,?,?)",
            [(y, *old.bounds(t)) for y, t in cuts.items()],
        )
        db.executemany(
            "INSERT INTO panel VALUES (?,?,?,?)",
            [
                (o["economy"], o["gni_year"], o["atlas_usd"] or None, o["recorded"])
                for o in obs
            ],
        )
        return {
            (code, y): vals
            for code, y, *vals in db.execute((D / "reference.sql").read_text())
        }
    finally:
        db.close()


def summary(rows):
    ready = [r for r in rows if r["distance"] is not None]
    missing = len(rows) - len(ready)
    changed = [r for r in ready if r["result"] == "different"]
    result = []
    for b in BUDGETS:
        exposed = [r for r in ready if 10000 * r["distance"] <= b * int(r["atlas_usd"])]
        reconciled = sum(
            10000 * abs(r["edit"]) <= b * int(r["atlas_usd"]) for r in changed
        )
        result.append(
            {
                "bps": b,
                "sensitive": len(exposed),
                "codes": len({r["economy"] for r in exposed}),
                "possible_min": len(exposed),
                "possible_max": len(exposed) + missing,
                "reconciled": reconciled,
            }
        )
    return {
        "cells": len(rows),
        "observed": len(ready),
        "missing": missing,
        "codes": len({r["economy"] for r in ready}),
        "different": len(changed),
        "budgets": result,
    }


def audit(run=None, write=False):
    need(not write or run is not None, "regeneration requires native execution")
    cuts = {t["gni_year"]: t for t in old.rows("thresholds")}
    obs = old.rows("observations")
    frozen = old.rows("results")
    refs = reference(obs, cuts)
    need(len(obs) == len(refs) == len(frozen) == 1090 and len(cuts) == 5, "panel")
    registry = (STUDY / "atlas.crp").read_text()
    need(old.package(cuts) == registry, "schedule drift")
    pkg = old.cr.parse(registry)
    specs = {
        y: old.cr.schedule(pkg[2][-1], t["effective"], pkg[1])[0]["spec"]
        for y, t in cuts.items()
    }
    queries = []
    for o in obs:
        if o["atlas_usd"]:
            y = o["gni_year"]
            queries.append(
                [
                    specs[y],
                    *old.case(o["economy"], y, o["atlas_usd"]),
                    "atlas_usd",
                    "band",
                    "0",
                    "200000",
                ]
            )
    claims = (
        run(queries)
        if run
        else (OUT / "certificates.jsonl").read_bytes().splitlines(keepends=True)
    )
    need(len(queries) == len(claims) == 982, "certificate count")
    records = []
    idx = 0
    probes = 0
    for o, archived in zip(obs, frozen, strict=True):
        code, y, s, g = [o[k] for k in ["economy", "gni_year", "atlas_usd", "recorded"]]
        need(
            all(
                o[k] == archived[k]
                for k in ("economy", "gni_year", "atlas_usd", "recorded")
            )
            and cuts[y]["edition"] == archived["edition"],
            "archived identity",
        )
        need(g == "" or g in BANDS, "recorded label")
        band = lo = hi = dist = edit = down = up = identity = None
        status = "missing_gni" if g else "missing_both"
        if s:
            q, raw = queries[idx], claims[idx]
            idx += 1
            cert = verify(q, raw)
            identity = sha(raw)
            x = int(s)
            band = BANDS[int(cert["y"]) - 1]
            need(x > 0 and band == archived["replay"], "observed band")
            status = ("match" if band == g else "different") if g else "missing_group"
            lo, hi = map(int, cert["stable"])
            down = x - lo + 1 if cert["below"] else None
            up = hi + 1 - x if cert["above"] else None
            dist = min(n for n in [down, up] if n is not None)
            rec = old.cr.run(pkg, *q[1:5])
            need(sha(rec) == archived["receipt_sha256"], "registry history")
            need(
                sha(cr.canonical(json.loads(rec)["graph"][0]["receipt"]))
                == cert["receipt_sha256"],
                "inner receipt",
            )
            tests = [(lo, band), (hi, band)]
            for side in ("below", "above"):
                if witness := cert[side]:
                    tests.append((int(witness["x"]), BANDS[int(witness["y"]) - 1]))
            if g:
                borders = [0] + [n + 1 for n in old.bounds(cuts[y])] + [200001]
                i = BANDS.index(g)
                target = min(max(x, borders[i]), borders[i + 1] - 1)
                edit = target - x
                if edit:
                    tests.append((target, g))
            for v, label in tests:
                csv0, id0, on0, cut0 = old.case(code, y, str(v))
                probe = old.cr.run(
                    pkg,
                    csv0.replace("WDI.NY.GNP.PCAP.CD", "hypothetical.margin"),
                    id0,
                    on0,
                    cut0,
                )
                need(
                    BANDS[int(json.loads(probe)["outputs"][0]["value"]) - 1] == label,
                    "boundary probe",
                )
                probes += 1
        else:
            need(
                not archived["receipt_sha256"] and not archived["replay"],
                "missing income",
            )
        need(
            [band, lo, hi, dist, edit] == refs[code, y]
            and status == archived["result"],
            "SQL or status disagreement",
        )
        records.append(
            {
                "economy": code,
                "gni_year": y,
                "atlas_usd": s,
                "recorded": g,
                "replay": band,
                "result": status,
                "stable_low": lo,
                "stable_high": hi,
                "down": down,
                "up": up,
                "distance": dist,
                "edit": edit,
                "certificate_sha256": identity,
            }
        )
    counts = Counter(r["economy"] for r in records if r["distance"] is not None)
    balanced = [r for r in records if counts[r["economy"]] == 5]
    need(len({o["economy"] for o in obs}) == 218, "codes")
    report = {
        "pooled": summary(records),
        "balanced": summary(balanced),
        "years": {y: summary([r for r in records if r["gni_year"] == y]) for y in cuts},
        "probes": probes,
    }
    panel = file_rows(records)
    corpus = b"".join(claims)
    inputs = [
        STUDY / k
        for k in (
            "observations.csv",
            "thresholds.csv",
            "results.csv",
            "atlas.crp",
            "sources.json",
        )
    ] + [D / "PROTOCOL.md", D / "reference.sql"]
    manifest = {p.relative_to(ROOT).as_posix(): sha(p.read_bytes()) for p in inputs}
    manifest["certificates.jsonl"] = sha(corpus)
    stream = b"".join(cr.canonical(q) for q in queries)
    manifest["queries.jsonl"] = sha(stream)
    manifest["panel.csv"] = sha(panel.encode())
    payload = {
        "panel": panel,
        "rules": specs,
        "claims": corpus.decode("ascii"),
        "cut": old.CUT,
    }
    files = {
        OUT / "panel.csv": panel.encode(),
        OUT / "queries.jsonl": stream,
        OUT / "certificates.jsonl": corpus,
        OUT / "summary.json": (
            json.dumps(report, sort_keys=True, indent=2) + "\n"
        ).encode(),
        OUT / "fingerprints.json": cr.canonical(manifest),
        ROOT / "public/assets/margin-data.js": b"window.MARGIN_DATA="
        + cr.canonical(payload).rstrip()
        + b";\n",
    }
    js = (ROOT / "public/assets/margins.js").read_text()
    need(
        sha(cr.canonical(payload).rstrip()) in js and sha(registry.encode()) in js,
        "review browser pins",
    )
    for path, content in files.items():
        if write:
            path.write_bytes(content)
        need(path.read_bytes() == content, "archive drift " + path.name)
    print(
        f"PASS {idx} independent certificates and nested receipts, {len(refs)} SQL rows, {probes} additional full registry replays"
    )
    print("PASS archive", sha(corpus))
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--native", action="store_true")
    parser.add_argument("--freeze", action="store_true")
    args = parser.parse_args()
    audit(native() if args.native else None, args.freeze)
