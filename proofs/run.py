"""Reproduce CR14 evidence from the distribution root."""

import argparse
import io
import json
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

import correspondence as bridge
import kernel as k

D = k.D
ROOT = D.parent
PUBLIC = ROOT / "public/assets"


def kit():
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, "w") as out:
        for name in sorted(
            k.FILES
            + [
                "kernel.py",
                "README.md",
                "LICENSE",
                "results/axioms.txt",
                "results/theorems.json",
            ]
        ):
            info = zipfile.ZipInfo("cr14-proofs/" + name, (2026, 12, 17, 0, 0, 0))
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            source = ROOT if name == "LICENSE" else D
            out.writestr(info, (source / name).read_bytes())
    return stream.getvalue()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for flag, desc in [
        ("lean", "run Lean and the projection adapter in a clean build"),
        ("native", "build locked offline Rust examples and compare full replies"),
        ("browser", "test offline verification panels in Chromium"),
        ("all", "enable all three execution paths"),
        ("freeze", "refresh archives after running both Lean and Rust"),
    ]:
        p.add_argument("--" + flag, action="store_true", help=desc)
    args = p.parse_args()
    lean, rust = args.lean or args.all, args.native or args.all
    if args.freeze and not (lean and rust):
        p.error("--freeze requires both --lean and --native")

    def artifact(path, content):
        if args.freeze:
            path.write_bytes(content)
        k.need(path.read_bytes() == content, f"archive drift in {path.name}")

    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        k.audit(work if lean else None, args.freeze)
        report = bridge.audit(lean, rust, work)
    artifact(D / "results/bridge.json", k.encode(report))
    payload = {
        "record": (D / "results/theorems.json").read_text(encoding="utf-8"),
        "bridge": report,
        "sources": {
            m: (D / f"ChronoRule/{m}.lean").read_text(encoding="utf-8")
            for m in k.MODULES
        },
    }
    artifact(
        PUBLIC / "proofs-data.js",
        ("globalThis.CR14 = " + json.dumps(payload, sort_keys=True) + ";\n").encode(),
    )
    artifact(PUBLIC / "cr14-proofs.zip", kit())
    print(
        "PASS regenerated Python vectors, six stream digests, proof kit and offline assets",
        flush=True,
    )
    if args.browser or args.all:
        for script in (
            "scripts/site.py",
            "verification/tests/web.py",
            "proofs/tests/web.py",
        ):
            subprocess.run([sys.executable, script], cwd=ROOT, check=True, timeout=240)
    if not lean or not rust:
        print(f"Execution flags: Lean={lean}, Rust={rust}. Use --all for full replay.")


if __name__ == "__main__":
    main()
