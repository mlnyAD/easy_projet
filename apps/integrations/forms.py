

from __future__ import annotations

from django import forms
from django.conf import settings
from django.db.models import Q

from apps.catalogs.models import CatalogValue
from apps.core.models import ClientEnvironment
from common.forms.fields import CatalogModelChoiceField

import json

from .models import ExternalIntegration
from .parameters import (
    KIND_URL,
    PROVIDER_PARAMETERS,
    form_field_name,
    get_parameter_specs,
)
from .secrets import decrypt_secrets, encrypt_secrets
from .services.access import IntegrationAccessService
from .services.network import public_url_error


SCOPE_GLOBAL = "global"
SCOPE_CLIENT = "client"


class ExternalIntegrationForm(forms.ModelForm):
    """
    Formulaire de création et de modification
    d'une intégration externe.
    """

    service_type = CatalogModelChoiceField(
        queryset=CatalogValue.objects.none(),
        catalog_code="INTEGRATION_SERVICE_TYPE",
        required=True,
        label="Type de service",
    )

    provider = CatalogModelChoiceField(
        queryset=CatalogValue.objects.none(),
        catalog_code="INTEGRATION_PROVIDER",
        required=True,
        label="Fournisseur",
    )

    connection_status = CatalogModelChoiceField(
        queryset=CatalogValue.objects.none(),
        catalog_code="INTEGRATION_CONNECTION_STATUS",
        required=True,
        label="État de connexion",
    )

    scope = forms.ChoiceField(
        choices=(),
        required=True,
        label="Portée",
    )

    client_environment = forms.ModelChoiceField(
        queryset=ClientEnvironment.objects.none(),
        required=False,
        label="Client",
        empty_label="---------",
    )

    class Meta:
        model = ExternalIntegration

        fields = (
            # Rattachement
            "client_environment",

            # Classification
            "service_type",
            "provider",
            "connection_status",

            # Identification
            "code",
            "name",

            # Orchestration
            "priority",

            # État
            "is_active",
        )

        labels = {
            "code": "Code",
            "name": "Nom",
            "priority": "Priorité",
            "is_active": "Intégration active",
        }

        widgets = {
            "code": forms.TextInput(
                attrs={
                    "autocomplete": "off",
                    "data-uppercase": True,
                    "data-trim": True,
                }
            ),
            "name": forms.TextInput(
                attrs={
                    "autocomplete": "off",
                    "data-trim": True,
                }
            ),
            "priority": forms.NumberInput(
                attrs={
                    "min": 1,
                    "step": 1,
                    "inputmode": "numeric",
                }
            ),
        }

    def __init__(
        self,
        *args,
        user,
        **kwargs,
    ) -> None:
        """
        La portée dépend du profil de ``user`` : l'administrateur
        système choisit entre globale et personnalisée ; un
        administrateur client ne crée que des intégrations
        personnalisées, pour les environnements qu'il administre.
        La portée et le client restent modifiables dans ces limites.
        """

        super().__init__(*args, **kwargs)

        self.user = user
        self.can_manage_global = (
            IntegrationAccessService.can_manage_global_integrations(
                user
            )
        )

        creating = self.instance._state.adding

        scope_choices = []
        # Une globale consultée en lecture seule garde sa portée
        # affichée ; seul l'administrateur système peut en créer.
        if self.can_manage_global or (
            not creating and self.instance.is_global
        ):
            scope_choices.append(
                (SCOPE_GLOBAL, "Globale (fournie par AXCIO-DATA)")
            )
        scope_choices.append(
            (SCOPE_CLIENT, "Personnalisée (propre à un client)")
        )
        self.fields["scope"].choices = scope_choices

        environments_field = self.fields["client_environment"]
        environments_field.label_from_instance = (
            lambda environment: environment.company.name
        )

        environments = (
            IntegrationAccessService.get_assignable_environments(user)
        )

        if not creating and self.instance.client_environment_id:
            # Le client actuel reste sélectionnable même s'il est
            # devenu inactif.
            environments = (
                ClientEnvironment.objects.select_related("company")
                .filter(
                    Q(pk__in=environments.values("pk"))
                    | Q(pk=self.instance.client_environment_id)
                )
                .order_by("company__name")
            )

        environments_field.queryset = environments

        if creating:
            if not self.is_bound:
                self.initial["scope"] = scope_choices[0][0]

                if not self.can_manage_global:
                    environment_ids = list(
                        environments.values_list("pk", flat=True)[:2]
                    )
                    if len(environment_ids) == 1:
                        self.initial["client_environment"] = (
                            environment_ids[0]
                        )
        else:
            self.initial["scope"] = (
                SCOPE_GLOBAL
                if self.instance.is_global
                else SCOPE_CLIENT
            )

        self._add_provider_parameter_fields()

        catalog_fields = (
            (
                "service_type",
                "INTEGRATION_SERVICE_TYPE",
            ),
            (
                "provider",
                "INTEGRATION_PROVIDER",
            ),
            (
                "connection_status",
                "INTEGRATION_CONNECTION_STATUS",
            ),
        )

        for field_name, catalog_code in catalog_fields:
            self._configure_catalog_field(
                field_name=field_name,
                catalog_code=catalog_code,
            )

        if not self.is_bound and self.instance._state.adding:
            for field_name, _ in catalog_fields:
                self._apply_catalog_default(field_name)

    # ------------------------------------------------------------------
    # Paramètres propres au fournisseur
    # ------------------------------------------------------------------

    def _existing_secrets(self) -> dict[str, str]:
        if self.instance._state.adding:
            return {}

        try:
            return decrypt_secrets(self.instance.encrypted_secrets)
        except ValueError:
            return {}

    def _server_setting(self, spec) -> str:
        """
        Réglage serveur historique utilisé à défaut par une intégration
        globale déjà enregistrée (voir IntegrationParameters).
        """

        if (
            not spec.fallback_setting
            or self.instance._state.adding
            or not self.instance.is_global
        ):
            return ""

        return str(
            getattr(settings, spec.fallback_setting, "") or ""
        ).strip()

    def _add_provider_parameter_fields(self) -> None:
        """
        Un champ par paramètre déclaré pour chaque fournisseur ; la
        page n'affiche que ceux du fournisseur choisi.
        """

        stored_secrets = self._existing_secrets()
        configuration = self.instance.configuration or {}

        for provider_code, specs in PROVIDER_PARAMETERS.items():
            for spec in specs:
                name = form_field_name(provider_code, spec.name)
                attrs = {
                    "data-param-provider": provider_code,
                    "autocomplete": "off",
                }

                if spec.is_secret:
                    field = forms.CharField(
                        required=False,
                        label=spec.label,
                        help_text=spec.help_text,
                        widget=forms.PasswordInput(
                            render_value=False,
                            attrs=attrs,
                        ),
                    )

                    if spec.name in stored_secrets:
                        field.widget.attrs["placeholder"] = (
                            "Valeur enregistrée : laisser vide "
                            "pour la conserver"
                        )
                    elif self._server_setting(spec):
                        field.widget.attrs["placeholder"] = (
                            "Valeur lue dans la configuration du "
                            "serveur : saisissez-la pour l'enregistrer "
                            "ici"
                        )
                else:
                    field = forms.CharField(
                        required=False,
                        label=spec.label,
                        help_text=spec.help_text,
                        widget=forms.TextInput(attrs=attrs),
                    )

                    value = (
                        configuration.get(spec.name)
                        or self._server_setting(spec)
                    )
                    if value:
                        self.initial[name] = value

                if spec.required:
                    field.help_text = (
                        f"{field.help_text} Obligatoire."
                    ).strip()

                self.fields[name] = field

        # Correspondance valeur du catalogue -> code du fournisseur,
        # lue par le script d'affichage des paramètres.
        provider_codes = {
            str(pk): code
            for pk, code in CatalogValue.objects.filter(
                catalog_type__code="INTEGRATION_PROVIDER",
                code__in=list(PROVIDER_PARAMETERS),
            ).values_list("pk", "code")
        }
        self.fields["provider"].widget.attrs[
            "data-provider-codes"
        ] = json.dumps(provider_codes)

    def _clean_provider_parameters(self, cleaned_data, environment):
        provider = cleaned_data.get("provider")

        if provider is None:
            return

        provider_code = provider.code
        stored_secrets = self._existing_secrets()

        for spec in get_parameter_specs(provider_code):
            name = form_field_name(provider_code, spec.name)
            value = (cleaned_data.get(name) or "").strip()

            if spec.is_secret:
                if not value and (
                    spec.name in stored_secrets
                    or self._server_setting(spec)
                ):
                    continue
            if not value:
                if spec.required:
                    self.add_error(
                        name,
                        "Ce paramètre est obligatoire.",
                    )
                continue

            if spec.kind == KIND_URL and environment is not None:
                error = public_url_error(value)
                if error:
                    self.add_error(name, error)

    def save(self, commit=True):
        integration = super().save(commit=False)

        provider_code = integration.provider.code
        specs = get_parameter_specs(provider_code)

        configuration = dict(integration.configuration or {})
        secrets = self._existing_secrets()
        new_secrets = {}

        for spec in specs:
            value = (
                self.cleaned_data.get(
                    form_field_name(provider_code, spec.name)
                )
                or ""
            ).strip()

            if spec.is_secret:
                new_secrets[spec.name] = value or secrets.get(
                    spec.name, ""
                )
            elif value:
                configuration[spec.name] = value
            else:
                configuration.pop(spec.name, None)

        integration.configuration = configuration
        integration.encrypted_secrets = encrypt_secrets(new_secrets)

        if commit:
            integration.save()
            self.save_m2m()

        return integration

    def _configure_catalog_field(
        self,
        *,
        field_name: str,
        catalog_code: str,
    ) -> None:
        """
        Configure le queryset d'un champ catalogue.
        """
        field = self.fields[field_name]

        queryset = (
            CatalogValue.objects
            .filter(
                catalog_type__code=catalog_code,
                catalog_type__is_active=True,
                is_active=True,
            )
            .select_related("catalog_type")
        )

        field.queryset = queryset.order_by(
            "level",
            "sort_order",
            "label",
        )

    def _apply_catalog_default(
        self,
        field_name: str,
    ) -> None:
        """
        Applique la valeur par défaut éventuelle
        du catalogue.
        """
        default_value = (
            self.fields[field_name]
            .queryset
            .filter(is_default=True)
            .first()
        )

        if default_value is not None:
            self.initial[field_name] = default_value.pk

    def clean(self):
        cleaned_data = super().clean()

        scope = cleaned_data.get("scope")
        environment = cleaned_data.get("client_environment")

        if scope == SCOPE_GLOBAL:
            if not self.can_manage_global:
                self.add_error(
                    "scope",
                    "Seul l'administrateur système peut créer ou "
                    "modifier une intégration globale.",
                )

            environment = None
            cleaned_data["client_environment"] = None

        elif scope == SCOPE_CLIENT and environment is None:
            self.add_error(
                "client_environment",
                "Sélectionnez le client concerné par cette "
                "intégration.",
            )

        # Le modèle valide la combinaison portée / service.
        self.instance.client_environment = environment

        self._clean_provider_parameters(cleaned_data, environment)

        code = cleaned_data.get("code")

        if code and scope:
            duplicates = ExternalIntegration.objects.filter(
                client_environment=environment,
                code__iexact=code.strip(),
            ).exclude(pk=self.instance.pk)

            if duplicates.exists():
                self.add_error(
                    "code",
                    "Ce code est déjà utilisé "
                    + (
                        "par ce client."
                        if environment
                        else "par une autre intégration globale."
                    ),
                )

        return cleaned_data
