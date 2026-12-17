"""Portable CR11 synthetic suite. Run only trusted local commands."""

import asyncio
import hashlib
import json
from pathlib import Path
import sys
from time import perf_counter_ns

HERE = Path(__file__).resolve().parent
TIMEOUT = 15
LIMIT = 65536


def require(ok, message):
    if not ok:
        raise ValueError(message)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def lines(raw):
    require(raw.endswith(b"\n") and b"\r" not in raw, "Expected LF terminated records")
    return raw.splitlines(keepends=True)


def load(folder=HERE):
    manifest = json.loads((folder / "manifest.json").read_bytes())
    require(manifest["format"] == "cr11-suite/1", "format")
    streams = []
    for key in ("queries", "expected"):
        data = (folder / (key + ".jsonl")).read_bytes()
        require(digest(data) == manifest[key], key + " checksum")
        streams.append(lines(data))
    rows = {}
    for case, q, a in zip(manifest["cases"], *streams, strict=True):
        tag = case["id"]
        require(
            tag not in rows
            and digest(q) == case["request"]
            and digest(a) == case["response"],
            "bad row " + tag,
        )
        obj = json.loads(a)
        if case["group"] == "negative":
            require(case["n"] is None and obj == {"error": tag}, "bad negative " + tag)
        else:
            require(len(obj["factors"]) == case["n"], "factor count " + tag)
        rows[tag] = (q, a)
    require(
        len(rows) == 78 and set(scaling()) <= rows.keys(), "corpus size or coverage"
    )
    return rows


def scaling():
    return [
        f"{g}-{n}-{v}" for g in ("flat", "diamond") for n in range(9) for v in range(3)
    ]


def check(tag, reply, answer):
    if reply != answer:
        raise ValueError(
            f"{tag} expected SHA256 {digest(answer)}, received {digest(reply)}"
        )


def verify(rows, raw):
    for (tag, (_, answer)), reply in zip(rows.items(), lines(raw), strict=True):
        check(tag, reply, answer)


async def session(command, rows, passes):
    proc = await asyncio.create_subprocess_exec(
        *command,
        stdin=asyncio.subprocess.PIPE,
        stdout=asyncio.subprocess.PIPE,
        limit=LIMIT,
    )
    result = []

    async def request(q):
        start = perf_counter_ns()
        proc.stdin.write(q)
        await proc.stdin.drain()
        reply = await proc.stdout.readline()
        return reply, perf_counter_ns() - start

    try:
        for idx, tags in enumerate(passes):
            for pos, tag in enumerate(tags, 1):
                q, answer = rows[tag]
                reply, ns = await asyncio.wait_for(request(q), TIMEOUT)
                check(tag, reply, answer)
                if idx:
                    result.append((idx, pos, tag, ns, digest(reply)))
        proc.stdin.close()
        extra = await asyncio.wait_for(proc.stdout.read(1), TIMEOUT)
        require(not extra, "extra output")
        require(await asyncio.wait_for(proc.wait(), TIMEOUT) == 0, "nonzero exit")
        return result
    finally:
        if proc.returncode is None:
            try:
                proc.kill()
            except ProcessLookupError:
                pass
            # Drain residual bytes after termination, including an oversized line.
            await asyncio.wait_for(proc.communicate(), TIMEOUT)


def main(args):
    rows = load()
    if len(args) == 2 and args[0] == "verify":
        verify(rows, Path(args[1]).read_bytes())
    elif len(args) >= 3 and args[0] in ("check", "bench") and args[1] == "--":
        passes = [list(rows)]
        if args[0] == "bench":
            passes.extend([scaling(), scaling()[::-1]])
        runs = asyncio.run(session(args[2:], rows, passes))
        if runs:
            print("pass,ordinal,case,ns,response")
            for r in runs:
                print(*r, sep=",")
    else:
        raise SystemExit("runner.py verify FILE | (check|bench) -- COMMAND [ARGS ...]")
    print("PASS all 78 canonical responses", file=sys.stderr)


if __name__ == "__main__":
    try:
        main(sys.argv[1:])
    except (ValueError, TimeoutError, OSError) as exc:
        raise SystemExit(f"FAIL {type(exc).__name__} {exc}")
