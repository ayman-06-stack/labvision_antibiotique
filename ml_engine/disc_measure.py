"""Mesure des zones d'inhibition d'un antibiogramme avec le modèle disc_best.pt (YOLOv8).

Le modèle détecte 3 classes : disc (0), zone (1), plate (2). Il ne sait PAS quel antibiotique
correspond à quel disque.

Utilisation seule :
    from ml_engine.disc_measure import measure_image
    res = measure_image("photo.jpg")

Utilisation dans l'application (modèle déjà chargé par disc_detector) :
    res = analyze_with_model(model, "photo.jpg")     # résultat mis en cache
    res = get_cached("photo.jpg")                    # relu plus tard par measurement.py

Ligne de commande :
    python -m ml_engine.disc_measure photo.jpg

Dépendance : pip install ultralytics   (les poids sont récupérés avec `dvc pull` ou via Git).
"""
from collections import OrderedDict
from pathlib import Path
import json
import sys

import numpy as np

DISC_MM = 6.0      # diamètre standard d'un disque d'antibiotique
PLATE_MM = 90.0    # boîte de Petri (extérieur, approximatif) : échelle de repli uniquement
WEIGHTS = Path(__file__).parent / "weights" / "disc_best.pt"
CLASS_DISC, CLASS_ZONE, CLASS_PLATE = 0, 1, 2
IMAGE_SUFFIXES = {".jpg", ".jpeg", ".png", ".bmp", ".tif", ".tiff", ".webp"}

_model = None
_cache = OrderedDict()     # (chemin, date de modification) -> résultat ; 16 images au plus
_CACHE_MAX = 16


def _get_model(weights=None):
    global _model
    if _model is None:
        from ultralytics import YOLO          # import tardif : le module reste importable sans ultralytics
        w = Path(weights or WEIGHTS)
        if not w.exists():
            raise FileNotFoundError(f"Modèle introuvable : {w}. Récupère les poids (git pull / dvc pull).")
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
    xy, cl, cf = xyxy[keep], cls[keep], conf[keep]
    discs, dconf = xy[cl == CLASS_DISC], cf[cl == CLASS_DISC]
    zones, plates = xy[cl == CLASS_ZONE], xy[cl == CLASS_PLATE]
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
            zone_box = None
            if inside:
                z = min(inside, key=lambda z: (z[2] - z[0]) * (z[3] - z[1]))
                diameter, found = max(float(_wh(z[None]).mean()) / scale, DISC_MM), True   # une zone contient le disque : minimum 6 mm
                zone_box = [float(v) for v in z]
            else:
                diameter, found = DISC_MM, False
            rows.append(dict(disc_id=i, cx=round(float(cx), 1), cy=round(float(cy), 1),
                             bbox=[float(v) for v in d], confidence=round(float(dconf[i]), 2),
                             zone_found=found, zone_bbox=zone_box, diameter_mm=round(diameter, 1),
                             inhibited=bool(diameter > DISC_MM + 1.0)))   # False = pas d'inhibition mesurable (zone <= 7 mm)
    return dict(scale_px_per_mm=scale, scale_source=source, scale_gap_pct=gap, discs=rows, warnings=warnings)


def _key(image_path):
    p = Path(image_path)
    return (str(p.resolve()), p.stat().st_mtime_ns)


def _check_image(image_path):
    p = Path(image_path)
    if not p.exists():
        raise FileNotFoundError(f"Image introuvable : {p}")
    if p.is_dir() or p.suffix.lower() not in IMAGE_SUFFIXES:
        raise ValueError(f"Donne le chemin d'un fichier image (.jpg, .png...), pas un dossier ou un autre fichier : {p}")
    return p


def analyze_with_model(model, image_path, conf=0.25, imgsz=960, device=None):
    """Analyse une image avec un modèle YOLO déjà chargé. Le résultat est mis en cache."""
    p = _check_image(image_path)
    key = _key(p)
    if key in _cache:
        _cache.move_to_end(key)
        return _cache[key]
    r = model.predict(str(p), conf=conf, imgsz=imgsz, iou=0.5, max_det=300, device=device, verbose=False)[0]
    b = r.boxes
    res = measure_from_arrays(b.xyxy.cpu().numpy(), b.cls.cpu().numpy().astype(int), b.conf.cpu().numpy(), conf_thr=conf)
    _cache[key] = res
    while len(_cache) > _CACHE_MAX:
        _cache.popitem(last=False)
    return res


def get_cached(image_path):
    """Résultat déjà calculé pour cette image, ou None."""
    try:
        return _cache.get(_key(image_path))
    except OSError:
        return None


def measure_image(image_path, conf=0.25, imgsz=960, weights=None, device=None):
    """Détecte disques / zones / boîte dans l'image et renvoie les diamètres en mm."""
    return analyze_with_model(_get_model(weights), image_path, conf, imgsz, device)


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit("usage : python -m ml_engine.disc_measure <image>")
    print(json.dumps(measure_image(sys.argv[1]), indent=2, ensure_ascii=False))
