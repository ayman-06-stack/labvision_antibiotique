from django.db import models

from apps.core.models import BaseAnalysis


class AntibiogramAnalysis(BaseAnalysis):
    STANDARDS = [("CLSI", "CLSI"), ("EUCAST", "EUCAST")]
    standard = models.CharField("Référentiel", max_length=10, choices=STANDARDS, default="CLSI")

    @property
    def summary(self):
        return "Échec" if self.status == self.ERROR else f"{self.results.count()} disques ({self.standard})"


class DiskResult(models.Model):
    analysis = models.ForeignKey(AntibiogramAnalysis, on_delete=models.CASCADE, related_name="results")
    antibiotic = models.CharField(max_length=40)
    diameter_mm = models.FloatField()
    interpretation = models.CharField(max_length=1)  # S / I / R
    confidence = models.FloatField()
