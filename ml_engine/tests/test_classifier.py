import json
from pathlib import Path

from django.test import SimpleTestCase

from ml_engine.classifier import classify

TABLE = json.loads((Path(__file__).parents[1] / "thresholds.json").read_text(encoding="utf-8"))


class ClassifyTests(SimpleTestCase):
    def test_boundaries_clsi_amp(self):
        r_max, s_min = TABLE["CLSI"]["AMP"]  # 13, 17 (valeurs de démo)
        self.assertEqual(classify("AMP", r_max, "CLSI"), "R")      # <= r_max -> R
        self.assertEqual(classify("AMP", r_max + 0.1, "CLSI"), "I")
        self.assertEqual(classify("AMP", s_min - 0.1, "CLSI"), "I")
        self.assertEqual(classify("AMP", s_min, "CLSI"), "S")      # >= s_min -> S

    def test_extremes(self):
        self.assertEqual(classify("CIP", 0, "CLSI"), "R")
        self.assertEqual(classify("CIP", 60, "EUCAST"), "S")

    def test_standards_can_differ(self):
        # 15 mm : AMP I en CLSI (13<d<17) mais S en EUCAST (>=14)
        self.assertEqual(classify("AMP", 15, "CLSI"), "I")
        self.assertEqual(classify("AMP", 15, "EUCAST"), "S")

    def test_all_thresholds_are_consistent(self):
        for std in ("CLSI", "EUCAST"):
            for abx, (r_max, s_min) in TABLE[std].items():
                self.assertLessEqual(r_max, s_min, f"{std}/{abx}")

    def test_both_standards_cover_same_antibiotics(self):
        self.assertEqual(set(TABLE["CLSI"]), set(TABLE["EUCAST"]))

    def test_unknown_antibiotic_raises_keyerror(self):
        with self.assertRaises(KeyError):
            classify("XXX", 20, "CLSI")

    def test_unknown_standard_raises_keyerror(self):
        with self.assertRaises(KeyError):
            classify("AMP", 20, "FOO")
