"""Rebuild the empirical panel, instrument tests, and self-contained browser input."""

import argparse, csv, io, json, math, os, subprocess, sys
from collections import Counter
from fractions import Fraction
from pathlib import Path
from model import (
    D,
    ROOT,
    need,
    canonical,
    inputs,
    shift,
    sha,
    checked,
    cases,
    spec,
    query,
    direct,
    rate,
)


def encode(rows):
    fp = io.StringIO(newline="")
    w = csv.DictWriter(fp, fieldnames=list(rows[0]), lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    return fp.getvalue().encode()


def native():
    args = [
        "cargo",
        "build",
        "--release",
        "--locked",
        "--offline",
        "--bin",
        "crcoalition",
    ]
    wd = ROOT / "coalitions"
    subprocess.run(args, cwd=wd, check=True)
    data = json.loads(
        subprocess.check_output(
            ["cargo", "metadata", "--offline", "--locked", "--format-version", "1"],
            cwd=wd,
        )
    )
    return [
        str(
            Path(data["target_directory"])
            / "release"
            / ("crcoalition.exe" if os.name == "nt" else "crcoalition")
        )
    ]


def audit(rust=False, wasm=False, freeze=False, *, javascript=False):
    if freeze:
        need(rust and wasm, "regeneration requires both producers")
    events, facts, refs = inputs()
    outputs = {}
    all_q, all_a, labels = [], [], []
    rows, probes, rounding, scenarios = [], [], [], []

    def put(name, b):
        outputs[D / name] = b

    def test(group, q, want):
        ans = checked(q, want)
        all_q.append(canonical(q))
        all_a.append(canonical(ans))
        labels.append(group)
        return ans

    for event in events:
        name = event["event"]
        f = facts[name]
        cut, revision, day = event["admitted"], event["annex"], event["boundary"]
        put("results/" + name + ".crp", spec(event).encode())
        # At the second cut test the adjacent days, including the disputed April 23.
        cuts = [shift(cut, -1), cut, shift(cut, 1)]
        if revision:
            cuts.extend([shift(revision, -1), revision, shift(revision, 1)])
        for at in cuts:
            for n in range(-2, 3):
                on = shift(day, n)
                c = ("probe", on, at, on, at)
                try:
                    want = direct(event, f, c, 10000, 10000)
                except ValueError as err:
                    need(str(err) in ("no_edition", "no_rule"), err)
                    want = str(err)
                ans = test("boundary", query(event, c), want)
                probes.append(
                    dict(
                        event=name,
                        on=on,
                        cut=at,
                        result=ans["error"] if "error" in ans else ans["values"][0],
                        certificate=sha(canonical(ans)),
                    )
                )
        if revision:
            alt = dict(event, annex=shift(revision, -1))
            sensitivity = []
            for at in [
                shift(revision, -2),
                shift(revision, -1),
                revision,
                shift(revision, 1),
            ]:
                c = ("alternative", day, at, day, at)
                values = []
                for e in (event, alt):
                    values.append(
                        test("sensitivity", query(e, c), direct(e, f, c, 10000, 10000))[
                            "values"
                        ][0]
                    )
                sensitivity.append(
                    dict(on=day, cut=at, statement_bps=values[0], earlier_bps=values[1])
                )
            need(
                [
                    s["cut"]
                    for s in sensitivity
                    if s["statement_bps"] != s["earlier_bps"]
                ]
                == ["2025-04-23"],
                "alternative date",
            )
            put("results/date_sensitivity.csv", encode(sensitivity))
        for c in cases(event):
            kind, oa, ca, ob, cb = c
            key = name + "." + kind
            a, b = rate(f, event, oa, ca), rate(f, event, ob, cb)
            period = 2 * math.lcm(a.denominator, b.denominator)
            equal = 0
            peak = Fraction()
            for x in range(1, period + 1):
                vals = direct(event, f, c, x, x)
                ans = test("residue", query(event, c, x), vals)
                delta = int(ans["effects"]["delta"])
                error = abs(delta - x * (b - a))
                peak = max(peak, error)
                equal += int(delta == 0)
                need(delta * (b - a) >= 0 and error <= 1, "rounding invariant")
                rounding.append(
                    dict(id=key, base=x, change=delta, absolute_error=str(error))
                )
            primary = direct(event, f, c, 10000, 10000)
            row = dict(
                id=key,
                country=event["country"],
                rate_class=event["rate_class"],
                kind=kind,
                on_a=oa,
                cut_a=ca,
                on_b=ob,
                cut_b=cb,
                bps_a=primary[0],
                bps_b=primary[-1],
                delta_bps=primary[-1] - primary[0],
                grid=period,
                unchanged=equal,
                peak_error=str(peak),
            )
            rows.append(row)
            for mode, y in [("fixed", 10000), ("joint", 12000)]:
                q = query(event, c, 10000, y if y != 10000 else None)
                vals = direct(event, f, c, 10000, y)
                ans = test(mode, q, vals)
                interaction = (
                    vals[-1] - vals[2] - vals[1] + vals[0] if len(vals) == 4 else 0
                )
                need(
                    interaction == int(2000 * (b - a)) * (mode == "joint"),
                    "interaction",
                )
                effect = ans["effects"]
                shares = {
                    r["id"]: Fraction(int(u), int(v))
                    for r, (u, v) in zip(ans["factors"], effect["shapley"], strict=True)
                }
                need(
                    shares.get("rule/levy", 0) == (b - a) * ((10000 + y) // 2)
                    and shares.get("fact/base", 0) == (y - 10000) * (a + b) / 2,
                    "independent two-player attribution",
                )
                row[mode + "_sha256"] = sha(canonical(ans))
                if mode == "joint":
                    row.update(
                        joint_delta=int(effect["delta"]),
                        interaction=interaction,
                        base_share=str(shares["fact/base"]),
                        rule_share=str(shares.get("rule/levy", 0)),
                    )
                scenarios.append(dict(id=key, mode=mode, q=q, ans=ans))
                if kind == "proposal":
                    prior = query(
                        event, c, 10000, y if y != 10000 else None, first_only=True
                    )
                    need(
                        test("invariance", prior, vals) == ans,
                        "future withdrawal leaked",
                    )
                if kind == "revision":
                    put(f"examples/withdrawal-{mode}.query.json", canonical(q))
                    put(f"examples/withdrawal-{mode}.claim.json", canonical(ans))
    stream = b"".join(all_q)
    replies = b"".join(all_a)
    for name, cmd in [
        (
            "JavaScript",
            ["node", str(ROOT / "conformance/cli.mjs"), "produce"]
            if javascript
            else None,
        ),
        ("native", native() if rust else None),
        ("Wasm", ["node", str(ROOT / "validation/wasm_worker.mjs")] if wasm else None),
    ]:
        if not cmd:
            continue
        got = subprocess.run(
            cmd, input=stream, stdout=subprocess.PIPE, check=True, timeout=240
        ).stdout
        if got != replies:
            for i, (actual, want) in enumerate(
                zip(got.splitlines(keepends=True), all_a, strict=True)
            ):
                need(
                    actual == want,
                    (
                        name,
                        i,
                        labels[i],
                        json.loads(all_q[i])[2:7],
                        actual[:90],
                        want[:90],
                    ),
                )
            raise ValueError("stream length")
        print("PASS", name, len(labels), "replies match Python")
    for field in ["q", "ans"]:
        put(
            "results/" + ("queries" if field == "q" else "claims") + ".jsonl",
            b"".join(canonical(s[field]) for s in scenarios),
        )
    put("results/panel.csv", encode(rows))
    put("results/boundaries.csv", encode(probes))
    put("results/rounding.csv", encode(rounding))
    realized = [r for r in rows if r["kind"] == "implemented"]
    stats = dict(
        countries=len(set(r["country"] for r in rows)),
        country_days=len(set((r["country"], r["on_b"]) for r in realized)),
        implemented=len(realized),
        increases=sum(r["delta_bps"] > 0 for r in realized),
        decreases=sum(r["delta_bps"] < 0 for r in realized),
        reversals_under_joint=[
            r["id"] for r in realized if r["delta_bps"] * r["joint_delta"] < 0
        ],
        zero_under_joint=[r["id"] for r in realized if r["joint_delta"] == 0],
        probes=dict(Counter(labels)),
        boundary_errors=dict(
            Counter(p["result"] for p in probes if not p["result"].isdigit())
        ),
        records=len(labels),
        requests_sha256=sha(stream),
        responses_sha256=sha(replies),
        sources={
            p.name: sha(p.read_bytes())
            for p in sorted((D / "sources").iterdir())
            if p.suffix in {".csv", ".json"}
        },
    )
    need(
        (stats["countries"], stats["country_days"], stats["implemented"])
        == (6, 10, 12),
        "sample",
    )
    put(
        "results/summary.json",
        (json.dumps(stats, sort_keys=True, indent=2) + "\n").encode(),
    )
    payload = dict(
        rows=rows,
        events={r["event"]: r for r in events},
        refs=refs,
        panel=encode(rows).decode(),
        queries={s["id"] + "." + s["mode"]: s["q"] for s in scenarios},
    )
    put(
        "../public/assets/policy-data.js",
        b"globalThis.CR12 = " + canonical(payload).rstrip() + b";\n",
    )
    for path, content in outputs.items():
        if freeze:
            path.write_bytes(content)
        need(path.read_bytes() == content, "evidence mismatch " + path.name)
    print(
        "PASS",
        len(rows),
        "contrasts,",
        len(scenarios),
        "certificates,",
        len(labels),
        "reference replies,",
        len(outputs),
        "artifacts",
    )
    return stats


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for k in ("native", "wasm", "freeze"):
        parser.add_argument("--" + k, action="store_true")
    a = parser.parse_args()
    audit(a.native, a.wasm, a.freeze)
