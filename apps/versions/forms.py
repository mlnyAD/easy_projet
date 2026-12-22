from django import forms

from .models import CommercialVersion


class CommercialVersionForm(forms.ModelForm):
    class Meta:
        model = CommercialVersion
        fields = ("version", "released_on", "changes")
        widgets = {
            "version": forms.TextInput(
                attrs={"class": "ep-input", "autocomplete": "off"}
            ),
            "released_on": forms.DateInput(
                attrs={"class": "ep-input", "type": "date"},
                format="%Y-%m-%d",
            ),
            "changes": forms.Textarea(
                attrs={"class": "ep-textarea", "rows": 6}
            ),
        }

    def clean_version(self):
        return self.cleaned_data["version"].strip()
