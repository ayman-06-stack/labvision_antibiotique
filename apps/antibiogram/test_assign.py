"""Association disque -> antibiotique (le vrai modèle nomme les disques DISQUE1, DISQUE2...)."""
from pathlib import Path

from django.contrib.auth.models import User
from PIL import Image

from apps.core.testutils import PASSWORD, MediaTestCase
from ml_engine.classifier import classify, known_antibiotics

from .models import AntibiogramAnalysis, DiskResult


class AssignAntibioticTests(MediaTestCase):
    def make(self, user=None, status="done", standard="EUCAST"):
        Image.new("RGB", (200, 100), "white").save(Path(self._media) / "annotee.jpg")
        a = AntibiogramAnalysis.objects.create(user=user or self.user, image="annotee.jpg", status=status,
                                               standard=standard, annotated_image="annotee.jpg")
        for i, mm in enumerate([25.0, 8.0, 16.0]):
            DiskResult.objects.create(analysis=a, antibiotic=f"DISQUE{i + 1}", diameter_mm=mm,
                                      interpretation="N", confidence=0.9)
        return a

    def url(self, a):
        return f"/antibiogram/{a.pk}/antibiotiques/"

    def discs(self, a):
        return list(a.results.order_by("pk"))

    def test_known_antibiotics_come_from_thresholds(self):
        self.assertIn("AMP", known_antibiotics("EUCAST"))
        self.assertEqual(known_antibiotics("CLSI"), [])        # M100 payant : table vide
        self.assertEqual(known_antibiotics("INCONNU"), [])

    def test_result_page_offers_assignment_form(self):
        a = self.make()
        r = self.client.get(a.get_absolute_url())
        self.assertContains(r, self.url(a))
        self.assertContains(r, f'name="disc_{self.discs(a)[0].pk}"')
        self.assertContains(r, '<option value="CIP">CIP - Ciprofloxacine')

    def test_assignment_computes_sir_with_measured_diameter(self):
        a = self.make()
        d1, d2, d3 = self.discs(a)
        r = self.client.post(self.url(a), {f"disc_{d1.pk}": "CIP", f"disc_{d2.pk}": "AMP"})
        self.assertRedirects(r, a.get_absolute_url(), fetch_redirect_response=False)
        d1, d2, d3 = self.discs(a)
        self.assertEqual((d1.antibiotic, d1.interpretation), ("CIP", classify("CIP", 25.0, "EUCAST")))
        self.assertEqual((d2.antibiotic, d2.interpretation), ("AMP", classify("AMP", 8.0, "EUCAST")))
        self.assertNotEqual(d1.interpretation, "N")
        self.assertEqual((d3.antibiotic, d3.interpretation), ("DISQUE3", "N"))   # champ vide : inchangé
        self.assertEqual([x.diameter_mm for x in (d1, d2, d3)], [25.0, 8.0, 16.0])

    def test_form_disappears_when_all_discs_are_interpreted(self):
        a = self.make()
        self.client.post(self.url(a), {f"disc_{d.pk}": "GEN" for d in self.discs(a)})
        self.assertFalse(a.has_uninterpreted)
        self.assertNotContains(self.client.get(a.get_absolute_url()), self.url(a))

    def test_unknown_antibiotic_is_rejected_and_nothing_changes(self):
        a = self.make()
        d1, d2, _ = self.discs(a)
        r = self.client.post(self.url(a), {f"disc_{d1.pk}": "CIP", f"disc_{d2.pk}": "<script>"}, follow=True)
        self.assertContains(r, "Antibiotique inconnu")
        self.assertEqual([d.antibiotic for d in self.discs(a)], ["DISQUE1", "DISQUE2", "DISQUE3"])

    def test_eucast_standard_is_used(self):
        a = self.make(standard="EUCAST")
        d1 = self.discs(a)[0]
        self.client.post(self.url(a), {f"disc_{d1.pk}": "AMK"})
        self.assertEqual(self.discs(a)[0].interpretation, classify("AMK", 25.0, "EUCAST"))

    def test_assignment_is_refused_when_the_standard_has_no_thresholds(self):
        a = self.make(standard="CLSI")
        d1 = self.discs(a)[0]
        r = self.client.post(self.url(a), {f"disc_{d1.pk}": "CIP"}, follow=True)
        self.assertContains(r, "Antibiotique inconnu")
        self.assertEqual(self.discs(a)[0].antibiotic, "DISQUE1")

    def test_read_code_is_preselected_but_not_interpreted_alone(self):
        a = self.make()
        d1 = self.discs(a)[0]
        DiskResult.objects.filter(pk=d1.pk).update(printed_code="CIP 5", suggestion="CIP")
        self.assertContains(self.client.get(a.get_absolute_url()), '<option value="CIP" selected>')
        self.assertEqual(self.discs(a)[0].interpretation, "N")      # l'utilisateur doit valider

    def test_antibiotic_without_threshold_can_be_named(self):
        a = self.make()
        d1 = self.discs(a)[0]
        self.client.post(self.url(a), {f"disc_{d1.pk}": "TZP"})
        d1 = self.discs(a)[0]
        self.assertEqual((d1.antibiotic, d1.interpretation), ("TZP", "N"))

    def test_get_is_not_allowed(self):
        self.assertEqual(self.client.get(self.url(self.make())).status_code, 405)

    def test_other_users_and_failed_analyses_are_not_found(self):
        other = User.objects.create_user("autre", password=PASSWORD)
        for a in (self.make(user=other), self.make(status="error")):
            self.assertEqual(self.client.post(self.url(a), {}).status_code, 404)

    def test_login_required(self):
        a = self.make()
        self.client.logout()
        self.assertEqual(self.client.post(self.url(a), {}).status_code, 302)
