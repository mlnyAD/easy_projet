from __future__ import annotations

from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import PermissionDenied
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse
from django.views.generic import ListView

from framework.integrations.django.list_view import EPListViewMixin

from .forms import CommercialVersionForm
from .lists import COMMERCIAL_VERSION_LIST_DEFINITION
from .models import CommercialVersion
from .services.info import get_database_updates, get_software_info


def _can_manage(user) -> bool:
    return bool(user.is_authenticated and user.is_system_admin)


class VersionsView(LoginRequiredMixin, EPListViewMixin, ListView):
    """
    Consultation des versions : liste des versions commerciales,
    version logicielle et mises à jour de la base de données.

    Lecture seule, sauf pour l'administrateur système (création et
    correction des versions commerciales).
    """

    model = CommercialVersion
    template_name = "versions/versions.html"
    context_object_name = "commercial_versions"
    list_definition = COMMERCIAL_VERSION_LIST_DEFINITION
    list_filters_template = "versions/version_list_filters.html"
    row_actions_template = "versions/version_actions.html"

    search_parameter = "q"

    # Formulaire de la fenêtre de saisie (administrateur système).
    dialog_form: CommercialVersionForm | None = None
    dialog_instance: CommercialVersion | None = None

    def get_row_actions_template(self) -> str | None:
        if _can_manage(self.request.user):
            return self.row_actions_template

        return None

    def get_search_term(self) -> str:
        return self.request.GET.get(self.search_parameter, "").strip()

    def get_queryset(self):
        queryset = super().get_queryset()

        term = self.get_search_term()
        if term:
            queryset = queryset.filter(
                Q(version__icontains=term) | Q(changes__icontains=term)
            )

        return queryset

    def get_sort_descending(self) -> bool:
        if self.sort_direction_parameter not in self.request.GET:
            return True

        return super().get_sort_descending()

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)

        can_manage = _can_manage(self.request.user)

        context.update(
            {
                "page_title": "Versions",
                "page_back_url": reverse("home"),
                "page_back_label": "Retour à l’accueil",
                "page_subtitle": (
                    "Versions commerciales, version logicielle et "
                    "mises à jour de la base de données."
                ),
                "software": get_software_info(),
                "database_updates": get_database_updates(),
                "can_manage_versions": can_manage,
                "search_term": self.get_search_term(),
            }
        )

        if can_manage:
            context["page_action_label"] = "Nouvelle version commerciale"
            context["page_action_icon"] = "plus"
            context["page_action_url"] = reverse("versions:create")

            form = self.dialog_form
            if form is not None:
                instance = self.dialog_instance
                context["version_form"] = form
                context["open_version_dialog"] = True
                context["version_dialog_title"] = (
                    f"Modifier la version {instance.version}"
                    if instance
                    else "Nouvelle version commerciale"
                )
                context["version_form_action"] = (
                    reverse("versions:update", args=[instance.pk])
                    if instance
                    else reverse("versions:create")
                )

        return context


class CommercialVersionEditView(VersionsView):
    """
    Saisie d'une version commerciale dans la fenêtre de la page
    Versions (création, ou correction si ``pk`` est fourni).
    """

    http_method_names = ["get", "post"]

    def dispatch(self, request, *args, **kwargs):
        if request.user.is_authenticated and not _can_manage(request.user):
            raise PermissionDenied

        return super().dispatch(request, *args, **kwargs)

    def get_instance(self) -> CommercialVersion | None:
        pk = self.kwargs.get("pk")

        if pk is None:
            return None

        return get_object_or_404(CommercialVersion, pk=pk)

    def get(self, request, *args, **kwargs):
        self.dialog_instance = self.get_instance()
        self.dialog_form = CommercialVersionForm(
            instance=self.dialog_instance
        )

        return super().get(request, *args, **kwargs)

    def post(self, request, *args, **kwargs):
        self.dialog_instance = self.get_instance()
        form = CommercialVersionForm(
            request.POST,
            instance=self.dialog_instance,
        )

        if form.is_valid():
            creating = self.dialog_instance is None
            version = form.save(commit=False)
            if creating:
                version.created_by = request.user
            version.save()

            messages.success(
                request,
                (
                    f"Version commerciale {version.version} enregistrée."
                    if creating
                    else f"Version commerciale {version.version} modifiée."
                ),
            )

            return redirect(reverse("versions:list"))

        self.dialog_form = form
        response = super().get(request, *args, **kwargs)
        response.status_code = 400

        return response
