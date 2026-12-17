"""Verify the unpacked CR16 preview. Cross-platform evidence is opt-in."""

import argparse
import hashlib
import json
import re
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
VERSION = "0.16.0-preview.1"


def need(ok, label):
    if not ok:
        raise ValueError(label)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def manifest():
    seen = set()
    for line in (ROOT / "SHA256SUMS").read_text(encoding="utf-8").splitlines():
        expected, name = line.split("  ", 1)
        path = ROOT / name
        need(
            path.is_file()
            and path.resolve().is_relative_to(ROOT)
            and name == path.relative_to(ROOT).as_posix()
            and ".." not in path.parts
            and not path.is_symlink()
            and name not in seen
            and name != "SHA256SUMS",
            name,
        )
        need(digest(path) == expected, "checksum " + name)
        seen.add(name)
    for name in (
        "README.md",
        "SECURITY.md",
        "CONTRIBUTING.md",
        "CITATION.cff",
        "CHANGELOG.md",
        "LICENSE",
        "release/check.py",
        "dashboard/build.py",
        "dashboard/economies.json",
        "dashboard/web.py",
        "public/index.html",
        "public/replay.html",
        "evidence/dashboard.txt",
        "release/README.md",
        "proofs/results/refinement.json",
        "proofs/REFINEMENT.md",
        "evidence/refinement.txt",
        "docs/dependencies.csv",
        "public/assets/notices.txt",
        "public/assets/rust-notices.txt",
        "public/kit-LICENSE.txt",
        "public/fonts/OFL-Inter.txt",
        "public/fonts/OFL-JetBrainsMono.txt",
        "policy/sources/register.json",
        "research/nass/REPLICATION.md",
        "registry/study/README.md",
    ):
        need(name in seen, name)
    for name in seen:
        if name.endswith(".zip"):
            with zipfile.ZipFile(ROOT / name) as z:
                need(z.testzip() is None, name)
                need(
                    all(
                        not p.startswith(("/", "\\")) and ".." not in p.split("/")
                        for p in z.namelist()
                    ),
                    name,
                )
    for doc in (
        "README.md",
        "dashboard/README.md",
        "release/README.md",
        "proofs/README.md",
        "proofs/REFINEMENT.md",
        "evidence/README.md",
        "docs/SITE.md",
    ):
        p = ROOT / doc
        for link in re.findall(r"\]\(([^\s)]+)\)", p.read_text(encoding="utf-8")):
            if ":" in link or link.startswith("#"):
                continue
            dst = (p.parent / link.partition("#")[0]).resolve()
            need(
                dst.is_relative_to(ROOT)
                and (
                    dst.relative_to(ROOT).as_posix() in seen
                    or any(
                        s.startswith(dst.relative_to(ROOT).as_posix() + "/")
                        for s in seen
                    )
                ),
                link,
            )
    for doc in ("README.md", "CITATION.cff", "CHANGELOG.md"):
        need(VERSION in (ROOT / doc).read_text(encoding="utf-8")[:850], doc)
    print(
        "PASS",
        len(seen),
        "listed checksums, release links, notices and nested ZIP integrity",
        flush=True,
    )


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument(
        "--platforms",
        type=Path,
        help="require binary-identical native runs for all three systems",
    )
    opts = cli.parse_args()
    manifest()
    sys.path.insert(0, str(ROOT / "scripts"))
    import platforms

    linux = ROOT / "evidence/native/linux"
    record = json.loads((linux / "platform.json").read_bytes())
    platforms.validate(record)
    need(
        record["os"] == "Linux"
        and all(digest(linux / k) == v for k, v in platforms.expected().items()),
        "Linux evidence",
    )
    if opts.platforms:
        platforms.compare(opts.platforms)
    for script in (
        "scripts/site.py",
        "dashboard/build.py",
        "proofs/run.py",
        "proofs/refinement.py",
    ):
        subprocess.run([sys.executable, "-X", "utf8", "-S", script], cwd=ROOT, check=True)
    print(
        "PASS local archive review only. See release/README.md for open publication checks."
    )


if __name__ == "__main__":
    main()
