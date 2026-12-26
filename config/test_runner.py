"""Lanceur de tests LabVision : les tests unitaires utilisent TOUJOURS le MOCK.

Depuis que ml_engine/weights/disc_best.pt est dans le dépôt, le chemin par défaut du modèle de disques
existe : sans cette précaution, les tests « mock » (images de bruit) tournaient avec le vrai modèle et
échouaient (aucun disque détecté), et la valeur de COLONY_MODEL_PATH / DISC_MODEL_PATH dans .env ou dans
le terminal changeait le résultat des tests.

Ici, pendant les tests, les deux chemins pointent vers un fichier absent. Les tests T22
(apps/core/test_e2e_real.py) forcent eux-mêmes les vrais poids de ml_engine/weights/.
"""
import os

from django.test.runner import DiscoverRunner

MODEL_VARS = ("COLONY_MODEL_PATH", "DISC_MODEL_PATH")
ABSENT = "__tests_mock__/modele_absent.pt"


def _reset_models():
    from ml_engine import colony_detector, disc_detector
    colony_detector.reset()
    disc_detector.reset()


class LabVisionTestRunner(DiscoverRunner):
    def setup_test_environment(self, **kwargs):
        super().setup_test_environment(**kwargs)
        self._saved_env = {k: os.environ.get(k) for k in MODEL_VARS}
        for k in MODEL_VARS:
            os.environ[k] = ABSENT
        _reset_models()

    def teardown_test_environment(self, **kwargs):
        for k, v in self._saved_env.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
        _reset_models()
        super().teardown_test_environment(**kwargs)
