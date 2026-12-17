"""Compile and embed the CR1 engine for a file:// or static deployment."""

import base64
import hashlib
import json
import subprocess
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "browser/wasm/Cargo.toml"
TARGET = "wasm32-unknown-unknown"
OUT = ROOT / "public/assets"


def run(*args):
    return subprocess.check_output(
        ["cargo", *args, "--manifest-path", str(MANIFEST), "--offline", "--locked"],
        cwd=ROOT,
    )


def packages(lock):
    return {
        (p["name"], p["version"]): p["checksum"]
        for p in tomllib.loads(lock.read_text())["package"]
        if "source" in p
    }


def main():
    native = packages(ROOT / "Cargo.lock")
    web = packages(MANIFEST.with_name("Cargo.lock"))
    if not web.items() <= native.items():
        raise ValueError("Browser dependencies diverged from the native lock")
    run("build", "--release", "--target", TARGET)
    meta = json.loads(run("metadata", "--format-version", "1"))
    raw = (
        Path(meta["target_directory"]) / TARGET / "release/chronorule_wasm.wasm"
    ).read_bytes()
    cases = {
        p.stem: p.read_text(encoding="ascii")
        for p in sorted((ROOT / "examples").glob("*.csv"))
    }
    cases["quarter"] = (ROOT / "browser/quarter.csv").read_text(encoding="ascii")
    payload = {
        "wasm": base64.b64encode(raw).decode(),
        "examples": cases,
        "sha256": hashlib.sha256(raw).hexdigest(),
    }
    (OUT / "bundle.js").write_bytes(
        (
            "window.CHRONO_DATA=" + json.dumps(payload, separators=(",", ":")) + ";\n"
        ).encode()
    )
    notices = {}
    for p in sorted(meta["packages"], key=lambda p: p["name"]):
        if not p["source"]:
            continue
        found = False
        for f in sorted(Path(p["manifest_path"]).parent.iterdir()):
            if f.is_file() and f.name.upper().startswith(
                ("LICENSE", "COPYING", "NOTICE", "UNLICENSE")
            ):
                found = True
                label = f"{p['name']} {p['version']} ({p['license']}) / {f.name}"
                notices.setdefault(f.read_text(encoding="utf-8").strip(), []).append(
                    label
                )
        if not found:
            raise ValueError(p["name"])
    result = [
        "ChronoRule web preview",
        "Application and original synthetic fixtures",
        (ROOT / "LICENSE").read_text().strip(),
        "Registry package notices from the locked dependency graph. The list includes build dependencies. Identical texts are grouped. See also rust-notices.txt and Inter-LICENSE.txt.",
    ]
    for t, labels in notices.items():
        result.extend(["\n".join(labels), t])
    (OUT / "notices.txt").write_bytes(("\n\n".join(result) + "\n").encode())
    print("WebAssembly", len(raw), "bytes", payload["sha256"])


if __name__ == "__main__":
    main()
