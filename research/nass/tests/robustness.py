"""Regression gates for the frozen corpus and changes to a series."""

import json
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import audit
import study


class TestStudy(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.raw = list(study.area_output())
        cls.coverage, cls.panel = study.partition(cls.raw)

    def test_nearest_even(self):
        self.assertEqual(
            [study.product(1, y) for y in (0, 5, 15, 25, 35, 44, 46)],
            [0, 0, 2, 2, 4, 4, 5],
        )

    def test_no_imputation(self):
        self.assertIsNone(study.value("(NA)"))
        self.assertEqual(sum(x["status"] == "unavailable" for x in self.coverage), 28)
        self.assertEqual(sum(x["status"] == "partial" for x in self.coverage), 37)
        self.assertEqual(sum(x["status"] == "pool" for x in self.coverage), 4)
        self.assertEqual(len(self.panel), 251)
        self.assertTrue(
            all(
                r["geo"] != "Other States" for rows in self.panel.values() for r in rows
            )
        )

    def test_order_and_duplicate(self):
        self.assertEqual(study.partition(list(reversed(self.raw)))[1], self.panel)
        with self.assertRaises(ValueError):
            study.partition(self.raw + [self.raw[0]])

    def test_sign(self):
        rows = self.panel[audit.SAMPLE]
        x = study.change(rows[4], rows[5])
        self.assertEqual(
            [
                x[k]
                for k in (
                    "published_delta",
                    "q_delta",
                    "yield_effect",
                    "area_effect",
                    "interaction",
                    "residual_change",
                )
            ],
            [-5742, 598, 8634, -8019, -17, -6340],
        )
        self.assertEqual(rows[4]["published_kbu"], 4276123)
        self.assertEqual(rows[5]["published_kbu"], 4270381)

    def test_identical_operands(self):
        rows = self.panel["soybeans.2024.united_states"]
        x = study.change(*rows[:2])
        self.assertEqual(study.label(x)[0], [False, True, True])
        self.assertEqual((x["published_delta"], x["q_delta"]), (-3301, 0))

    def test_transient_and_constant(self):
        rows = self.panel["soybeans.2024.new_york"]
        self.assertEqual(study.endpoints(rows)["return_to_start"], 1)
        self.assertEqual(study.endpoints(rows[-2:])["return_to_start"], 0)

    def test_exhaustive_change_accounting(self):
        for rows in self.panel.values():
            for a in rows:
                for b in rows:
                    x = study.change(a, b)
                    self.assertEqual(
                        x["yield_effect"]
                        + x["area_effect"]
                        + x["interaction"]
                        + x["residual_change"],
                        b["published_kbu"] - a["published_kbu"],
                    )

    def test_missing_denominators(self):
        self.assertTrue(
            all(
                r["precision"] is None and r["recall"] is None
                for r in study.matrices([])
            )
        )

    def test_aggregate_and_scale(self):
        national = list(study.composition(self.raw))
        self.assertEqual(len(national), 54)
        self.assertEqual(sum(x["missing"] == 0 for x in national), 43)
        self.assertTrue(all(r["gap"] == 0 and r["direct_gap"] != 0 for r in national))
        self.assertTrue(
            all(study.evaluate(r)["band"] for v in self.panel.values() for r in v)
        )

    def test_tamper(self):
        with TemporaryDirectory() as d:
            path = Path(d) / "altered.json"
            original = (study.RESULTS / "example.json").read_bytes()
            for i in range(8):
                x = json.loads(original)
                if i == 0:
                    x["observations"][0]["published_kbu"] += 1
                if i == 1:
                    x["observations"][0]["area_line"] += 1
                if i == 2:
                    x["observations"].pop(2)
                if i == 3:
                    x["history"]["states"][0]["basis"] = "a.unknown"
                if i == 4:
                    terms = x["diffs"][4]["terms"]
                    terms["fact"] = str(int(terms["fact"]) - 1)
                    terms["rule"] = str(int(terms["rule"]) + 1)
                if i == 5:
                    x["series"] = "soybeans.2021.united_states"
                if i == 6:
                    x["format"] = "crop-replay/2"
                path.write_bytes(study.json_bytes(x) if i != 7 else original.rstrip())
                with self.assertRaises(ValueError):
                    audit.verify_external(self.panel, audit.SAMPLE, path)
            path.write_bytes(original)
            with self.assertRaises(ValueError):
                audit.verify_external(self.panel, "corn.2022.united_states", path)
            path.write_bytes(b"x" * (audit.LIMIT + 1))
            with self.assertRaises(ValueError):
                audit.verify_external(self.panel, audit.SAMPLE, path)


if __name__ == "__main__":
    unittest.main(verbosity=2)
