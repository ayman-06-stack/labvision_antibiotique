from io import BytesIO

from django.test import SimpleTestCase
from PIL import Image, ImageDraw, ImageFilter

from .quality import ControleQualiteMixin, controler_qualite


def damier(clair=200, sombre=60):
    image = Image.new("L", (200, 200), sombre)
    dessin = ImageDraw.Draw(image)
    for x in range(0, 200, 10):
        for y in range(0, 200, 10):
            if (x + y) // 10 % 2 == 0:
                dessin.rectangle([x, y, x + 9, y + 9], fill=clair)
    return image


def en_fichier(image):
    fichier = BytesIO()
    image.save(fichier, format="PNG")
    fichier.seek(0)
    return fichier


class ControleQualiteTests(SimpleTestCase):
    def test_image_nette_et_bien_exposee(self):
        resultat = controler_qualite(en_fichier(damier()))
        self.assertTrue(resultat.acceptable)

    def test_image_floue(self):
        floue = damier().filter(ImageFilter.GaussianBlur(8))
        resultat = controler_qualite(en_fichier(floue))
        self.assertIn("Image floue.", resultat.problemes)

    def test_image_trop_sombre(self):
        resultat = controler_qualite(en_fichier(damier(clair=60, sombre=5)))
        self.assertIn("Image trop sombre.", resultat.problemes)

    def test_image_trop_claire(self):
        resultat = controler_qualite(en_fichier(damier(clair=255, sombre=200)))
        self.assertIn("Image trop claire.", resultat.problemes)

    def test_fichier_illisible(self):
        with self.assertRaises(ValueError):
            controler_qualite(BytesIO(b"pas une image"))

    def test_fichier_reste_lisible(self):
        fichier = en_fichier(damier())
        controler_qualite(fichier)
        self.assertEqual(fichier.tell(), 0)


class _Base:
    def __init__(self, image):
        self.cleaned_data = {"image": image}
        self.erreurs = {}

    def clean(self):
        return self.cleaned_data

    def add_error(self, champ, message):
        self.erreurs[champ] = message


class _Formulaire(ControleQualiteMixin, _Base):
    pass


class ControleQualiteMixinTests(SimpleTestCase):
    def test_bonne_image_acceptee(self):
        formulaire = _Formulaire(en_fichier(damier()))
        formulaire.clean()
        self.assertEqual(formulaire.erreurs, {})

    def test_image_floue_refusee(self):
        formulaire = _Formulaire(en_fichier(damier().filter(ImageFilter.GaussianBlur(8))))
        formulaire.clean()
        self.assertIn("Image floue.", formulaire.erreurs["image"])
