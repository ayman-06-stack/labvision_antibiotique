"""Détection des colonies. MOCK : à remplacer par YOLO (+ SAM2 si besoin). Voir docs/contrat.md."""
import math

from PIL import Image

from ._mock import rng

SPECIES = ["S. aureus", "B. subtilis", "P. aeruginosa", "E. coli", "C. albicans"]


def detect_colonies(image_path):
    """-> [{"bbox": [x1, y1, x2, y2], "species": str, "confidence": float}]"""
    w, h = Image.open(image_path).size
    r, radius, out = rng(image_path), min(w, h) * 0.4, []
    for _ in range(r.randint(25, 60)):
        a, d, s = r.uniform(0, 2 * math.pi), radius * math.sqrt(r.random()), r.uniform(6, 14)
        x, y = w / 2 + d * math.cos(a), h / 2 + d * math.sin(a)
        out.append({"bbox": [x - s, y - s, x + s, y + s], "species": r.choice(SPECIES),
                    "confidence": round(r.uniform(0.6, 0.99), 2)})
    return out
