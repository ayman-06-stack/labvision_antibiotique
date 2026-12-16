from django import forms

from apps.core.validators import ImageUploadFormMixin

from .models import ColonyAnalysis


class ColonyForm(ImageUploadFormMixin, forms.ModelForm):
    class Meta:
        model = ColonyAnalysis
        fields = ["image"]
