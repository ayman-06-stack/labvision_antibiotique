"""Exports CSV et PDF des analyses (T24). Fabrique les vues pour une application d'analyse."""
import csv
import io
from pathlib import Path

from django.contrib.auth.decorators import login_required
from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone

_FORMULA_START = ("=", "+", "-", "@", "\t", "\r")


def safe_cell(value):
    """Neutralise l'injection de formules (Excel) dans les textes venant du modèle ou de l'utilisateur."""
    if isinstance(value, str) and value.startswith(_FORMULA_START):
        return "'" + value
    return value


def fmt_date(dt):
    return timezone.localtime(dt).strftime("%Y-%m-%d %H:%M")


def csv_response(filename, header, rows):
    resp = HttpResponse(content_type="text/csv; charset=utf-8")
    resp["Content-Disposition"] = f'attachment; filename="{filename}"'
    resp.write("\ufeff")  # BOM : Excel reconnaît l'UTF-8
    writer = csv.writer(resp, delimiter=";")  # « ; » : séparateur d'Excel en français
    writer.writerow(header)
    for row in rows:
        writer.writerow([safe_cell(c) for c in row])
    return resp


def build_pdf(a, title, header, rows, meta, mock):
    """Rapport PDF d'une analyse. Lève ImportError si reportlab n'est pas installé."""
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.lib.units import cm
    from reportlab.platypus import Image, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
    from xml.sax.saxutils import escape
    from PIL import Image as PILImage

    styles = getSampleStyleSheet()
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=2 * cm, rightMargin=2 * cm, topMargin=2 * cm,
                            bottomMargin=2 * cm, title=f"{title} #{a.pk}", author="LabVision")
    story = [Paragraph(escape(f"{title} - analyse n° {a.pk}"), styles["Title"]),
             Paragraph(escape(f"Date : {fmt_date(a.created_at)} - Utilisateur : {a.user.get_username()}"), styles["Normal"])]
    for label, value in meta:
        story.append(Paragraph(escape(f"{label} : {value}"), styles["Normal"]))
    if mock:
        story.append(Spacer(1, 6))
        story.append(Paragraph("<b>Attention :</b> résultats produits par le moteur de démonstration (mock), "
                               "sans valeur clinique.", styles["Normal"]))
    story.append(Spacer(1, 10))

    if a.status == a.ERROR:
        story.append(Paragraph(escape(f"L'analyse a échoué : {a.error_message}"), styles["Normal"]))
    else:
        if a.annotated_image:
            path = Path(a.annotated_image.path)
            if path.is_file():
                with PILImage.open(path) as im:
                    w, h = im.size
                width = min(12 * cm, 16 * cm)
                story += [Image(str(path), width=width, height=width * h / w), Spacer(1, 10)]
        data = [[Paragraph(f"<b>{escape(str(c))}</b>", styles["Normal"]) for c in header]]
        data += [[Paragraph(escape(str(c)), styles["Normal"]) for c in row] for row in rows]
        table = Table(data, repeatRows=1)
        table.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.4, colors.grey),
                                   ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e6f1ef")),
                                   ("VALIGN", (0, 0), (-1, -1), "TOP")]))
        story.append(table)
    doc.build(story)
    return buf.getvalue()


def make_export_views(app, model, title, detail_header, detail_rows, history_header, history_row,
                      meta=lambda a: [], mock_check=lambda: False):
    """Renvoie (export_csv, history_csv, export_pdf), toutes réservées au propriétaire des analyses."""

    @login_required
    def export_csv(request, pk):
        a = get_object_or_404(model, pk=pk, user=request.user)
        rows = [[a.pk, fmt_date(a.created_at), *r] for r in detail_rows(a)]
        return csv_response(f"{app}_{a.pk}.csv", ["ID analyse", "Date", *detail_header], rows)

    @login_required
    def history_csv(request):
        rows = [history_row(a) for a in model.objects.filter(user=request.user)]
        return csv_response(f"{app}_historique.csv", history_header, rows)

    @login_required
    def export_pdf(request, pk):
        a = get_object_or_404(model, pk=pk, user=request.user)
        try:
            mock = mock_check()
        except Exception:  # modèle illisible : on n'empêche pas l'export
            mock = False
        try:
            pdf = build_pdf(a, title, detail_header, detail_rows(a), meta(a), mock)
        except ImportError:
            return HttpResponse("L'export PDF nécessite la bibliothèque reportlab (pip install reportlab).",
                                status=501, content_type="text/plain; charset=utf-8")
        resp = HttpResponse(pdf, content_type="application/pdf")
        resp["Content-Disposition"] = f'attachment; filename="{app}_{a.pk}.pdf"'
        return resp

    return export_csv, history_csv, export_pdf
