

from __future__ import annotations

from django.contrib import messages
from django.contrib.auth.mixins import (
    LoginRequiredMixin,
)
from django.core.exceptions import ValidationError
from django.db import transaction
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

        try:
            ChantierMessageService.validate_new_message_recipients(
                user=request.user,
                recipients=recipients,
                project=project,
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
                    allow_cross_company_internal=True,
                    uploaded_files=request.FILES.getlist(
                        "attachments",
                    ),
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
            "Votre message a été envoyé.",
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