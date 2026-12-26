"""Détection des colonies (T17). Voir docs/contrat.md.

- Si un modèle YOLO existe (COLONY_MODEL_PATH, défaut models/colony_detector.pt), il est utilisé.
- Sinon, on garde le MOCK (résultats factices) et on le signale dans les logs.
Le modèle est chargé UNE SEULE FOIS (variable de module), pas à chaque appel.
"""
import logging
import math
import os
from pathlib import Path

from PIL import Image

from ._mock import rng

log = logging.getLogger(__name__)

SPECIES = ["S. aureus", "B. subtilis", "P. aeruginosa", "E. coli", "C. albicans"]
ROOT = Path(__file__).resolve().parents[1]
DEFAULT_MODEL = "models/colony_detector.pt"



def _key(name):
    """Clé de comparaison : minuscules, sans espaces, points, tirets ni soulignés."""
    return "".join(c for c in str(name).lower() if c.isalnum())


_SPECIES_BY_KEY = {_key(s): s for s in SPECIES}


def normalize_species(name):
    """Nom du modèle -> nom de SPECIES ("S.aureus", "s_aureus", " S. aureus " -> "S. aureus").
    Un nom inconnu est renvoyé tel quel (sans espaces autour)."""
    return _SPECIES_BY_KEY.get(_key(name), str(name).strip())


_model = None      # modèle chargé (None = pas de modèle -> mock)
_loaded = False    # True une fois le chargement tenté


def model_path():
    """Chemin du modèle (COLONY_MODEL_PATH, relatif à la racine du projet si besoin)."""
    p = Path(os.environ.get("COLONY_MODEL_PATH") or DEFAULT_MODEL)
    return p if p.is_absolute() else ROOT / p


def _load_model(path):
    try:
        from ultralytics import YOLO
    except ImportError as exc:
        raise RuntimeError("Le modèle de colonies est présent mais la bibliothèque "
                           "'ultralytics' n'est pas installée (pip install ultralytics).") from exc
    try:
        return YOLO(str(path))
    except Exception as exc:
        raise RuntimeError(f"Impossible de charger le modèle de colonies ({path.name}) : {exc}") from exc


def get_model():
    """Charge le modèle une seule fois. Renvoie None si le fichier n'existe pas (-> mock)."""
    global _model, _loaded
    if not _loaded:
        path = model_path()
        if path.is_file():
            _model = _load_model(path)  # une erreur ici n'est PAS mise en cache : on réessaiera
            log.info("Modèle de colonies chargé : %s", path)
        else:
            _model = None
            log.warning("Modèle de colonies introuvable (%s) : utilisation du MOCK.", path)
        _loaded = True
    return _model


def reset():
    """Oublie le modèle chargé (tests, ou changement de COLONY_MODEL_PATH)."""
    global _model, _loaded
    _model, _loaded = None, False


def using_mock():
    return get_model() is None


def detect_colonies(image_path):
    """-> [{"bbox": [x1, y1, x2, y2], "species": str, "confidence": float}]"""
    model = get_model()
    if model is None:
        return _detect_mock(image_path)
    return _detect_model(model, image_path)


def _detect_model(model, image_path):
    try:
        result = model(str(image_path), verbose=False)[0]
        names = result.names
        return [{"bbox": [float(v) for v in box.xyxy[0].tolist()],
                 "species": normalize_species(names[int(box.cls[0])]),
                 "confidence": round(float(box.conf[0]), 2)}
                for box in result.boxes]
    except Exception as exc:  # message affiché tel quel à l'utilisateur
        raise RuntimeError(f"Échec de la détection des colonies : {exc}") from exc


def _detect_mock(image_path):
    w, h = Image.open(image_path).size
    r, radius, out = rng(image_path), min(w, h) * 0.4, []
    for _ in range(r.randint(25, 60)):
        a, d, s = r.uniform(0, 2 * math.pi), radius * math.sqrt(r.random()), r.uniform(6, 14)
        x, y = w / 2 + d * math.cos(a), h / 2 + d * math.sin(a)
        out.append({"bbox": [x - s, y - s, x + s, y + s], "species": r.choice(SPECIES),
                    "confidence": round(r.uniform(0.6, 0.99), 2)})
    return out
