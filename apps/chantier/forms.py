

from django import forms


class ChantierTaskMessageForm(forms.Form):
    body = forms.CharField(
        label="Votre message",
        max_length=2000,
        widget=forms.Textarea(
            attrs={
                "rows": 6,
                "autocomplete": "off",
                "placeholder": (
                    "Expliquez simplement ce que vous souhaitez "
                    "signaler au chef de projet."
                ),
            },
        ),
    )

    def clean_body(self):
        body = self.cleaned_data["body"].strip()

        if not body:
            raise forms.ValidationError(
                "Le message ne peut pas être vide."
            )

        return body