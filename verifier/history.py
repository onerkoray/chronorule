"""Check a CR1 history with SQLite temporal joins and decimal arithmetic.
This file never imports the Rust evaluator or the Python replay checker.
"""

import argparse
import csv
import hashlib
import io
import json
import re
import sqlite3
import sys
from datetime import date
from decimal import ROUND_HALF_EVEN, Decimal, localcontext
from pathlib import Path

VERSION = "0.1.0-alpha.3"
PREVIOUS = "0.1.0-alpha.2"
SQL = Path(__file__).with_suffix(".sql").read_text(encoding="ascii")
HEADER = "id,key,valid_from,valid_until,known_from,known_until,value,unit,source"
MAXIMUM = 170141183460469231731687303715884105727
LIMIT = 786432


def require(condition, code):
    if not condition:
        raise ValueError(code)


def valid_day(text):
    try:
        return len(text) == 10 and date.fromisoformat(text).isoformat() == text
    except ValueError:
        return False


def identifier(text):
    return re.fullmatch(r"[a-zA-Z0-9_.-]{1,64}", text)


def load(db, raw, end):
    require(len(raw) <= 524288, "too_large")
    db.execute(
        """CREATE TABLE versions(id TEXT PRIMARY KEY,kind TEXT,vf TEXT,vu TEXT,kf TEXT,ku TEXT,amount TEXT,unit TEXT,source TEXT)"""
    )
    text = raw.decode("utf8").replace("\r\n", "\n")
    lines = text.removesuffix("\n").split("\n")
    require(lines[0] == HEADER, "header")
    seen = set()
    for n, line in enumerate(lines[1:], 1):
        require(n <= 1024, "too_many_rows")
        require(
            line.isascii() and len(line) <= 320 and line.count(",") == 8, "row_format"
        )
        row = next(csv.reader([line], quoting=csv.QUOTE_NONE))
        name, kind, vf, vu, kf, ku, amount, unit, source = row
        require(valid_day(kf), "invalid_day")
        if kf > end:
            continue
        require(identifier(name) and identifier(source), "invalid_token")
        require(kind in ("rate", "basis"), "unknown_key")
        require((kind, unit) in (("rate", "bps"), ("basis", "credit")), "unit_mismatch")
        require(
            valid_day(vf) and (not vu or valid_day(vu)) and (not ku or valid_day(ku)),
            "invalid_day",
        )
        require((not vu or vf < vu) and (not ku or kf < ku), "invalid_interval")
        require(
            amount.isdigit() and str(int(amount)) == amount and int(amount) <= MAXIMUM,
            "invalid_value",
        )
        require(name not in seen, "duplicate_id")
        seen.add(name)
        if ku > end:
            row[5] = ""
        db.execute("INSERT INTO versions VALUES(?,?,?,?,?,?,?,?,?)", row)
    conflict = db.execute("""SELECT 1 FROM versions x JOIN versions y
        ON x.id<y.id AND x.kind=y.kind
        AND (x.vu='' OR y.vf<x.vu) AND (y.vu='' OR x.vf<y.vu)
        AND (x.ku='' OR y.kf<x.ku) AND (y.ku='' OR x.kf<y.ku) LIMIT 1""").fetchone()
    require(conflict is None, "overlap")
    buf = io.StringIO(newline="")
    w = csv.writer(buf, lineterminator="\n", quoting=csv.QUOTE_NONE)
    w.writerow(HEADER.split(","))
    w.writerows(db.execute("SELECT * FROM versions ORDER BY id COLLATE BINARY"))
    return hashlib.sha256(buf.getvalue().encode("ascii")).hexdigest()


def result(r, f):
    if r is None:
        return "missing_rate", None
    if f is None:
        return "missing_basis", None
    with localcontext() as ctx:
        ctx.prec = 90
        product = Decimal(r) * Decimal(f)
        if product > MAXIMUM:
            return "overflow", None
        return "ok", str(
            (product / Decimal(10000)).quantize(Decimal(1), rounding=ROUND_HALF_EVEN)
        )


def reconstruct(raw, decision, on, start, through, *, engine=VERSION):
    require(engine in (VERSION, PREVIOUS), "unknown_engine")
    require(identifier(decision), "invalid_token")
    require(all(valid_day(d) for d in [on, start, through]), "invalid_day")
    require(start <= through, "invalid_comparison")
    db = sqlite3.connect(":memory:")
    try:
        snapshot = load(db, raw, through)
        states = []
        for t, r, b, x, y in db.execute(
            SQL, {"day": on, "start": start, "end": through}
        ):
            status, out = result(x, y)
            states.append(
                {"from": t, "rate": r, "basis": b, "status": status, "result": out}
            )
    finally:
        db.close()
    return {
        "format": "cr1-history",
        "engine": engine,
        "profile": "service-credit/1",
        "decision": decision,
        "on": on,
        "start": start,
        "through": through,
        "snapshot_sha256": snapshot,
        "states": states,
    }


def encode(obj):
    return (json.dumps(obj, sort_keys=True, separators=(",", ":")) + "\n").encode(
        "ascii"
    )


def verify(raw, decision, on, start, through, claim, *, engine=VERSION):
    require(len(claim) <= LIMIT, "too_large")
    require(
        encode(reconstruct(raw, decision, on, start, through, engine=engine)) == claim,
        "receipt_mismatch",
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for field in ["ledger", "decision", "on", "start", "through", "claim"]:
        parser.add_argument(field)
    parser.add_argument("--engine", choices=(VERSION, PREVIOUS), default=VERSION)
    a = parser.parse_args()
    try:
        with open(a.ledger, "rb") as src, open(a.claim, "rb") as ref:
            verify(
                src.read(524289),
                a.decision,
                a.on,
                a.start,
                a.through,
                ref.read(LIMIT + 1),
                engine=a.engine,
            )
    except (ValueError, OSError, sqlite3.Error, csv.Error) as ex:
        print(
            "ERROR", str(ex) if type(ex) is ValueError else "input_io", file=sys.stderr
        )
        return 2
    print("VERIFIED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
