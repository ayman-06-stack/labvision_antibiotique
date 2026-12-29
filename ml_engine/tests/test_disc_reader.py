from unittest import mock

from django.test import SimpleTestCase

from ml_engine import disc_reader
from ml_engine.classifier import known_antibiotics
from ml_engine.disc_reader import EUCAST_LOAD, decide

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
        self.assertEqual(decide([("TZP", 1, "110", 1)] * 3), {"printed": "TZP 110", "suggestion": ""})

    def test_every_eucast_antibiotic_has_a_load(self):
        self.assertEqual(sorted(EUCAST_LOAD), known_antibiotics("EUCAST"))

    def test_without_ocr_nothing_is_suggested(self):
        with mock.patch.object(disc_reader, "get_engine", return_value=None):
            self.assertEqual(disc_reader.read_codes("absent.jpg", [{"bbox": [0, 0, 1, 1]}]), [NOTHING])
