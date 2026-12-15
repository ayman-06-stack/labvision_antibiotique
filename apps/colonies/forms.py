from django import forms

from .models import ColonyAnalysis


class ColonyForm(forms.ModelForm):
    class Meta:
        model = ColonyAnalysis
        fields = ["image"]
