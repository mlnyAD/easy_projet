

from __future__ import annotations

from django import forms
from django.contrib.auth.forms import (
    AuthenticationForm,
    PasswordResetForm,
    SetPasswordForm,
)
from django.contrib.auth.password_validation import (
    password_validators_help_text_html,
    validate_password,
)
from django.core.exceptions import ValidationError

from apps.catalogs.models import CatalogValue
from apps.companies.models import Company
from apps.users.services.access import UserAccessService
from common.constants.user import (
    USER_EMAIL_LENGTH,
    USER_FIRST_NAME_LENGTH,
    USER_LAST_NAME_LENGTH,
    USER_MOBILE_LENGTH,
    USER_PHONE_LENGTH,
)
from common.forms.fields import CatalogModelChoiceField
from common.forms.widgets import (
    FileUploadInput,
    TelInput,
)

from .models import User


class UserLoginForm(AuthenticationForm):
    """
    Formulaire de connexion Easy Projet.

    L'identifiant fonctionnel est l'adresse électronique.
    """

    FIELD_CLASSES = (
        "block w-full rounded-md "
        "border border-axcio-border-light "
        "bg-axcio-surface "
        "px-3 py-2 "
        "text-sm text-axcio-text "
        "placeholder:text-axcio-text-muted "
        "focus:border-axcio-clair "
        "focus:outline-none "
        "focus:ring-1 focus:ring-axcio-clair "
        "dark:border-axcio-border-dark "
        "dark:bg-axcio-surface-dark "
        "dark:text-axcio-text-dark "
        "dark:placeholder:text-axcio-text-muted-dark"
    )

    username = forms.EmailField(
        label="Adresse électronique",
        widget=forms.EmailInput(
            attrs={
                "autofocus": True,
                "autocomplete": "email",
                "placeholder": "prenom.nom@entreprise.fr",
                "class": FIELD_CLASSES,
            }
        ),
    )

    password = forms.CharField(
        label="Mot de passe",
        strip=False,
        widget=forms.PasswordInput(
            attrs={
                "autocomplete": "current-password",
                "class": FIELD_CLASSES,
            }
        ),
    )


class PasswordResetRequestForm(PasswordResetForm):
    """
    Demande de réinitialisation du mot de passe par adresse
    électronique.
    """

    email = forms.EmailField(
        label="Adresse électronique",
        max_length=USER_EMAIL_LENGTH,
        widget=forms.EmailInput(
            attrs={
                "autofocus": True,
                "autocomplete": "email",
                "placeholder": "prenom.nom@entreprise.fr",
                "class": UserLoginForm.FIELD_CLASSES,
            }
        ),
    )


class PasswordResetSetForm(SetPasswordForm):
    """
    Choix du nouveau mot de passe depuis le lien reçu par courriel.

    Un mot de passe provisoire cesse d'être exigé : l'utilisateur
    vient de choisir le sien.
    """

    new_password1 = forms.CharField(
        label="Nouveau mot de passe",
        strip=False,
        help_text=password_validators_help_text_html(),
        widget=forms.PasswordInput(
            attrs={
                "autocomplete": "new-password",
                "autofocus": True,
                "class": UserLoginForm.FIELD_CLASSES,
            }
        ),
    )

    new_password2 = forms.CharField(
        label="Confirmation du nouveau mot de passe",
        strip=False,
        widget=forms.PasswordInput(
            attrs={
                "autocomplete": "new-password",
                "class": UserLoginForm.FIELD_CLASSES,
            }
        ),
    )

    def save(self, commit=True):
        user = super().save(commit=False)
        user.must_change_password = False

        if commit:
            user.save(
                update_fields=[
                    "password",
                    "must_change_password",
                    "updated_at",
                ]
            )

        return user


class RequiredPasswordChangeForm(forms.Form):
    """
    Définition obligatoire du mot de passe personnel
    après connexion avec un mot de passe provisoire.
    """

    FIELD_CLASSES = (
        "block w-full rounded-md "
        "border border-axcio-border-light "
        "bg-axcio-surface "
        "px-3 py-2 "
        "text-sm text-axcio-text "
        "focus:border-axcio-clair "
        "focus:outline-none "
        "focus:ring-1 focus:ring-axcio-clair "
        "dark:border-axcio-border-dark "
        "dark:bg-axcio-surface-dark "
        "dark:text-axcio-text-dark"
    )

    new_password = forms.CharField(
        label="Nouveau mot de passe",
        strip=False,
        help_text=password_validators_help_text_html(),
        widget=forms.PasswordInput(
            attrs={
                "autocomplete": "new-password",
                "class": FIELD_CLASSES,
            }
        ),
    )

    new_password_confirmation = forms.CharField(
        label="Confirmation du nouveau mot de passe",
        strip=False,
        widget=forms.PasswordInput(
            attrs={
                "autocomplete": "new-password",
                "class": FIELD_CLASSES,
            }
        ),
    )

    def __init__(
        self,
        *args,
        user: User,
        **kwargs,
    ) -> None:
        super().__init__(
            *args,
            **kwargs,
        )

        self.user = user

    def clean(self):
        cleaned_data = super().clean()

        new_password = cleaned_data.get(
            "new_password"
        )

        confirmation = cleaned_data.get(
            "new_password_confirmation"
        )

        if (
            new_password
            and confirmation
            and new_password != confirmation
        ):
            self.add_error(
                "new_password_confirmation",
                "Les deux mots de passe ne correspondent pas.",
            )

        if new_password:
            try:
                validate_password(
                    new_password,
                    user=self.user,
                )
            except ValidationError as error:
                self.add_error(
                    "new_password",
                    error,
                )

        return cleaned_data

    def save(self) -> User:
        password = self.cleaned_data[
            "new_password"
        ]

        self.user.set_password(
            password
        )

        self.user.must_change_password = False

        self.user.save(
            update_fields=[
                "password",
                "must_change_password",
                "updated_at",
            ]
        )

        return self.user



class UserForm(forms.ModelForm):
    """
    Formulaire de création et de modification de l'identité
    globale et des droits structurels d'un utilisateur.

    Les rattachements aux environnements clients sont gérés
    par une collection associée à la vue.

    Les rôles opérationnels restent gérés dans les projets.

    Le mot de passe et les préférences personnelles ne sont
    jamais saisis dans ce formulaire d'administration.
    """

    job = CatalogModelChoiceField(
        queryset=CatalogValue.objects.none(),
        catalog_code="USER_JOB",
        required=False,
        label="Métier",
    )

    class Meta:
        model = User

        fields = (
            "last_name",
            "first_name",
            "email",
            "phone",
            "mobile",
            "company",
            "job",
            "is_active",
            "is_system_admin",
        )

        labels = {
            "is_active": "Utilisateur actif",
            "is_system_admin": (
                "Administrateur système"
            ),
        }

        widgets = {
            "last_name": forms.TextInput(
                attrs={
                    "maxlength": USER_LAST_NAME_LENGTH,
                    "autocomplete": "family-name",
                    "data-uppercase": True,
                    "data-trim": True,
                }
            ),
            "first_name": forms.TextInput(
                attrs={
                    "maxlength": USER_FIRST_NAME_LENGTH,
                    "autocomplete": "given-name",
                    "data-trim": True,
                }
            ),
            "email": forms.EmailInput(
                attrs={
                    "maxlength": USER_EMAIL_LENGTH,
                    "autocomplete": "email",
                    "placeholder": (
                        "prenom.nom@entreprise.fr"
                    ),
                    "data-lowercase": True,
                    "data-trim": True,
                }
            ),
            "phone": TelInput(
                attrs={
                    "maxlength": USER_PHONE_LENGTH,
                    "autocomplete": "tel",
                    "inputmode": "tel",
                    "placeholder": "01 23 45 67 89",
                    "data-phone": True,
                    "data-trim": True,
                }
            ),
            "mobile": TelInput(
                attrs={
                    "maxlength": USER_MOBILE_LENGTH,
                    "autocomplete": "tel",
                    "inputmode": "tel",
                    "placeholder": "06 12 34 56 78",
                    "data-phone": True,
                    "data-trim": True,
                }
            ),
        }

    def __init__(
        self,
        *args,
        user: User | None = None,
        **kwargs,
    ) -> None:
        super().__init__(*args, **kwargs)

        self.actor = user

        if user is None:
            self.fields["company"].queryset = (
                Company.objects.none()
            )
        else:
            self.fields["company"].queryset = (
                UserAccessService
                .get_assignable_companies(user)
            )

        self._configure_catalog_field(
            field_name="job",
            catalog_code="USER_JOB",
        )

        """
        Le droit système n'est administrable que par un
        administrateur système.

        Le champ reste affiché, mais désactivé, pour que le
        statut d'un utilisateur soit lisible par un
        administrateur client sans lui permettre de le changer.
        """
        if (
            user is None
            or not user.is_system_admin
        ):
            self.fields[
                "is_system_admin"
            ].disabled = True

        if not self.is_bound and self.instance._state.adding:
            self._apply_catalog_default(
                "job"
            )

    def clean(self):
        cleaned_data = super().clean()

        is_system_admin = cleaned_data.get(
            "is_system_admin",
            False,
        )

        """
        La désactivation du champ côté interface ne suffit
        pas : la règle est également imposée côté serveur.
        """
        if (
            self.actor is None
            or not self.actor.is_system_admin
        ):
            cleaned_data["is_system_admin"] = (
                self.instance.is_system_admin
            )
            return cleaned_data

        """
        Un administrateur système ne peut pas se retirer
        lui-même ce droit depuis sa propre session.
        """
        if (
            self.instance.pk == self.actor.pk
            and self.instance.is_system_admin
            and not is_system_admin
        ):
            self.add_error(
                "is_system_admin",
                (
                    "Vous ne pouvez pas retirer votre propre "
                    "rôle d'administrateur système."
                ),
            )

        return cleaned_data

    def save(
        self,
        commit: bool = True,
    ) -> User:
        user = super().save(
            commit=False
        )

        if user._state.adding:
            user.set_unusable_password()

        if commit:
            user.save()
            self.save_m2m()

        return user

    def _configure_catalog_field(
        self,
        *,
        field_name: str,
        catalog_code: str,
    ) -> None:
        catalog = (
            CatalogValue.objects
            .filter(
                catalog_type__code=catalog_code,
                catalog_type__is_active=True,
            )
            .values(
                "catalog_type__is_editable",
                "catalog_type__is_incremental",
            )
            .first()
        )

        field = self.fields[field_name]

        field.queryset = (
            CatalogValue.objects
            .filter(
                catalog_type__code=catalog_code,
                catalog_type__is_active=True,
                is_active=True,
            )
            .select_related(
                "catalog_type"
            )
            .order_by(
                "level",
                "sort_order",
                "label",
            )
        )

        if catalog is None:
            field.catalog_is_editable = False
            field.catalog_is_incremental = False
            return

        field.catalog_is_editable = (
            catalog[
                "catalog_type__is_editable"
            ]
        )

        field.catalog_is_incremental = (
            catalog[
                "catalog_type__is_incremental"
            ]
        )

    def _apply_catalog_default(
        self,
        field_name: str,
    ) -> None:
        default_value = (
            self.fields[field_name]
            .queryset
            .filter(
                is_default=True
            )
            .first()
        )

        if default_value is not None:
            self.initial[
                field_name
            ] = default_value.pk


class AccountForm(forms.ModelForm):
    """
    Formulaire personnel de l'utilisateur connecté.

    Les données administratives sont affichées
    en lecture seule.

    L'utilisateur peut modifier sa photo
    et son mot de passe.
    """

    company_display = forms.CharField(
        label="Société",
        required=False,
        disabled=True,
    )

    current_password = forms.CharField(
        label="Mot de passe actuel",
        required=False,
        strip=False,
        widget=forms.PasswordInput(
            attrs={
                "autocomplete": "current-password",
            }
        ),
    )

    new_password = forms.CharField(
        label="Nouveau mot de passe",
        required=False,
        strip=False,
        help_text=password_validators_help_text_html(),
        widget=forms.PasswordInput(
            attrs={
                "autocomplete": "new-password",
            }
        ),
    )

    new_password_confirmation = forms.CharField(
        label="Confirmation du nouveau mot de passe",
        required=False,
        strip=False,
        widget=forms.PasswordInput(
            attrs={
                "autocomplete": "new-password",
            }
        ),
    )

    class Meta:
        model = User

        fields = (
            "photo",
            "first_name",
            "last_name",
            "email",
            "preferred_application",
        )

        widgets = {
            "photo": FileUploadInput(),
            "first_name": forms.TextInput(
                attrs={
                    "autocomplete": "given-name",
                }
            ),
            "last_name": forms.TextInput(
                attrs={
                    "autocomplete": "family-name",
                }
            ),
            "email": forms.EmailInput(
                attrs={
                    "autocomplete": "email",
                }
            ),
        }

    def __init__(
        self,
        *args,
        **kwargs,
    ) -> None:
        super().__init__(
            *args,
            **kwargs,
        )

        if not self.instance.has_usable_password():
            self.fields[
                "current_password"
            ].required = False

            self.fields[
                "current_password"
            ].disabled = True

            self.fields[
                "current_password"
            ].help_text = (
                "Aucun mot de passe n'est encore "
                "défini pour ce compte."
            )

        # Données administrées depuis Contacts.
        self.fields["first_name"].disabled = True
        self.fields["last_name"].disabled = True
        self.fields["email"].disabled = True

        self.fields[
            "company_display"
        ].initial = (
            self.instance.company.name
            if self.instance.company_id
            else ""
        )

    def clean(self):
        cleaned_data = super().clean()

        current_password = cleaned_data.get(
            "current_password"
        )

        new_password = cleaned_data.get(
            "new_password"
        )

        confirmation = cleaned_data.get(
            "new_password_confirmation"
        )

        password_change_requested = any(
            (
                current_password,
                new_password,
                confirmation,
            )
        )

        if not password_change_requested:
            return cleaned_data

        if self.instance.has_usable_password():
            if not current_password:
                self.add_error(
                    "current_password",
                    "Saisissez votre mot de passe actuel.",
                )
            elif not self.instance.check_password(
                current_password
            ):
                self.add_error(
                    "current_password",
                    "Le mot de passe actuel est incorrect.",
                )

        if not new_password:
            self.add_error(
                "new_password",
                "Saisissez le nouveau mot de passe.",
            )

        if not confirmation:
            self.add_error(
                "new_password_confirmation",
                "Confirmez le nouveau mot de passe.",
            )

        if (
            new_password
            and confirmation
            and new_password != confirmation
        ):
            self.add_error(
                "new_password_confirmation",
                "Les deux mots de passe ne correspondent pas.",
            )

        if new_password:
            try:
                validate_password(
                    new_password,
                    user=self.instance,
                )
            except ValidationError as error:
                self.add_error(
                    "new_password",
                    error,
                )

        return cleaned_data

    def save(
        self,
        commit: bool = True,
    ) -> User:
        user = super().save(
            commit=False
        )

        new_password = (
            self.cleaned_data.get(
                "new_password"
            )
        )

        if new_password:
            user.set_password(
                new_password
            )

        if commit:
            user.save()
            self.save_m2m()

        return user