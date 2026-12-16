



from __future__ import annotations

import re

from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.db import transaction
from django.db.models import Exists, OuterRef, Q
from django.http import (
    FileResponse,
    Http404,
    HttpRequest,
    JsonResponse,
)
from django.shortcuts import get_object_or_404
from django.template.loader import render_to_string
from django.utils import timezone
from django.views import View
from django.views.generic import TemplateView

from apps.communications.models import (
    CommunicationConversation,
    CommunicationMessage,
    CommunicationMessageAttachment,
    CommunicationMessageRecipient,
)
from apps.communications.services import CommunicationService
from apps.communications.recipient_scope import CommunicationRecipientScope
from apps.projects.services.access import ProjectAccessService
from apps.users.models import User
from apps.documents.storage import get_document_storage


class CommunicationRecipientsView(LoginRequiredMixin, View):
    def get(self, request):
        project_id = request.GET.get("project", "").strip()
        environment_id = request.GET.get("environment", "").strip() or None
        try:
            project = None
            if project_id:
                try:
                    project = CommunicationRecipientScope.projects(user=request.user).filter(pk=project_id).first()
                except (ValidationError, ValueError):
                    project = None
                if project is None:
                    raise ValidationError("Ce projet n'est pas accessible.")
            recipients = CommunicationRecipientScope.recipients(user=request.user, project=project, environment_id=environment_id)
            response = JsonResponse({"recipients": [{"id": str(u.pk), "label": str(u)} for u in recipients]})
        except ValidationError as error:
            response = JsonResponse({"error": error.messages[0]}, status=400)
        response["Cache-Control"] = "private, no-store"
        return response


class CommunicationInboxView(
    LoginRequiredMixin,
    TemplateView,
):
    """
    Vue pleine page conservée comme point d'accès secondaire.

    Le volet droit constitue l'accès habituel à la messagerie.
    """

    template_name = "communications/inbox.html"

    def get_context_data(
        self,
        **kwargs,
    ):
        context = super().get_context_data(
            **kwargs,
        )

        context["conversations"] = (
            CommunicationConversation.objects
            .filter(
                is_active=True,
            )
            .annotate(has_visible_message=Exists(
                CommunicationMessage.objects.filter(conversation_id=OuterRef("pk"), is_active=True)
                .filter(Q(author=self.request.user) | Q(recipients__user=self.request.user, recipients__channel=CommunicationMessageRecipient.Channel.INTERNAL))
                .exclude(user_deletions__user=self.request.user)
            ))
            .filter(has_visible_message=True)
            .prefetch_related(
                "projects",
            )
            .distinct()
            .order_by(
                "-updated_at",
                "-created_at",
            )
        )

        return context


class CommunicationMessageCreateView(
    LoginRequiredMixin,
    View,
):
    """
    Création d'un message personnel depuis le volet global.

    Les destinataires internes sont des utilisateurs actifs
    de la même société que l'expéditeur.

    Les projets constituent seulement un contexte facultatif.
    """

    http_method_names = [
        "post",
    ]

    def post(
        self,
        request: HttpRequest,
        *args,
        **kwargs,
    ) -> JsonResponse:
        internal_ids = request.POST.getlist(
            "internal_recipients"
        )
        project_ids = [value for value in request.POST.getlist("projects") if value.strip()]

        try:
            projects = self.get_projects(
                project_ids=project_ids,
            )

            if len(project_ids) > 1:
                raise ValidationError("Sélectionnez un seul projet au maximum.")
            internal_recipients = list(User.objects.filter(pk__in=internal_ids, is_active=True))

            if (
                len(internal_recipients)
                != len(set(internal_ids))
            ):
                raise ValidationError(
                    {
                        "recipients": (
                            "Un ou plusieurs destinataires "
                            "internes ne sont pas autorisés."
                        ),
                    }
                )

            if len(projects) != len(set(project_ids)):
                raise ValidationError(
                    {
                        "projects": (
                            "Un ou plusieurs projets "
                            "ne sont pas accessibles."
                        ),
                    }
                )

            if internal_recipients:
                CommunicationRecipientScope.validate_recipients(
                    user=request.user, recipients=internal_recipients,
                    project=projects[0] if projects else None,
                    environment_id=request.POST.get("environment") or None,
                )

            recipient_purposes = {}
            external_emails = {}
            for field, purpose in (("external_to", "ACTION"), ("external_cc", "INFORMATION")):
                raw = request.POST.get(field, "")
                if len(raw) > 2540:
                    raise ValidationError("La liste des adresses e-mail est trop longue.")
                for value in re.split(r"[,;\n]+", raw):
                    email = value.strip().lower()
                    if not email:
                        continue
                    validate_email(email)
                    if email in external_emails and external_emails[email] != purpose:
                        raise ValidationError("Une adresse ne peut pas être à la fois en À et en CC.")
                    external_emails[email] = purpose
            if len(external_emails) > 10:
                raise ValidationError("Dix adresses e-mail maximum sont autorisées.")
            recipient_purposes.update(external_emails)
            confirmed = request.POST.get("confirm_external_files") == "on"
            if external_emails and (request.FILES.getlist("attachments") or request.POST.getlist("document_versions")) and not confirmed:
                raise ValidationError("Confirmez l'envoi des pièces jointes à l'extérieur.")

            for recipient in internal_recipients:
                recipient_purposes[
                    str(recipient.pk)
                ] = (
                    request.POST.get(
                        (
                            "recipient_purpose_"
                            f"{recipient.pk}"
                        ),
                        (
                            CommunicationMessageRecipient
                            .Purpose
                            .INFORMATION
                        ),
                    )
                    or (
                        CommunicationMessageRecipient
                        .Purpose
                        .INFORMATION
                    )
                )

            with transaction.atomic():
                conversation = (
                    CommunicationService
                    .create_conversation(
                        author=request.user,
                        title=(
                            request.POST.get(
                                "subject",
                                "",
                            )
                            or ""
                        ),
                        projects=projects,
                    )
                )

                message = (
                    CommunicationService
                    .send_message(
                        conversation=conversation,
                        author=request.user,
                        subject=(
                            request.POST.get(
                                "subject",
                                "",
                            )
                            or ""
                        ),
                        body=(
                            request.POST.get(
                                "body",
                                "",
                            )
                            or ""
                        ),
                        internal_recipients=(
                            internal_recipients
                        ),
                        direct_email_recipients=list(external_emails),
                        allow_cross_company_internal=True,
                        recipient_purposes=(
                            recipient_purposes
                        ),
                        uploaded_files=request.FILES.getlist(
                            "attachments",
                        ),
                        document_version_ids=request.POST.getlist("document_versions"),
                        confirm_external_files=confirmed,
                    )
                )

        except ValidationError as error:
            return JsonResponse(
                {
                    "ok": False,
                    "error": self.get_validation_message(
                        error
                    ),
                },
                status=400,
            )

        message = (
            CommunicationMessage.objects
            .select_related(
                "author",
                "imported_by",
                "conversation",
            )
            .prefetch_related(
                "conversation__projects",
                "attachments",
                "recipients",
                "recipients__user",
                "recipients__external_participant",
            )
            .get(
                pk=message.pk,
            )
        )

        return JsonResponse(
            {
                "ok": True,
                "message": {
                    "id": str(message.pk),
                    "html": render_to_string(
                        "communications/message.html",
                        {
                            "message": message,
                            "request": request,
                        },
                        request=request,
                    ),
                },
            }
        )

    def get_internal_recipients(
        self,
        *,
        recipient_ids: list[str],
    ) -> list[User]:
        if not recipient_ids:
            return []

        return list(
            User.objects
            .filter(
                pk__in=recipient_ids,
                company=self.request.user.company,
                is_active=True,
            )
            .exclude(
                pk=self.request.user.pk,
            )
            .order_by(
                "last_name",
                "first_name",
            )
        )

    def get_projects(
        self,
        *,
        project_ids: list[str],
    ) -> list:
        if not project_ids:
            return []

        return list(
            CommunicationRecipientScope
            .projects(user=self.request.user)
            .filter(
                pk__in=project_ids,
            )
            .order_by(
                "reference",
            )
        )

    @staticmethod
    def get_validation_message(
        error: ValidationError,
    ) -> str:
        if hasattr(
            error,
            "message_dict",
        ):
            messages = []

            for values in (
                error.message_dict.values()
            ):
                messages.extend(values)

            if messages:
                return " ".join(
                    str(message)
                    for message in messages
                )

        return " ".join(
            str(message)
            for message in error.messages
        )


class CommunicationMarkReadView(
    LoginRequiredMixin,
    View,
):
    """
    Marque comme lus les messages internes personnels
    non lus de l'utilisateur connecté.
    """

    http_method_names = [
        "post",
    ]

    def post(
        self,
        request: HttpRequest,
        *args,
        **kwargs,
    ) -> JsonResponse:
        updated_count = (
            CommunicationMessageRecipient.objects
            .filter(
                user=request.user,
                channel=(
                    CommunicationMessageRecipient
                    .Channel
                    .INTERNAL
                ),
                read_at__isnull=True,
                message__is_active=True,
                message__conversation__is_active=True,
            )
            .exclude(message__user_deletions__user=request.user)
            .update(
                status=(
                    CommunicationMessageRecipient
                    .Status
                    .READ
                ),
                read_at=timezone.now(),
            )
        )

        return JsonResponse(
            {
                "ok": True,
                "marked_read": updated_count,
            }
        )


class CommunicationAttachmentDownloadView(
    LoginRequiredMixin,
    View,
):
    """
    Téléchargement sécurisé d'une pièce jointe.

    L'auteur ou un destinataire interne du message
    peut télécharger la pièce jointe.
    """

    http_method_names = [
        "get",
    ]

    def get(
        self,
        request: HttpRequest,
        *args,
        **kwargs,
    ):
        attachment = get_object_or_404(
            CommunicationMessageAttachment.objects
            .select_related(
                "message",
                "message__conversation",
            )
            .filter(
                Q(
                    message__author=request.user,
                )
                | Q(
                    message__recipients__user=request.user,
                    message__recipients__channel=CommunicationMessageRecipient.Channel.INTERNAL,
                )
            )
            .filter(message__is_active=True, message__conversation__is_active=True)
            .exclude(message__user_deletions__user=request.user)
            .distinct(),
            pk=self.kwargs["pk"],
        )

        if attachment.document_version_id:
            version = attachment.document_version
            if (version.document.trashed_at is not None or not ProjectAccessService.can_access_project(user=request.user, project=version.document.project)):
                raise Http404("Le document joint n'est pas disponible.")
            try:
                file_handle = get_document_storage().open(version.storage_key)
            except (FileNotFoundError, OSError):
                raise Http404("Le document joint est introuvable.")
            return FileResponse(file_handle, as_attachment=True, filename=version.original_filename, content_type=version.mime_type or "application/octet-stream")

        if not attachment.uploaded_file:
            raise Http404(
                "Le fichier joint n'est pas disponible."
            )

        try:
            file_handle = (
                attachment.uploaded_file.open(
                    "rb"
                )
            )

        except (
            FileNotFoundError,
            OSError,
        ) as error:
            raise Http404(
                "Le fichier joint est introuvable."
            ) from error

        return FileResponse(
            file_handle,
            as_attachment=True,
            filename=(
                attachment.original_filename
                or "piece-jointe"
            ),
            content_type=(
                attachment.mime_type
                or "application/octet-stream"
            ),
        )
