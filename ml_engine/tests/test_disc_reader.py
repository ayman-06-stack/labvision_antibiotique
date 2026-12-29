from unittest import mock

from django.test import SimpleTestCase

from ml_engine import disc_reader
from ml_engine.classifier import NOT_INTERPRETABLE, known_antibiotics
from ml_engine.disc_reader import EUCAST_LOAD, NAME_ONLY, decide

NOTHING = {"printed": "", "suggestion": ""}


class DecideTests(SimpleTestCase):
    def test_repeated_reading_is_suggested(self):
        self.assertEqual(decide([("AK", 0.99, "30", 0.99)] * 3 + [("AK", 0.9, "107", 0.8)]),
                         {"printed": "AK 30", "suggestion": "AMK"})

    def test_partly_hidden_code_is_not_guessed(self):
        self.assertEqual(decide([("PM", 0.95, "0", 0.95)] * 5), NOTHING)

    def test_single_or_weak_readings_are_refused(self):
        self.assertEqual(decide([("CIP", 1.0, "5", 1.0)]), NOTHING)
        self.assertEqual(decide([("CIP", 0.5, "5", 0.5)] * 3), NOTHING)

    def test_ambiguous_readings_are_refused(self):
        self.assertEqual(decide([("CTX", 1, "5", 1)] * 3 + [("CRO", 1, "30", 1)] * 3), NOTHING)

    def test_wrong_disc_load_is_read_but_not_suggested(self):
        self.assertEqual(decide([("CTX", 1, "30", 1)] * 3), {"printed": "CTX 30", "suggestion": ""})

    def test_antibiotic_without_threshold_is_named(self):
        self.assertEqual(decide([("TE", 1, "30", 1)] * 3), {"printed": "TE 30", "suggestion": "TET"})
        self.assertLessEqual(NAME_ONLY, set(NOT_INTERPRETABLE))

    def test_single_letter_needs_more_evidence(self):
        self.assertEqual(decide([("E", 1, "15", 1)] * 2), NOTHING)
        self.assertEqual(decide([("E", 1, "15", 1)] * 4), {"printed": "E 15", "suggestion": "ERY"})

    def test_frequent_misreadings_are_corrected_only_with_the_right_load(self):
        self.assertEqual(decide([("1PM", 1, "10", 1)] * 3), {"printed": "IPM 10", "suggestion": "IPM"})
        self.assertEqual(decide([("CAL", 1, "10", 1)] * 3), {"printed": "CAZ 10", "suggestion": "CAZ"})
        self.assertEqual(decide([("CAL", 1, "30", 1)] * 3), {"printed": "CAZ 30", "suggestion": ""})

    def test_impossible_load_is_ignored(self):
        self.assertEqual(decide([("S", 1, "25", 1)] * 5), NOTHING)
        self.assertEqual(decide([("AK", 1, "20", 1)] * 3 + [("AK", 1, "30", 1)] * 2), {"printed": "AK 30", "suggestion": "AMK"})

    def test_unknown_code_is_shown_but_not_suggested(self):
        self.assertEqual(decide([("XYZ", 1, "30", 1)] * 4), {"printed": "XYZ 30", "suggestion": ""})

    def test_every_eucast_antibiotic_has_a_load(self):
        self.assertEqual(sorted(EUCAST_LOAD), known_antibiotics("EUCAST"))

    def test_without_ocr_nothing_is_suggested(self):
        with mock.patch.object(disc_reader, "get_engine", return_value=None):
            self.assertEqual(disc_reader.read_codes("absent.jpg", [{"bbox": [0, 0, 1, 1]}]), [NOTHING])
