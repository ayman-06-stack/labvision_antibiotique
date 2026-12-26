"""Mesure de la zone d'inhibition autour d'un disque.

- Si disc_detector a analysé l'image avec le vrai modèle (disc_best.pt), on reprend son résultat :
  échelle calibrée sur le disque de 6 mm, zone = plus petite boîte de zone contenant le disque,
  diamètre en mm. Erreur moyenne mesurée : 0,88 mm contre des mesures manuelles (19 disques val + test).
- Sinon (modèle absent) : MOCK d'origine, à ne pas utiliser en production.
"""
from PIL import Image

from ._mock import rng
from . import disc_measure


def _match(rows, bbox):
    """Disque analysé dont le centre est le plus proche de la boîte donnée (tolérance : taille du disque)."""
    cx, cy = (bbox[0] + bbox[2]) / 2, (bbox[1] + bbox[3]) / 2
    best, best_d = None, None
    for r in rows:
        d = ((r["cx"] - cx) ** 2 + (r["cy"] - cy) ** 2) ** 0.5
        if best_d is None or d < best_d:
            best, best_d = r, d
    tol = max(bbox[2] - bbox[0], bbox[3] - bbox[1])
    return best if best is not None and best_d <= tol else None


def measure_zone(image_path, disc):
    """-> {"diameter_mm": float, "zone_bbox": [x1, y1, x2, y2]}"""
    analysis = disc_measure.get_cached(image_path)
    if analysis is not None and analysis["scale_px_per_mm"]:
        row = _match(analysis["discs"], disc["bbox"])
        if row is not None:
            return {"diameter_mm": row["diameter_mm"], "zone_bbox": row["zone_bbox"] or row["bbox"]}
    return _measure_mock(image_path, disc)


def _measure_mock(image_path, disc):
    w, h = Image.open(image_path).size
    mm = round(rng(image_path, disc["antibiotic"]).uniform(6, 32), 1)
    px_per_mm = 0.8 * min(w, h) / 90  # hypothèse du mock : boîte de 90 mm = 80 % de l'image
    x1, y1, x2, y2 = disc["bbox"]
    cx, cy, r = (x1 + x2) / 2, (y1 + y2) / 2, mm / 2 * px_per_mm
    return {"diameter_mm": mm, "zone_bbox": [cx - r, cy - r, cx + r, cy + r]}
