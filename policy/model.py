"""Bounded, self-contained public policy registries for the CR-10 engine."""

from datetime import date, timedelta
from fractions import Fraction
import csv, json, sys, hashlib
from pathlib import Path
from urllib.parse import urlsplit

D = Path(__file__).resolve().parent
ROOT = D.parent
sys.path.insert(0, str(ROOT / "coalitions"))
from check import canonical, expected, ref


def need(ok, why):
    if not ok:
        raise ValueError(why)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def shift(day, n):
    return (date.fromisoformat(day) + timedelta(days=n)).isoformat()


def csvrows(name):
    with (D / "sources" / name).open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def inputs():
    sources = json.loads((D / "sources/register.json").read_bytes())
    events = csvrows("events.csv")
    facts = csvrows("landmarks.csv")
    need(
        len(events) == len(facts) == 13 and len({r["event"] for r in facts}) == 13,
        "event count",
    )
    landmarks = {f["event"]: f for f in facts}
    used = set()
    for id, s in sources.items():
        u = urlsplit(s["url"])
        need(
            s["reuse"] == "citation-only"
            and u.scheme == "https"
            and u.hostname
            and s["locator"]
            and s["publisher"],
            id,
        )
        if s["posted"]:
            need(
                s["posted"] <= s["reviewed"] and shift(s["posted"], 0) == s["posted"],
                id,
            )
    for e in events:
        name = e["event"]
        keys = [e["anchor"], *e["corroboration"].split()]
        need(len(set(keys)) == len(keys) >= 2 and set(keys) <= sources.keys(), name)
        used.update(keys)
        need(shift(e["admitted"], 0) == e["admitted"] < e["boundary"], name)
        if e["annex"]:
            need(
                name == "ZA25"
                and e["admitted"] < e["annex"] < e["boundary"]
                and e["annex"] == sources["zaStop"]["posted"],
                name,
            )
        f = landmarks[name]
        rates = [
            Fraction(f[k + "_percent"]) * 100
            for k in ("previous", "planned", "realized")
        ]
        a, b = int(e["prior_bps"]), int(e["scheduled_bps"])
        need(
            f["day"] == e["boundary"]
            and rates == [a, b, a if e["annex"] else b]
            and a != b,
            "landmark disagreement " + name,
        )
    need(
        used == sources.keys() and {e["event"] for e in events} == landmarks.keys(),
        "source coverage",
    )
    return events, landmarks, sources


def spec(e, first_only=False):
    day = e["boundary"]
    start, end = shift(day, -1), shift(day, 2)

    def node(rate, left, right):
        return (
            f"node levy r{rate} {left} {right}\nrule computation\ninput base count\n"
            f"const rate bps {rate}\nmul amount base rate even\nemit amount\nend\n"
        )

    result = (
        f"registry {e['event']} levy\nedition original {e['admitted']} {e['anchor']}\n"
    )
    result += node(e["prior_bps"], start, day) + node(e["scheduled_bps"], day, end)
    if e["annex"] and not first_only:
        result += f"edition withdrawal {e['annex']} zaStop\n" + node(
            e["prior_bps"], start, end
        )
    return result


def cases(e):
    day = e["boundary"]
    previous = shift(day, -1)
    a, b = e["admitted"], e["annex"]
    if b:
        yield "revision", day, a, day, b
        yield "proposal", previous, a, day, a
        yield "retained", previous, b, day, b
        yield "placebo", previous, a, previous, b
    else:
        yield "implemented", previous, a, day, a


def query(e, case, x=10000, y=None, first_only=False):
    kind, oa, ca, ob, cb = case
    first = "1900-01-01"

    def row(key, v, on=first, until="", cut=first, through=""):
        return f"{key},base,{on},{until},{cut},{through},{v},count,illustration\n"

    ledger = ref.HEAD + "\n"
    if y is None:
        ledger += row("a", x)
    elif oa != ob:
        ledger += row("a", x, until=ob) + row("b", y, on=ob)
    else:
        ledger += row("a", x, through=cb) + row("b", y, cut=cb)
    return [
        spec(e, first_only),
        ledger,
        e["event"] + "." + kind,
        oa,
        ca,
        ob,
        cb,
        "amount",
    ]


def rate(f, e, on, cut):
    # Independent point lookup from percentages, without parsing a registry.
    if cut < e["admitted"]:
        raise ValueError("no_edition")
    if abs((date.fromisoformat(on) - date.fromisoformat(f["day"])).days) > 1:
        raise ValueError("no_rule")
    k = (
        "previous"
        if on < f["day"]
        else "planned"
        if e["annex"] and cut < e["annex"]
        else "realized"
    )
    return Fraction(f[k + "_percent"]) / 100


def direct(e, f, case, x, y):
    _, oa, ca, ob, cb = case
    a, b = rate(f, e, oa, ca), rate(f, e, ob, cb)
    vals = [round(x * a)]
    if y != x:
        vals.append(round(y * a))
    if a != b:
        vals.append(round(x * b))
        if y != x:
            vals.append(round(y * b))
    return vals


def checked(q, values):
    try:
        ans = expected(q)
    except ValueError as err:
        need(str(err) == values, ("unexpected failure", q[2:7], str(err), values))
        return {"error": values}
    need(
        isinstance(values, list) and list(map(int, ans["values"])) == values,
        ("fractional oracle", q[2:7], values, ans["values"]),
    )
    need(int(ans["effects"]["delta"]) == values[-1] - values[0], "endpoint change")
    return ans
