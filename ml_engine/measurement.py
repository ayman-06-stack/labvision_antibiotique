"""Mesure de la zone d'inhibition autour d'un disque. MOCK : à remplacer (SAM2 / Mask R-CNN / U-Net).
Conversion pixels -> mm : à partir du diamètre connu de la boîte (90 mm) ou du disque (6 mm)."""
from PIL import Image

from ._mock import rng


def measure_zone(image_path, disc):
    """-> {"diameter_mm": float, "zone_bbox": [x1, y1, x2, y2]}"""
    w, h = Image.open(image_path).size
    mm = round(rng(image_path, disc["antibiotic"]).uniform(6, 32), 1)
    px_per_mm = 0.8 * min(w, h) / 90  # hypothèse du mock : boîte de 90 mm = 80 % de l'image
    x1, y1, x2, y2 = disc["bbox"]
    cx, cy, r = (x1 + x2) / 2, (y1 + y2) / 2, mm / 2 * px_per_mm
    return {"diameter_mm": mm, "zone_bbox": [cx - r, cy - r, cx + r, cy + r]}
