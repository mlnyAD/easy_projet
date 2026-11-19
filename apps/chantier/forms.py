

from django import forms

from apps.projects.models import Project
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
        widget=forms.CheckboxSelectMultiple,
        error_messages={
            "required": (
                "Sélectionnez au moins un destinataire."
            ),
        },
    )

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
        **kwargs,
    ):
        super().__init__(
            *args,
            **kwargs,
        )

        self.fields["project"].queryset = projects
        self.fields["recipients"].queryset = recipients


class ChantierTaskMessageForm(ChantierMessageForm):
    """
    Formulaire conservé pour le message depuis une tâche.
    """

    pass