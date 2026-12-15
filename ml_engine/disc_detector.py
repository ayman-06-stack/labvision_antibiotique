"""Détection des disques d'antibiotiques. MOCK : à remplacer par YOLO. Voir docs/contrat.md."""
import math

from PIL import Image

from ._mock import rng

ANTIBIOTICS = ["AMP", "CIP", "GEN", "TET", "CRO", "SXT"]


def detect_discs(image_path):
    """-> [{"antibiotic": str, "bbox": [x1, y1, x2, y2], "confidence": float}]"""
    w, h = Image.open(image_path).size
    r, radius, s, out = rng(image_path, "discs"), min(w, h) * 0.3, min(w, h) * 0.02, []
    for i, name in enumerate(ANTIBIOTICS):
        a = 2 * math.pi * i / len(ANTIBIOTICS)
        x, y = w / 2 + radius * math.cos(a), h / 2 + radius * math.sin(a)
        out.append({"antibiotic": name, "bbox": [x - s, y - s, x + s, y + s],
                    "confidence": round(r.uniform(0.7, 0.99), 2)})
    return out
