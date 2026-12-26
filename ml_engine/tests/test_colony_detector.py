import os
import sys
import tempfile
from pathlib import Path
from unittest import mock

from django.test import SimpleTestCase
from PIL import Image

from ml_engine import colony_detector as cd


class FakeTensor(list):
    def tolist(self):
        return list(self)


class FakeBox:
    def __init__(self, xyxy, conf, cls):
        self.xyxy, self.conf, self.cls = [FakeTensor(xyxy)], [conf], [cls]


class FakeResult:
    names = {0: "E. coli", 1: "S. aureus"}
    boxes = [FakeBox([10, 20, 30, 40], 0.9137, 0), FakeBox([50, 60, 70, 80], 0.5, 1)]


class FakeModel:
    def __init__(self):
        self.calls = 0

    def __call__(self, path, verbose=False):
        self.calls += 1
        return [FakeResult()]


class ColonyDetectorTests(SimpleTestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.img = str(Path(self.tmp.name) / "boite.png")
        Image.new("RGB", (400, 400), "white").save(self.img)
        self.model_file = Path(self.tmp.name) / "colony_detector.pt"
        cd.reset()
        self.addCleanup(cd.reset)

    def env(self, path):
        return mock.patch.dict(os.environ, {"COLONY_MODEL_PATH": str(path)})

    def test_missing_model_falls_back_to_mock(self):
        with self.env(self.tmp.name + "/absent.pt"):
            self.assertTrue(cd.using_mock())
            dets = cd.detect_colonies(self.img)
        self.assertGreater(len(dets), 0)
        self.assertEqual(dets, cd._detect_mock(self.img))  # déterministe

    def test_mock_output_respects_contract(self):
        with self.env(self.tmp.name + "/absent.pt"):
            for d in cd.detect_colonies(self.img):
                self.assertEqual(len(d["bbox"]), 4)
                self.assertIsInstance(d["species"], str)
                self.assertTrue(0 <= d["confidence"] <= 1)

    def test_real_model_output_is_converted_to_contract(self):
        self.model_file.write_bytes(b"fake")
        fake = FakeModel()
        with self.env(self.model_file), mock.patch.object(cd, "_load_model", return_value=fake):
            dets = cd.detect_colonies(self.img)
        self.assertEqual(dets, [
            {"bbox": [10.0, 20.0, 30.0, 40.0], "species": "E. coli", "confidence": 0.91},
            {"bbox": [50.0, 60.0, 70.0, 80.0], "species": "S. aureus", "confidence": 0.5}])

    def test_model_is_loaded_only_once(self):
        self.model_file.write_bytes(b"fake")
        fake = FakeModel()
        with self.env(self.model_file), mock.patch.object(cd, "_load_model", return_value=fake) as load:
            cd.detect_colonies(self.img)
            cd.detect_colonies(self.img)
            cd.detect_colonies(self.img)
        self.assertEqual(load.call_count, 1)
        self.assertEqual(fake.calls, 3)

    def test_model_failure_gives_clear_error(self):
        self.model_file.write_bytes(b"fake")
        broken = mock.Mock(side_effect=ValueError("image corrompue"))
        with self.env(self.model_file), mock.patch.object(cd, "_load_model", return_value=broken):
            with self.assertRaisesRegex(RuntimeError, "Échec de la détection.*image corrompue"):
                cd.detect_colonies(self.img)

    def test_model_present_but_ultralytics_missing(self):
        self.model_file.write_bytes(b"fake")
        with self.env(self.model_file), mock.patch.dict(sys.modules, {"ultralytics": None}):
            with self.assertRaisesRegex(RuntimeError, "ultralytics"):
                cd.detect_colonies(self.img)

    def test_failed_loading_is_retried_not_cached(self):
        self.model_file.write_bytes(b"fake")
        with self.env(self.model_file), mock.patch.dict(sys.modules, {"ultralytics": None}):
            with self.assertRaises(RuntimeError):
                cd.get_model()
            with self.assertRaises(RuntimeError):
                cd.get_model()

    def test_relative_path_is_resolved_from_project_root(self):
        with mock.patch.dict(os.environ, {"COLONY_MODEL_PATH": "models/x.pt"}):
            self.assertEqual(cd.model_path(), cd.ROOT / "models" / "x.pt")


class SpeciesNameNormalizationTests(SimpleTestCase):
    """Le vrai modèle écrit "S.aureus" ; l'app (SPECIES, couleurs, rapport) attend "S. aureus"."""

    def test_real_model_names_map_to_species(self):
        model_names = ["S.aureus", "B.subtilis", "P.aeruginosa", "E.coli", "C.albicans"]
        self.assertEqual([cd.normalize_species(n) for n in model_names], cd.SPECIES)

    def test_variants_are_tolerated(self):
        for name in ("S. aureus", " s.AUREUS ", "s_aureus", "S-aureus", "Saureus"):
            with self.subTest(name=name):
                self.assertEqual(cd.normalize_species(name), "S. aureus")

    def test_unknown_name_is_kept(self):
        self.assertEqual(cd.normalize_species("  Klebsiella sp. "), "Klebsiella sp.")

    def test_model_output_uses_normalized_names(self):
        class Result:
            names = {0: "S.aureus", 1: "E.coli"}
            boxes = [FakeBox([1, 2, 3, 4], 0.9, 0), FakeBox([5, 6, 7, 8], 0.8, 1)]

        dets = cd._detect_model(lambda path, verbose=False: [Result()], "x.png")
        self.assertEqual([d["species"] for d in dets], ["S. aureus", "E. coli"])
