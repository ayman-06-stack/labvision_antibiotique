from apps.core.generic import make_views

from .forms import ColonyForm
from .models import ColonyAnalysis
from .services import run_analysis

upload, result, history, delete = make_views(
    "colonies", ColonyAnalysis, ColonyForm, run_analysis, "Comptage de colonies")
