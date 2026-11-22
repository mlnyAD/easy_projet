

from urllib.parse import urlencode
from uuid import UUID

from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme
from django.views import View
from django.views.generic import ListView

from apps.catalogs.models import CatalogValue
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
from framework.integrations.django.views import EPCreateView, EPUpdateView
from framework.integrations.django.viewmodel import (
    DjangoListViewModelBuilder,
)
from framework.runtime import EPList, ListPage

from .models import Opr, OprReserve, OprReserveComment
from .reserve_form_definition import OPR_RESERVE_FORM_DEFINITION
from .reserve_forms import (
    OprReserveCommentForm,
    OprReserveCompanyFormSet,
    OprReserveForm,
)
from .reserve_lists import OPR_RESERVE_LIST_DEFINITION


class OprReserveListView(
    EPListSortingMixin,
    EPListPreferencesMixin,
    EPListPaginationMixin,
    ListView,
):
    """Liste des réserves d'une OPR accessible."""

    model = OprReserve
    template_name = "opr/opr_reserve_list.html"
    context_object_name = "reserves"
    list_definition = OPR_RESERVE_LIST_DEFINITION

    status_parameter = "status"
    responsible_parameter = "responsible"
    activity_parameter = "activity"
    activity_all = "all"
    activity_active = "active"
    activity_inactive = "inactive"
    activity_values = (activity_all, activity_active, activity_inactive)

    def get_opr(self) -> Opr:
        if not hasattr(self, "_opr"):
            self._opr = get_object_or_404(
                Opr.objects.select_related("project", "responsible").filter(
                    project__in=ProjectAccessService.get_accessible_projects(
                        self.request.user
                    )
                ),
                pk=self.kwargs["opr_pk"],
            )
        return self._opr

    def get_sort_field_map(self) -> dict[str, str]:
        sort_field_map = super().get_sort_field_map()
        sort_field_map.update(
            {
                "status": "status__sort_order",
                "responsible": "responsible__last_name",
            }
        )
        return sort_field_map

    def get_reserve_scope(self):
        return OprReserve.objects.filter(opr=self.get_opr()).select_related(
            "opr",
            "opr__project",
            "author",
            "status",
            "responsible",
            "plan_document",
        )

    def get_filter_statuses(self):
        status_ids = self.get_reserve_scope().values_list(
            "status_id",
            flat=True,
        )
        return CatalogValue.objects.filter(pk__in=status_ids).order_by(
            "sort_order",
            "label",
        )

    def get_filter_responsibles(self):
        responsible_ids = (
            self.get_reserve_scope()
            .exclude(responsible__isnull=True)
            .values_list("responsible_id", flat=True)
        )
        return User.objects.filter(pk__in=responsible_ids).order_by(
            "last_name",
            "first_name",
        )

    def get_status_filter(self) -> int | None:
        raw_status_id = self.request.GET.get(self.status_parameter, "").strip()
        if not raw_status_id:
            return None
        try:
            status_id = int(raw_status_id)
        except ValueError:
            return None
        if not self.get_filter_statuses().filter(pk=status_id).exists():
            return None
        return status_id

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
        queryset = self.get_reserve_scope()
        status_id = self.get_status_filter()
        if status_id is not None:
            queryset = queryset.filter(status_id=status_id)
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

    def get_create_url(self) -> str:
        return (
            f"{reverse('opr:reserve-create', kwargs={'opr_pk': self.get_opr().pk})}?"
            f"{urlencode({'next': self.get_return_url()})}"
        )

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
        opr = self.get_opr()
        context.update(
            {
                "list_view": list_view,
                "list": list_view,
                "list_definition": self.get_list_definition(),
                "visible_column_identifiers": visible_column_identifiers,
                "can_save_list_preferences": self.request.user.is_authenticated,
                "sort_by": sort_by,
                "sort_descending": sort_descending,
                "filter_statuses": self.get_filter_statuses(),
                "filter_responsibles": self.get_filter_responsibles(),
                "status_filter": self.get_status_filter(),
                "responsible_filter": self.get_responsible_filter(),
                "reserve_activity": self.get_activity_filter(),
                "list_filters_template": "opr/opr_reserve_list_filters.html",
                "row_actions_template": "opr/opr_reserve_actions.html",
                "return_url": self.get_return_url(),
                "opr": opr,
                "project": opr.project,
                "page_title": "Réserves de l'OPR",
                "page_subtitle": (
                    f"{opr.reference} — {opr.project.reference} — "
                    f"{opr.project.name}"
                ),
                "page_back_url": reverse(
                    "opr:update",
                    kwargs={"pk": opr.pk},
                ),
                "page_back_label": "Retour à l'OPR",
            }
        )
        can_create = ProjectAuthorizationService.can_work_on_project(
            user=self.request.user,
            project=opr.project,
        )
        context["page_action_label"] = "Nouvelle réserve" if can_create else None
        context["page_action_icon"] = "plus" if can_create else None
        context["page_action_url"] = self.get_create_url() if can_create else None
        return context


class OprReserveFormMixin:
    def get_return_url(self):
        candidate = self.request.GET.get("next")
        if candidate and url_has_allowed_host_and_scheme(
            candidate,
            allowed_hosts={self.request.get_host()},
            require_https=self.request.is_secure(),
        ):
            return candidate

        opr = getattr(self, "object", None)
        if opr is not None and getattr(opr, "opr_id", None):
            return reverse("opr:reserve-list", kwargs={"opr_pk": opr.opr_id})

        return reverse("opr:list")

    def get_success_url(self):
        return self.get_return_url()

    def get_cancel_url(self):
        return self.get_return_url()

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["user"] = self.request.user
        return kwargs

    def get_company_formset(self, *, data=None, instance=None, project=None):
        if instance is None:
            instance = self.object
        return OprReserveCompanyFormSet(
            data=data,
            instance=instance,
            prefix="companies",
            project=project,
        )

    def get_formsets(self, *, django_form, context):
        if "formsets" in context:
            return context["formsets"]
        selected_opr = self._get_form_opr(django_form=django_form)
        data = self.request.POST if self.request.method == "POST" else None
        return {
            "companies": self.get_company_formset(
                data=data,
                instance=django_form.instance,
                project=selected_opr.project if selected_opr else None,
            ),
        }

    @staticmethod
    def _get_form_opr(*, django_form):
        if django_form.is_bound:
            opr_id = django_form.data.get(django_form.add_prefix("opr"))
        elif django_form.instance.opr_id:
            return django_form.instance.opr
        else:
            opr_id = django_form.initial.get("opr")

        if isinstance(opr_id, Opr):
            return opr_id
        if not opr_id:
            return None
        return django_form.fields["opr"].queryset.filter(pk=opr_id).first()

    def form_valid(self, form):
        selected_opr = form.cleaned_data["opr"]
        company_formset = self.get_company_formset(
            data=self.request.POST,
            instance=form.instance,
            project=selected_opr.project,
        )
        if not company_formset.is_valid():
            return self.render_to_response(
                self.get_context_data(
                    form=form,
                    formsets={"companies": company_formset},
                )
            )

        with transaction.atomic():
            self.object = form.save(commit=False)
            if self.object._state.adding:
                self.object.author = self.request.user
            self.object.save()

            company_formset.instance = self.object
            company_formset.save()

        messages.success(self.request, self.success_message)
        return redirect(self.get_success_url())

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        reserve = getattr(self, "object", None)
        if reserve is None or reserve.pk is None:
            context["reserve_comments"] = ()
            context["comment_form"] = None
            context["can_add_comment"] = False
            return context

        context["reserve_comments"] = reserve.comments.select_related(
            "author"
        ).all()
        can_edit = ProjectAuthorizationService.can_work_on_project(
            user=self.request.user,
            project=reserve.opr.project,
        )
        context["can_add_comment"] = can_edit
        context["comment_form"] = OprReserveCommentForm() if can_edit else None
        context["comment_create_url"] = reverse(
            "opr:reserve-comment-create",
            kwargs={"pk": reserve.pk},
        )
        return context


class OprReserveCreateView(
    UserPassesTestMixin,
    OprReserveFormMixin,
    EPCreateView,
):
    model = OprReserve
    form_class = OprReserveForm
    definition = OPR_RESERVE_FORM_DEFINITION
    template_name = "opr/opr_reserve_form.html"
    success_message = "La réserve a été créée avec succès."

    def get_opr(self):
        if not hasattr(self, "_opr"):
            self._opr = get_object_or_404(
                Opr.objects.select_related("project").filter(
                    project__in=ProjectAuthorizationService.get_workable_projects(
                        self.request.user
                    )
                ),
                pk=self.kwargs["opr_pk"],
            )
        return self._opr

    def test_func(self):
        return ProjectAuthorizationService.can_work_on_project(
            user=self.request.user,
            project=self.get_opr().project,
        )

    def get_initial(self):
        initial = super().get_initial()
        initial["opr"] = self.get_opr()
        return initial

    def get_return_url(self):
        candidate = self.request.GET.get("next")
        if candidate and url_has_allowed_host_and_scheme(
            candidate,
            allowed_hosts={self.request.get_host()},
            require_https=self.request.is_secure(),
        ):
            return candidate
        return reverse(
            "opr:reserve-list",
            kwargs={"opr_pk": self.get_opr().pk},
        )


class OprReserveUpdateView(OprReserveFormMixin, EPUpdateView):
    model = OprReserve
    form_class = OprReserveForm
    definition = OPR_RESERVE_FORM_DEFINITION
    template_name = "opr/opr_reserve_form.html"
    success_message = "La réserve a été modifiée avec succès."

    def get_queryset(self):
        return OprReserve.objects.filter(
            opr__project__in=ProjectAccessService.get_accessible_projects(
                self.request.user
            )
        ).select_related("opr", "opr__project", "author", "status", "responsible")

    def can_edit_object(self) -> bool:
        return ProjectAuthorizationService.can_work_on_project(
            user=self.request.user,
            project=self.object.opr.project,
        )


class OprReserveCommentCreateView(LoginRequiredMixin, View):
    """Ajoute un commentaire de suivi à une réserve modifiable."""

    def post(self, request, *, pk):
        reserve = get_object_or_404(
            OprReserve.objects.select_related("opr", "opr__project").filter(
                opr__project__in=ProjectAccessService.get_accessible_projects(
                    request.user
                )
            ),
            pk=pk,
        )
        if not ProjectAuthorizationService.can_work_on_project(
            user=request.user,
            project=reserve.opr.project,
        ):
            raise PermissionDenied

        form = OprReserveCommentForm(request.POST)
        if form.is_valid():
            comment = form.save(commit=False)
            comment.reserve = reserve
            comment.author = request.user
            comment.full_clean()
            comment.save()
            messages.success(request, "Le commentaire a été ajouté.")
        else:
            messages.error(request, "Le commentaire n'a pas pu être ajouté.")

        update_url = reverse("opr:reserve-update", kwargs={"pk": reserve.pk})
        next_url = request.POST.get("next", "").strip()
        if next_url:
            update_url = f"{update_url}?{urlencode({'next': next_url})}"

        return redirect(update_url)
