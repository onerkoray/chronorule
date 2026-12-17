"""Assemble a deterministic standalone comparison kit without upstream study records."""

import io, sys, zipfile, hashlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEST = ROOT / "public/assets/cr13-kit.zip"


def archive():
    names = [
        "LICENSE",
        "conformance/cli.mjs",
        "conformance/PROFILE.md",
        "public/assets/independent.js",
        "coalitions/SPEC.md",
        "registry/SPEC.md",
        "rules/SPEC.md",
        "coalitions/examples/award.query.json",
        "coalitions/examples/award.claim.json",
        "conformance/fixtures/manifest.json",
        "conformance/fixtures/queries.jsonl",
        "conformance/fixtures/replies.jsonl",
        "conformance/results/synthetic.json",
    ]
    data = {n: (ROOT / n).read_bytes() for n in sorted(names)}
    data["README.md"] = (
        b"# CR13 comparison kit\n\nStart with [the profile](conformance/PROFILE.md). Run \x60node conformance/cli.mjs suite\x60 from this directory with Node 24. The three protocol documents are reference copies. Their links to implementation files and original studies require the full ChronoRule distribution.\n"
    )
    data["SHA256SUMS"] = "".join(
        hashlib.sha256(b).hexdigest() + "  " + n + "\n" for n, b in sorted(data.items())
    ).encode()
    dst = io.BytesIO()
    with zipfile.ZipFile(dst, "w") as z:
        for n, b in sorted(data.items()):
            info = zipfile.ZipInfo("cr13-kit/" + n, (2026, 12, 17, 0, 0, 0))
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            z.writestr(info, b)
    return dst.getvalue()


def audit(write=False):
    raw = archive()
    if write:
        DEST.write_bytes(raw)
    if raw != DEST.read_bytes():
        raise ValueError("standalone kit drift")
    print("PASS standalone kit", hashlib.sha256(raw).hexdigest())


if __name__ == "__main__":
    audit("--write" in sys.argv)
