"""Compare matched economies under crossed annual GNI and schedule years."""

import csv
import json
import sqlite3
from collections import Counter
from pathlib import Path

from reference import check_registry as cr
from study.analyze import GROUPS, case, rows

D = Path(__file__).resolve().parent


def crossed(spec, write=False):
    db = sqlite3.connect(":memory:")
    db.executescript("""
    CREATE TABLE facts(code TEXT,y INTEGER,x INTEGER,PRIMARY KEY(code,y));
    CREATE TABLE limits(y INTEGER PRIMARY KEY,a INTEGER,b INTEGER,c INTEGER);
    CREATE VIEW bands AS
    SELECT code,f.y AS observation,t.y AS schedule,
           (x>a)+(x>b)+(x>c) AS band
    FROM facts f CROSS JOIN limits t;
    """)
    db.executemany(
        "INSERT INTO facts VALUES (?,?,?)",
        [
            (r["economy"], int(r["gni_year"]), int(r["atlas_usd"]))
            for r in rows("observations")
            if r["atlas_usd"]
        ],
    )
    db.executemany(
        "INSERT INTO limits VALUES (?,?,?,?)",
        [
            (r["gni_year"], r["low"], r["lower_middle"], r["upper_middle"])
            for r in rows("thresholds")
        ],
    )
    bands = {(k, y, t): GROUPS[v] for k, y, t, v in db.execute("SELECT * FROM bands")}
    with (D / "results.csv").open(encoding="ascii") as f:
        for r in csv.DictReader(f):
            y = int(r["gni_year"])
            cr.need(
                bands.get((r["economy"], y, y), "") == r["replay"], "SQL annual result"
            )
    table = [
        "economy,first_year,second_year,first_usd,second_usd,baseline,income_only,threshold_only,both,pattern"
    ]
    counts = Counter()
    checks = []
    pkg = cr.parse(spec)
    for (
        k,
        y,
        x,
        z,
        w,
    ) in db.execute("""SELECT f.code,f.y,f.x,g.y,g.x FROM facts f JOIN facts g
        ON f.code=g.code AND g.y=f.y+1 ORDER BY f.y,f.code"""):
        a, b, c, d = [bands[k, t, u] for t, u in [(y, y), (z, y), (y, z), (z, z)]]
        for obs, sched, value, expected in [(z, y, w, b), (y, z, x, c)]:
            csv_text, _, on, cut = case(k, sched, value)
            csv_text = csv_text.replace(f"{k}.{sched},", f"hyp.{k}.{obs},").replace(
                "WDI.NY.GNP.PCAP.CD", "hypothetical.cross"
            )
            args = csv_text, f"hyp.{k}.{obs}.{sched}", on, cut
            raw = cr.run(pkg, *args)
            cr.need(
                GROUPS[int(json.loads(raw)["outputs"][0]["value"]) - 1] == expected,
                "SQL crossed result",
            )
            checks.append((args, raw))
        if a == d:
            kind = "stable" if b == c == a else "offset"
        elif b == d and c == d:
            kind = "either"
        elif b == d:
            kind = "income"
        elif c == d:
            kind = "threshold"
        else:
            kind = "joint"
        counts[kind] += 1
        table.append(f"{k},{y},{z},{x},{w},{a},{b},{c},{d},{kind}")
    db.close()
    data = ("\n".join(table) + "\n").encode("ascii")
    path = D / "pairs.csv"
    if write:
        path.write_bytes(data)
    cr.need(path.read_bytes() == data, "paired comparisons drift")
    print(
        "Adjacent pairs", len(table) - 1, dict(counts), "crossed replays", len(checks)
    )
    return checks
