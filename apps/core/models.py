from django.conf import settings
from django.db import models
from django.urls import reverse


class BaseAnalysis(models.Model):
    """Champs communs aux analyses (colonies, antibiogramme)."""
    PENDING, DONE, ERROR = "pending", "done", "error"

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
                             related_name="%(app_label)s_analyses")
    image = models.ImageField("Image de la boîte de Petri", upload_to="uploads/%Y/%m/")
    annotated_image = models.ImageField(upload_to="annotated/%Y/%m/", blank=True)
    status = models.CharField(max_length=10, default=PENDING)
    error_message = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        abstract = True
        ordering = ["-created_at"]

    def get_absolute_url(self):
        return reverse(f"{self._meta.app_label}:result", args=[self.pk])

    def get_delete_url(self):
        return reverse(f"{self._meta.app_label}:delete", args=[self.pk])
