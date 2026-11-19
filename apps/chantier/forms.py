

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
                "class": (
                    "block min-h-40 w-full resize-y rounded-lg "
                    "border border-axcio-border-light "
                    "bg-axcio-surface px-4 py-3 "
                    "text-base leading-6 text-axcio-text "
                    "placeholder:text-axcio-text-muted "
                    "focus:border-axcio-light focus:outline-none "
                    "focus:ring-2 focus:ring-axcio-light/20 "
                    "dark:border-axcio-border-dark "
                    "dark:bg-axcio-surface-dark "
                    "dark:text-axcio-text-dark "
                    "dark:placeholder:text-axcio-text-muted-dark"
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