

from django import forms
from django.core.validators import validate_email
import re

from apps.projects.models import Project
from apps.core.models import ClientEnvironment
from apps.users.models import User


FIELD_CLASSES = (
    "block w-full rounded-lg border "
    "border-axcio-border-light bg-axcio-surface "
    "px-4 py-3 text-base text-axcio-text "
    "focus:border-axcio-light focus:outline-none "
    "focus:ring-2 focus:ring-axcio-light/20 "
    "dark:border-axcio-border-dark "
    "dark:bg-axcio-surface-dark "
    "dark:text-axcio-text-dark"
)


class ChantierMessageForm(forms.Form):
    """
    Corps commun aux nouveaux messages et aux réponses.
    """

    body = forms.CharField(
        label="Votre message",
        max_length=2000,
        widget=forms.Textarea(
            attrs={
                "rows": 6,
                "autocomplete": "off",
                "placeholder": (
                    "Écrivez votre message."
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


class ChantierNewMessageForm(ChantierMessageForm):
    """
    Formulaire de création d'une nouvelle conversation.
    """

    project = forms.ModelChoiceField(
        label="Projet concerné",
        required=False,
        empty_label="Aucun projet associé",
        queryset=Project.objects.none(),
        widget=forms.Select(
            attrs={
                "class": FIELD_CLASSES,
            },
        ),
    )

    recipients = forms.ModelMultipleChoiceField(
        label="Destinataires",
        queryset=User.objects.none(),
        required=False,
        widget=forms.CheckboxSelectMultiple,
        error_messages={
            "required": (
                "Sélectionnez au moins un destinataire."
            ),
        },
    )

    environment = forms.ModelChoiceField(
        label="Environnement client", queryset=ClientEnvironment.objects.none(),
        required=False, empty_label="Choisissez un environnement client",
        widget=forms.Select(attrs={"class": FIELD_CLASSES}),
    )

    external_emails = forms.CharField(
        label="Destinataires externes par e-mail",
        required=False,
        max_length=2540,
        widget=forms.Textarea(attrs={"rows": 3, "class": FIELD_CLASSES, "placeholder": "Une adresse par ligne ou séparée par une virgule"}),
    )

    confirm_external_files = forms.BooleanField(
        label="Je confirme la transmission des pièces jointes aux destinataires externes.",
        required=False,
    )

    def clean_external_emails(self):
        value = self.cleaned_data["external_emails"]
        addresses = list(dict.fromkeys(part.strip().lower() for part in re.split(r"[,;\n]+", value) if part.strip()))
        if len(addresses) > 10:
            raise forms.ValidationError("Dix adresses e-mail maximum sont autorisées.")
        for address in addresses:
            validate_email(address)
        return addresses

    def clean(self):
        cleaned = super().clean()
        if not cleaned.get("recipients") and not cleaned.get("external_emails"):
            raise forms.ValidationError("Sélectionnez un destinataire interne ou indiquez une adresse e-mail externe.")
        return cleaned

    subject = forms.CharField(
        label="Objet",
        required=False,
        max_length=200,
        widget=forms.TextInput(
            attrs={
                "autocomplete": "off",
                "placeholder": "Objet facultatif",
                "class": FIELD_CLASSES,
            },
        ),
    )

    def __init__(
        self,
        *args,
        projects,
        recipients,
        environments=None,
        **kwargs,
    ):
        super().__init__(
            *args,
            **kwargs,
        )

        self.fields["project"].queryset = projects
        self.fields["recipients"].queryset = recipients
        if environments is not None:
            self.fields["environment"].queryset = environments


class ChantierTaskMessageForm(ChantierMessageForm):
    """
    Formulaire conservé pour le message depuis une tâche.
    """

    pass
