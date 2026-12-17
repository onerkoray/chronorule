"""Derive the offline comparison index from archived certificates, without network access."""

import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "public/assets"


def read_js(name):
    return json.loads(
        (ASSETS / name)
        .read_text(encoding="utf8")
        .split("=", 1)[1]
        .strip()
        .removesuffix(";")
    )


def need(ok, why):
    if not ok:
        raise ValueError(why)


def build():
    coal = read_js("coalition-data.js")
    policy = read_js("policy-data.js")
    src = {}
    for folder in ["coalitions", "policy"]:
        for raw in (
            (ROOT / folder / "results/claims.jsonl")
            .read_bytes()
            .splitlines(keepends=True)
        ):
            key = hashlib.sha256(raw).hexdigest()
            need(key not in src, "duplicate claim")
            src[key] = json.loads(raw)
    out = []

    def add(q, key, group, kind="", metadata=None):
        c = src.pop(key)
        v = list(map(int, c["values"]))
        effects = c["effects"]
        need(q[2] == c["decision"] and q[-1] == c["output"], "query ID")
        need(
            q[3:7] == [x[k] for x in c["endpoints"] for k in ["on", "cut"]], "endpoint"
        )
        need(
            len(v) == 2 ** len(c["factors"]) and v[-1] - v[0] == int(effects["delta"]),
            "shape",
        )
        cat = (
            "changed" if v[0] != v[-1] else "offset" if len(set(v)) > 1 else "constant"
        )
        interaction = any(
            i.bit_count() > 1 and int(d) != 0
            for i, d in enumerate(effects["dividends"])
        )
        if metadata is not None:
            need(metadata == [cat, int(interaction)], "label drift")
        need(max(map(abs, v)) < 2**52, "exact display range")
        out.append(
            [
                group,
                q[2],
                *q[3:7],
                v[0],
                v[-1],
                len(c["factors"]),
                cat,
                int(interaction),
                key,
                kind,
            ]
        )

    for group, rest, key, cat, mixed in coal["cases"]:
        if group == "example":
            continue
        add([coal["specs"][group], *rest], key, group, metadata=[cat, mixed])
    for p in policy["rows"]:
        for mode in ["fixed", "joint"]:
            add(
                policy["queries"][p["id"] + "." + mode],
                p[mode + "_sha256"],
                "policy",
                mode,
            )
    need(not src and len(out) == 2257, "certificate coverage")
    labels = (ROOT / "dashboard/economies.json").read_bytes()
    need(
        hashlib.sha256(labels).hexdigest()
        == "b98fbf44af41751416f36d73ef06da989da197c5c7517f3433b98ef4a190d038",
        "label vintage",
    )
    return (
        "globalThis.CR16="
        + json.dumps(out, separators=(",", ":"))
        + ";\nglobalThis.CR16_NAMES="
        + json.dumps(json.loads(labels))
        + ";\n"
    ).encode()


if __name__ == "__main__":
    data = build()
    path = ASSETS / "dashboard-data.js"
    if sys.argv[1:] == ["--write"]:
        path.write_bytes(data)
    need(path.read_bytes() == data, "dashboard drift")
    print("PASS 2,257 archived endpoint pairs, SHA-256 links and outcome classes")
