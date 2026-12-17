"""Python 3.11+ client for one local crbatch process per immutable policy."""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
import threading
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from types import MappingProxyType
from typing import Self


@dataclass(frozen=True, slots=True)
class Query:
    csv: str
    id: str
    on: str
    cut: str


@dataclass(frozen=True, slots=True)
class Result:
    receipt: bytes | None
    error: str | None


class PolicyError(ValueError):
    """Package, query or transport rejection with a stable code."""


class Policy:
    """Use as a context manager. Calls from multiple threads serialize on this handle."""

    def __init__(self, source: str, *, binary: str | Path | None = None):
        self._lock = threading.RLock()
        exe = binary or os.environ.get("CHRONORULE_BIN") or "crbatch"
        self._child = subprocess.Popen(
            [str(exe)], stdin=subprocess.PIPE, stdout=subprocess.PIPE
        )
        try:
            data = self._exchange(source)
            if (
                data.get("protocol") != "cr-batch/1"
                or data.get("sha256") != hashlib.sha256(source.encode()).hexdigest()
            ):
                raise PolicyError("handshake")
            self.info = MappingProxyType(data)
        except BaseException:
            self.close()
            raise

    def _exchange(self, payload):
        encoded = json.dumps(
            payload, ensure_ascii=False, separators=(",", ":")
        ).encode()
        if len(encoded) > 4194304:
            raise PolicyError("request_limit")
        with self._lock:
            child = self._child
            if child.stdin.closed:
                raise PolicyError("closed")
            try:
                child.stdin.write(encoded + b"\n")
                child.stdin.flush()
                raw = child.stdout.readline(16777218)
                if not raw.endswith(b"\n") or len(raw) > 16777217:
                    raise PolicyError("protocol")
                data = json.loads(raw)
            except BaseException:
                self.close()
                raise
            if isinstance(data, dict) and "error" in data:
                raise PolicyError(data["error"])
            return data

    def batch(self, queries: Sequence[Query]) -> list[Result]:
        if len(queries) > 256:
            raise PolicyError("batch_limit")
        rows = [[q.csv, q.id, q.on, q.cut] for q in queries]
        data = self._exchange(rows)
        if not isinstance(data, list) or len(data) != len(rows):
            raise PolicyError("protocol")
        out = []
        for status, value in data:
            if status == "ok":
                out.append(Result(value.encode("ascii"), None))
            elif status == "error":
                out.append(Result(None, value))
            else:
                raise PolicyError("protocol")
        return out

    def run(self, q: Query) -> bytes:
        item = self.batch([q])[0]
        if item.receipt is None:
            raise PolicyError(item.error)
        return item.receipt

    def verify(self, q: Query, claim: bytes) -> bool:
        return self.run(q) == claim

    def changes(self) -> bytes:
        data = self._exchange("changes")
        return (json.dumps(data, sort_keys=True, separators=(",", ":")) + "\n").encode(
            "ascii"
        )

    def close(self) -> None:
        with self._lock:
            child = self._child
            if child.stdin.closed:
                return
            try:
                child.stdin.close()
            except BrokenPipeError:
                pass
            try:
                child.wait(timeout=3)
            except subprocess.TimeoutExpired:
                child.kill()
                child.wait()
            finally:
                child.stdout.close()

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *_):
        self.close()
