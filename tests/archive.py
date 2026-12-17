"""Reverify prior CR1 receipts with a separately specified producer identity."""

import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "verifier"))
import check
import history


def archived(folder, old):
    archive = ROOT / "archive" / folder
    digest = hashlib.sha256()
    for c in json.loads((ROOT / "tests/cases.json").read_bytes()):
        try:
            r = check.replay(
                (ROOT / c["ledger"]).read_bytes(), "demo", c["on"], c["cut"], engine=old
            )
            digest.update(check.canonical(r))
        except ValueError as e:
            check.need(str(e) == c["expected"], "legacy error")
            digest.update(f"ERROR {e}\n".encode())
    check.need(
        digest.hexdigest() == (archive / "tests/expected.sha256").read_text().strip(),
        "archived digest",
    )
    on, late = "2026-01-15", "2026-03-03"
    count = 0
    for p in (ROOT / "examples").glob("*.csv"):
        raw = p.read_bytes()
        for cut in [on, late]:
            claim = (archive / "examples" / f"{p.stem}.{cut}.json").read_bytes()
            check.verify(raw, "demo", on, cut, claim, engine=old)
            try:
                check.verify(raw, "demo", on, cut, claim)
            except ValueError as exc:
                check.need(str(exc) == "receipt_mismatch", "rejection")
            else:
                raise ValueError("automatic downgrade")
            count += 1
        claim = (archive / "examples/diffs" / (p.stem + ".json")).read_bytes()
        check.verify_diff(raw, "demo", on, on, late, claim, engine=old)
        count += 1
        if old == check.PREVIOUS:
            payload = (archive / "examples/history" / (p.stem + ".json")).read_bytes()
            history.verify(raw, "demo", on, "2026-01-01", late, payload, engine=old)
            count += 1
    check.need(count == (12 if old == check.LEGACY else 16), "legacy count")
    print("PASS", count, "archived", old, "artifacts and original 80-case digest")


if __name__ == "__main__":
    archived("alpha1", check.LEGACY)
    archived("alpha2", check.PREVIOUS)
