"""Recompute the complete study from the trusted extracts and compare with frozen v1 evidence."""

import argparse
import hashlib
import json
import subprocess
import sys
import tempfile
from pathlib import Path

from reference import check_rule as ref

D = Path(__file__).resolve().parent
sys.path.insert(0, str(D.parent / "research/nass"))
import audit
from study import analyze, change, compare, need, product

RULES = {k: (D / f"examples/{k}.rule").read_text("ascii") for k in ("crop", "revision")}
SLOTS = [
    ("area", "area_kac", "kac", "area_line"),
    ("yield", "yield_tenths", "dbu_per_ac", "output_line"),
    ("published", "published_kbu", "kbu", "output_line"),
]


def ledger(rows, paired=False):
    out = [ref.HEAD]
    for i, r in enumerate(rows):
        end = "" if paired or i == len(rows) - 1 else rows[i + 1]["cut"]
        start = rows[-1]["cut"] if paired else r["cut"]
        y = r["year"]
        for name, field, unit, line in SLOTS:
            key = name[0] + str(i) if paired else name
            out.append(
                ",".join(
                    [
                        name[0] + "." + r["doc"],
                        key,
                        f"{y}-01-01",
                        f"{y + 1}-01-01",
                        start,
                        end,
                        str(r[field]),
                        unit,
                        r["doc"] + ".L" + str(r[line]),
                    ]
                )
            )
    return "\n".join(out) + "\n"


def envelope(key, rows, native=None, folder=None):
    on = f"{rows[0]['year']}-07-01"

    def run(rule, csv, cut):
        expected = ref.replay(RULES[rule], csv, key, on, cut)
        if native:
            path = folder / "input.csv"
            path.write_bytes(csv.encode())
            got = subprocess.check_output(
                [native, "run", D / "examples" / (rule + ".rule"), path, key, on, cut],
                timeout=15,
            )
            need(got == expected, (key, cut, rule))
        return json.loads(expected)

    raw = ledger(rows)
    receipts = []
    diffs = []
    for i, r in enumerate(rows):
        receipt = run("crop", raw, r["cut"])
        need(
            ref.replay(RULES["crop"], ledger(rows[: i + 1]), key, on, r["cut"])
            == ref.canonical(receipt),
            "Prefix drift",
        )
        q = product(r["area_kac"], r["yield_tenths"])
        need(
            [int(v["value"]) for v in receipt["outputs"]]
            == [q, r["published_kbu"] - q],
            "Output mismatch",
        )
        receipts.append(receipt)
        if i:
            pair = run("revision", ledger(rows[i - 1 : i + 1], True), r["cut"])
            old = change(rows[i - 1], r)
            expected = [
                old[k]
                for k in (
                    "q_delta",
                    "published_delta",
                    "yield_effect",
                    "area_effect",
                    "interaction",
                    "residual_change",
                )
            ]
            need(
                [int(v["value"]) for v in pair["outputs"]] == expected,
                "Attribution mismatch",
            )
            diffs.append(pair)
    return ref.canonical(
        {
            "format": "crop-replay/2",
            "series": key,
            "observations": rows,
            "receipts": receipts,
            "comparisons": diffs,
        }
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--verify", nargs=2, metavar=("SERIES", "CLAIM"))
    mode.add_argument("--native", type=Path)
    parser.add_argument("--write", action="store_true")
    a = parser.parse_args()
    artifacts, panel = analyze()
    compare(artifacts)
    if a.verify:
        key, path = a.verify
        need(key in panel, "Unknown series")
        need(envelope(key, panel[key]) == ref.read(path, 131072), "Series mismatch")
        print("VERIFIED crop-replay/2", key)
        return
    h1 = hashlib.sha256()
    h2 = hashlib.sha256()
    index = []
    with tempfile.TemporaryDirectory() as tmp:
        for key, rows in panel.items():
            old = audit.envelope(key, rows)
            h1.update(old)
            new = envelope(key, rows, a.native, Path(tmp))
            need(len(new) <= 131072, "Series size limit")
            before = json.loads(old)
            after = json.loads(new)
            for state, receipt in zip(
                before["history"]["states"], after["receipts"], strict=True
            ):
                need(
                    state["from"] == receipt["cut"]
                    and state["result"] == receipt["outputs"][0]["value"],
                    "Level drift",
                )
            for diff, receipt in zip(
                before["diffs"], after["comparisons"], strict=True
            ):
                outs = {x["id"]: x["value"] for x in receipt["outputs"]}
                need(
                    diff["delta"] == outs["delta"]
                    and [diff["terms"][k] for k in ("rule", "fact", "interaction")]
                    == [
                        outs[k] for k in ("yield_effect", "area_effect", "interaction")
                    ],
                    "Legacy delta drift",
                )
            h2.update(new)
            index.append(hashlib.sha256(new).hexdigest() + "  " + key)
            if key == audit.SAMPLE:
                sample = new
    need(
        h1.hexdigest() == (audit.RESULTS / "panel.sha256").read_text().strip(),
        "Legacy evidence changed",
    )
    compare(
        {
            D / "examples/series.json": sample,
            D / "series.sha256": ("\n".join(index) + "\n").encode(),
            D / "panel.sha256": (h2.hexdigest() + "\n").encode(),
        },
        a.write,
    )
    print("PASS legacy panel", h1.hexdigest())
    print(
        "PASS typed panel",
        h2.hexdigest(),
        "native Rust + Python" if a.native else "Python only",
    )


if __name__ == "__main__":
    main()
