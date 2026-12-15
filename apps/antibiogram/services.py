from pathlib import Path

from apps.core.utils import annotate
from ml_engine.classifier import classify
from ml_engine.disc_detector import detect_discs
from ml_engine.measurement import measure_zone

from .models import AntibiogramAnalysis, DiskResult

SIR_COLOR = {"S": "#1a7f4b", "I": "#b7791f", "R": "#b42318"}


def run_analysis(a):
    try:
        path, rows, items = a.image.path, [], []
        for disc in detect_discs(path):
            zone = measure_zone(path, disc)
            sir = classify(disc["antibiotic"], zone["diameter_mm"], a.standard)
            rows.append(DiskResult(analysis=a, antibiotic=disc["antibiotic"], diameter_mm=zone["diameter_mm"],
                                   interpretation=sir, confidence=disc["confidence"]))
            items.append((zone["zone_bbox"], SIR_COLOR[sir], f'{disc["antibiotic"]} {zone["diameter_mm"]} mm'))
        DiskResult.objects.bulk_create(rows)
        a.annotated_image.save(f"{Path(path).stem}_annotated.jpg", annotate(path, items), save=False)
        a.status = AntibiogramAnalysis.DONE
    except Exception as exc:  # message affiché à l'utilisateur
        a.status, a.error_message = AntibiogramAnalysis.ERROR, str(exc)
    a.save()
    return a
