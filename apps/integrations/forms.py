

from __future__ import annotations

from django import forms
from django.db.models import Q

from apps.catalogs.models import CatalogValue
from apps.core.models import ClientEnvironment
from common.forms.fields import CatalogModelChoiceField

from .models import ExternalIntegration
from .services.access import IntegrationAccessService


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
        if self.can_manage_global:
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

            if not self.can_manage_global:
                # Un administrateur client ne peut pas rendre une
                # intégration globale.
                self.fields["scope"].choices = [
                    (SCOPE_CLIENT, "Personnalisée (propre à un client)")
                ]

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
