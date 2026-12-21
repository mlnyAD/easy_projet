

from __future__ import annotations

from django.contrib.auth.mixins import (
    LoginRequiredMixin,
)
from django.http import Http404
from django.shortcuts import (
    get_object_or_404,
    render,
)
from django.urls import reverse
from django.utils.http import (
    url_has_allowed_host_and_scheme,
)
from django.views import View

from apps.documents.integrations import (
    DocumentCapability,
    DocumentIntegrationResolver,
)
from apps.documents.models import (
    DocumentVersion,
)
from apps.projects.services.access import (
    ProjectAccessService,
)


class DocumentCadViewerView(
    LoginRequiredMixin,
    View,
):
    """
    Ouvre une version CAO dans CADViewer.
    """

    template_name = (
        "documents/document_cadviewer.html"
    )

    def get_return_path(
        self,
        request,
        *,
        document,
    ) -> str:
        default_path = reverse(
            "documents:folder",
            kwargs={
                "project_id": document.project_id,
                "folder_id": document.folder_id,
            },
        )

        next_path = request.GET.get(
            "next",
            "",
        ).strip()

        if (
            next_path.startswith("/")
            and not next_path.startswith("//")
        ):
            return next_path

        if (
            next_path
            and url_has_allowed_host_and_scheme(
                next_path,
                allowed_hosts={request.get_host()},
                require_https=request.is_secure(),
            )
        ):
            return next_path

        return default_path
    
    def get(
        self,
        request,
        *,
        version_id,
    ):
        accessible_projects = (
            ProjectAccessService
            .get_accessible_projects(
                request.user
            )
        )

        version = get_object_or_404(
            DocumentVersion.objects
            .select_related(
                "document",
                "document__project",
                "document__project__company",
            )
            .filter(
                document__project__in=(
                    accessible_projects
                ),
                document__trashed_at__isnull=True,
            ),
            pk=version_id,
        )

        document = version.document

        company = document.project.company

        resolver = DocumentIntegrationResolver()

        try:
            resolved = (
                resolver.resolve_configured_for_company(
                    version=version,
                    capability=(
                        DocumentCapability.CAD_VIEW
                    ),
                    company=company,
                )
            )
        except LookupError as exc:
            raise Http404(
                "Aucun visualiseur CAO compatible "
                "n'est configuré pour ce document."
            ) from exc

        viewer = resolved.adapter.open(
            version=version,
            capability=DocumentCapability.CAD_VIEW,
            user=request.user,
            integration=resolved.external_integration,
        )

        return render(
            request,
            self.template_name,
            {
                "document": document,
                "version": version,
                "viewer": viewer,
                "viewer_return_url": (
                    self.get_return_path(
                        request,
                        document=document,
                    )
                ),
            },
        )