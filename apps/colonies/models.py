from django.db import models

from apps.core.models import BaseAnalysis


class ColonyAnalysis(BaseAnalysis):
    total = models.PositiveIntegerField(null=True, blank=True)

    @property
    def summary(self):
        return "Échec" if self.status == self.ERROR else f"{self.total} colonies"


class ColonyResult(models.Model):
    analysis = models.ForeignKey(ColonyAnalysis, on_delete=models.CASCADE, related_name="results")
    species = models.CharField(max_length=80)
    count = models.PositiveIntegerField()
    mean_confidence = models.FloatField()
