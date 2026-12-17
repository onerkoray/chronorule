"""Line-oriented adapter to the independent Python certificate oracle."""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "coalitions"))
from check import expected, canonical

for row in sys.stdin.buffer:
    try:
        result = expected(json.loads(row))
    except ValueError as exc:
        result = {"error": str(exc)}
    sys.stdout.buffer.write(canonical(result))
    sys.stdout.buffer.flush()
