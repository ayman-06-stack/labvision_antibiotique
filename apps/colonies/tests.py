from unittest import mock

from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile

from apps.core.testutils import PASSWORD, MediaTestCase, fake_image
from ml_engine.colony_detector import detect_colonies

from .models import ColonyAnalysis, ColonyResult


class ColonyServiceTests(MediaTestCase):
    def post(self, **kw):
        return self.client.post("/colonies/nouvelle/", {"image": fake_image(), **kw})

    def test_upload_creates_done_analysis_with_consistent_counts(self):
        r = self.post()
        a = ColonyAnalysis.objects.get()
        self.assertRedirects(r, a.get_absolute_url())
        self.assertEqual(a.status, ColonyAnalysis.DONE)
        self.assertTrue(a.annotated_image)
        self.assertEqual(a.user, self.user)
        # le total = somme des comptes par espèce
        self.assertEqual(a.total, sum(x.count for x in a.results.all()))
        self.assertGreater(a.total, 0)

    def test_mean_confidence_in_range(self):
        self.post()
        for res in ColonyResult.objects.all():
            self.assertTrue(0 < res.mean_confidence <= 1)

    def test_result_page_shows_summary(self):
        self.post()
        a = ColonyAnalysis.objects.get()
        r = self.client.get(a.get_absolute_url())
        self.assertContains(r, f"{a.total} colonies")

    def test_engine_error_is_stored_and_displayed(self):
        with mock.patch("apps.colonies.services.detect_colonies", side_effect=RuntimeError("Image illisible")):
            self.post()
        a = ColonyAnalysis.objects.get()
        self.assertEqual((a.status, a.error_message), (ColonyAnalysis.ERROR, "Image illisible"))
        self.assertEqual(a.summary, "Échec")
        self.assertContains(self.client.get(a.get_absolute_url()), "Image illisible")

    def test_no_colony_detected_gives_zero_total(self):
        with mock.patch("apps.colonies.services.detect_colonies", return_value=[]):
            self.post()
        a = ColonyAnalysis.objects.get()
        self.assertEqual((a.status, a.total, a.results.count()), (ColonyAnalysis.DONE, 0, 0))

    def test_unknown_species_does_not_crash(self):
        det = [{"bbox": [10, 10, 30, 30], "species": "Espèce inconnue", "confidence": 0.9}]
        with mock.patch("apps.colonies.services.detect_colonies", return_value=det):
            self.post()
        a = ColonyAnalysis.objects.get()
        self.assertEqual((a.status, a.total), (ColonyAnalysis.DONE, 1))

    def test_missing_or_invalid_file_is_rejected(self):
        self.assertEqual(self.client.post("/colonies/nouvelle/", {}).status_code, 200)
        r = self.client.post("/colonies/nouvelle/", {"image": SimpleUploadedFile("x.png", b"pas une image")})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(ColonyAnalysis.objects.count(), 0)

    def test_history_lists_only_own_analyses(self):
        self.post()
        other = User.objects.create_user("autre", password=PASSWORD)
        ColonyAnalysis.objects.create(user=other, image="x.png", status=ColonyAnalysis.DONE, total=1)
        r = self.client.get("/colonies/")
        self.assertEqual(len(r.context["analyses"]), 1)

    def test_delete_requires_post(self):
        self.post()
        a = ColonyAnalysis.objects.get()
        self.assertEqual(self.client.get(a.get_delete_url()).status_code, 405)
        self.assertEqual(ColonyAnalysis.objects.count(), 1)

    def test_pages_require_login(self):
        self.client.logout()
        for url in ("/colonies/", "/colonies/nouvelle/"):
            self.assertEqual(self.client.get(url).status_code, 302)


class ColonyDetectorContractTests(MediaTestCase):
    """Contrat docs/contrat.md : format de retour de detect_colonies."""

    def test_format_and_determinism(self):
        img = fake_image()
        path = self._media + "/c.png"
        open(path, "wb").write(img.read())
        dets = detect_colonies(path)
        self.assertEqual(dets, detect_colonies(path))
        for d in dets:
            self.assertEqual(len(d["bbox"]), 4)
            self.assertIsInstance(d["species"], str)
            self.assertTrue(0 <= d["confidence"] <= 1)
