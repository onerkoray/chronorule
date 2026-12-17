"""Small independent arithmetic reference for the two design examples."""
from datetime import date
from fractions import Fraction
import json
from pathlib import Path


def require(condition, label):
    if not condition:
        raise ValueError(label)


def contains(interval, day):
    start, end = interval
    d = date.fromisoformat(day)
    a = date.fromisoformat(start)
    b = date.fromisoformat(end) if end is not None else None
    require(b is None or a < b, "invalid interval")
    return a <= d and (b is None or d < b)


def select(rows, day, cut):
    require(len({r["id"] for r in rows}) == len(rows), "duplicate ID")
    matches = [r for r in rows if contains(r["known"], cut) and contains(r["valid"], day)]
    require(len(matches) == 1, "ambiguous" if matches else "missing")
    return matches[0]


def credit(bps, basis):
    return round(Fraction(bps * basis, 10000))


def replay(case, day, cuts):
    versions = [(select(case["rules"], day, c), select(case["facts"], day, c)) for c in cuts]
    history = [credit(r["value"], f["value"]) for r, f in versions]
    first, last = versions[0], versions[-1]
    cells = [credit(r["value"], f["value"]) for r in (first[0], last[0])
             for f in (first[1], last[1])]
    a, b, c, d = cells
    terms = [c - a, b - a, d - b - c + a]
    require(history == case["history"], "history")
    require(cells == case["cells"], "cells")
    require(terms == case["terms"] and sum(terms) == d - a, "terms")
    require(all(old["id"] != new["id"] for old, new in zip(first, last)), "version change")
    print(case["name"], "history", history, "terms", terms, "delta", d - a)


def rejected(rows, day, cut, reason):
    try:
        select(rows, day, cut)
    except ValueError as exc:
        require(str(exc) == reason, "wrong failure")
    else:
        raise ValueError("expected " + reason)


def main():
    data = json.loads(Path(__file__).with_name("examples.json").read_text(encoding="utf-8"))
    day, cuts = data["effective_day"], data["cuts"]
    require(len(data["examples"]) == 2, "example count")
    for case in data["examples"]:
        replay(case, day, cuts)
        facts = case["facts"]
        require(select(facts[::-1], day, cuts[1])["id"] == "f2", "boundary")
        rejected(facts, "2026-01-16", cuts[-1], "missing")
        rejected(facts[1:], day, cuts[0], "missing")
        rejected(facts + [facts[0]], day, cuts[0], "duplicate ID")
        rejected(facts + [dict(facts[0], id="extra")], day, cuts[0], "ambiguous")
    require(credit(5000, 1) == 0 and credit(5000, 3) == 2, "ties to even")
    print("PASS")


if __name__ == "__main__":
    main()
