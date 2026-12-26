import os
import sys
import tempfile
from pathlib import Path
from unittest import mock

from django.test import SimpleTestCase
from PIL import Image

import numpy as np

from ml_engine import disc_detector as cd
from ml_engine import disc_measure


class FakeArray:
    """Imite un tenseur torch : .cpu().numpy()."""

    def __init__(self, values):
        self.values = np.array(values, dtype=float)

    def cpu(self):
        return self

    def numpy(self):
        return self.values


class FakeBoxes:
    # 2 disques (classe 0), 1 zone (classe 1) autour du premier disque, 1 boîte (classe 2)
    xyxy = FakeArray([[10, 20, 30, 40], [50, 60, 70, 80], [0, 10, 40, 50], [0, 0, 400, 400]])
    cls = FakeArray([0, 0, 1, 2])
    conf = FakeArray([0.9137, 0.5, 0.8, 0.95])


class FakeResult:
    boxes = FakeBoxes()


class FakeModel:
    """Le vrai modèle est appelé par disc_measure.analyze_with_model via model.predict(...)."""

    def __init__(self):
        self.calls = 0

    def predict(self, path, **kwargs):
        self.calls += 1
        return [FakeResult()]


class DiscDetectorTests(SimpleTestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.img = str(Path(self.tmp.name) / "boite.png")
        Image.new("RGB", (400, 400), "white").save(self.img)
        self.model_file = Path(self.tmp.name) / "disc_detector.pt"
        cd.reset()
        self.addCleanup(cd.reset)
        disc_measure._cache.clear()
        self.addCleanup(disc_measure._cache.clear)

    def env(self, path):
        return mock.patch.dict(os.environ, {"DISC_MODEL_PATH": str(path)})

    def test_missing_model_falls_back_to_mock(self):
        with self.env(self.tmp.name + "/absent.pt"):
            self.assertTrue(cd.using_mock())
            dets = cd.detect_discs(self.img)
        self.assertGreater(len(dets), 0)
        self.assertEqual(dets, cd._detect_mock(self.img))  # déterministe

    def test_mock_output_respects_contract(self):
        with self.env(self.tmp.name + "/absent.pt"):
            for d in cd.detect_discs(self.img):
                self.assertEqual(len(d["bbox"]), 4)
                self.assertIn(d["antibiotic"], cd.ANTIBIOTICS)
                self.assertTrue(0 <= d["confidence"] <= 1)

    def test_real_model_output_is_converted_to_contract(self):
        self.model_file.write_bytes(b"fake")
        fake = FakeModel()
        with self.env(self.model_file), mock.patch.object(cd, "_load_model", return_value=fake):
            dets = cd.detect_discs(self.img)
        # Le modèle ne lit pas l'antibiotique : les disques sont nommés DISQUE1, DISQUE2...
        self.assertEqual(dets, [
            {"antibiotic": "DISQUE1", "bbox": [10.0, 20.0, 30.0, 40.0], "confidence": 0.91},
            {"antibiotic": "DISQUE2", "bbox": [50.0, 60.0, 70.0, 80.0], "confidence": 0.5}])

    def test_model_is_loaded_only_once(self):
        self.model_file.write_bytes(b"fake")
        fake = FakeModel()
        with self.env(self.model_file), mock.patch.object(cd, "_load_model", return_value=fake) as load:
            cd.detect_discs(self.img)
            cd.detect_discs(self.img)
            cd.detect_discs(self.img)
        self.assertEqual(load.call_count, 1)
        # même image (même date de modification) : l'analyse est mise en cache par disc_measure
        self.assertEqual(fake.calls, 1)
        disc_measure._cache.clear()
        with self.env(self.model_file), mock.patch.object(cd, "_load_model", return_value=fake) as load:
            cd.detect_discs(self.img)
        self.assertEqual((load.call_count, fake.calls), (0, 2))   # modèle gardé, nouvelle prédiction

    def test_model_failure_gives_clear_error(self):
        self.model_file.write_bytes(b"fake")
        broken = mock.Mock()
        broken.predict.side_effect = ValueError("image corrompue")
        with self.env(self.model_file), mock.patch.object(cd, "_load_model", return_value=broken):
            with self.assertRaisesRegex(RuntimeError, "Échec de la détection.*image corrompue"):
                cd.detect_discs(self.img)

    def test_model_present_but_ultralytics_missing(self):
        self.model_file.write_bytes(b"fake")
        with self.env(self.model_file), mock.patch.dict(sys.modules, {"ultralytics": None}):
            with self.assertRaisesRegex(RuntimeError, "ultralytics"):
                cd.detect_discs(self.img)

    def test_failed_loading_is_retried_not_cached(self):
        self.model_file.write_bytes(b"fake")
        with self.env(self.model_file), mock.patch.dict(sys.modules, {"ultralytics": None}):
            with self.assertRaises(RuntimeError):
                cd.get_model()
            with self.assertRaises(RuntimeError):
                cd.get_model()

    def test_relative_path_is_resolved_from_project_root(self):
        with mock.patch.dict(os.environ, {"DISC_MODEL_PATH": "models/x.pt"}):
            self.assertEqual(cd.model_path(), cd.ROOT / "models" / "x.pt")
