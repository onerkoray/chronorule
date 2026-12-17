"""Offline tour of four CR1 comparisons. Does not require Rust."""

from pathlib import Path

from verifier import check, history

ROOT = Path(__file__).resolve().parent
ON = "2026-01-15"
LATE = "2026-03-03"


def main():
    cases = sorted((ROOT / "examples").glob("*.csv"))
    check.need(len(cases) == 4, "case count")
    for p in cases:
        raw = p.read_bytes()
        for cut in (ON, LATE):
            check.verify(
                raw, "demo", ON, cut, p.with_suffix("." + cut + ".json").read_bytes()
            )
        check.verify_diff(
            raw,
            "demo",
            ON,
            ON,
            LATE,
            (p.parent / "diffs" / (p.stem + ".json")).read_bytes(),
        )
        d = check.comparison(raw, "demo", ON, ON, LATE)
        terms = d["terms"]
        print(p.stem)
        payload = (p.parent / "history" / (p.stem + ".json")).read_bytes()
        history.verify(raw, "demo", ON, "2026-01-01", LATE, payload)
        states = history.reconstruct(raw, "demo", ON, "2026-01-01", LATE)["states"]
        print(
            "  History  "
            + "  |  ".join(
                s["from"] + " " + (s["result"] or s["status"]) for s in states
            )
        )
        print(
            "  earlier",
            d["earlier"]["result"],
            " later",
            d["later"]["result"],
            " delta",
            d["delta"],
        )
        if terms["status"] == "ok":
            print(
                "  rule",
                terms["rule"],
                " fact",
                terms["fact"],
                " interaction",
                terms["interaction"],
            )
        else:
            print("  Attribution unavailable because one mixed product exceeds i128.")
        if not d["changes"]["result"]:
            print("  Same total, different rule and fact versions.")
    print(
        "VERIFIED 8 receipts, 4 histories and 4 explanations against the supplied examples"
    )


if __name__ == "__main__":
    main()
