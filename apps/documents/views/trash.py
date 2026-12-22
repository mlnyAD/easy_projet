

from __future__ import annotations

from django.contrib.auth.mixins import LoginRequiredMixin
from django.utils.http import url_has_allowed_host_and_scheme
from django.urls import reverse
from django.views.generic import ListView


from apps.documents.lists import DOCUMENT_TRASH_LIST_DEFINITION
from apps.documents.models import Document
from apps.documents.views.mixins import (
    ProjectDocumentAccessMixin,
)
from apps.projects.services.authorization import (
    ProjectAuthorizationService,
)


from framework.integrations.django.list_view import EPListViewMixin


class DocumentTrashListView(
    LoginRequiredMixin,
    ProjectDocumentAccessMixin,
    EPListViewMixin,
    ListView,
):
    """Liste des documents source placés dans la corbeille."""

    model = Document
    template_name = "documents/document_trash.html"
    context_object_name = "documents"

    list_definition = DOCUMENT_TRASH_LIST_DEFINITION

    def get_queryset(self):
        project = self.get_project()

        return (
            super()
            .get_queryset()
            .filter(
                project=project,
                is_doe_generated=False,
                trashed_at__isnull=False,
            )
            .select_related(
                "folder",
                "current_version",
                "trashed_by",
            )
        )

    def get_sort_descending(self) -> bool:
        if self.sort_direction_parameter not in self.request.GET:
            return True

        return super().get_sort_descending()

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)

        project = self.get_project()
        can_work_on_project = (
            ProjectAuthorizationService.can_work_on_project(
                user=self.request.user,
                project=project,
            )
        )

        can_permanently_delete_document = (
            ProjectAuthorizationService
            .can_permanently_delete_document(
                user=self.request.user,
                project=project,
            )
        )

        context.update(
            {
                "page_title": "Corbeille",
                "page_subtitle": (
                    f"{project.reference} — {project.name}"
                    + ("" if can_work_on_project else " (lecture seule)")
                ),
                "page_back_label": "Documentation",
                "page_back_url": (
                    self.get_return_url()
                    or reverse("documents:explorer", args=[project.pk])
                ),
                "project": project,
                "can_work_on_project": can_work_on_project,
                "can_permanently_delete_document": (
                    can_permanently_delete_document
                ),
                "return_url": self.get_return_url(),
            }
        )

        return context
    
    def get_row_actions_template(self) -> str | None:
        if ProjectAuthorizationService.can_work_on_project(
            user=self.request.user,
            project=self.get_project(),
        ):
            return "documents/document_trash_actions.html"

        return None

    def get_return_url(self) -> str | None:
        candidate = (
            self.request.GET.get("next")
            or ""
        ).strip()

        if (
            candidate
            and url_has_allowed_host_and_scheme(
                candidate,
                allowed_hosts={self.request.get_host()},
                require_https=self.request.is_secure(),
            )
        ):
            return candidate

        return None