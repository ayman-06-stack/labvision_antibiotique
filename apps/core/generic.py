"""Vues communes (upload / résultat / historique / suppression) pour les deux types d'analyse."""
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_POST


def make_views(app, model, form_cls, run, title):
    def ctx(**kw):
        return {"title": title, "upload_url": reverse(f"{app}:upload"),
                "history_url": reverse(f"{app}:history"),
                "export_url": reverse(f"{app}:history_csv"), **kw}

    @login_required
    def upload(request):
        form = form_cls(request.POST or None, request.FILES or None)
        if form.is_valid():
            a = form.save(commit=False)
            a.user = request.user
            a.save()
            return redirect(run(a))
        return render(request, f"{app}/upload.html", ctx(form=form))

    @login_required
    def result(request, pk):
        a = get_object_or_404(model, pk=pk, user=request.user)
        return render(request, f"{app}/result.html", ctx(a=a))

    @login_required
    def history(request):
        return render(request, f"{app}/history.html", ctx(analyses=model.objects.filter(user=request.user)))

    @login_required
    @require_POST
    def delete(request, pk):
        get_object_or_404(model, pk=pk, user=request.user).delete()
        messages.success(request, "Analyse supprimée.")
        return redirect(f"{app}:history")

    return upload, result, history, delete
