"""Rebuild the SDK Wasm and the classic-script adapter for local file pages."""

import base64
import json
import os
import subprocess
import sys
import tomllib
from pathlib import Path

D = Path(__file__).resolve().parent


def deps(p):
    return {
        (x["name"], x["version"], x["source"], x["checksum"])
        for x in tomllib.loads(p.read_text())["package"]
        if "source" in x
    }


def browser_bytes():
    src = (D / "typescript/dist/index.js").read_text()
    if src.count("export class Policy ") != 1:
        raise ValueError("unexpected exports")
    wasm = base64.b64encode((D / "chronorule_sdk.wasm").read_bytes()).decode()
    return (
        """'use strict';
(()=>{
"""
        + src.replace("export class Policy ", "class Policy ")
        + """
const bytes=Uint8Array.from(atob('"""
        + wasm
        + """'),c=>c.charCodeAt(0));
const module=new WebAssembly.Module(bytes);
window.ChronoBatch=Object.freeze({compile:source=>new Policy(module,source)});
})();
"""
    ).encode()


def build(replace=False):
    if deps(D / "Cargo.lock") - deps(D.parent / "registry/Cargo.lock"):
        raise ValueError("new dependency")
    env = dict(os.environ)
    # Rust embeds source locations in panic paths. Pin both the local crates and
    # package cache so checkout and account names do not enter the release.
    cargo_home = Path(env.get("CARGO_HOME", Path.home() / ".cargo")).resolve()
    env["CARGO_ENCODED_RUSTFLAGS"] = "\x1f".join(
        [
            f"--remap-path-prefix={D.parent}=/chronorule",
            f"--remap-path-prefix={cargo_home}=/cargo-home",
        ]
    )

    def cargo(*args):
        return subprocess.check_output(
            ["cargo", *args, "--locked", "--offline"], cwd=D, env=env
        )

    target = "wasm32-unknown-unknown"
    cargo("build", "--lib", "--release", "--target", target)
    src = (
        Path(json.loads(cargo("metadata", "--format-version", "1"))["target_directory"])
        / target
        / "release/chronorule_sdk.wasm"
    )
    staging = src.parent / "sdk-staging"
    staging.mkdir(exist_ok=True)

    subprocess.run(
        [
            "node",
            "node_modules/typescript/bin/tsc",
            "-p",
            ".",
            "--outDir",
            str(staging),
        ],
        cwd=D / "typescript",
        check=True,
    )
    pairs = [(src, D / "chronorule_sdk.wasm")] + [
        (staging / x, D / "typescript/dist" / x) for x in ("index.js", "index.d.ts")
    ]
    if replace:
        for actual, shipped in pairs:
            shipped.write_bytes(actual.read_bytes())
        (D.parent / "public/assets/batch-engine.js").write_bytes(browser_bytes())
    for actual, shipped in pairs:
        if actual.read_bytes() != shipped.read_bytes():
            raise ValueError(
                f"Local build differs from {shipped.name}. Review {actual} before replacing archived evidence."
            )
    if (D.parent / "public/assets/batch-engine.js").read_bytes() != browser_bytes():
        raise ValueError("bundle drift")
    print("PASS rebuilt Wasm, TypeScript, declarations and browser bundle")


if __name__ == "__main__":
    build("--replace" in sys.argv)
