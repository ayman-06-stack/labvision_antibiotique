from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import UserCreationForm
from django.db.models import Count
from django.shortcuts import redirect, render

from apps.antibiogram.models import AntibiogramAnalysis, DiskResult
from apps.colonies.models import ColonyAnalysis

from .stats import dashboard_stats


def signup(request):
    form = UserCreationForm(request.POST or None)
    if form.is_valid():
        login(request, form.save())
        return redirect("core:home")
    return render(request, "registration/signup.html", {"form": form})


@login_required
def home(request):
    col = ColonyAnalysis.objects.filter(user=request.user)
    abg = AntibiogramAnalysis.objects.filter(user=request.user)
    sir = dict(DiskResult.objects.filter(analysis__user=request.user)
               .values_list("interpretation").annotate(n=Count("id")))
    return render(request, "core/home.html", {
        "n_col": col.count(), "n_abg": abg.count(), "last_col": col[:5], "last_abg": abg[:5],
        "sir": [(k, sir.get(k, 0)) for k in "SIR"], "stats": dashboard_stats(request.user)})
