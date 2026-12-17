"""Check the release Wasm module or intentionally replace the generated source."""

import base64
import json
import os
import shutil
import subprocess
import sys
import tempfile
import tomllib
from pathlib import Path

D = Path(__file__).resolve().parent


def deps(path):
    lock = tomllib.loads((path / "Cargo.lock").read_text())
    return {
        (p["name"], p["version"], p["checksum"])
        for p in lock["package"]
        if "source" in p
    }


def stage(tree):
    """Keep all three Rust packages inside one workspace so Cargo sees relative paths."""
    release = (
        "[profile.release]"
        + (D / "Cargo.toml").read_text().split("[profile.release]", 1)[1]
    )
    workspace = (
        '[workspace]\nresolver = "3"\nmembers = ["rules", "registry", "coalitions"]\n'
    )
    (tree / "Cargo.toml").write_text(workspace + release)
    shutil.copyfile(D / "Cargo.lock", tree / "Cargo.lock")
    shutil.copyfile(D.parent / "rust-toolchain.toml", tree / "rust-toolchain.toml")
    for name in ("rules", "registry", "coalitions"):
        src = D.parent / name
        dest = tree / name
        shutil.copytree(src / "src", dest / "src", ignore=shutil.ignore_patterns("*~"))
        contents = (src / "Cargo.toml").read_text()
        if release not in contents or '[workspace]\nresolver = "3"' not in contents:
            raise ValueError("review the workspace or release profile")
        contents = contents.replace(release, "").replace(
            '[workspace]\nresolver = "3"', ""
        )
        (dest / "Cargo.toml").write_text(contents)


def build(replace=False):
    if deps(D) != deps(D.parent / "registry"):
        raise ValueError("new dependency")
    env = dict(os.environ)
    if "CARGO_TARGET_DIR" in env:
        env["CARGO_TARGET_DIR"] = str(Path(env["CARGO_TARGET_DIR"]).resolve())
    cache = Path(env.get("CARGO_HOME", Path.home() / ".cargo")).resolve()
    # Cargo fingerprints its flags. Inject physical path mappings at rustc
    # invocation time so the checkout name cannot perturb crate metadata.
    env["CARGO_HOME"] = str(cache)
    env["CARGO_ENCODED_RUSTFLAGS"] = "--cfg=cr10_mapped_paths"
    env.pop("RUSTC_WORKSPACE_WRAPPER", None)
    with tempfile.TemporaryDirectory() as tmp:
        tree = Path(tmp)
        stage(tree)
        flags = [
            f"--remap-path-prefix={tree}=/chronorule",
            f"--remap-path-prefix={cache}=/cargo-home",
        ]
        if os.name == "posix":
            wrapper = Path(tmp) / "map-paths"
            wrapper.write_text('#!/bin/sh\nexec "$@" "$CR10_TREE" "$CR10_HOME"\n')
            wrapper.chmod(0o700)
            env.update(
                RUSTC_WRAPPER=str(wrapper), CR10_TREE=flags[0], CR10_HOME=flags[1]
            )
        else:
            env["CARGO_ENCODED_RUSTFLAGS"] = "\x1f".join(flags)
        return compile_checked(env, replace, tree)


def compile_checked(env, replace, tree):
    def cargo(*args):
        return subprocess.check_output(
            ["cargo", *args, "--locked", "--offline"], env=env, cwd=tree
        )

    target = "wasm32-unknown-unknown"
    cargo(
        "build", "--release", "-p", "chronorule-coalitions", "--lib", "--target", target
    )
    out = Path(
        json.loads(cargo("metadata", "--format-version", "1"))["target_directory"]
    )
    raw = (out / target / "release/chronorule_coalitions.wasm").read_bytes()
    source = b'globalThis.CR_COALITION_WASM="' + base64.b64encode(raw) + b'";\n'
    path = D.parent / "public/assets/coalition-engine.js"
    if replace:
        path.write_bytes(source)
    if source != path.read_bytes():
        raise ValueError("Wasm differs. Review toolchain and source paths.")
    print("PASS Wasm rebuild", len(raw), "bytes")


if __name__ == "__main__":
    build(sys.argv[1:] == ["--replace"])
