"""Negative controls for the offline evidence checker."""

import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

D = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(D))
import audit
import mutations


class Controls(unittest.TestCase):
    def test_invalid_witness(self):
        for key, value in [
            ("package", "invalid"),
            ("index", 0),
            ("baseline_sha256", "00"),
            ("mutant", "unchanged"),
        ]:
            records = audit.load(audit.R / "mutations.json")
            records[0][key] = value
            with self.assertRaises(ValueError):
                mutations.audit(records)

    def test_timing_design(self):
        with tempfile.TemporaryDirectory() as d:
            directory = Path(d)
            shutil.copy(audit.R / "host.json", directory)
            rows = (audit.R / "timings.csv").read_text().splitlines()
            for altered in [
                rows[:-1],
                rows[:1] + [rows[1].replace(",128,", ",0,")] + rows[2:],
                rows[:1] + [rows[1].rsplit(",", 1)[0] + ",0"] + rows[2:],
                rows[:1] + [rows[1].replace(",events,", ",typed,")] + rows[2:],
            ]:
                (directory / "timings.csv").write_bytes(
                    ("\n".join(altered) + "\n").encode()
                )
                with self.assertRaises(ValueError):
                    audit.summarize(directory)

    def test_control(self):
        report = json.loads((D / "results/formal.json").read_bytes())
        self.assertEqual(audit.check_formal(), report)
        self.assertEqual(audit.workload()["distinct"], 2312)
        self.assertEqual(
            audit.summarize(audit.R), audit.load(audit.R / "statistics.json")
        )


if __name__ == "__main__":
    unittest.main()
