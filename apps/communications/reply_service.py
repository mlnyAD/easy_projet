from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Q

from apps.communications.models import CommunicationMessage, CommunicationMessageRecipient
from apps.communications.recipient_scope import CommunicationRecipientScope
from apps.communications.services import CommunicationService


class CommunicationReplyService:
    """Prépare une réponse à un message visible et vérifie son envoi."""

    @staticmethod
    def visible_message(*, user, message_id):
        if not user.is_active:
            raise ValidationError("Message indisponible.")
        try:
            message = (CommunicationMessage.objects.filter(
                is_active=True, conversation__is_active=True,
            ).filter(
                Q(author=user) | Q(recipients__user=user, recipients__channel=CommunicationMessageRecipient.Channel.INTERNAL)
            ).exclude(user_deletions__user=user).select_related("conversation", "author").distinct().filter(pk=message_id).first())
        except (ValidationError, ValueError, TypeError):
            message = None
        if message is None:
            raise ValidationError("Message indisponible.")
        return message

    @classmethod
    def original_internal_recipients(cls, *, user, message_id, environment_id=None):
        """Retourne les correspondants du message avec leur disponibilité actuelle."""
        message = cls.visible_message(user=user, message_id=message_id)
        projects = list(message.conversation.projects.all()[:2])
        if len(projects) > 1:
            raise ValidationError("Cette ancienne conversation concerne plusieurs projets ; créez un nouveau message.")
        allowed = set(CommunicationRecipientScope.recipients(
            user=user, project=projects[0] if projects else None,
            environment_id=environment_id,
        ).values_list("pk", flat=True))
        correspondents = {}
        if message.author_id and message.author_id != user.pk:
            correspondents[message.author_id] = message.author
        for recipient in message.recipients.select_related("user").filter(
            channel=CommunicationMessageRecipient.Channel.INTERNAL,
            user__isnull=False,
        ):
            if recipient.user_id != user.pk:
                correspondents[recipient.user_id] = recipient.user
        return [
            {"user": correspondent, "available": correspondent.pk in allowed}
            for correspondent in correspondents.values()
        ]

    @classmethod
    @transaction.atomic
    def send(cls, *, user, message_id, body, internal_recipients=(),
             direct_email_recipients=(), recipient_purposes=None,
             environment_id=None, uploaded_files=(), document_version_ids=(),
             confirm_external_files=False):
        original = cls.visible_message(user=user, message_id=message_id)
        projects = list(original.conversation.projects.all()[:2])
        if len(projects) > 1:
            raise ValidationError("Cette ancienne conversation concerne plusieurs projets ; créez un nouveau message.")
        recipients = list(internal_recipients)
        emails = list(direct_email_recipients)
        uploads = list(uploaded_files)
        documents = list(document_version_ids)
        if recipients:
            CommunicationRecipientScope.validate_recipients(
                user=user, recipients=recipients,
                project=projects[0] if projects else None,
                environment_id=environment_id,
            )
        if emails and (uploads or documents) and not confirm_external_files:
            raise ValidationError("Confirmez l'envoi des pièces jointes à l'extérieur.")
        return CommunicationService.send_message(
            conversation=original.conversation, author=user, body=body,
            subject=original.subject, internal_recipients=recipients,
            direct_email_recipients=emails, recipient_purposes=recipient_purposes,
            allow_cross_company_internal=True, uploaded_files=uploads,
            document_version_ids=documents,
            confirm_external_files=confirm_external_files,
        )
