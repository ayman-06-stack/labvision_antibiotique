"""T22 : tests de bout en bout avec de VRAIES images et les VRAIS modèles YOLO.

Flux testé : upload via le client de test Django -> analyse -> statut "done" -> page résultat
-> export CSV / PDF.

- Les modèles utilisés sont ml_engine/weights/colony_best.pt et disc_best.pt (forcés ici, quelle que
  soit la valeur de COLONY_MODEL_PATH / DISC_MODEL_PATH dans .env ou dans le terminal).
- Les tests sont sautés proprement si les poids ou la bibliothèque ultralytics sont absents.
- Les modèles chargés sont oubliés (reset) avant et après, pour ne pas gêner les tests MOCK.

Images :
- Colonies : docs/results/figures/erreurs_colonies/*.jpg (vraies photos de boîtes AGAR).
- Antibiogramme : le dépôt ne contient AUCUNE photo brute d'antibiogramme. On découpe une boîte
  dans la figure docs/results/figures/mesures_exemples.png (photo réelle, mais avec de fines boîtes
  d'annotation dessinées dessus). C'est un test du flux complet, pas une mesure de précision.

Lancer : python manage.py test apps.core.test_e2e_real
"""
import csv
import importlib.util
import io
import os
from collections import Counter
from pathlib import Path
from unittest import mock, skipUnless

from django.core.files.uploadedfile import SimpleUploadedFile
from PIL import Image

from apps.antibiogram.models import AntibiogramAnalysis
from apps.colonies import services
from apps.colonies.models import ColonyAnalysis
from ml_engine import colony_detector, disc_detector, disc_measure

from .testutils import MediaTestCase

ROOT = Path(__file__).resolve().parents[2]
WEIGHTS = ROOT / "ml_engine" / "weights"
COLONY_WEIGHTS = WEIGHTS / "colony_best.pt"
DISC_WEIGHTS = WEIGHTS / "disc_best.pt"
FIGURES = ROOT / "docs" / "results" / "figures"
COLONY_IMAGES = [FIGURES / "erreurs_colonies" / "01_bright_1399.jpg",   # boîte claire, beaucoup de colonies
                 FIGURES / "erreurs_colonies" / "04_vague_11884.jpg"]   # boîte sombre
ABG_FIGURE = FIGURES / "mesures_exemples.png"
ABG_CROPS = {"boite_haut_gauche.jpg": (30, 37, 749, 763),    # 6 disques détectés
             "boite_bas_gauche.jpg": (21, 797, 757, 1524)}   # 6 disques détectés (7 sur la photo)

COLONY_CLASSES = set(colony_detector.SPECIES)   # noms du modèle ("S.aureus"...) ramenés à SPECIES ("S. aureus"...)

HAS_ULTRALYTICS = importlib.util.find_spec("ultralytics") is not None
REASON = "Vrais modèles indisponibles (poids dans ml_engine/weights/ ou ultralytics manquants)."


def upload_file(path, name=None):
    path = Path(path)
    ctype = "image/png" if path.suffix.lower() == ".png" else "image/jpeg"
    return SimpleUploadedFile(name or path.name, path.read_bytes(), ctype)


def crop_upload(name, box):
    buf = io.BytesIO()
    Image.open(ABG_FIGURE).convert("RGB").crop(box).save(buf, "JPEG", quality=95)
    return SimpleUploadedFile(name, buf.getvalue(), "image/jpeg")


def parse_csv(response):
    text = response.content.decode("utf-8").lstrip("\ufeff")
    return list(csv.reader(io.StringIO(text), delimiter=";"))


class RealModelsMixin:
    """Force les vrais modèles pendant chaque test, puis revient à l'état initial."""

    def setUp(self):
        env = mock.patch.dict(os.environ, {"COLONY_MODEL_PATH": str(COLONY_WEIGHTS),
                                           "DISC_MODEL_PATH": str(DISC_WEIGHTS)})
        env.start()
        self.addCleanup(env.stop)
        for module in (colony_detector, disc_detector):
            module.reset()
            self.addCleanup(module.reset)   # exécuté après env.stop : le prochain test MOCK recharge proprement
        disc_measure._cache.clear()
        self.addCleanup(disc_measure._cache.clear)
        super().setUp()


@skipUnless(HAS_ULTRALYTICS and COLONY_WEIGHTS.is_file(), REASON)
class ColonyRealImagesE2E(RealModelsMixin, MediaTestCase):
    def test_real_model_is_used(self):
        self.assertFalse(colony_detector.using_mock())

    def test_full_flow_on_real_plates(self):
        for img in COLONY_IMAGES:
            with self.subTest(image=img.name):
                with mock.patch("apps.colonies.services.annotate", wraps=services.annotate) as spy:
                    r = self.client.post("/colonies/nouvelle/", {"image": upload_file(img)})
                a = ColonyAnalysis.objects.latest("pk")
                self.assertRedirects(r, a.get_absolute_url())
                self.assertEqual(a.status, ColonyAnalysis.DONE, a.error_message)
                self.assertGreater(a.total, 0)

                # Le total de l'app = nombre de boîtes du modèle appelé directement sur la même image
                direct = colony_detector.get_model()(a.image.path, verbose=False)[0]
                self.assertEqual(a.total, len(direct.boxes))

                results = list(a.results.all())
                self.assertEqual(a.total, sum(x.count for x in results))
                for res in results:
                    self.assertIn(res.species, COLONY_CLASSES)
                    self.assertTrue(0 < res.mean_confidence <= 1)

                self.assertTrue(a.annotated_image)
                self.assertTrue(Path(a.annotated_image.path).is_file())
                with Image.open(a.annotated_image.path) as annotated, Image.open(img) as original:
                    self.assertEqual(annotated.size, original.size)
                # chaque espèce a sa couleur sur l'image annotée (plus de boîtes blanches par défaut)
                colors = {color for _, color, _ in spy.call_args.args[1]}
                self.assertNotIn("#ffffff", colors)
                self.assertEqual(len(colors), len({r.species for r in results}))

                page = self.client.get(a.get_absolute_url())
                self.assertContains(page, f"{a.total} colonies")

                rows = parse_csv(self.client.get(f"/colonies/{a.pk}/export.csv"))
                self.assertEqual(rows[0], ["ID analyse", "Date", "Espèce", "Nombre", "Confiance moyenne"])
                self.assertEqual(sum(int(row[3]) for row in rows[1:]), a.total)

                pdf = self.client.get(f"/colonies/{a.pk}/export.pdf")
                self.assertEqual(pdf.status_code, 200)
                self.assertTrue(pdf.content.startswith(b"%PDF"))

        self.assertEqual(ColonyAnalysis.objects.filter(status=ColonyAnalysis.DONE).count(), len(COLONY_IMAGES))
        history = parse_csv(self.client.get("/colonies/export.csv"))
        self.assertEqual(len(history) - 1, len(COLONY_IMAGES))

    def test_bright_plate_is_mostly_s_aureus(self):
        """Repère de non-régression sur 01_bright_1399.jpg (190 colonies, quasi toutes S. aureus avec ces poids)."""
        self.client.post("/colonies/nouvelle/", {"image": upload_file(COLONY_IMAGES[0])})
        a = ColonyAnalysis.objects.get()
        counts = Counter({r.species: r.count for r in a.results.all()})
        self.assertGreater(a.total, 100)
        self.assertEqual(counts.most_common(1)[0][0], "S. aureus")


@skipUnless(HAS_ULTRALYTICS and DISC_WEIGHTS.is_file() and ABG_FIGURE.is_file(), REASON)
class AntibiogramRealImagesE2E(RealModelsMixin, MediaTestCase):
    def test_real_model_is_used(self):
        self.assertFalse(disc_detector.using_mock())

    def test_full_flow_on_real_plates(self):
        for name, box in ABG_CROPS.items():
            with self.subTest(image=name):
                r = self.client.post("/antibiogram/nouvelle/", {"standard": "EUCAST", "image": crop_upload(name, box)})
                a = AntibiogramAnalysis.objects.latest("pk")
                self.assertRedirects(r, a.get_absolute_url())
                self.assertEqual(a.status, AntibiogramAnalysis.DONE, a.error_message)

                discs = list(a.results.order_by("pk"))
                self.assertGreaterEqual(len(discs), 4)
                self.assertEqual([d.antibiotic for d in discs], [f"DISQUE{i + 1}" for i in range(len(discs))])
                for d in discs:
                    # diamètre en mm : au moins le disque (6 mm), au plus la boîte de Petri (90 mm)
                    self.assertGreaterEqual(d.diameter_mm, 6.0)
                    self.assertLess(d.diameter_mm, 90.0)
                    self.assertTrue(0 < d.confidence <= 1)
                    # le modèle ne lit pas le nom de l'antibiotique -> pas de seuil -> « N »
                    self.assertEqual(d.interpretation, "N")
                # au moins une vraie zone d'inhibition mesurée sur ces boîtes
                self.assertTrue(any(d.diameter_mm > 10 for d in discs))
                self.assertTrue(a.has_uninterpreted)

                self.assertTrue(a.annotated_image)
                self.assertTrue(Path(a.annotated_image.path).is_file())

                page = self.client.get(a.get_absolute_url())
                self.assertContains(page, "DISQUE1")
                self.assertContains(page, "N : non interprété")

                rows = parse_csv(self.client.get(f"/antibiogram/{a.pk}/export.csv"))
                self.assertEqual(rows[0][2:], ["Référentiel", "Antibiotique", "Diamètre (mm)", "Interprétation", "Confiance"])
                self.assertEqual(len(rows) - 1, len(discs))

                pdf = self.client.get(f"/antibiogram/{a.pk}/export.pdf")
                self.assertEqual(pdf.status_code, 200)
                self.assertTrue(pdf.content.startswith(b"%PDF"))

    def test_measurement_reuses_cached_model_analysis(self):
        """Les diamètres enregistrés viennent bien de l'analyse du modèle (pas du MOCK de mesure)."""
        name, box = next(iter(ABG_CROPS.items()))
        self.client.post("/antibiogram/nouvelle/", {"standard": "EUCAST", "image": crop_upload(name, box)})
        a = AntibiogramAnalysis.objects.get()
        analysis = disc_measure.get_cached(a.image.path)
        self.assertIsNotNone(analysis)
        self.assertEqual(analysis["scale_source"], "disc")
        self.assertEqual(sorted(d.diameter_mm for d in a.results.all()),
                         sorted(row["diameter_mm"] for row in analysis["discs"]))

    def test_assigning_antibiotics_gives_sir_on_real_results(self):
        """Après l'analyse réelle, l'utilisateur associe chaque disque à un antibiotique -> S / I / R."""
        from ml_engine.classifier import classify, known_antibiotics

        name, box = next(iter(ABG_CROPS.items()))
        self.client.post("/antibiogram/nouvelle/", {"standard": "EUCAST", "image": crop_upload(name, box)})
        a = AntibiogramAnalysis.objects.get()
        discs = list(a.results.order_by("pk"))
        codes = known_antibiotics("EUCAST")
        data = {f"disc_{d.pk}": codes[i % len(codes)] for i, d in enumerate(discs)}
        self.client.post(f"/antibiogram/{a.pk}/antibiotiques/", data)
        for i, d in enumerate(a.results.order_by("pk")):
            self.assertEqual(d.antibiotic, codes[i % len(codes)])
            self.assertIn(d.interpretation, {"S", "I", "R"})
            self.assertEqual(d.interpretation, classify(d.antibiotic, d.diameter_mm, "EUCAST"))
        self.assertFalse(a.has_uninterpreted)
        rows = parse_csv(self.client.get(f"/antibiogram/{a.pk}/export.csv"))
        self.assertTrue(all(row[5] in {"S", "I", "R"} for row in rows[1:]))


@skipUnless(HAS_ULTRALYTICS and COLONY_WEIGHTS.is_file(), REASON)
class InvalidUploadAfterRealModelE2E(RealModelsMixin, MediaTestCase):
    def test_non_image_is_rejected_cleanly_once_ultralytics_is_loaded(self):
        """ultralytics remplace PIL.Image.open : un faux fichier image doit rester une erreur de formulaire."""
        self.client.post("/colonies/nouvelle/", {"image": upload_file(COLONY_IMAGES[1])})   # charge le modèle
        r = self.client.post("/colonies/nouvelle/",
                             {"image": SimpleUploadedFile("faux.jpg", b"pas une image", "image/jpeg")})
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, "image valide")
        self.assertEqual(ColonyAnalysis.objects.count(), 1)
