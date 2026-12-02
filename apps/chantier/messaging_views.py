

from __future__ import annotations

from uuid import UUID

from django.contrib import messages
from django.contrib.auth.mixins import (
    LoginRequiredMixin,
)
from django.core.exceptions import ValidationError
from django.db import transaction
from django.http import JsonResponse
from django.shortcuts import redirect, render
from django.views import View

from apps.chantier.forms import (
    ChantierNewMessageForm,
)
from apps.chantier.services.messages import (
    ChantierMessageService,
)
from apps.communications.services import (
    CommunicationService,
)


class ChantierMessageRecipientsView(LoginRequiredMixin, View):
    """Participants actifs du projet choisi pour un nouveau message."""

    def get(self, request):
        raw_project = request.GET.get("project", "").strip()
        project = None
        if raw_project:
            try:
                project_id = UUID(raw_project)
            except (TypeError, ValueError, AttributeError):
                return JsonResponse({"error": "Projet invalide."}, status=400)
            project = ChantierMessageService.get_message_projects(user=request.user).filter(pk=project_id).first()
            if project is None:
                return JsonResponse({"error": "Ce projet n'est pas accessible."}, status=404)

        recipients = ChantierMessageService.get_message_recipients(user=request.user, project=project)
        response = JsonResponse({"recipients": [{"id": str(user.pk), "label": str(user)} for user in recipients]})
        response["Cache-Control"] = "private, no-store"
        return response


class ChantierMessageCreateView(
    LoginRequiredMixin,
    View,
):
    """
    Création d'une conversation interne depuis Chantier.
    """

    template_name = "chantier/message_create.html"

    def get(
        self,
        request,
    ):
        return self.render_form(
            request=request,
            form=self.get_form(),
        )

    def post(
        self,
        request,
    ):
        form = self.get_form(
            data=request.POST,
        )

        if not form.is_valid():
            return self.render_form(
                request=request,
                form=form,
            )

        project = form.cleaned_data["project"]
        recipients = form.cleaned_data["recipients"]
        external_emails = form.cleaned_data["external_emails"]

        if external_emails and (request.FILES.getlist("attachments") or request.POST.getlist("document_versions")) and not form.cleaned_data["confirm_external_files"]:
            form.add_error("confirm_external_files", "Confirmez l'envoi des pièces jointes à l'extérieur.")
            return self.render_form(request=request, form=form)

        try:
            if recipients:
                ChantierMessageService.validate_new_message_recipients(
                    user=request.user, recipients=recipients, project=project,
                )

            with transaction.atomic():
                conversation = (
                    CommunicationService.create_conversation(
                        author=request.user,
                        title=form.cleaned_data["subject"],
                        projects=(
                            [project]
                            if project is not None
                            else []
                        ),
                    )
                )

                CommunicationService.send_message(
                    conversation=conversation,
                    author=request.user,
                    subject=form.cleaned_data["subject"],
                    body=form.cleaned_data["body"],
                    internal_recipients=recipients,
                    direct_email_recipients=external_emails,
                    allow_cross_company_internal=True,
                    uploaded_files=request.FILES.getlist(
                        "attachments",
                    ),
                    document_version_ids=request.POST.getlist("document_versions"),
                    confirm_external_files=form.cleaned_data["confirm_external_files"],
                )

        except ValidationError as error:
            form.add_error(
                None,
                error.messages[0],
            )

            return self.render_form(
                request=request,
                form=form,
            )

        messages.success(
            request,
            "Message enregistré ; les e-mails externes sont en attente d’envoi." if external_emails else "Votre message a été envoyé.",
        )

        return redirect(
            "chantier:message-detail",
            conversation_pk=conversation.pk,
        )

    def get_form(
        self,
        *,
        data=None,
    ):
        return ChantierNewMessageForm(
            data=data,
            projects=(
                ChantierMessageService.get_message_projects(
                    user=self.request.user,
                )
            ),
            recipients=(
                ChantierMessageService.get_message_recipients(
                    user=self.request.user,
                )
            ),
        )

    def render_form(
        self,
        *,
        request,
        form,
    ):
        return render(
            request,
            self.template_name,
            {
                "form": form,
            },
        )
