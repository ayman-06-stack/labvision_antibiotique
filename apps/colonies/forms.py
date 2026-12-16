from django import forms

from apps.core.quality import ControleQualiteMixin
from apps.core.validators import ImageUploadFormMixin

from .models import ColonyAnalysis


class ColonyForm(ControleQualiteMixin, ImageUploadFormMixin, forms.ModelForm):
    class Meta:
        model = ColonyAnalysis
        fields = ["image"]
