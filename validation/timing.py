"""Order-balanced end-to-end timings and strict replay of archived summaries."""

import argparse, asyncio, base64, csv, itertools, json, platform, statistics, subprocess, sys, time
from pathlib import Path
from theory import D, ROOT, canonical, need, sha
from suite import runner

ARCHIVE = D / "results" / "paired"
ENGINES = ("rust", "wasm", "python")
FIELDS = ["block", "slot", "engine", "pass", "ordinal", "case", "ns", "response"]


def commands(binary):
    return {
        "rust": [str(binary)],
        "wasm": ["node", str(D / "wasm_worker.mjs")],
        "python": [sys.executable, str(D / "python_worker.py")],
    }


def design():
    for block, order in enumerate(itertools.permutations(ENGINES), 1):
        tags = sorted(runner.scaling(), key=lambda k: sha(f"cr11/{block}/{k}".encode()))
        for slot, engine in enumerate(order, 1):
            yield block, slot, engine, [tags, tags, tags[::-1]]


def sources():
    wasm = (ROOT / "public/assets/coalition-engine.js").read_text().split('"')[1]
    names = [
        "validation/" + s
        for s in (
            "timing.py",
            "PROTOCOL.md",
            "suite/runner.py",
            "suite/manifest.json",
            "python_worker.py",
            "wasm_worker.mjs",
        )
    ]
    names += [
        "public/assets/coalition-api.js",
        "coalitions/check.py",
        "coalitions/Cargo.lock",
    ]
    names += sorted(
        p.relative_to(ROOT).as_posix() for p in (ROOT / "coalitions/src").glob("*.rs")
    )
    return {
        "module": sha(base64.b64decode(wasm, validate=True)),
        **{name: sha((ROOT / name).read_bytes()) for name in names},
    }


def host(binary):
    clock = time.get_clock_info("perf_counter")

    def version(name):
        return subprocess.check_output([name, "--version"], text=True).strip()

    return {
        "system": platform.system(),
        "kernel": platform.release(),
        "arch": platform.machine(),
        "python": platform.python_version(),
        "rustc": version("rustc"),
        "node": version("node"),
        "clock": clock.implementation,
        "resolution_seconds": clock.resolution,
        "sources": sources(),
        "release_binary": sha(binary.read_bytes()),
    }


async def qualify(cmds):
    rows = runner.load()
    for name, command in cmds.items():
        await runner.session(command, rows, [list(rows)])
        print("PASS", name, "78 byte-exact replies", flush=True)


async def collect(folder, binary):
    cmds = commands(binary)
    rows = runner.load()
    folder.mkdir(parents=True, exist_ok=False)
    metadata = host(binary)
    await qualify(cmds)
    with (folder / "raw.csv").open("w", newline="", encoding="ascii") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(FIELDS)
        for block, slot, engine, passes in design():
            data = await runner.session(cmds[engine], rows, passes)
            writer.writerows([[block, slot, engine, *r] for r in data])
            f.flush()
            print("completed", block, slot, engine, flush=True)
    metadata["raw_sha256"] = sha((folder / "raw.csv").read_bytes())
    (folder / "host.json").write_bytes(canonical(metadata))
    audit(folder, True)


def summarize(raw):
    rows = runner.load()
    reader = csv.reader(raw.decode("ascii").splitlines())
    need(next(reader, None) == FIELDS, "header")
    cells = {}
    for b, s, e, passes in design():
        for p, tags in enumerate(passes[1:], 1):
            for ordinal, tag in enumerate(tags, 1):
                row = next(reader, [])
                need(
                    len(row) == 8
                    and row[:6] == [str(b), str(s), e, str(p), str(ordinal), tag],
                    "schedule",
                )
                need(row[7] == sha(rows[tag][1]), "unexpected result digest")
                ns = int(row[6])
                need(
                    0 < ns <= runner.TIMEOUT * 10**9 and str(ns) == row[6],
                    "invalid timing",
                )
                g, n, _ = tag.split("-")
                cells.setdefault((e, g, int(n)), {}).setdefault(b, []).append(ns)
    need(next(reader, None) is None, "extra samples")
    out = []
    for (engine, g, n), by_block in sorted(cells.items()):
        need(
            len(by_block) == 6 and all(len(v) == 6 for v in by_block.values()),
            "unbalanced",
        )
        medians = [statistics.median(v) for v in by_block.values()]
        out.append(
            dict(
                engine=engine,
                graph=g,
                n=n,
                blocks_ns=medians,
                median_ns=statistics.median(medians),
                min_ns=min(medians),
                max_ns=max(medians),
            )
        )
    return {"cells": out, "samples": len(out) * 36, "raw_sha256": sha(raw)}


def audit(folder=ARCHIVE, write=False):
    result = summarize((folder / "raw.csv").read_bytes())
    h = json.loads((folder / "host.json").read_bytes())
    need(
        h["sources"] == sources() and h["raw_sha256"] == result["raw_sha256"],
        "measurement provenance",
    )
    path = folder / "summary.json"
    if write:
        path.write_bytes(canonical(result))
    need(path.read_bytes() == canonical(result), "summary")
    print("PASS paired design", result["samples"], "samples")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--collect", type=Path)
    parser.add_argument("--audit", type=Path, default=ARCHIVE)
    args = parser.parse_args()
    if args.collect:
        import bridge

        asyncio.run(collect(args.collect, bridge.native()[0]))
    else:
        audit(args.audit)
