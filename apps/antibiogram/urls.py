from django.urls import path

from . import views

app_name = "antibiogram"
urlpatterns = [
    path("", views.history, name="history"),
    path("nouvelle/", views.upload, name="upload"),
    path("<int:pk>/", views.result, name="result"),
    path("<int:pk>/supprimer/", views.delete, name="delete"),
]
