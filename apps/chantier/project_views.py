

from __future__ import annotations

from django.conf import settings
from django.contrib.auth.mixins import LoginRequiredMixin
from django.http import Http404
from django.views.generic import TemplateView

from apps.documents.models import Document, DocumentVersion
from apps.meetings.models import Meeting
from apps.projects.models import ProjectMembership
from apps.projects.services.geocoding import (
    ProjectGeocodingError,
    ProjectGeocodingService,
)

from .views import ChantierProjectContextMixin


class ChantierSelectedProjectMixin(
    ChantierProjectContextMixin,
):
    """
    Sécurise les écrans liés à un chantier sélectionné.

    Une page détaillée ne peut être ouverte que pour le chantier
    actuellement choisi dans la session Chantier.
    """

    project = None

    def dispatch(self, request, *args, **kwargs):
        project = self.get_current_project()

        if (
            project is None
            or project.pk != kwargs["project_pk"]
        ):
            raise Http404

        self.project = project

        return super().dispatch(
            request,
            *args,
            **kwargs,
        )

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)

        context["current_project"] = self.project
        context["project"] = self.project

        return context


class ChantierProjectPhotoView(
    LoginRequiredMixin,
    ChantierSelectedProjectMixin,
    TemplateView,
):
    """Photo de présentation du chantier, en lecture seule."""

    template_name = "chantier/project_photo.html"


class ChantierProjectLocationView(
    LoginRequiredMixin,
    ChantierSelectedProjectMixin,
    TemplateView,
):
    """Localisation Google Maps d'un chantier."""

    template_name = "chantier/project_location.html"

    @staticmethod
    def build_address(project) -> str:
        address_parts = (
            project.address_1,
            project.address_2,
            project.address_3,
            project.postal_code,
            project.city,
            project.country,
        )

        return ", ".join(
            part.strip()
            for part in address_parts
            if part and part.strip()
        )

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)

        project = self.project
        location_error = None

        if (
            project.latitude is None
            or project.longitude is None
        ):
            try:
                ProjectGeocodingService.geocode_and_save(
                    project
                )
                project.refresh_from_db(
                    fields=[
                        "latitude",
                        "longitude",
                    ]
                )
            except ProjectGeocodingError as exc:
                location_error = str(exc)

        context.update(
            {
                "project_address": self.build_address(project),
                "location_error": location_error,
                "google_maps_api_key": (
                    settings.GOOGLE_MAPS_API_KEY
                ),
            }
        )

        return context


class ChantierProjectParticipantsView(
    LoginRequiredMixin,
    ChantierSelectedProjectMixin,
    TemplateView,
):
    """Participants actifs du chantier."""

    template_name = "chantier/project_participants.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)

        context["participants"] = (
            ProjectMembership.objects
            .filter(
                project=self.project,
                is_active=True,
            )
            .select_related(
                "user",
                "role",
            )
            .order_by(
                "user__last_name",
                "user__first_name",
            )
        )

        return context


class ChantierProjectMeetingsView(
    LoginRequiredMixin,
    ChantierSelectedProjectMixin,
    TemplateView,
):
    """Réunions actives du chantier, en lecture seule."""

    template_name = "chantier/project_meetings.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)

        context["meetings"] = (
            Meeting.objects
            .filter(
                project=self.project,
                is_active=True,
            )
            .select_related(
                "organizer",
                "status",
            )
            .prefetch_related(
                "participants__participant",
            )
            .order_by(
                "-scheduled_at",
                "reference",
            )
        )

        return context


class ChantierProjectPhotoAlbumView(
    LoginRequiredMixin,
    ChantierSelectedProjectMixin,
    TemplateView,
):
    """Album des photos déjà présentes dans la GED du chantier."""

    template_name = "chantier/project_photo_album.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)

        context["photos"] = (
            Document.objects
            .filter(
                project=self.project,
                trashed_at__isnull=True,
                current_version__technical_type=(
                    DocumentVersion.TechnicalType.IMAGE
                ),
            )
            .select_related(
                "folder",
                "current_version",
            )
            .order_by(
                "-current_version__created_at",
                "-created_at",
            )
        )

        return context


class ChantierProjectDocumentsView(
    LoginRequiredMixin,
    ChantierSelectedProjectMixin,
    TemplateView,
):
    """
    Liste documentaire simplifiée du chantier.

    L'utilisateur consulte ou télécharge les documents existants ;
    aucune fonction de gestion documentaire n'est proposée ici.
    """

    template_name = "chantier/project_documents.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)

        context["documents"] = (
            Document.objects
            .filter(
                project=self.project,
                trashed_at__isnull=True,
                current_version__isnull=False,
            )
            .select_related(
                "folder",
                "current_version",
                "document_type",
            )
            .order_by(
                "folder__name",
                "title",
            )
        )

        return context