"""Independent SQL source-to-outcome implementation. No project imports."""

import csv
import json
import sqlite3
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]


def load(db):
    db.execute(
        "CREATE TABLE cells (issue, crop, block, geo, n INTEGER, val INTEGER, PRIMARY KEY (issue,crop,block,geo,n))"
    )
    db.execute("CREATE TABLE calendar(issue PRIMARY KEY, cut TEXT)")
    for info in json.loads((BASE / "sources/editions.json").read_bytes()):
        db.execute("INSERT INTO calendar VALUES (?,?)", (info["id"], info["edition"]))
    for line in (BASE / "sources/cells.jsonl").read_bytes().splitlines():
        issue, crop, block, geo, _, _, fields = json.loads(line)
        for index, v in enumerate(fields, 1):
            # Yield is printed to exactly one decimal. Keep its unscaled digits.
            number = None if v == "(NA)" else int(v.replace(",", "").replace(".", ""))
            db.execute(
                "INSERT INTO cells VALUES(?,?,?,?,?,?)",
                (issue, crop, block, geo, index, number),
            )
    db.executescript("""
    CREATE VIEW original AS
    WITH rows AS (
      SELECT issue,crop,geo, CAST(substr(cut,1,4) AS INTEGER) AS yr,cut,
             max(n) AS width,
             max(CASE WHEN n=2 THEN val END) AS a,
             max(CASE WHEN n=4 THEN val END) AS col4,
             max(CASE WHEN n=5 THEN val END) AS col5,
             max(CASE WHEN n=6 THEN val END) AS col6,
             max(CASE WHEN n=7 THEN val END) AS col7
      FROM cells JOIN calendar USING(issue)
      WHERE block='forecast' GROUP BY issue,crop,geo,cut
    )
    SELECT issue,crop,geo,yr,cut,a,CASE width WHEN 6 THEN col4 ELSE col5 END AS y,
           CASE width WHEN 6 THEN col6 ELSE col7 END AS p
    FROM rows
    UNION ALL
    SELECT a.issue,a.crop,a.geo,CAST(substr(c.cut,1,4) AS INTEGER)+a.n-7 AS yr,c.cut,a.val,y.val,p.val
    FROM cells a
    JOIN cells y USING(issue,crop,geo)
    JOIN cells p USING(issue,crop,geo)
    JOIN calendar c USING(issue)
    WHERE a.block='harvest' AND y.block='output' AND p.block='output'
      AND a.n>3 AND y.n=a.n-3 AND p.n=a.n AND yr BETWEEN 2021 AND 2024;
    CREATE TEMP TABLE observations AS SELECT * FROM original;
    CREATE TEMP VIEW complete AS
      SELECT crop, yr, geo FROM observations WHERE geo!='Other States'
      GROUP BY crop,yr,geo
      HAVING count(DISTINCT issue)=CASE yr WHEN 2024 THEN 6 ELSE 7 END
      AND count(a)=count(*) AND count(y)=count(*) AND count(p)=count(*);
    CREATE TEMP TABLE fitted AS
      SELECT *, a*y/10 + CASE WHEN (a*y)%10 >5 OR (a*y)%20=15 THEN 1 ELSE 0 END AS q
      FROM observations JOIN complete USING(crop,yr,geo);
    CREATE TEMP VIEW transitions AS
      SELECT *, p-lag(p) OVER w AS dp,q-lag(q) OVER w AS dq,
        a!=lag(a) OVER w AS area,y!=lag(y) OVER w AS yield
      FROM fitted WINDOW w AS (PARTITION BY crop,yr,geo ORDER BY cut);
    """)


def test_rows(db, table, query, keys):
    with (BASE / "results" / (table + ".csv")).open(encoding="utf8", newline="") as f:
        rows = [tuple(row[k] for k in keys.split()) for row in csv.DictReader(f)]
    expected = [
        tuple("" if x is None else str(x) for x in row) for row in db.execute(query)
    ]
    if not expected or sorted(expected) != sorted(rows):
        raise ValueError(table + " differs from independent SQL")
    print("PASS independent SQLite", table, len(expected))


def main():
    db = sqlite3.connect(":memory:")
    try:
        load(db)
        test_rows(
            db,
            "observations",
            "SELECT issue,crop,geo,yr,cut,a,y,p FROM observations",
            "doc crop geo year cut area_kac yield_tenths published_kbu",
        )
        test_rows(
            db,
            "estimates",
            "SELECT issue,crop,geo,yr,q,q-p FROM fitted",
            "doc crop geo year q residual",
        )
        test_rows(
            db,
            "transitions",
            "SELECT issue,crop,geo,yr,dp,dq,area,yield FROM transitions WHERE dp IS NOT NULL",
            "to_doc crop geo year published_delta q_delta area_changed yield_changed",
        )
        test_rows(
            db,
            "composition",
            """SELECT issue,crop,yr,count(*),count(*)-count(p),sum(p) FROM observations WHERE geo!='United States' GROUP BY issue,crop,yr""",
            "doc crop year components missing sum_available",
        )
    finally:
        db.close()


if __name__ == "__main__":
    main()
