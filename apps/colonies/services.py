from collections import defaultdict
from pathlib import Path

from apps.core.utils import annotate
from ml_engine.colony_detector import SPECIES, detect_colonies

from .models import ColonyAnalysis, ColonyResult

PALETTE = ["#e4572e", "#17bebb", "#ffc914", "#76b041", "#7b6cf6"]


def run_analysis(a):
    try:
        path = a.image.path
        dets = detect_colonies(path)
        groups = defaultdict(list)
        for d in dets:
            groups[d["species"]].append(d["confidence"])
        ColonyResult.objects.bulk_create(
            ColonyResult(analysis=a, species=s, count=len(c), mean_confidence=sum(c) / len(c))
            for s, c in groups.items())
        a.total = len(dets)
        items = [(d["bbox"], PALETTE[SPECIES.index(d["species"]) % 5] if d["species"] in SPECIES else "#ffffff", "")
                 for d in dets]
        a.annotated_image.save(f"{Path(path).stem}_annotated.jpg", annotate(path, items), save=False)
        a.status = ColonyAnalysis.DONE
    except Exception as exc:  # message affiché à l'utilisateur
        a.status, a.error_message = ColonyAnalysis.ERROR, str(exc)
    a.save()
    return a
