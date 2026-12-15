from django import forms

from .models import AntibiogramAnalysis


class AntibiogramForm(forms.ModelForm):
    class Meta:
        model = AntibiogramAnalysis
        fields = ["standard", "image"]
