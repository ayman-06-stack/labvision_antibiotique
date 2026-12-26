"""Mesure des zones d'inhibition d'un antibiogramme avec le modèle disc_best.pt (YOLOv8).

Utilisation :
    from ml_engine.disc_measure import measure_image
    res = measure_image("photo.jpg")
    for d in res["discs"]:
        print(d["disc_id"], d["diameter_mm"], d["zone_found"])

Ligne de commande :
    python -m ml_engine.disc_measure photo.jpg

Dépendance : pip install ultralytics   (les poids sont récupérés avec `dvc pull`).
"""
from pathlib import Path
import json
import sys

import numpy as np

DISC_MM = 6.0      # diamètre standard d'un disque d'antibiotique
PLATE_MM = 90.0    # boîte de Petri (extérieur, approximatif) : échelle de repli uniquement
WEIGHTS = Path(__file__).parent / "weights" / "disc_best.pt"
CLASS_DISC, CLASS_ZONE, CLASS_PLATE = 0, 1, 2

_model = None


def _get_model(weights=None):
    global _model
    if _model is None:
        from ultralytics import YOLO          # import tardif : le module reste importable sans ultralytics
        w = Path(weights or WEIGHTS)
        if not w.exists():
            raise FileNotFoundError(f"Modèle introuvable : {w}. Lance `dvc pull` pour récupérer les poids.")
        _model = YOLO(str(w))
    return _model


def _wh(boxes):
    return np.c_[boxes[:, 2] - boxes[:, 0], boxes[:, 3] - boxes[:, 1]]


def measure_from_arrays(xyxy, cls, conf, conf_thr=0.25):
    """Calibre l'image puis mesure le diamètre de la zone de chaque disque.

    Échelle : médiane du diamètre des disques détectés / 6 mm (repli : boîte de Petri / 90 mm).
    Zone d'un disque : la plus petite zone dont la boîte contient le centre du disque.
    Pas de zone trouvée = diamètre 6 mm (aucune inhibition). Le diamètre n'est jamais inférieur à 6 mm.
    """
    keep = conf >= conf_thr
    xy, cl = xyxy[keep], cls[keep]
    discs, zones, plates = xy[cl == CLASS_DISC], xy[cl == CLASS_ZONE], xy[cl == CLASS_PLATE]
    warnings = []

    s_disc = float(np.median(_wh(discs).mean(1))) / DISC_MM if len(discs) else None
    s_plate = None
    if len(plates):
        big = plates[np.argmax(_wh(plates).prod(1))]
        s_plate = float(_wh(big[None]).mean()) / PLATE_MM
    scale = s_disc or s_plate
    source = "disc" if s_disc else ("plate" if s_plate else None)
    gap = abs(s_disc - s_plate) / s_plate * 100 if (s_disc and s_plate) else None

    if not len(discs): warnings.append("Aucun disque détecté.")
    if scale is None: warnings.append("Échelle impossible à calculer : ni disque ni boîte détectés.")
    if gap is not None and gap > 25: warnings.append(f"Écart d'échelle disque / boîte élevé ({gap:.0f} %) : vérifier l'image.")

    rows = []
    if scale:
        for i, d in enumerate(discs):
            cx, cy = (d[0] + d[2]) / 2, (d[1] + d[3]) / 2
            inside = [z for z in zones if z[0] <= cx <= z[2] and z[1] <= cy <= z[3]]
            if inside:
                z = min(inside, key=lambda z: (z[2] - z[0]) * (z[3] - z[1]))
                diameter, found = max(float(_wh(z[None]).mean()) / scale, DISC_MM), True   # une zone contient le disque : minimum 6 mm
            else:
                diameter, found = DISC_MM, False
            rows.append(dict(disc_id=i, cx=round(float(cx), 1), cy=round(float(cy), 1),
                             zone_found=found, diameter_mm=round(diameter, 1),
                             inhibited=bool(diameter > DISC_MM + 1.0)))   # False = pas d'inhibition mesurable (zone <= 7 mm)
    return dict(scale_px_per_mm=scale, scale_source=source, scale_gap_pct=gap, discs=rows, warnings=warnings)


def measure_image(image_path, conf=0.25, imgsz=960, weights=None, device=None):
    """Détecte disques / zones / boîte dans l'image et renvoie les diamètres en mm."""
    p = Path(image_path)
    if not p.exists():
        raise FileNotFoundError(f"Image introuvable : {p}")
    if p.is_dir() or p.suffix.lower() not in {".jpg", ".jpeg", ".png", ".bmp", ".tif", ".tiff", ".webp"}:
        raise ValueError(f"Donne le chemin d'un fichier image (.jpg, .png...), pas un dossier ou un autre fichier : {p}")
    model = _get_model(weights)
    r = model.predict(str(image_path), conf=conf, imgsz=imgsz, iou=0.5, max_det=300,
                      device=device, verbose=False)[0]
    b = r.boxes
    return measure_from_arrays(b.xyxy.cpu().numpy(), b.cls.cpu().numpy().astype(int), b.conf.cpu().numpy(), conf_thr=conf)


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit("usage : python -m ml_engine.disc_measure <image>")
    print(json.dumps(measure_image(sys.argv[1]), indent=2, ensure_ascii=False))