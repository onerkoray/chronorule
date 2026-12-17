"""Build the offline typed runtime. All registry checksums must match the original web inventory."""

import base64
import hashlib
import json
import subprocess
import tomllib
from pathlib import Path

D = Path(__file__).resolve().parent


def deps(path):
    return {
        (p["name"], p["version"], p["source"], p["checksum"])
        for p in tomllib.loads(path.read_text())["package"]
        if "source" in p
    }


def main():
    if deps(D / "Cargo.lock") - deps(D.parent / "browser/wasm/Cargo.lock"):
        raise ValueError("Unreviewed dependency")
    target = "wasm32-unknown-unknown"
    subprocess.run(
        [
            "cargo",
            "build",
            "--lib",
            "--release",
            "--offline",
            "--locked",
            "--target",
            target,
        ],
        cwd=D,
        check=True,
    )
    path = Path(
        json.loads(
            subprocess.check_output(
                ["cargo", "metadata", "--locked", "--offline", "--format-version", "1"],
                cwd=D,
            )
        )["target_directory"]
    )
    raw = (path / target / "release/chronorule_rules.wasm").read_bytes()
    examples = D / "examples"
    cases = {
        p.name: p.read_text(encoding="ascii")
        for p in sorted(examples.iterdir())
        if p.suffix in (".csv", ".rule")
    }
    cases["quarter.csv"] = (D.parent / "browser/quarter.csv").read_text(
        encoding="ascii"
    )
    output = {
        "wasm": base64.b64encode(raw).decode(),
        "sha256": hashlib.sha256(raw).hexdigest(),
        "files": cases,
    }
    (D.parent / "public/assets/typed-data.js").write_bytes(
        (
            "window.TYPED_DATA=" + json.dumps(output, separators=(",", ":")) + ";\n"
        ).encode()
    )
    print("Typed wasm", len(raw), output["sha256"])


if __name__ == "__main__":
    main()
