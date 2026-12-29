from unittest import mock

from apps.core.testutils import MediaTestCase, fake_image
from ml_engine.disc_detector import ANTIBIOTICS, detect_discs
from ml_engine.measurement import measure_zone

from . import services
from .models import AntibiogramAnalysis


class AntibiogramServiceTests(MediaTestCase):
    def post(self, standard="EUCAST", **kw):
        return self.client.post("/antibiogram/nouvelle/", {"standard": standard, "image": fake_image(), **kw})

    def test_upload_creates_one_result_per_disc(self):
        r = self.post()
        a = AntibiogramAnalysis.objects.get()
        self.assertRedirects(r, a.get_absolute_url())
        self.assertEqual(a.status, AntibiogramAnalysis.DONE)
        self.assertEqual(a.results.count(), len(ANTIBIOTICS))
        self.assertTrue(a.annotated_image)

    def test_interpretation_is_S_I_or_R_and_diameter_positive(self):
        self.post()
        for res in AntibiogramAnalysis.objects.get().results.all():
            self.assertIn(res.interpretation, {"S", "I", "R"})
            self.assertGreater(res.diameter_mm, 0)

    def test_badges_use_the_same_numbers_as_the_table(self):
        with mock.patch("apps.antibiogram.services.annotate", wraps=services.annotate) as spy:
            self.post()
        results = AntibiogramAnalysis.objects.get().results.order_by("pk")
        self.assertEqual([b[2] for b in spy.call_args.args[2]],
                         [f"N°{i} : {r.diameter_mm} mm" for i, r in enumerate(results, 1)])

    def test_both_standards_accepted(self):
        for std in ("CLSI", "EUCAST"):
            self.post(std)
        self.assertEqual(sorted(AntibiogramAnalysis.objects.values_list("standard", flat=True)), ["CLSI", "EUCAST"])

    def test_clsi_is_not_interpreted_yet(self):
        """CLSI M100 est payant : la table est vide, l'analyse aboutit mais sans S/I/R."""
        self.post("CLSI")
        a = AntibiogramAnalysis.objects.get()
        self.assertEqual(a.status, AntibiogramAnalysis.DONE)
        self.assertTrue(a.has_uninterpreted)
        self.assertEqual({r.interpretation for r in a.results.all()}, {"N"})

    def test_invalid_standard_is_rejected(self):
        r = self.post("FOO")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(AntibiogramAnalysis.objects.count(), 0)

    def test_result_page_shows_badges(self):
        self.post()
        a = AntibiogramAnalysis.objects.get()
        r = self.client.get(a.get_absolute_url())
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, "AMP")

    def test_no_disc_found_message_is_displayed(self):
        with mock.patch("apps.antibiogram.services.detect_discs", side_effect=ValueError("Aucun disque détecté")):
            self.post()
        a = AntibiogramAnalysis.objects.get()
        self.assertEqual((a.status, a.error_message), (AntibiogramAnalysis.ERROR, "Aucun disque détecté"))
        self.assertContains(self.client.get(a.get_absolute_url()), "Aucun disque détecté")

    def test_unknown_antibiotic_is_not_interpreted_but_analysis_continues(self):
        discs = [{"antibiotic": "XXX", "bbox": [10, 10, 20, 20], "confidence": 0.9},
                 {"antibiotic": "AMP", "bbox": [50, 50, 60, 60], "confidence": 0.9}]
        with mock.patch("apps.antibiogram.services.detect_discs", return_value=discs):
            r = self.post()
        self.assertEqual(r.status_code, 302)
        a = AntibiogramAnalysis.objects.get()
        self.assertEqual(a.status, AntibiogramAnalysis.DONE)
        self.assertEqual(a.results.get(antibiotic="XXX").interpretation, "N")
        self.assertIn(a.results.get(antibiotic="AMP").interpretation, {"S", "I", "R"})
        self.assertTrue(a.has_uninterpreted)
        self.assertContains(self.client.get(a.get_absolute_url()), "non interprété")

    def test_normal_analysis_has_no_uninterpreted_note(self):
        self.post()
        a = AntibiogramAnalysis.objects.get()
        self.assertFalse(a.has_uninterpreted)
        self.assertNotContains(self.client.get(a.get_absolute_url()), "non interprété")

    def test_no_disc_detected_is_an_error_with_clear_message(self):
        with mock.patch("apps.antibiogram.services.detect_discs", return_value=[]):
            self.post()
        a = AntibiogramAnalysis.objects.get()
        self.assertEqual(a.status, AntibiogramAnalysis.ERROR)
        self.assertIn("Aucun disque", a.error_message)

    def test_measure_failure_names_the_antibiotic(self):
        with mock.patch("apps.antibiogram.services.measure_zone", side_effect=ValueError("étalon introuvable")):
            self.post()
        a = AntibiogramAnalysis.objects.get()
        self.assertEqual(a.status, AntibiogramAnalysis.ERROR)
        self.assertIn("Mesure impossible pour AMP", a.error_message)
        self.assertIn("étalon introuvable", a.error_message)

    def test_invalid_diameter_is_an_error(self):
        zone = {"diameter_mm": float("nan"), "zone_bbox": [0, 0, 1, 1]}
        with mock.patch("apps.antibiogram.services.measure_zone", return_value=zone):
            self.post()
        self.assertEqual(AntibiogramAnalysis.objects.get().status, AntibiogramAnalysis.ERROR)

    def test_delete_removes_results_too(self):
        self.post()
        a = AntibiogramAnalysis.objects.get()
        self.client.post(a.get_delete_url())
        self.assertEqual(AntibiogramAnalysis.objects.count(), 0)

    def test_pages_require_login(self):
        self.client.logout()
        for url in ("/antibiogram/", "/antibiogram/nouvelle/"):
            self.assertEqual(self.client.get(url).status_code, 302)


class EngineContractTests(MediaTestCase):
    """Contrat docs/contrat.md : disc_detector et measurement."""

    def setUp(self):
        super().setUp()
        self.path = self._media + "/a.png"
        open(self.path, "wb").write(fake_image().read())

    def test_detect_discs_format(self):
        for d in detect_discs(self.path):
            self.assertIn(d["antibiotic"], ANTIBIOTICS)
            self.assertEqual(len(d["bbox"]), 4)
            self.assertTrue(0 <= d["confidence"] <= 1)

    def test_measure_zone_format(self):
        disc = detect_discs(self.path)[0]
        z = measure_zone(self.path, disc)
        self.assertGreater(z["diameter_mm"], 0)
        self.assertEqual(len(z["zone_bbox"]), 4)
