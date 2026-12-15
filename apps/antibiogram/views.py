from apps.core.generic import make_views

from .forms import AntibiogramForm
from .models import AntibiogramAnalysis
from .services import run_analysis

upload, result, history, delete = make_views(
    "antibiogram", AntibiogramAnalysis, AntibiogramForm, run_analysis, "Antibiogramme")
