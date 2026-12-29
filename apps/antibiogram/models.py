from django.db import models

from apps.core.models import BaseAnalysis


class AntibiogramAnalysis(BaseAnalysis):
    STANDARDS = [("EUCAST", "EUCAST v16.1 (Enterobacterales)"), ("CLSI", "CLSI (seuils non renseignés)")]
    standard = models.CharField("Référentiel", max_length=10, choices=STANDARDS, default="EUCAST")

    @property
    def summary(self):
        return "Échec" if self.status == self.ERROR else f"{self.results.count()} disques ({self.standard})"

    @property
    def antibiotic_choices(self):
        """Antibiotiques ayant un seuil dans le référentiel de l'analyse (pour l'association des disques)."""
        from ml_engine.classifier import known_antibiotics
        return known_antibiotics(self.standard)

    @property
    def has_uninterpreted(self):
        """Vrai si au moins un disque n'a pas de seuil (interprétation « N »)."""
        return self.results.filter(interpretation="N").exists()


class DiskResult(models.Model):
    analysis = models.ForeignKey(AntibiogramAnalysis, on_delete=models.CASCADE, related_name="results")
    antibiotic = models.CharField(max_length=40)
    diameter_mm = models.FloatField()
    interpretation = models.CharField(max_length=1)  # S / I / R
    confidence = models.FloatField()
