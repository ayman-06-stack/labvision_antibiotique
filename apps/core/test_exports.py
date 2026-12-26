import csv
import io
import sys
from datetime import timedelta
from pathlib import Path
from unittest import mock

from django.contrib.auth.models import User
from django.utils import timezone
from PIL import Image

from apps.antibiogram.models import AntibiogramAnalysis, DiskResult
from apps.colonies.models import ColonyAnalysis, ColonyResult

from .exports import safe_cell
from .stats import dashboard_stats
from .testutils import PASSWORD, MediaTestCase


def parse_csv(response):
    text = response.content.decode("utf-8")
    assert text.startswith("\ufeff")
    return list(csv.reader(io.StringIO(text[1:]), delimiter=";"))


class DataMixin:
    def annotated(self):
        """Nom d'une image annotée réellement présente dans MEDIA_ROOT (une analyse terminée en a toujours une)."""
        Image.new("RGB", (200, 100), "white").save(Path(self._media) / "annotee.jpg")
        return "annotee.jpg"

    def make_colony(self, user=None, **kw):
        a = ColonyAnalysis.objects.create(user=user or self.user, image="x.png", status="done", total=7,
                                          annotated_image=self.annotated(), **kw)
        ColonyResult.objects.create(analysis=a, species="E. coli", count=4, mean_confidence=0.912)
        ColonyResult.objects.create(analysis=a, species="=cmd|' /C calc'!A0", count=3, mean_confidence=0.8)
        return a

    def make_abg(self, user=None):
        a = AntibiogramAnalysis.objects.create(user=user or self.user, image="x.png", status="done", standard="EUCAST",
                                               annotated_image=self.annotated())
        for name, mm, sir in [("AMP", 12.5, "R"), ("CIP", 26.0, "S"), ("XXX", 18.0, "N")]:
            DiskResult.objects.create(analysis=a, antibiotic=name, diameter_mm=mm, interpretation=sir, confidence=0.9)
        return a


class CsvExportTests(DataMixin, MediaTestCase):
    def test_colony_detail_csv(self):
        a = self.make_colony()
        r = self.client.get(f"/colonies/{a.pk}/export.csv")
        self.assertEqual(r.status_code, 200)
        self.assertIn("text/csv", r["Content-Type"])
        self.assertIn(f"colonies_{a.pk}.csv", r["Content-Disposition"])
        rows = parse_csv(r)
        self.assertEqual(rows[0], ["ID analyse", "Date", "Espèce", "Nombre", "Confiance moyenne"])
        self.assertEqual(rows[1][2:], ["E. coli", "4", "0.91"])
        self.assertEqual(len(rows), 3)

    def test_formula_injection_is_neutralised(self):
        self.assertEqual(safe_cell("=1+1"), "'=1+1")
        self.assertEqual(safe_cell("@SUM(A1)"), "'@SUM(A1)")
        self.assertEqual(safe_cell("E. coli"), "E. coli")
        self.assertEqual(safe_cell(-3.5), -3.5)
        a = self.make_colony()
        rows = parse_csv(self.client.get(f"/colonies/{a.pk}/export.csv"))
        self.assertTrue(rows[2][2].startswith("'="))

    def test_antibiogram_detail_csv_keeps_not_interpreted(self):
        a = self.make_abg()
        rows = parse_csv(self.client.get(f"/antibiogram/{a.pk}/export.csv"))
        self.assertEqual(rows[0][2:], ["Référentiel", "Antibiotique", "Diamètre (mm)", "Interprétation", "Confiance"])
        self.assertEqual([r[5] for r in rows[1:]], ["R", "S", "N"])
        self.assertEqual(rows[1][2], "EUCAST")

    def test_history_csv_only_own_analyses(self):
        self.make_colony()
        other = User.objects.create_user("autre", password=PASSWORD)
        self.make_colony(user=other)
        rows = parse_csv(self.client.get("/colonies/export.csv"))
        self.assertEqual(len(rows), 2)  # en-tête + 1 analyse
        self.assertEqual(rows[0], ["ID", "Date", "Statut", "Colonies"])

    def test_other_user_gets_404(self):
        other = User.objects.create_user("autre", password=PASSWORD)
        a = self.make_colony(user=other)
        self.assertEqual(self.client.get(f"/colonies/{a.pk}/export.csv").status_code, 404)
        self.assertEqual(self.client.get(f"/colonies/{a.pk}/export.pdf").status_code, 404)

    def test_exports_require_login(self):
        a = self.make_colony()
        self.client.logout()
        for url in (f"/colonies/{a.pk}/export.csv", f"/colonies/{a.pk}/export.pdf", "/antibiogram/export.csv"):
            self.assertEqual(self.client.get(url).status_code, 302, url)

    def test_result_page_links_to_exports(self):
        a = self.make_colony()
        r = self.client.get(a.get_absolute_url())
        self.assertContains(r, f"/colonies/{a.pk}/export.csv")
        self.assertContains(r, f"/colonies/{a.pk}/export.pdf")


class PdfExportTests(DataMixin, MediaTestCase):
    def test_pdf_is_generated(self):
        a = self.make_abg()
        r = self.client.get(f"/antibiogram/{a.pk}/export.pdf")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r["Content-Type"], "application/pdf")
        self.assertTrue(r.content.startswith(b"%PDF"))

    def test_pdf_with_annotated_image(self):
        a = self.make_colony()
        r = self.client.get(f"/colonies/{a.pk}/export.pdf")
        self.assertTrue(r.content.startswith(b"%PDF"))

    def test_pdf_of_failed_analysis_does_not_crash(self):
        a = ColonyAnalysis.objects.create(user=self.user, image="x.png", status="error", error_message="Image floue.")
        self.assertEqual(self.client.get(f"/colonies/{a.pk}/export.pdf").status_code, 200)

    def test_missing_reportlab_gives_clear_message(self):
        a = self.make_colony()
        # cacher reportlab ET ses sous-modules déjà importés (sinon un PDF généré avant ce test le rend inopérant)
        hidden = {name: None for name in list(sys.modules) if name == "reportlab" or name.startswith("reportlab.")}
        with mock.patch.dict(sys.modules, {"reportlab": None, **hidden}):
            r = self.client.get(f"/colonies/{a.pk}/export.pdf")
        self.assertEqual(r.status_code, 501)
        self.assertIn("reportlab", r.content.decode())

    def test_export_links_hidden_for_failed_analysis(self):
        a = ColonyAnalysis.objects.create(user=self.user, image="x.png", status="error", error_message="x")
        self.assertNotContains(self.client.get(a.get_absolute_url()), "export.pdf")


class DashboardTests(DataMixin, MediaTestCase):
    def test_stats_values(self):
        self.make_colony()
        self.make_abg()
        s = dashboard_stats(self.user)
        self.assertEqual({b["label"]: b["value"] for b in s["sir"]}, {"S": 1, "I": 0, "R": 1, "N": 1})
        self.assertEqual(s["total_disks"], 3)
        self.assertEqual(s["species"][0]["label"], "E. coli")
        self.assertEqual(s["species"][0]["pct"], 100)
        self.assertEqual(len(s["timeline"]), 14)
        self.assertEqual(s["timeline"][-1]["value"], 2)  # 2 analyses aujourd'hui

    def test_stats_are_per_user(self):
        other = User.objects.create_user("autre", password=PASSWORD)
        self.make_colony(user=other)
        s = dashboard_stats(self.user)
        self.assertEqual((s["total_disks"], s["species"]), (0, []))
        self.assertTrue(all(b["value"] == 0 and b["pct"] == 0 for b in s["timeline"]))

    def test_old_analyses_outside_window_not_counted(self):
        a = self.make_colony()
        ColonyAnalysis.objects.filter(pk=a.pk).update(created_at=timezone.now() - timedelta(days=40))
        self.assertEqual(sum(b["value"] for b in dashboard_stats(self.user)["timeline"]), 0)

    def test_home_renders_charts_with_and_without_data(self):
        r = self.client.get("/")
        self.assertContains(r, "Aucun disque analysé")
        self.assertContains(r, "Aucune colonie comptée")
        self.make_colony()
        self.make_abg()
        r = self.client.get("/")
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, "Interprétations des antibiogrammes")
        self.assertContains(r, "Non interprété")
        self.assertContains(r, "/antibiogram/export.csv")
