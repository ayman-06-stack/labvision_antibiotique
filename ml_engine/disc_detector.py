"""Détection des disques d'antibiotiques (T18). Voir docs/contrat.md.

- Si un modèle YOLO existe (DISC_MODEL_PATH, défaut ml_engine/weights/disc_best.pt), il est utilisé.
- Sinon, on garde le MOCK (résultats factices) et on le signale dans les logs.
Le modèle est chargé UNE SEULE FOIS (variable de module), pas à chaque appel.

IMPORTANT : le vrai modèle (disc_best.pt) détecte 3 classes : disc, zone, plate. Il NE SAIT PAS
quel antibiotique est quel disque. Les disques détectés sont donc nommés DISQUE1, DISQUE2...
(l'utilisateur devra associer chaque disque à un antibiotique, ou une lecture des codes sera ajoutée).
L'analyse complète (échelle, zones, diamètres) est faite ici une seule fois et mise en cache pour
measurement.measure_zone.
"""
import logging
import math
import os
from pathlib import Path

from PIL import Image

from ._mock import rng
from . import disc_measure

log = logging.getLogger(__name__)

ANTIBIOTICS = ["AMP", "CIP", "GEN", "AMK", "CRO", "SXT"]   # codes présents dans thresholds.json (MOCK uniquement)
ROOT = Path(__file__).resolve().parents[1]
DEFAULT_MODEL = "ml_engine/weights/disc_best.pt"

_model = None
_loaded = False


def model_path():
    """Chemin du modèle (DISC_MODEL_PATH, relatif à la racine du projet si besoin)."""
    p = Path(os.environ.get("DISC_MODEL_PATH") or DEFAULT_MODEL)
    return p if p.is_absolute() else ROOT / p


def _load_model(path):
    try:
        from ultralytics import YOLO
    except ImportError as exc:
        raise RuntimeError("Le modèle de disques est présent mais la bibliothèque "
                           "'ultralytics' n'est pas installée (pip install ultralytics).") from exc
    try:
        return YOLO(str(path))
    except Exception as exc:
        raise RuntimeError(f"Impossible de charger le modèle de disques ({path.name}) : {exc}") from exc


def get_model():
    """Charge le modèle une seule fois. Renvoie None si le fichier n'existe pas (-> mock)."""
    global _model, _loaded
    if not _loaded:
        path = model_path()
        if path.is_file():
            _model = _load_model(path)  # une erreur ici n'est PAS mise en cache : on réessaiera
            log.info("Modèle de disques chargé : %s", path)
        else:
            _model = None
            log.warning("Modèle de disques introuvable (%s) : utilisation du MOCK.", path)
        _loaded = True
    return _model


def reset():
    """Oublie le modèle chargé (tests, ou changement de DISC_MODEL_PATH)."""
    global _model, _loaded
    _model, _loaded = None, False


def using_mock():
    return get_model() is None


def detect_discs(image_path):
    """-> [{"antibiotic": str, "bbox": [x1, y1, x2, y2], "confidence": float}]"""
    model = get_model()
    if model is None:
        return _detect_mock(image_path)
    return _detect_model(model, image_path)


def _detect_model(model, image_path):
    try:
        analysis = disc_measure.analyze_with_model(model, image_path)   # mis en cache pour measurement.py
        return [{"antibiotic": f"DISQUE{i + 1}", "bbox": d["bbox"], "confidence": d["confidence"]}
                for i, d in enumerate(analysis["discs"])]
    except Exception as exc:  # message affiché tel quel à l'utilisateur
        raise RuntimeError(f"Échec de la détection des disques : {exc}") from exc


def _detect_mock(image_path):
    w, h = Image.open(image_path).size
    r, radius, s, out = rng(image_path, "discs"), min(w, h) * 0.3, min(w, h) * 0.02, []
    for i, name in enumerate(ANTIBIOTICS):
        a = 2 * math.pi * i / len(ANTIBIOTICS)
        x, y = w / 2 + radius * math.cos(a), h / 2 + radius * math.sin(a)
        out.append({"antibiotic": name, "bbox": [x - s, y - s, x + s, y + s],
                    "confidence": round(r.uniform(0.7, 0.99), 2)})
    return out
