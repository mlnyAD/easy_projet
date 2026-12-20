from urllib.parse import urlencode
from uuid import UUID
from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.http import Http404
from django.shortcuts import get_object_or_404
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme
from django.db.models import Case, IntegerField, Value, When
from django.db.models.functions import Coalesce
from django.views.generic import ListView

from framework.integrations.django.list_pagination import (
    EPListPaginationMixin,
)
from framework.integrations.django.views import (
    EPCreateView,
    EPUpdateView,
)
from apps.catalogs.models import CatalogValue
from apps.core.models import ClientEnvironment

from framework.integrations.django.list_preferences import (
    EPListPreferencesMixin,
)
from framework.integrations.django.list_sorting import (
    EPListSortingMixin,
)
from framework.runtime import EPList, ListPage
from framework.viewmodel.builder import ListViewModelBuilder

from .form_definition import (
    EXTERNAL_INTEGRATION_FORM_DEFINITION,
)
from .forms import ExternalIntegrationForm
from .lists import EXTERNAL_INTEGRATION_LIST_DEFINITION
from .models import ExternalIntegration
from .services.access import IntegrationAccessService


def get_allowed_return_url(
    request,
    *,
    default_url,
):
    """
    Retourne l'URL de retour demandée si elle est sûre.
    """
    candidate = request.GET.get("next")

    if candidate and url_has_allowed_host_and_scheme(
        candidate,
        allowed_hosts={request.get_host()},
        require_https=request.is_secure(),
    ):
        return candidate

    return default_url


class ExternalIntegrationListView(
    EPListSortingMixin,
    EPListPreferencesMixin,
    EPListPaginationMixin,
    ListView,
):
    """
    Liste des intégrations externes accessibles.
    """

    model = ExternalIntegration
    # Clés de tri : les intégrations globales d'abord, puis par client.
    queryset = ExternalIntegration.objects.annotate(
        scope_sort=Case(
            When(client_environment__isnull=True, then=0),
            default=1,
            output_field=IntegerField(),
        ),
        client_sort=Coalesce(
            "client_environment__company__name",
            Value(""),
        ),
    )
    template_name = "integrations/integration_list.html"
    context_object_name = "integrations"

    list_definition = EXTERNAL_INTEGRATION_LIST_DEFINITION

    service_type_parameter = "service_type"
    provider_parameter = "provider"
    connection_status_parameter = "connection_status"
    activity_parameter = "activity"

    activity_all = "all"
    activity_active = "active"
    activity_inactive = "inactive"

    activity_values = (
        activity_all,
        activity_active,
        activity_inactive,
    )

    def get_sort_field_map(self) -> dict[str, str]:
        sort_field_map = super().get_sort_field_map()

        sort_field_map.update(
            {
                "scope_display": "scope_sort",
                "client_display": "client_sort",
                "service_type": "service_type__sort_order",
                "provider": "provider__sort_order",
                "connection_status": ("connection_status__sort_order"),
            }
        )

        return sort_field_map

    # ------------------------------------------------------------------
    # Périmètre : intégrations globales (par défaut) ou personnalisées
    # d'un environnement client (voir ClientIntegrationListView).
    # ------------------------------------------------------------------

    def get_client_environment(self):
        """
        None pour les intégrations globales AXCIO-DATA.
        """

        return None

    def has_access(self) -> bool:
        return IntegrationAccessService.can_view_integrations(
            self.request.user
        )

    def dispatch(self, request, *args, **kwargs):
        if not request.user.is_authenticated:
            return self.handle_no_permission()

        if not self.has_access():
            raise PermissionDenied

        return super().dispatch(request, *args, **kwargs)

    def handle_no_permission(self):
        from django.contrib.auth.views import redirect_to_login

        return redirect_to_login(self.request.get_full_path())

    def get_integration_scope(self):
        return IntegrationAccessService.get_visible_integrations(
            self.request.user
        )

    def get_create_url(self) -> str | None:
        """
        Création d'une intégration globale : réservée à
        l'administrateur système. Les intégrations personnalisées
        se créent depuis la configuration du client.
        """

        if IntegrationAccessService.can_manage_global_integrations(
            self.request.user
        ):
            return reverse("integrations:create")

        return None

    def get_create_label(self) -> str:
        return "Nouvelle intégration globale"

    def get_page_context(self) -> dict:
        return {
            "page_title": "Intégrations",
            "page_subtitle": (
                "Globales : fournies par AXCIO-DATA aux clients qui "
                "n'ont pas défini les leurs. Personnalisées : "
                "propres à un client."
            ),
            "page_back_url": None,
            "page_back_label": None,
        }

    def get_filter_catalog_values(self, field_name: str):
        value_ids = self.get_integration_scope().values_list(
            f"{field_name}_id",
            flat=True,
        )

        return CatalogValue.objects.filter(
            pk__in=value_ids,
        ).order_by(
            "sort_order",
            "label",
        )

    def get_filter_service_types(self):
        return self.get_filter_catalog_values("service_type")

    def get_filter_providers(self):
        return self.get_filter_catalog_values("provider")

    def get_filter_connection_statuses(self):
        return self.get_filter_catalog_values("connection_status")

    def get_catalog_filter(
        self,
        *,
        parameter: str,
        queryset,
    ) -> int | None:
        raw_value = self.request.GET.get(
            parameter,
            "",
        ).strip()

        if not raw_value:
            return None

        try:
            value_id = int(raw_value)
        except ValueError:
            return None

        if not queryset.filter(pk=value_id).exists():
            return None

        return value_id

    def get_service_type_filter(self) -> int | None:
        return self.get_catalog_filter(
            parameter=self.service_type_parameter,
            queryset=self.get_filter_service_types(),
        )

    def get_provider_filter(self) -> int | None:
        return self.get_catalog_filter(
            parameter=self.provider_parameter,
            queryset=self.get_filter_providers(),
        )

    def get_connection_status_filter(self) -> int | None:
        return self.get_catalog_filter(
            parameter=self.connection_status_parameter,
            queryset=self.get_filter_connection_statuses(),
        )

    def get_scope_filter(self) -> str:
        scope = self.request.GET.get("scope", "all")

        if scope not in ("all", "global", "custom"):
            return "all"

        return scope

    def get_activity_filter(self) -> str:
        activity = self.request.GET.get(
            self.activity_parameter,
            self.activity_active,
        )

        if activity not in self.activity_values:
            return self.activity_active

        return activity

    def get_queryset(self):
        queryset = (
            super()
            .get_queryset()
            .filter(pk__in=self.get_integration_scope())
            .select_related(
                "client_environment",
                "client_environment__company",
                "service_type",
                "provider",
                "connection_status",
            )
        )

        service_type_id = self.get_service_type_filter()
        if service_type_id is not None:
            queryset = queryset.filter(
                service_type_id=service_type_id,
            )

        provider_id = self.get_provider_filter()
        if provider_id is not None:
            queryset = queryset.filter(
                provider_id=provider_id,
            )

        connection_status_id = self.get_connection_status_filter()
        if connection_status_id is not None:
            queryset = queryset.filter(
                connection_status_id=connection_status_id,
            )

        scope = self.get_scope_filter()
        if scope == "global":
            queryset = queryset.filter(
                client_environment__isnull=True,
            )
        elif scope == "custom":
            queryset = queryset.filter(
                client_environment__isnull=False,
            )

        activity = self.get_activity_filter()
        if activity != self.activity_all:
            queryset = queryset.filter(
                is_active=activity == self.activity_active,
            )

        return queryset

    def paginate_queryset(self, queryset, page_size):
        paginator, page, object_list, is_paginated = (
            super().paginate_queryset(queryset, page_size)
        )

        user = self.request.user
        can_manage_global = (
            IntegrationAccessService.can_manage_global_integrations(user)
        )
        editable_environment_ids = set(
            IntegrationAccessService.get_assignable_environments(
                user
            ).values_list("pk", flat=True)
        )

        rows = list(object_list)

        for integration in rows:
            if integration.is_global:
                integration.scope_display = "Globale"
                integration.client_display = ""
                integration.can_edit = can_manage_global
            else:
                integration.scope_display = "Personnalisée"
                integration.client_display = (
                    integration.client_environment.company.name
                )
                integration.can_edit = (
                    integration.client_environment_id
                    in editable_environment_ids
                )

        page.object_list = rows

        return paginator, page, rows, is_paginated

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)

        django_page = context["page_obj"]

        runtime = EPList(
            definition=self.list_definition,
            rows=django_page.object_list,
        )

        framework_page = ListPage(
            rows=tuple(django_page.object_list),
            page=django_page.number,
            page_size=django_page.paginator.per_page,
            total_items=django_page.paginator.count,
            total_pages=django_page.paginator.num_pages,
            has_previous=django_page.has_previous(),
            has_next=django_page.has_next(),
        )

        visible_column_identifiers = self.get_visible_column_identifiers()
        sort_by = self.get_sort_by()
        sort_descending = self.get_sort_descending()

        list_view = ListViewModelBuilder().build(
            runtime=runtime,
            page=framework_page,
            sort_by=sort_by,
            descending=sort_descending,
            visible_column_identifiers=(visible_column_identifiers),
        )

        context["list_view"] = list_view
        context["list"] = list_view

        context["list_definition"] = self.get_list_definition()
        context["visible_column_identifiers"] = visible_column_identifiers
        context["can_save_list_preferences"] = self.request.user.is_authenticated

        context["sort_by"] = sort_by
        context["sort_descending"] = sort_descending

        context["filter_service_types"] = self.get_filter_service_types()
        context["filter_providers"] = self.get_filter_providers()
        context["filter_connection_statuses"] = self.get_filter_connection_statuses()

        context["service_type_filter"] = self.get_service_type_filter()
        context["provider_filter"] = self.get_provider_filter()
        context["connection_status_filter"] = self.get_connection_status_filter()
        context["integration_activity"] = self.get_activity_filter()
        context["scope_filter"] = self.get_scope_filter()

        context["list_filters_template"] = "integrations/integration_list_filters.html"
        context["row_actions_template"] = "integrations/integration_actions.html"
        context["return_url"] = self.request.get_full_path()

        context.update(self.get_page_context())
        environment = self.get_client_environment()
        context["client_environment_pk"] = (
            environment.pk if environment else None
        )

        create_url = self.get_create_url()

        if create_url:
            context["page_action_label"] = self.get_create_label()
            context["page_action_icon"] = "plus"
            context["page_action_url"] = (
                f"{create_url}?"
                f"{urlencode({'next': self.request.get_full_path()})}"
            )
        else:
            context["page_action_label"] = None
            context["page_action_icon"] = None
            context["page_action_url"] = None

        return context


class ClientEnvironmentScopeMixin:
    """
    Fixe l'environnement client d'une vue d'intégrations
    personnalisées (paramètre d'URL ``client_environment_pk``).
    """

    def get_client_environment(self):
        if not hasattr(self, "_client_environment"):
            environment = get_object_or_404(
                ClientEnvironment.objects.select_related("company"),
                pk=self.kwargs["client_environment_pk"],
            )

            if not IntegrationAccessService.can_manage_client_integrations(
                self.request.user,
                environment,
            ):
                raise Http404

            self._client_environment = environment

        return self._client_environment

    def has_access(self) -> bool:
        self.get_client_environment()
        return True


class ClientIntegrationListView(
    ClientEnvironmentScopeMixin,
    ExternalIntegrationListView,
):
    """
    Intégrations personnalisées d'un environnement client.
    """

    def get_integration_scope(self):
        return IntegrationAccessService.get_client_integrations(
            self.request.user,
            self.get_client_environment(),
        )

    def get_create_url(self) -> str:
        return reverse(
            "integrations:client-create",
            args=[self.get_client_environment().pk],
        )

    def get_create_label(self) -> str:
        return "Nouvelle intégration personnalisée"

    def get_page_context(self) -> dict:
        environment = self.get_client_environment()

        return {
            "page_title": "Intégrations personnalisées",
            "page_subtitle": (
                f"{environment.company.name} · services que "
                "ce client utilise avec ses propres comptes ; à "
                "défaut, les intégrations globales s'appliquent."
            ),
            "page_back_url": reverse("client_configuration:home"),
            "page_back_label": "Configuration client",
        }


class IntegrationFormMixin:
    """
    Comportement commun de création et de modification.
    """

    model = ExternalIntegration
    form_class = ExternalIntegrationForm
    definition = EXTERNAL_INTEGRATION_FORM_DEFINITION
    template_name = "edf/form/view.html"

    def get_client_environment(self):
        return None

    def check_access(self) -> None:
        if not IntegrationAccessService.can_manage_global_integrations(
            self.request.user
        ):
            raise PermissionDenied

    def get_default_return_url(self) -> str:
        return reverse("integrations:list")

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["client_environment"] = self.get_client_environment()
        return kwargs

    def get_return_url(self):
        return get_allowed_return_url(
            self.request,
            default_url=self.get_default_return_url(),
        )

    def get_success_url(self):
        return self.get_return_url()

    def get_cancel_url(self):
        return self.get_return_url()


class ClientIntegrationFormMixin(
    ClientEnvironmentScopeMixin,
    IntegrationFormMixin,
):
    """
    Variante personnalisée : l'environnement vient de l'URL.
    """

    def check_access(self) -> None:
        self.get_client_environment()

    def get_default_return_url(self) -> str:
        return reverse(
            "integrations:client-list",
            args=[self.get_client_environment().pk],
        )

    def get_client_environment(self):
        return ClientEnvironmentScopeMixin.get_client_environment(self)


class ExternalIntegrationCreateView(
    IntegrationFormMixin,
    EPCreateView,
):
    """
    Création d'une intégration globale.
    """

    def dispatch(self, request, *args, **kwargs):
        if request.user.is_authenticated:
            self.check_access()

        return super().dispatch(request, *args, **kwargs)

    def form_valid(self, form):
        response = super().form_valid(form)

        messages.success(
            self.request,
            "L'intégration a été créée avec succès.",
        )

        return response


class ExternalIntegrationUpdateView(
    IntegrationFormMixin,
    EPUpdateView,
):
    """
    Modification d'une intégration globale.
    """

    def dispatch(self, request, *args, **kwargs):
        if request.user.is_authenticated:
            self.check_access()

        return super().dispatch(request, *args, **kwargs)

    def get_queryset(self):
        return IntegrationAccessService.get_global_integrations(
            self.request.user
        )

    def form_valid(self, form):
        response = super().form_valid(form)

        messages.success(
            self.request,
            "L'intégration a été modifiée avec succès.",
        )

        return response


class ClientIntegrationCreateView(
    ClientIntegrationFormMixin,
    ExternalIntegrationCreateView,
):
    """
    Création d'une intégration personnalisée d'un client.
    """


class ClientIntegrationUpdateView(
    ClientIntegrationFormMixin,
    ExternalIntegrationUpdateView,
):
    """
    Modification d'une intégration personnalisée d'un client.
    """

    def get_queryset(self):
        return IntegrationAccessService.get_client_integrations(
            self.request.user,
            self.get_client_environment(),
        )
