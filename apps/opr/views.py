

from urllib.parse import urlencode
from uuid import UUID

from django.contrib import messages
from django.contrib.auth.mixins import UserPassesTestMixin
from django.shortcuts import get_object_or_404
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.generic import ListView

from apps.projects.models import Project
from apps.projects.services.access import ProjectAccessService
from apps.projects.services.authorization import (
    ProjectAuthorizationService,
)
from apps.users.models import User
from framework.integrations.django.list_pagination import (
    EPListPaginationMixin,
)
from framework.integrations.django.list_preferences import (
    EPListPreferencesMixin,
)
from framework.integrations.django.list_sorting import (
    EPListSortingMixin,
)
from framework.integrations.django.views import (
    EPCreateView,
    EPUpdateView,
)
from framework.integrations.django.viewmodel import (
    DjangoListViewModelBuilder,
)
from framework.runtime import EPList, ListPage

from .form_definition import OPR_FORM_DEFINITION
from .forms import OprForm
from .lists import OPR_LIST_DEFINITION
from .models import Opr


class OprListView(
    EPListSortingMixin,
    EPListPreferencesMixin,
    EPListPaginationMixin,
    ListView,
):
    """Liste des OPR accessibles à l'utilisateur connecté."""

    model = Opr
    template_name = "opr/opr_list.html"
    context_object_name = "oprs"

    list_definition = OPR_LIST_DEFINITION

    project_parameter = "project"
    responsible_parameter = "responsible"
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
                "project": "project__reference",
                "responsible": "responsible__last_name",
            }
        )
        return sort_field_map

    def get_accessible_projects(self):
        return ProjectAccessService.get_accessible_projects(
            self.request.user
        )

    def get_opr_scope(self):
        return Opr.objects.filter(
            project__in=self.get_accessible_projects(),
        ).select_related(
            "project",
            "responsible",
            "plan_document",
        )

    def get_filter_projects(self):
        return self.get_accessible_projects().order_by(
            "reference",
            "name",
        )

    def get_filter_responsibles(self):
        responsible_ids = self.get_opr_scope().values_list(
            "responsible_id",
            flat=True,
        )
        return User.objects.filter(pk__in=responsible_ids).order_by(
            "last_name",
            "first_name",
        )

    def get_project_filter(self) -> str | None:
        raw_project_id = self.request.GET.get(
            self.project_parameter,
            "",
        ).strip()

        if not raw_project_id:
            return None

        try:
            project_id = UUID(raw_project_id)
        except ValueError:
            return None

        if not self.get_filter_projects().filter(pk=project_id).exists():
            return None

        return str(project_id)

    def get_responsible_filter(self) -> str | None:
        raw_responsible_id = self.request.GET.get(
            self.responsible_parameter,
            "",
        ).strip()

        if not raw_responsible_id:
            return None

        try:
            responsible_id = UUID(raw_responsible_id)
        except ValueError:
            return None

        if not self.get_filter_responsibles().filter(
            pk=responsible_id,
        ).exists():
            return None

        return str(responsible_id)

    def get_activity_filter(self) -> str:
        activity = self.request.GET.get(
            self.activity_parameter,
            self.activity_active,
        )
        if activity not in self.activity_values:
            return self.activity_active
        return activity

    def get_queryset(self):
        queryset = self.get_opr_scope()

        project_id = self.get_project_filter()
        if project_id is not None:
            queryset = queryset.filter(project_id=project_id)

        responsible_id = self.get_responsible_filter()
        if responsible_id is not None:
            queryset = queryset.filter(responsible_id=responsible_id)

        activity = self.get_activity_filter()
        if activity != self.activity_all:
            queryset = queryset.filter(
                is_active=activity == self.activity_active,
            )

        return queryset

    def get_return_url(self) -> str:
        return self.request.get_full_path()

    def get_create_project(self) -> Project | None:
        return None

    def get_create_url(self) -> str:
        parameters = {"next": self.get_return_url()}
        project = self.get_create_project()
        if project is not None:
            parameters["project"] = str(project.pk)
        return f"{reverse('opr:create')}?{urlencode(parameters)}"

    def get_page_title(self) -> str:
        return "OPR"

    def get_page_subtitle(self) -> str:
        return "Opérations préalables à la réception"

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

        list_view = DjangoListViewModelBuilder().build(
            runtime=runtime,
            page=framework_page,
            sort_by=sort_by,
            descending=sort_descending,
            visible_column_identifiers=visible_column_identifiers,
        )
        context["list_view"] = list_view
        context["list"] = list_view
        context["list_definition"] = self.get_list_definition()
        context["visible_column_identifiers"] = visible_column_identifiers
        context["can_save_list_preferences"] = (
            self.request.user.is_authenticated
        )
        context["sort_by"] = sort_by
        context["sort_descending"] = sort_descending

        context["filter_projects"] = self.get_filter_projects()
        context["filter_responsibles"] = self.get_filter_responsibles()
        context["project_filter"] = self.get_project_filter()
        context["responsible_filter"] = self.get_responsible_filter()
        context["opr_activity"] = self.get_activity_filter()
        context["list_filters_template"] = "opr/opr_list_filters.html"
        context["row_actions_template"] = "opr/opr_actions.html"
        context["is_project_context"] = False
        context["return_url"] = self.get_return_url()
        context["page_title"] = self.get_page_title()
        context["page_subtitle"] = self.get_page_subtitle()

        can_create = (
            ProjectAuthorizationService.get_workable_projects(
                self.request.user
            ).exists()
        )
        context["page_action_label"] = "Nouvelle OPR" if can_create else None
        context["page_action_icon"] = "plus" if can_create else None
        context["page_action_url"] = (
            self.get_create_url() if can_create else None
        )
        return context


class OprListByProjectView(OprListView):
    """Liste des OPR d'un projet accessible."""

    def get_project(self) -> Project:
        if not hasattr(self, "_project"):
            self._project = get_object_or_404(
                ProjectAccessService.get_accessible_projects(
                    self.request.user
                ),
                pk=self.kwargs["project_pk"],
            )
        return self._project

    def get_opr_scope(self):
        return super().get_opr_scope().filter(project=self.get_project())

    def get_return_url(self) -> str:
        return self.request.get_full_path()

    def get_create_project(self) -> Project:
        return self.get_project()

    def get_page_title(self) -> str:
        return "OPR du projet"

    def get_page_subtitle(self) -> str:
        project = self.get_project()
        return f"{project.reference} — {project.name}"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        project = self.get_project()
        context["project"] = project
        context["current_project"] = project
        context["is_project_context"] = True
        context["page_back_url"] = reverse(
            "projects:workspace",
            kwargs={"pk": project.pk},
        )
        context["page_back_label"] = "Retour au projet"

        if not ProjectAuthorizationService.can_work_on_project(
            user=self.request.user,
            project=project,
        ):
            context["page_action_label"] = None
            context["page_action_icon"] = None
            context["page_action_url"] = None

        return context


class OprCreateView(UserPassesTestMixin, EPCreateView):
    model = Opr
    form_class = OprForm
    definition = OPR_FORM_DEFINITION
    template_name = "edf/form/view.html"

    def test_func(self):
        return ProjectAuthorizationService.get_workable_projects(
            self.request.user
        ).exists()

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["user"] = self.request.user
        return kwargs

    def get_return_url(self):
        candidate = self.request.GET.get("next")
        if candidate and url_has_allowed_host_and_scheme(
            candidate,
            allowed_hosts={self.request.get_host()},
            require_https=self.request.is_secure(),
        ):
            return candidate
        return reverse("opr:list")

    def get_success_url(self):
        return self.get_return_url()

    def get_cancel_url(self):
        return self.get_return_url()

    def get_initial(self):
        initial = super().get_initial()
        project_pk = self.request.GET.get("project")
        if project_pk:
            project = (
                ProjectAuthorizationService.get_workable_projects(
                    self.request.user
                )
                .filter(pk=project_pk, is_active=True)
                .first()
            )
            if project is not None:
                initial["project"] = project
        return initial

    def form_valid(self, form):
        response = super().form_valid(form)
        messages.success(self.request, "L'OPR a été créée avec succès.")
        return response


class OprUpdateView(EPUpdateView):
    model = Opr
    form_class = OprForm
    definition = OPR_FORM_DEFINITION
    template_name = "opr/opr_form.html"

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["user"] = self.request.user
        return kwargs

    def get_queryset(self):
        return Opr.objects.filter(
            project__in=ProjectAccessService.get_accessible_projects(
                self.request.user
            ),
        ).select_related("project", "responsible", "plan_document")

    def can_edit_object(self) -> bool:
        return ProjectAuthorizationService.can_work_on_project(
            user=self.request.user,
            project=self.object.project,
        )

    def get_return_url(self):
        candidate = self.request.GET.get("next")
        if candidate and url_has_allowed_host_and_scheme(
            candidate,
            allowed_hosts={self.request.get_host()},
            require_https=self.request.is_secure(),
        ):
            return candidate
        return reverse("opr:list")

    def get_success_url(self):
        return self.get_return_url()

    def get_cancel_url(self):
        return self.get_return_url()

    def form_valid(self, form):
        response = super().form_valid(form)
        messages.success(self.request, "L'OPR a été modifiée avec succès.")
        return response

