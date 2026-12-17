"""Regression checks for the measurement apparatus itself."""

import asyncio, io, json, sys, unittest, zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import publish, timing
from suite import runner
from envelope import profile, MAX, edge


class Integrity(unittest.TestCase):
    def setUp(self):
        self.rows = runner.load()
        self.raw = (timing.ARCHIVE / "raw.csv").read_bytes()

    def test_expected_kit(self):
        with zipfile.ZipFile(io.BytesIO(publish.kit())) as z:
            self.assertIsNone(z.testzip())
            self.assertEqual(len(z.namelist()), 6)
            for member in z.namelist():
                self.assertEqual(
                    z.read(member), (runner.HERE / Path(member).name).read_bytes()
                )
            runner.verify(self.rows, z.read("cr11-suite/expected.jsonl"))

    def test_missing_extra_changed_order_and_whitespace(self):
        lines = [v[1] for v in self.rows.values()]
        for bad in [
            lines[:-1],
            lines + [lines[0]],
            [lines[1], lines[0], *lines[2:]],
            [b" " + lines[0], *lines[1:]],
        ]:
            with self.assertRaises(ValueError):
                runner.verify(self.rows, b"".join(bad))

    def test_bad_processes(self):
        row = {"test": (b"[]\n", b"{}\n")}
        for code in [
            "print('bad')",
            "print('{}');print('{}')",
            "print('{}');sys.exit(1)",
            "print('x'*100000)",
            "pass",
        ]:
            cmd = [
                sys.executable,
                "-c",
                "import sys;sys.stdin.buffer.readline();" + code,
            ]
            with self.assertRaises((ValueError, OSError)):
                asyncio.run(runner.session(cmd, row, [["test"]]))

    def test_timeout(self):
        old = runner.TIMEOUT
        try:
            runner.TIMEOUT = 0.15
            with self.assertRaises(TimeoutError):
                asyncio.run(
                    runner.session(
                        [sys.executable, "-c", "import time; time.sleep(10)"],
                        self.rows,
                        [["award"]],
                    )
                )
        finally:
            runner.TIMEOUT = old

    def test_damaged_measurements(self):
        lines = self.raw.splitlines(keepends=True)
        for records in [
            lines[:-1],
            lines + [lines[1]],
            [lines[0], lines[2], lines[1], *lines[3:]],
        ]:
            with self.assertRaises(ValueError):
                timing.summarize(b"".join(records))
        for index, value in [
            (5, b"flat-0-2"),
            (6, b"0"),
            (6, b"-1"),
            (6, b"nan"),
            (7, b"deadbeef\n"),
        ]:
            parts = lines[1].split(b",")
            self.assertNotEqual(parts[index], value)
            parts[index] = value
            with self.assertRaises(ValueError):
                timing.summarize(lines[0] + b",".join(parts) + b"".join(lines[2:]))

    def test_bound_witnesses(self):
        for n in range(9):
            p = profile(n)

            def evaluate(k):
                return sum(
                    a * b for a, b in zip(p["coefficients"], edge(p, k), strict=True)
                )

            self.assertLessEqual(evaluate(0), MAX)
            self.assertGreater(evaluate(1), MAX)

    def test_equivalent_histories(self):
        def result(k):
            return json.loads(self.rows[k][1])

        for case in ("permuted", "future", "recovery"):
            for key in ("effects", "values", "factors"):
                self.assertEqual(result("award")[key], result(case)[key])


if __name__ == "__main__":
    unittest.main()
