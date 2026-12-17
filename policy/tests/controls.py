"""Falsification checks independent of the publication script."""

import csv, json, sys, unittest
from fractions import Fraction
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from model import D, inputs
from check import canonical, verify


def rows(file):
    with (D / "results" / file).open(newline="") as f:
        return list(csv.DictReader(f))


class Study(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.claims = {}
        for req, claim in zip(
            (D / "results/queries.jsonl").read_bytes().splitlines(),
            (D / "results/claims.jsonl").read_bytes().splitlines(keepends=True),
            strict=True,
        ):
            q = json.loads(req)
            record = verify(q, claim)
            cls.claims[q[2], "joint" if "b,base," in q[1] else "fixed"] = record

    def test_shapes(self):
        events, _, sources = inputs()
        self.assertEqual(len(sources), 19)
        self.assertEqual(len({x["url"] for x in sources.values()}), 19)
        self.assertEqual(len(self.claims), 32)
        self.assertEqual([e["event"] for e in events if e["annex"]], ["ZA25"])

    def test_wrong_vintage_rejected(self):
        q = json.loads((D / "examples/withdrawal-fixed.query.json").read_bytes())
        claim = (D / "examples/withdrawal-fixed.claim.json").read_bytes()
        q[6] = "2025-04-22"
        with self.assertRaisesRegex(ValueError, "certificate_mismatch"):
            verify(q, claim)

    def test_forged_interaction_rejected(self):
        q = json.loads((D / "examples/withdrawal-joint.query.json").read_bytes())
        c = json.loads((D / "examples/withdrawal-joint.claim.json").read_bytes())
        c["effects"]["dividends"][3] = "0"
        with self.assertRaisesRegex(ValueError, "certificate_mismatch"):
            verify(q, canonical(c))

    def test_no_change_still_binds_provenance(self):
        c = self.claims["ZA25.placebo", "fixed"]
        self.assertEqual(c["values"], ["1500"])
        self.assertEqual(c["factors"], [])
        a, b = c["endpoints"]
        self.assertEqual(a["on"], b["on"])
        self.assertNotEqual(a["sha256"], b["sha256"])

    def test_offsetting_base(self):
        c = self.claims["CA08.implemented", "joint"]
        self.assertEqual(c["values"], ["600", "720", "500", "600"])
        self.assertEqual(c["effects"]["shapley"], [["110", "1"], ["-110", "1"]])

    def test_reversal_controls(self):
        for key, want in [
            ("proposal", "50"),
            ("revision", "-50"),
            ("retained", "0"),
            ("placebo", "0"),
        ]:
            self.assertEqual(
                self.claims["ZA25." + key, "fixed"]["effects"]["delta"], want
            )

    def test_half_even_period(self):
        for r in rows("panel.csv"):
            p = int(r["grid"])
            for bps in (r["bps_a"], r["bps_b"]):
                f = Fraction(int(bps), 10000)
                self.assertEqual(p * f % 2, 0)
                for x in range(1, p + 1):
                    self.assertEqual(round((x + p) * f) - round(x * f), p * f)

    def test_findings(self):
        t = [r for r in rows("panel.csv") if r["kind"] == "implemented"]
        self.assertEqual(sum(int(r["delta_bps"]) > 0 for r in t), 7)
        self.assertEqual(
            [r["id"] for r in t if int(r["delta_bps"]) * int(r["joint_delta"]) < 0],
            ["CA06.implemented", "EC17.implemented", "DE20S.implemented"],
        )
        faults = json.loads((D / "results/faults.json").read_text())
        self.assertEqual(
            {k: v["detected"] for k, v in faults.items()},
            dict(
                early_rate=27,
                late_rate=27,
                strict_admission=65,
                stale_plan=4,
                future_leak=6,
                late_withdrawal=2,
            ),
        )


if __name__ == "__main__":
    unittest.main()
