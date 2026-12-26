from django.urls import path

from . import views

app_name = "antibiogram"
urlpatterns = [
    path("", views.history, name="history"),
    path("nouvelle/", views.upload, name="upload"),
    path("export.csv", views.history_csv, name="history_csv"),
    path("<int:pk>/", views.result, name="result"),
    path("<int:pk>/supprimer/", views.delete, name="delete"),
    path("<int:pk>/antibiotiques/", views.assign, name="assign"),
    path("<int:pk>/export.csv", views.export_csv, name="export_csv"),
    path("<int:pk>/export.pdf", views.export_pdf, name="export_pdf"),
]
