"""Post-design negative controls on schedules. Compare outcomes, ignoring digest drift."""

import argparse, csv, json, subprocess
from model import D, ROOT, canonical, need, inputs, query, shift, expected
from replay import native, encode


def variants(e, q):
    name = e["event"]
    s = q[0]
    # Move the internal boundary without changing either end of the three-day window.
    before = shift(e["boundary"], -1)
    latter = s.index("node levy r" + e["scheduled_bps"] + " ")
    yield (
        "early_rate",
        s[: s.index("node levy ")] + s[latter:].replace(e["boundary"], before, 1),
    )
    yield "late_rate", s.replace(e["boundary"], shift(e["boundary"], 1))
    yield "strict_admission", s.replace(e["admitted"], shift(e["admitted"], 1))
    if e["annex"]:
        split = s.index("edition withdrawal")
        yield "stale_plan", s[:split]
        yield (
            "future_leak",
            f"registry {name} levy\n" + s[split:].replace(e["annex"], e["admitted"]),
        )
        yield "late_withdrawal", s.replace(e["annex"], shift(e["annex"], 1))


def audit(rust=False, wasm=False, freeze=False, *, javascript=False):
    events = {e["event"]: e for e in inputs()[0]}
    with (D / "results/boundaries.csv").open(newline="") as f:
        probes = list(csv.DictReader(f))
    data = []
    asks = []
    replies = []
    for row in probes:
        e = events[row["event"]]
        on, cut = row["on"], row["cut"]
        baseline = query(e, ("probe", on, cut, on, cut))
        for name, s in variants(e, baseline):
            q = [s, *baseline[1:]]
            try:
                ans = expected(q)
            except ValueError as err:
                need(str(err) in ("no_rule", "no_edition"), (name, err))
                ans = {"error": str(err)}
            actual = ans["error"] if "error" in ans else ans["values"][0]
            asks.append(canonical(q))
            replies.append(canonical(ans))
            data.append(
                dict(
                    fault=name,
                    event=e["event"],
                    on=on,
                    cut=cut,
                    baseline=row["result"],
                    observed=actual,
                    detected=int(actual != row["result"]),
                )
            )
    counts = {}
    for fault in sorted({r["fault"] for r in data}):
        group = [r for r in data if r["fault"] == fault]
        hits = [r for r in group if r["detected"]]
        need(0 < len(hits) < len(group), "missing positive or negative control")
        counts[fault] = {"probes": len(group), "detected": len(hits), "first": hits[0]}
    need(len(counts) == 6 and len(data) == 720, "coverage")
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
        if cmd:
            got = subprocess.check_output(cmd, input=b"".join(asks), timeout=150)
            need(got == b"".join(replies), name + " fault disagreement")
            print("PASS", name, len(data), "fault probes")
    for file, body in [
        ("faults.csv", encode(data)),
        ("faults.json", (json.dumps(counts, sort_keys=True, indent=2) + "\n").encode()),
    ]:
        dest = D / "results" / file
        if freeze:
            need(rust and wasm, "producer requirement")
            dest.write_bytes(body)
        need(dest.read_bytes() == body, "fault drift")
    print("PASS altered schedules", {k: v["detected"] for k, v in counts.items()})


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    for arg in ["native", "wasm", "freeze"]:
        p.add_argument("--" + arg, action="store_true")
    args = p.parse_args()
    audit(args.native, args.wasm, args.freeze)
