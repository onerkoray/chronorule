"""Independent Python evaluator. No Rust, WebAssembly or producer results are required."""

import itertools
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "rules" / "reference"))

import check_rule as ref
from check_rule import canonical, day, digest, need, token

HEADER = "id,key,valid_from,valid_until,known_from,known_until,value,unit,source"


def schedule(edition, on, root):
    active = {}
    for r in edition["rules"]:
        if r["start"] <= on and (r["end"] == "-" or on < r["end"]):
            need(r["key"] not in active, "overlap")
            active[r["key"]] = r
    if not active:
        return []
    need(len(active) <= 32, "too_many_nodes")
    # Iterative postorder over a sorted set of aliases.
    stack = [(root, False)]
    done = {}
    visiting = set()
    external = {}
    reserved = set()
    while stack:
        k, finish = stack.pop()
        if k in done:
            continue
        need(k in active, "missing_node")
        r = active[k]
        if not finish:
            need(k not in visiting, "cycle")
            visiting.add(k)
            stack.append((k, True))
            for a in sorted(r["links"], reverse=True):
                stack.append((r["links"][a][0], False))
        else:
            visiting.remove(k)
            for alias, unit in r["schema"].items():
                if alias in r["links"]:
                    reserved.add(alias)
                    dep, out = r["links"][alias]
                    need(out in done[dep]["outputs"], "missing_output")
                    need(done[dep]["outputs"][out] == unit, "unit_mismatch")
                else:
                    need(external.setdefault(alias, unit) == unit, "unit_mismatch")
            done[k] = r
    need(len(done) == len(active), "orphan")
    need(not reserved.intersection(external), "shadow")
    return list(done.values())


def boundaries(ed):
    return {
        r[field] for r in ed["rules"] for field in ("start", "end") if r[field] != "-"
    }


def parse(text):
    need(len(text.encode()) <= 131072, "too_large")
    need(re.fullmatch(r"(?:[!-~]+(?: [!-~]+)*\n)+", text), "syntax")
    lines = text.splitlines()

    def parts(i, tag, n):
        need(i < len(lines), "syntax")
        row = lines[i].split()
        need(row[0] == tag and len(row) == n + 1, "syntax")
        return row[1:]

    name, root = parts(0, "registry", 2)
    token(name)
    token(root)
    editions = []
    identity = {}
    count = 0
    i = 1
    while i < len(lines):
        eid, date, source = parts(i, "edition", 3)
        token(eid)
        token(source)
        day(date)
        need(
            all(e["admitted"] < date and e["edition"] != eid for e in editions),
            "edition_order",
        )
        i += 1
        rules = []
        while i < len(lines) and lines[i].startswith("node "):
            count += 1
            need(count <= 128, "too_many_rules")
            k, rev, start, end = parts(i, "node", 4)
            token(k)
            token(rev)
            day(start)
            if end != "-":
                need(day(end) > day(start), "invalid_interval")
            i += 1
            links = {}
            while i < len(lines) and lines[i].startswith("use "):
                a, dep, out = parts(i, "use", 3)
                need(a not in links, "duplicate_link")
                links[a] = [dep, out]
                i += 1
            j = lines.index("end", i)
            spec = "\n".join(lines[i:j]) + "\n"
            _, _, plan, schema, emitted = ref.compile_rule(spec)
            need(links.keys() <= schema.keys(), "unknown_link")
            need(
                identity.setdefault((k, rev), (spec, links)) == (spec, links),
                "revision_reused",
            )
            rules.append(
                {
                    "key": k,
                    "rev": rev,
                    "start": start,
                    "end": end,
                    "links": links,
                    "spec": spec,
                    "schema": schema,
                    "outputs": {n: plan[n]["unit"] for n in emitted},
                }
            )
            i = j + 1
        need(rules, "empty_edition")
        e = {
            "edition": eid,
            "admitted": date,
            "source": source,
            "rules": rules,
            "prefix_sha256": digest("\n".join(lines[:i]) + "\n"),
        }
        for t in sorted(boundaries(e)):
            schedule(e, t, root)
        editions.append(e)
    need(editions, "no_edition")
    return name, root, editions


def changes(pkg):
    name, root, editions = pkg
    rows = []
    for a, b in itertools.pairwise(editions):
        at = b["admitted"]
        dates = sorted(t for t in boundaries(a) | boundaries(b) | {at} if t <= at)
        for t, u in itertools.pairwise(dates):
            old, new = (
                {r["key"]: r["rev"] for r in schedule(e, t, root)} for e in (a, b)
            )
            if old == new:
                continue
            kind = (
                "added"
                if not old
                else "withdrawn"
                if not new
                else "direct"
                if old[root] != new[root]
                else "upstream"
            )
            rows.append(
                {
                    "from": a["edition"],
                    "to": b["edition"],
                    "admitted": at,
                    "valid": [t, u],
                    "kind": kind,
                    "before": old,
                    "after": new,
                }
            )
    return canonical({"format": "cr-changes/1", "registry": name, "changes": rows})


def run(pkg, csv, decision, on, cut):
    name, root, editions = pkg
    day(on)
    day(cut)
    token(decision)
    available = [e for e in editions if e["admitted"] <= cut]
    need(available, "no_edition")
    e = available[-1]
    order = schedule(e, on, root)
    need(order, "no_rule")
    external = set().union(*(r["schema"].keys() - r["links"].keys() for r in order))
    need(len(csv.encode()) <= 524288, "too_large")
    lines = ref.lines(csv)
    need(lines and lines[0] == HEADER, "header")
    need(len(lines) <= 1025, "too_many_rows")
    ids = set()
    raw = []
    for s in lines[1:]:
        f = s.split(",")
        need(
            len(s) <= 320
            and s.isascii()
            and not {"\r", "\0"}.intersection(s)
            and len(f) == 9,
            "row_format",
        )
        if day(f[4]) > day(cut):
            continue
        need(f[1] in external and not f[0].startswith("link."), "unknown_key")
        need(f[0] not in ids, "duplicate_id")
        ids.add(f[0])
        raw.append((f[1], s))
    graph = []
    results = {}
    for r in order:
        rows = [HEADER] + [s for k, s in raw if k in r["schema"]]
        for alias, (dep, out) in sorted(r["links"].items()):
            v = results[dep, out]
            rows.append(
                f"link.{alias},{alias},{on},,{cut},,{v['value']},{v['unit']},{dep}"
            )
        record = json.loads(
            ref.replay(r["spec"], "\n".join(rows) + "\n", decision, on, cut)
        )
        for v in record["outputs"]:
            results[r["key"], v["id"]] = v
        graph.append(
            {
                "node": r["key"],
                "revision": r["rev"],
                "valid": [r["start"], r["end"]],
                "links": r["links"],
                "receipt": record,
            }
        )
    header = {k: v for k, v in e.items() if k != "rules"}
    out = canonical(
        dict(
            format="cr-registry/1",
            engine="0.5.0-preview.1",
            decision=decision,
            on=on,
            cut=cut,
            registry=name,
            root=root,
            graph=graph,
            outputs=record["outputs"],
            **header,
        )
    )
    need(len(out) <= 4194304, "too_large")
    return out


def read(path, limit):
    with open(path, "rb") as stream:
        data = stream.read(limit + 1)
    need(len(data) <= limit, "too_large")
    return data


def replay(raw, args):
    spec = parse(raw.decode("ascii"))
    if not args:
        return changes(spec)
    return run(spec, read(args[0], 524288).decode("ascii"), *args[1:4])


def main(args):
    need(
        args and (args[0], len(args)) in {("changes", 2), ("run", 6), ("verify", 7)},
        "usage: changes PACKAGE | run PACKAGE CSV ID ON CUT | verify PACKAGE CSV ID ON CUT CLAIM",
    )
    out = replay(read(args[1], 131072), args[2:])
    if args[0] == "verify":
        need(read(args[-1], 4194304) == out, "receipt_mismatch")
        out = b"VERIFIED\n"
    sys.stdout.buffer.write(out)


if __name__ == "__main__":
    try:
        main(sys.argv[1:])
    except (OSError, ValueError) as exc:
        print("ERROR", exc, file=sys.stderr)
        sys.exit(2)
