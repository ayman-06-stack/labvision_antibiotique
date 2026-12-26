from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import UserCreationForm
from django.db.models import Count
from django.shortcuts import redirect, render

from apps.antibiogram.models import AntibiogramAnalysis, DiskResult
from apps.colonies.models import ColonyAnalysis

from .stats import dashboard_stats

from datetime import timedelta

from django.contrib.admin.views.decorators import staff_member_required
from django.contrib.auth import get_user_model
from django.db.models import Sum
from django.db.models.functions import TruncDate
from django.utils import timezone

from apps.colonies.models import ColonyResult
from django.contrib.auth import authenticate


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


def admin_login(request):
    if request.user.is_authenticated and request.user.is_staff:
        return redirect("core:admin_dashboard")
    error = ""
    if request.method == "POST":
        ident = request.POST.get("email", "").strip()
        code = request.POST.get("code", "")
        User = get_user_model()
        found = None
        if ident:
            found = (User.objects.filter(email__iexact=ident).first()
                     or User.objects.filter(username__iexact=ident).first())
        user = authenticate(request, username=found.get_username(), password=code) if found else None
        if user is not None and user.is_staff:
            login(request, user)
            return redirect("core:admin_dashboard")
        error = "Email ou code incorrect, ou acc\u00e8s non autoris\u00e9."
    return render(request, "core/admin_login.html", {"error": error})


@staff_member_required(login_url="core:admin_login")
def admin_dashboard(request):
    days = 14
    start = timezone.localdate() - timedelta(days=days - 1)
    per_day = {}
    for model in (ColonyAnalysis, AntibiogramAnalysis):
        rows = (model.objects.filter(created_at__date__gte=start)
                .annotate(d=TruncDate("created_at")).values("d").annotate(n=Count("id")))
        for r in rows:
            per_day[r["d"]] = per_day.get(r["d"], 0) + r["n"]
    chart = [{"day": start + timedelta(days=i), "n": per_day.get(start + timedelta(days=i), 0)}
             for i in range(days)]
    top = max(c["n"] for c in chart) or 1
    for c in chart:
        c["h"] = round(c["n"] * 110 / top)

    User = get_user_model()
    users = User.objects.annotate(
        n_col=Count("colonies_analyses", distinct=True),
        n_abg=Count("antibiogram_analyses", distinct=True)).order_by("username")

    species = list(ColonyResult.objects.values("species").annotate(total=Sum("count")).order_by("-total"))
    top_sp = max([s["total"] for s in species] or [1])
    for s in species:
        s["pct"] = round(s["total"] * 100 / top_sp)

    sir = dict(DiskResult.objects.values_list("interpretation").annotate(n=Count("id")))
    sir_total = sum(sir.values()) or 1
    sir_rows = [{"key": k, "label": label, "n": sir.get(k, 0),
                 "pct": round(sir.get(k, 0) * 100 / sir_total)}
                for k, label in (("S", "Sensible"), ("I", "Interm\u00e9diaire"),
                                 ("R", "R\u00e9sistant"), ("N", "Non interpr\u00e9t\u00e9"))]

    latest = [("Colonies", a) for a in ColonyAnalysis.objects.select_related("user")[:10]]
    latest += [("Antibiogramme", a) for a in AntibiogramAnalysis.objects.select_related("user")[:10]]
    latest = sorted(latest, key=lambda t: t[1].created_at, reverse=True)[:10]

    errors = (ColonyAnalysis.objects.filter(status="error").count()
              + AntibiogramAnalysis.objects.filter(status="error").count())

    return render(request, "core/admin_dashboard.html", {
        "chart": chart, "users": users, "species": species, "sir_rows": sir_rows,
        "latest": latest, "errors": errors, "n_users": users.count(),
        "n_col": ColonyAnalysis.objects.count(), "n_abg": AntibiogramAnalysis.objects.count()})
