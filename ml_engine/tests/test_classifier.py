import json
from pathlib import Path

from django.test import SimpleTestCase

from ml_engine.classifier import (UnknownThreshold, breakpoint_for, classify, in_atu,
                                  known_antibiotics, standard_source)

TABLE = json.loads((Path(__file__).parents[1] / "thresholds.json").read_text(encoding="utf-8"))
ENT = TABLE["EUCAST"]["Enterobacterales"]


class BreakpointTableTests(SimpleTestCase):
    """La table doit rester cohérente avec le tableau EUCAST recopié."""

    def test_eucast_enterobacterales_is_filled(self):
        self.assertGreaterEqual(len(ENT), 16)
        for code in ("AMP", "AMC", "CIP", "GEN", "AMK", "SXT", "ETP", "MEM"):
            self.assertIn(code, ENT)

    def test_every_breakpoint_has_the_expected_fields(self):
        for species, antibiotics in TABLE["EUCAST"].items():
            for code, bp in antibiotics.items():
                with self.subTest(espece=species, antibiotique=code):
                    self.assertEqual(set(bp), {"nom", "disk", "S_min", "R_lt", "atu", "note"})
                    self.assertIsInstance(bp["S_min"], int)
                    self.assertIsInstance(bp["R_lt"], int)
                    self.assertGreaterEqual(bp["S_min"], bp["R_lt"])   # R_lt <= S_min, sinon S et R se chevauchent
                    self.assertGreater(bp["R_lt"], 6)                  # un seuil ne peut pas être sous le disque
                    if bp["atu"]:
                        self.assertEqual(len(bp["atu"]), 2)
                        self.assertLessEqual(bp["atu"][0], bp["atu"][1])

    def test_known_values_match_eucast_v16_1(self):
        for code, s_min, r_lt in [("AMP", 14, 14), ("AMC", 19, 19), ("FEP", 27, 24), ("CTX", 20, 17),
                                  ("CRO", 27, 24), ("CAZ", 22, 19), ("ATM", 26, 21), ("ETP", 23, 23),
                                  ("IPM", 22, 19), ("MEM", 22, 16), ("CIP", 25, 22), ("LVX", 23, 19),
                                  ("GEN", 17, 17), ("AMK", 18, 18), ("TOB", 16, 16), ("SXT", 15, 15)]:
            with self.subTest(antibiotique=code):
                self.assertEqual((ENT[code]["S_min"], ENT[code]["R_lt"]), (s_min, r_lt))

    def test_clsi_is_empty_and_documented(self):
        self.assertEqual(TABLE["CLSI"], {})
        self.assertIn("M100", standard_source("CLSI"))

    def test_source_is_documented(self):
        self.assertIn("v16.1", standard_source("EUCAST"))


class ClassifyTests(SimpleTestCase):
    def test_boundaries_ciprofloxacine(self):
        # EUCAST, Enterobacterales, CIP 5 µg : S >= 25, R < 22
        self.assertEqual([classify("CIP", d) for d in (30, 25, 24, 22, 21.4, 6)],
                         ["S", "S", "I", "I", "R", "R"])

    def test_no_intermediate_category_for_ampicilline(self):
        self.assertEqual([classify("AMP", d) for d in (14, 13)], ["S", "R"])

    def test_diameter_is_rounded_to_the_millimetre(self):
        self.assertEqual(classify("SXT", 14.5), "S")    # arrondi à 15 -> S
        self.assertEqual(classify("SXT", 14.4), "R")    # arrondi à 14 -> R

    def test_species_specific_breakpoint_is_found(self):
        self.assertEqual(classify("NIT", 12, "EUCAST", "E.coli"), "S")
        self.assertEqual(breakpoint_for("NIT", "EUCAST", "E.coli")["espece"], "E.coli")

    def test_species_falls_back_to_the_group(self):
        self.assertEqual(classify("CIP", 30, "EUCAST", "K.pneumoniae"), "S")
        self.assertEqual(breakpoint_for("CIP", "EUCAST", "E.coli")["espece"], "Enterobacterales")

    def test_antibiotic_reserved_to_another_species_is_unknown(self):
        with self.assertRaises(UnknownThreshold):
            classify("NIT", 12, "EUCAST", "K.pneumoniae")

    def test_species_outside_the_table_is_never_interpreted(self):
        for species in ("S.aureus", "P.aeruginosa", "inconnue"):
            with self.subTest(espece=species), self.assertRaises(UnknownThreshold):
                classify("CIP", 30, "EUCAST", species)
            self.assertEqual(known_antibiotics("EUCAST", species), [])

    def test_atu_is_reported(self):
        self.assertTrue(in_atu("CIP", 23))        # 22-24 mm : incertitude technique
        self.assertFalse(in_atu("CIP", 26))
        self.assertFalse(in_atu("AMP", 14))       # pas d'ATU pour l'ampicilline

    def test_unknown_antibiotic_message_is_readable(self):
        with self.assertRaises(UnknownThreshold) as cm:
            classify("XXX", 20)
        self.assertIn("Pas de seuil EUCAST pour l'antibiotique « XXX »", str(cm.exception))

    def test_unrenseigned_standard_is_refused_with_a_clear_message(self):
        with self.assertRaises(UnknownThreshold) as cm:
            classify("AMP", 20, "CLSI")
        self.assertIn("n'est pas renseigné", str(cm.exception))

    def test_unknown_standard_raises_keyerror(self):
        with self.assertRaises(KeyError):
            classify("AMP", 20, "FOO")

    def test_private_keys_are_not_standards(self):
        with self.assertRaises(UnknownThreshold):
            classify("AMP", 20, "_source")

    def test_invalid_diameters_rejected(self):
        for bad in (float("nan"), float("inf"), -1, None, "12", True):
            with self.assertRaises(ValueError, msg=repr(bad)):
                classify("AMP", bad)

    def test_test_standard_is_isolated_from_real_ones(self):
        self.assertEqual(classify("ATB-X", 22, "TEST", "FICTIF-TEST"), "S")
        with self.assertRaises(UnknownThreshold):
            classify("ATB-X", 22, "EUCAST")


class KnownAntibioticsTests(SimpleTestCase):
    def test_lists_group_and_species_codes(self):
        codes = known_antibiotics("EUCAST", "E.coli")
        self.assertIn("CIP", codes)      # groupe Enterobacterales
        self.assertIn("NIT", codes)      # propre à E. coli
        self.assertNotIn("NIT", known_antibiotics("EUCAST", "K.pneumoniae"))

    def test_empty_for_unknown_or_unrenseigned_standards(self):
        for standard in ("CLSI", "INCONNU", "_source"):
            self.assertEqual(known_antibiotics(standard), [], standard)
