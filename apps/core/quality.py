"""T20 : contrôle qualité d'une image (netteté et exposition).

Les seuils sont provisoires : à calibrer avec de vraies images de boîtes de Petri.
"""
from dataclasses import dataclass

from PIL import Image, ImageFilter, ImageStat

TAILLE_ANALYSE = 1000      # plus grand côté, pour comparer des images de tailles différentes
SEUIL_NETTETE = 50.0       # variance du laplacien : en dessous, image floue
LUMINOSITE_MIN = 50.0      # moyenne des gris (0 à 255)
LUMINOSITE_MAX = 210.0

# Décalage de 128 pour conserver les valeurs négatives du laplacien
_LAPLACIEN = ImageFilter.Kernel((3, 3), [0, 1, 0, 1, -4, 1, 0, 1, 0], scale=1, offset=128)


@dataclass(frozen=True)
class Qualite:
    nettete: float
    luminosite: float
    problemes: tuple

    @property
    def acceptable(self):
        return not self.problemes


def controler_qualite(source):
    """Analyse un chemin ou un fichier image. Lève ValueError si l'image est illisible."""
    try:
        if hasattr(source, "seek"):
            source.seek(0)
        with Image.open(source) as image:
            gris = image.convert("L")
    except (OSError, SyntaxError, ImportError, Image.DecompressionBombError) as erreur:  # ImportError : voir validators.py
        raise ValueError("Image illisible.") from erreur
    finally:
        if hasattr(source, "seek"):
            source.seek(0)  # le fichier doit rester lisible pour l'enregistrement

    gris.thumbnail((TAILLE_ANALYSE, TAILLE_ANALYSE))
    if min(gris.size) < 3:
        raise ValueError("Image trop petite.")

    # Les pixels du bord ne sont pas filtrés par PIL : on les retire
    bords = gris.filter(_LAPLACIEN).crop((1, 1, gris.width - 1, gris.height - 1))
    nettete = ImageStat.Stat(bords).var[0]
    luminosite = ImageStat.Stat(gris).mean[0]

    problemes = []
    if luminosite < LUMINOSITE_MIN:
        problemes.append("Image trop sombre.")
    elif luminosite > LUMINOSITE_MAX:
        problemes.append("Image trop claire.")
    if nettete < SEUIL_NETTETE:
        problemes.append("Image floue.")

    return Qualite(nettete, luminosite, tuple(problemes))


class ControleQualiteMixin:
    """À placer en premier dans un formulaire qui a un champ "image"."""

    def clean(self):
        donnees = super().clean()
        image = donnees.get("image")
        if image:
            try:
                problemes = controler_qualite(image).problemes
            except ValueError as erreur:
                problemes = (str(erreur),)
            if problemes:
                self.add_error("image", " ".join(problemes))
        return donnees
