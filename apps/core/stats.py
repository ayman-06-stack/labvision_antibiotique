"""Statistiques du tableau de bord (T24) : calculées côté serveur, affichées en barres HTML/CSS."""
from datetime import timedelta

from django.db.models import Count, Sum
from django.db.models.functions import TruncDate
from django.utils import timezone

from apps.antibiogram.models import AntibiogramAnalysis, DiskResult
from apps.colonies.models import ColonyAnalysis, ColonyResult

SIR_LABELS = {"S": "Sensible", "I": "Intermédiaire", "R": "Résistant", "N": "Non interprété"}


def _bars(pairs):
    """[(label, valeur)] -> [{"label", "value", "pct"}] avec pct relatif au maximum."""
    top = max((v for _, v in pairs), default=0)
    return [{"label": label, "value": v, "pct": round(100 * v / top) if top else 0} for label, v in pairs]


def dashboard_stats(user, days=14, species_limit=8):
    # Interprétations S / I / R / N (toujours les 4, même à zéro)
    counts = dict(DiskResult.objects.filter(analysis__user=user)
                  .values_list("interpretation").annotate(n=Count("id")))
    sir = _bars([(k, counts.get(k, 0)) for k in SIR_LABELS])
    for bar in sir:
        bar["name"] = SIR_LABELS[bar["label"]]

    # Colonies par espèce (somme sur toutes les analyses terminées de l'utilisateur)
    species = (ColonyResult.objects.filter(analysis__user=user, analysis__status=ColonyAnalysis.DONE)
               .values("species").annotate(total=Sum("count")).order_by("-total", "species")[:species_limit])
    species = _bars([(row["species"], row["total"]) for row in species])

    # Analyses par jour sur les `days` derniers jours (colonies + antibiogrammes)
    today = timezone.localdate()
    start = today - timedelta(days=days - 1)
    per_day = {}
    for model in (ColonyAnalysis, AntibiogramAnalysis):
        rows = (model.objects.filter(user=user, created_at__date__gte=start)
                .annotate(day=TruncDate("created_at")).values("day").annotate(n=Count("id")))
        for row in rows:
            per_day[row["day"]] = per_day.get(row["day"], 0) + row["n"]
    timeline = _bars([((start + timedelta(days=i)).strftime("%d/%m"),
                       per_day.get(start + timedelta(days=i), 0)) for i in range(days)])

    return {"sir": sir, "species": species, "timeline": timeline,
            "total_disks": sum(counts.values()), "total_colonies": sum(b["value"] for b in species)}
