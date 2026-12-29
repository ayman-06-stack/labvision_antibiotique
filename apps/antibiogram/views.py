from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect
from django.views.decorators.http import require_POST

from apps.core.exports import fmt_date, make_export_views
from apps.core.generic import make_views
from ml_engine import disc_detector
from ml_engine.classifier import NOT_INTERPRETABLE, classify, known_antibiotics

from .forms import AntibiogramForm
from .models import AntibiogramAnalysis
from .services import run_analysis

upload, result, history, delete = make_views(
    "antibiogram", AntibiogramAnalysis, AntibiogramForm, run_analysis, "Antibiogramme")

export_csv, history_csv, export_pdf = make_export_views(
    "antibiogram", AntibiogramAnalysis, "Antibiogramme",
    detail_header=["Référentiel", "Antibiotique", "Diamètre (mm)", "Interprétation", "Confiance"],
    detail_rows=lambda a: [[a.standard, r.antibiotic, r.diameter_mm, r.interpretation, round(r.confidence, 2)]
                           for r in a.results.all()],
    history_header=["ID", "Date", "Référentiel", "Statut", "Disques"],
    history_row=lambda a: [a.pk, fmt_date(a.created_at), a.standard, a.status, a.results.count()],
    meta=lambda a: [("Référentiel", a.standard), ("Disques analysés", a.results.count())],
    mock_check=disc_detector.using_mock)


@login_required
@require_POST
def assign(request, pk):
    """Le vrai modèle trouve les disques mais ne lit pas leur code (DISQUE1, DISQUE2...) : l'utilisateur
    indique l'antibiotique de chaque disque, puis on recalcule S / I / R avec le diamètre déjà mesuré.
    Champ de formulaire disc_<id du résultat> ; une valeur vide laisse le disque tel quel."""
    a = get_object_or_404(AntibiogramAnalysis, pk=pk, user=request.user, status=AntibiogramAnalysis.DONE)
    allowed = set(known_antibiotics(a.standard))
    updates = []
    for r in a.results.all():
        value = request.POST.get(f"disc_{r.pk}", "").strip()
        if not value:
            continue
        if value in NOT_INTERPRETABLE:            # nommé, mais sans seuil applicable
            r.antibiotic, r.interpretation = value, "N"
            updates.append(r)
            continue
        if value not in allowed:
            messages.error(request, f"Antibiotique inconnu pour le référentiel {a.standard} : « {value} ».")
            return redirect(a)
        r.antibiotic, r.interpretation = value, classify(value, r.diameter_mm, a.standard)
        updates.append(r)
    for r in updates:
        r.save(update_fields=["antibiotic", "interpretation"])
    if updates:
        messages.success(request, f"{len(updates)} disque(s) enregistré(s).")
    return redirect(a)


