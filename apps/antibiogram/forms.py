from django import forms

from apps.core.quality import ControleQualiteMixin
from apps.core.validators import ImageUploadFormMixin

from .models import AntibiogramAnalysis


class AntibiogramForm(ControleQualiteMixin, ImageUploadFormMixin, forms.ModelForm):
    class Meta:
        model = AntibiogramAnalysis
        fields = ["standard", "image"]
