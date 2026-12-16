from django import forms

from apps.core.validators import ImageUploadFormMixin

from .models import AntibiogramAnalysis


class AntibiogramForm(ImageUploadFormMixin, forms.ModelForm):
    class Meta:
        model = AntibiogramAnalysis
        fields = ["standard", "image"]
