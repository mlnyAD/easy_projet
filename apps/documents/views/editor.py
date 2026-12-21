

from __future__ import annotations

from django.contrib.auth.mixins import (
    LoginRequiredMixin,
)
from django.http import (
    Http404,
    HttpResponseForbidden,
    JsonResponse,
)
from django.shortcuts import (
    get_object_or_404,
    render,
)
from django.urls import reverse
from django.views import View
from django.utils.http import (
    url_has_allowed_host_and_scheme,
)
from apps.documents.integrations import (
    DocumentCapability,
    DocumentIntegrationResolver,
)
from apps.documents.models import DocumentVersion
from apps.documents.services import (
    DocumentEditLockService,
)
from apps.projects.services.access import (
    ProjectAccessService,
)
from apps.projects.services.authorization import (
    ProjectAuthorizationService,
)


class DocumentEditorView(
    LoginRequiredMixin,
    View,
):
    """
    Ouvre une version documentaire dans l'éditeur configuré
    pour la société du projet.
    """

    template_name = (
        "documents/document_editor.html"
    )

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
                "document__current_version",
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

        if (
            document.current_version_id
            != version.pk
        ):
            raise Http404(
                "Cette version n'est plus "
                "la version courante du document."
            )

        company = document.project.company

        can_work_on_project = (
            ProjectAuthorizationService
            .can_work_on_project(
                user=request.user,
                project=document.project,
            )
        )

        read_only_due_to_lock = False
        read_only_due_to_permission = False
        edit_lock_owner = None
        heartbeat_url = None

        if can_work_on_project:
            lock_result = (
                DocumentEditLockService.acquire(
                    document=document,
                    version=version,
                    user=request.user,
                )
            )

            if lock_result.acquired:
                capability = (
                    DocumentCapability.OFFICE_EDIT
                )

                heartbeat_url = reverse(
                    "documents:version-edit-lock-refresh",
                    kwargs={
                        "version_id": version.pk,
                    },
                )
            else:
                capability = (
                    DocumentCapability.OFFICE_VIEW
                )

                read_only_due_to_lock = True
                edit_lock_owner = lock_result.owner
        else:
            capability = (
                DocumentCapability.OFFICE_VIEW
            )

            read_only_due_to_permission = True

        resolver = DocumentIntegrationResolver()

        try:
            resolved = (
                resolver.resolve_configured_for_company(
                    version=version,
                    capability=capability,
                    company=company,
                )
            )
        except LookupError as exc:
            raise Http404(
                "Aucun éditeur compatible "
                "n'est configuré pour ce document."
            ) from exc

        return_path = self.get_return_path(
            request,
            document=document,
        )

        return_url = request.build_absolute_uri(
            return_path
        )
        
        editor = resolved.adapter.open(
            version=version,
            capability=capability,
            user=request.user,
            return_url=return_url,
            integration=resolved.external_integration,
        )

        return render(
            request,
            self.template_name,
            {
                "document": document,
                "version": version,
                "editor": editor,
                "onlyoffice_api_url": (
                    editor["api_url"]
                ),
                "onlyoffice_config": (
                    editor["config"]
                ),
                "read_only_due_to_lock": (
                    read_only_due_to_lock
                ),
                "read_only_due_to_permission": (
                    read_only_due_to_permission
                ),
                "edit_lock_owner": (
                    edit_lock_owner
                ),
                "edit_lock_heartbeat_url": (
                    heartbeat_url
                ),
                "editor_return_url": return_path,
            },
        )
    
    def get_return_path(
        self,
        request,
        *,
        document,
    ) -> str:
        """
        Retourne une destination sûre après fermeture de l'éditeur.

        Sans paramètre next, conserve le retour historique vers
        le dossier documentaire Bureau.
        """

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
            next_path
            and url_has_allowed_host_and_scheme(
                next_path,
                allowed_hosts={request.get_host()},
                require_https=request.is_secure(),
            )
        ):
            return next_path

        return default_path


class DocumentEditLockRefreshView(
    LoginRequiredMixin,
    View,
):
    """
    Renouvelle le verrou d'édition détenu par
    l'utilisateur connecté.
    """

    http_method_names = [
        "post",
    ]

    def post(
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
                "document__current_version",
            )
            .filter(
                document__project__in=(
                    accessible_projects
                ),
            ),
            pk=version_id,
        )

        document = version.document

        if not (
            ProjectAuthorizationService
            .can_work_on_project(
                user=request.user,
                project=document.project,
            )
        ):
            return HttpResponseForbidden(
                "Vous ne pouvez pas modifier ce document."
            )

        if (
            document.current_version_id
            != version.pk
        ):
            return JsonResponse(
                {
                    "ok": False,
                    "reason": "version_not_current",
                },
                status=409,
            )

        refreshed = (
            DocumentEditLockService.refresh(
                document=document,
                user=request.user,
            )
        )

        if not refreshed:
            return JsonResponse(
                {
                    "ok": False,
                    "reason": "lock_not_owned",
                },
                status=409,
            )

        return JsonResponse(
            {
                "ok": True,
            }
        )