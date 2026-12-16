from apps.core.exports import fmt_date, make_export_views
from apps.core.generic import make_views
from ml_engine import disc_detector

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
