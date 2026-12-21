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
from django.shortcuts import redirect
from django.views import View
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
from .services.connection_test import apply_result, test_connection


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
        Administrateur système ou administrateur client ; la portée
        est choisie dans le formulaire.
        """

        if IntegrationAccessService.can_create_integration(
            self.request.user
        ):
            return reverse("integrations:create")

        return None

    def get_create_label(self) -> str:
        return "Nouvelle intégration"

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

    def get_filter_clients(self):
        if not IntegrationAccessService.can_view_integrations(
            self.request.user
        ):
            return ClientEnvironment.objects.none()

        return IntegrationAccessService.get_assignable_environments(
            self.request.user
        )

    def get_client_filter(self):
        """
        Environnement client demandé (paramètre ``client``), s'il
        est dans le périmètre de l'utilisateur.
        """

        raw_value = self.request.GET.get("client", "").strip()

        if not raw_value:
            return None

        try:
            UUID(raw_value)
        except ValueError:
            return None

        if not self.get_filter_clients().filter(pk=raw_value).exists():
            return None

        return raw_value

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

        client_id = self.get_client_filter()
        if client_id is not None:
            queryset = queryset.filter(
                client_environment_id=client_id,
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
        context["filter_clients"] = self.get_filter_clients()
        context["client_filter"] = self.get_client_filter()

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


class IntegrationFormMixin:
    """
    Comportement commun de création et de modification.

    La portée (globale ou propre à un client) est choisie dans le
    formulaire selon le profil de l'utilisateur.
    """

    model = ExternalIntegration
    form_class = ExternalIntegrationForm
    definition = EXTERNAL_INTEGRATION_FORM_DEFINITION
    template_name = "edf/form/view.html"

    def get_default_return_url(self) -> str:
        return reverse("integrations:list")

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["user"] = self.request.user
        return kwargs

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)

        context["form_extra_template"] = (
            "integrations/integration_form_extra.html"
        )

        integration = getattr(self, "object", None)

        if integration is not None and integration.pk:
            context["test_integration"] = integration
            context["test_changes_status"] = (
                IntegrationAccessService.can_update_integration(
                    self.request.user,
                    integration,
                )
            )
            context["test_url"] = reverse(
                "integrations:test",
                kwargs={"pk": integration.pk},
            )
            context["return_url"] = self.request.get_full_path()

        return context

    def get_return_url(self):
        return get_allowed_return_url(
            self.request,
            default_url=self.get_default_return_url(),
        )

    def get_success_url(self):
        return self.get_return_url()

    def get_cancel_url(self):
        return self.get_return_url()


class ExternalIntegrationCreateView(
    IntegrationFormMixin,
    EPCreateView,
):
    """
    Création d'une intégration (globale ou personnalisée).
    """

    def dispatch(self, request, *args, **kwargs):
        if (
            request.user.is_authenticated
            and not IntegrationAccessService.can_create_integration(
                request.user
            )
        ):
            raise PermissionDenied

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
    Modification d'une intégration : les globales sont réservées à
    l'administrateur système.
    """

    def get_queryset(self):
        return IntegrationAccessService.get_visible_integrations(
            self.request.user
        )

    def can_edit_object(self) -> bool:
        """
        Une intégration visible mais non modifiable (globale pour un
        administrateur client) s'ouvre en lecture seule : on peut y
        tester la connexion.
        """

        return IntegrationAccessService.can_update_integration(
            self.request.user,
            self.object,
        )

    def form_valid(self, form):
        response = super().form_valid(form)

        messages.success(
            self.request,
            "L'intégration a été modifiée avec succès.",
        )

        return response


class ExternalIntegrationTestView(View):
    """
    Teste la connexion d'une intégration enregistrée. Le résultat
    est reporté dans son état de connexion si l'utilisateur peut la
    modifier ; sinon il est seulement affiché.
    """

    http_method_names = ["post"]

    def post(self, request, pk):
        if not request.user.is_authenticated:
            raise PermissionDenied

        integration = get_object_or_404(
            IntegrationAccessService.get_visible_integrations(
                request.user
            ),
            pk=pk,
        )

        result = test_connection(integration)

        # Un utilisateur qui ne peut que consulter l'intégration (une
        # globale, pour un administrateur client) obtient le résultat
        # sans modifier l'état partagé par tous les clients.
        if IntegrationAccessService.can_update_integration(
            request.user,
            integration,
        ):
            apply_result(integration, result)

        if result.ok is True:
            messages.success(request, result.message)
        elif result.ok is False:
            messages.error(request, result.message)
        else:
            messages.info(request, result.message)

        return redirect(
            get_allowed_return_url(
                request,
                default_url=reverse(
                    "integrations:update",
                    kwargs={"pk": integration.pk},
                ),
            )
        )
