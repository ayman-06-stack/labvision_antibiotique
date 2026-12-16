from apps.core.exports import fmt_date, make_export_views
from apps.core.generic import make_views
from ml_engine import colony_detector

from .forms import ColonyForm
from .models import ColonyAnalysis
from .services import run_analysis

upload, result, history, delete = make_views(
    "colonies", ColonyAnalysis, ColonyForm, run_analysis, "Comptage de colonies")

export_csv, history_csv, export_pdf = make_export_views(
    "colonies", ColonyAnalysis, "Comptage de colonies",
    detail_header=["Espèce", "Nombre", "Confiance moyenne"],
    detail_rows=lambda a: [[r.species, r.count, round(r.mean_confidence, 2)] for r in a.results.all()],
    history_header=["ID", "Date", "Statut", "Colonies"],
    history_row=lambda a: [a.pk, fmt_date(a.created_at), a.status, "" if a.total is None else a.total],
    meta=lambda a: [("Total", a.summary)],
    mock_check=colony_detector.using_mock)
