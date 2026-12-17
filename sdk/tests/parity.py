"""Replay the release corpus via both SDK transports and the independent evaluator."""

import hashlib
import json
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

D = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(D / "python"))
sys.path.insert(0, str(D.parent / "registry"))
from chronorule import Policy, PolicyError, Query
from reference.check_registry import need

from reproduce import corpus


def rejected(f, code):
    try:
        f()
    except PolicyError as e:
        need(str(e) == code, str(e))
    else:
        raise ValueError("accepted " + code)


def main(binary):
    groups = {}
    for spec, q, expected in corpus():
        groups.setdefault(spec, []).append((q, expected))
    count = 0
    vectors = []
    for spec, cases in groups.items():
        items = []
        for q, e in cases:
            item = {"args": list(q)}
            if isinstance(e, str):
                item["error"] = e
            else:
                item["hash"] = hashlib.sha256(e).hexdigest()
            items.append(item)
        vectors.append({"source": spec, "items": items})
        try:
            plan = Policy(spec, binary=binary)
        except PolicyError as exc:
            need(
                all(e == str(exc) for _, e in cases),
                "compilation rejection " + str(exc),
            )
            count += len(cases)
            continue
        with plan:
            calls = []
            for q, e in cases:
                if q:
                    calls.append((Query(*q), e))
                else:
                    need(plan.changes() == e, "changes")
                    count += 1
            for i in range(0, len(calls), 89):
                block = calls[i : i + 89]
                result = plan.batch([q for q, _ in block])
                for item, (_, expected) in zip(result, block, strict=True):
                    need(
                        (item.error if item.error else item.receipt) == expected,
                        "Python SDK " + str(count),
                    )
                    count += 1
    need(count == 3018, "corpus size")
    award = D.parent / "registry/examples"
    spec = (award / "award.crp").read_bytes().decode()
    q = Query((award / "award.csv").read_text(), "demo", "2026-02-15", "2026-03-03")
    claim = (award / "award.json").read_bytes()
    with Policy(spec, binary=binary) as plan:
        need(plan.verify(q, claim) and not plan.verify(q, claim[:-1]), "strict claim")
        need(plan.batch([]) == [], "empty")
        rejected(lambda: plan.batch([q] * 257), "batch_limit")
        rejected(
            lambda: plan.batch([q] * 8 + [Query("x" * 4194304, "a", q.on, q.cut)]),
            "request_limit",
        )
        need(len(plan.batch([q] * 256)) == 256, "full")
        with ThreadPoolExecutor(max_workers=4) as workers:
            values = list(workers.map(plan.run, [q] * 40))
        need(all(r == claim for r in values), "thread sharing")
    rejected(lambda: plan.run(q), "closed")
    print(
        "PASS Python / native",
        count,
        "cases, limits, tampering, shared worker and disposal",
        flush=True,
    )
    with tempfile.TemporaryDirectory() as temp:
        dest = Path(temp) / "cases.json"
        dest.write_bytes(json.dumps(vectors).encode())
        subprocess.run(["node", D / "tests/parity.mjs", dest], check=True)


if __name__ == "__main__":
    main(Path(sys.argv[1]).resolve())
