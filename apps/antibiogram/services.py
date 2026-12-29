from pathlib import Path

from apps.core.utils import annotate
from ml_engine.classifier import UnknownThreshold, classify
from ml_engine import disc_detector, disc_reader
from ml_engine.disc_detector import detect_discs
from ml_engine.measurement import measure_zone

from .models import AntibiogramAnalysis, DiskResult

NOT_INTERPRETED = "N"  # antibiotique sans seuil dans thresholds.json : on affiche le diamètre sans S/I/R
SIR_COLOR = {"S": "#1a7f4b", "I": "#b7791f", "R": "#b42318", NOT_INTERPRETED: "#6b7280"}


def run_analysis(a):
    try:
        path, rows, items, badges = a.image.path, [], [], []
        discs = detect_discs(path)
        if not discs:
            raise ValueError("Aucun disque d'antibiotique détecté sur l'image.")
        # le MOCK invente des disques : il n'y a rien à lire dessus
        codes = [{}] * len(discs) if disc_detector.using_mock() else disc_reader.read_codes(path, discs)
        for number, disc in enumerate(discs, 1):   # même numéro que la colonne « N° » de la page
            name = disc["antibiotic"]
            try:
                zone = measure_zone(path, disc)
            except Exception as exc:
                raise RuntimeError(f"Mesure impossible pour {name} : {exc}") from exc
            try:
                sir = classify(name, zone["diameter_mm"], a.standard)
            except UnknownThreshold:
                sir = NOT_INTERPRETED
            rows.append(DiskResult(analysis=a, antibiotic=name, diameter_mm=zone["diameter_mm"],
                                   interpretation=sir, confidence=disc["confidence"],
                                   printed_code=codes[number - 1].get("printed", ""),
                                   suggestion=codes[number - 1].get("suggestion", "")))
            items.append((zone["zone_bbox"], SIR_COLOR[sir], ""))
            badges.append((disc["bbox"], SIR_COLOR[sir], f'N°{number} : {zone["diameter_mm"]} mm'))
        DiskResult.objects.bulk_create(rows)
        a.annotated_image.save(f"{Path(path).stem}_annotated.jpg", annotate(path, items, badges), save=False)
        a.status = AntibiogramAnalysis.DONE
    except Exception as exc:  # message affiché à l'utilisateur
        a.status, a.error_message = AntibiogramAnalysis.ERROR, str(exc)
    a.save()
    return a
