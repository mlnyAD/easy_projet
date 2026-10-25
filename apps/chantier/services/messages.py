

from __future__ import annotations

from django.db.models import (
    Exists,
    Max,
    OuterRef,
    Prefetch,
    Q,
)
from django.utils import timezone

from apps.communications.models import (
    CommunicationConversation,
    CommunicationMessage,
    CommunicationMessageRecipient,
)
from apps.projects.models import Project
from apps.users.models import User


class ChantierMessageService:
    """
    Accès aux conversations internes du chantier courant.

    Un utilisateur voit uniquement les conversations auxquelles il
    participe, dans le contexte du projet sélectionné.
    """

    @classmethod
    def get_conversations(
        cls,
        *,
        user: User,
        project: Project,
    ):
        unread_recipients = (
            CommunicationMessageRecipient.objects
            .filter(
                user=user,
                channel=(
                    CommunicationMessageRecipient
                    .Channel
                    .INTERNAL
                ),
                read_at__isnull=True,
                message__is_active=True,
                message__conversation_id=OuterRef("pk"),
            )
        )

        messages = (
            CommunicationMessage.objects
            .filter(
                is_active=True,
            )
            .select_related(
                "author",
            )
            .order_by(
                "-created_at",
            )
        )

        return (
            CommunicationConversation.objects
            .filter(
                is_active=True,
                projects=project,
                messages__is_active=True,
            )
            .filter(
                Q(
                    messages__author=user,
                )
                | Q(
                    messages__recipients__user=user,
                )
            )
            .annotate(
                has_unread=Exists(
                    unread_recipients,
                ),
                last_message_at=Max(
                    "messages__created_at",
                ),
            )
            .prefetch_related(
                Prefetch(
                    "messages",
                    queryset=messages,
                    to_attr="chantier_messages",
                ),
            )
            .distinct()
            .order_by(
                "-last_message_at",
                "-created_at",
            )
        )

    @classmethod
    def get_conversation(
        cls,
        *,
        user: User,
        project: Project,
        conversation_pk,
    ) -> CommunicationConversation | None:
        return (
            cls.get_conversations(
                user=user,
                project=project,
            )
            .filter(
                pk=conversation_pk,
            )
            .first()
        )

    @staticmethod
    def get_conversation_messages(
        *,
        conversation: CommunicationConversation,
    ):
        return (
            conversation.messages
            .filter(
                is_active=True,
            )
            .select_related(
                "author",
            )
            .prefetch_related(
                "recipients__user",
                "attachments",
            )
            .order_by(
                "created_at",
            )
        )

    @staticmethod
    def get_unread_count(
        *,
        user: User,
        project: Project,
    ) -> int:
        return (
            CommunicationMessageRecipient.objects
            .filter(
                user=user,
                channel=(
                    CommunicationMessageRecipient
                    .Channel
                    .INTERNAL
                ),
                read_at__isnull=True,
                message__is_active=True,
                message__conversation__is_active=True,
                message__conversation__projects=project,
            )
            .distinct()
            .count()
        )

    @staticmethod
    def mark_conversation_as_read(
        *,
        conversation: CommunicationConversation,
        user: User,
    ) -> None:
        CommunicationMessageRecipient.objects.filter(
            user=user,
            channel=(
                CommunicationMessageRecipient
                .Channel
                .INTERNAL
            ),
            read_at__isnull=True,
            message__conversation=conversation,
            message__is_active=True,
        ).update(
            status=(
                CommunicationMessageRecipient
                .Status
                .READ
            ),
            read_at=timezone.now(),
        )

    @staticmethod
    def get_reply_recipient(
        *,
        conversation: CommunicationConversation,
        user: User,
    ) -> User | None:
        message = (
            conversation.messages
            .filter(
                is_active=True,
                author__isnull=False,
                author__is_active=True,
            )
            .exclude(
                author=user,
            )
            .select_related(
                "author",
            )
            .order_by(
                "-created_at",
            )
            .first()
        )

        if message is None:
            return None

        return message.author