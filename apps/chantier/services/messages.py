

from __future__ import annotations

from django.core.exceptions import ValidationError
from django.db.models import (
    Exists,
    OuterRef,
    Prefetch,
    Q,
    Subquery,
)
from django.utils import timezone

from apps.communications.models import (
    CommunicationConversation,
    CommunicationMessage,
    CommunicationMessageRecipient,
    CommunicationMessageUserDeletion,
)
from apps.projects.models import (
    Project,
    ProjectMembership,
)
from apps.projects.services.access import (
    ProjectAccessService,
)
from apps.users.models import User


class ChantierMessageService:
    """
    Accès aux conversations internes visibles dans Chantier.

    Les conversations sont personnelles : elles ne dépendent pas
    du chantier courant. Lors d'un nouvel envoi, les destinataires
    doivent néanmoins partager au moins un projet actif avec l'auteur.
    """

    @classmethod
    def get_message_projects(
        cls,
        *,
        user: User,
    ):
        """
        Projets auxquels l'utilisateur participe réellement.

        Ils constituent les seuls contextes disponibles lors de la
        création d'un nouveau message depuis Chantier.
        """

        accessible_projects = (
            ProjectAccessService.get_accessible_projects(
                user,
            )
        )

        membership_project_ids = (
            ProjectMembership.objects
            .filter(
                user=user,
                is_active=True,
                project__in=accessible_projects,
            )
            .values_list(
                "project_id",
                flat=True,
            )
        )

        return (
            accessible_projects
            .filter(
                pk__in=membership_project_ids,
            )
            .order_by(
                "reference",
                "name",
            )
            .distinct()
        )

    @classmethod
    def get_message_recipients(
        cls,
        *,
        user: User,
        project: Project | None = None,
    ):
        """
        Participants actifs pouvant recevoir un message.

        Si un projet est choisi, le destinataire doit en être membre.
        Sans projet, il doit partager au moins un projet avec l'auteur.
        """

        projects = cls.get_message_projects(
            user=user,
        )

        if project is not None:
            projects = projects.filter(
                pk=project.pk,
            )

        recipient_ids = (
            ProjectMembership.objects
            .filter(
                project__in=projects,
                is_active=True,
                user__is_active=True,
            )
            .exclude(
                user=user,
            )
            .values_list(
                "user_id",
                flat=True,
            )
        )

        return (
            User.objects
            .filter(
                pk__in=recipient_ids,
                is_active=True,
            )
            .select_related(
                "company",
            )
            .order_by(
                "last_name",
                "first_name",
                "email",
            )
            .distinct()
        )

    @classmethod
    def validate_new_message_recipients(
        cls,
        *,
        user: User,
        recipients,
        project: Project | None = None,
    ) -> None:
        """
        Vérifie côté serveur que tous les destinataires sont autorisés.
        """

        allowed_recipient_ids = set(
            cls.get_message_recipients(
                user=user,
                project=project,
            ).values_list(
                "pk",
                flat=True,
            )
        )

        selected_recipient_ids = {
            recipient.pk
            for recipient in recipients
        }

        if not selected_recipient_ids:
            raise ValidationError(
                "Sélectionnez au moins un destinataire."
            )

        if not selected_recipient_ids.issubset(
            allowed_recipient_ids,
        ):
            if project is not None:
                raise ValidationError(
                    "Chaque destinataire doit participer "
                    "au projet sélectionné."
                )

            raise ValidationError(
                "Chaque destinataire doit partager au moins "
                "un projet actif avec vous."
            )

    @classmethod
    def get_conversations(
        cls,
        *,
        user: User,
    ):
        """
        Conversations auxquelles l'utilisateur participe.
        """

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
            .exclude(message__user_deletions__user=user)
        )

        messages = (
            CommunicationMessage.objects
            .filter(
                is_active=True,
            )
            .filter(Q(author=user) | Q(recipients__user=user, recipients__channel=CommunicationMessageRecipient.Channel.INTERNAL))
            .exclude(user_deletions__user=user)
            .select_related(
                "author",
            )
            .distinct()
            .order_by(
                "-created_at",
            )
        )

        return (
            CommunicationConversation.objects
            .filter(
                is_active=True,
            )
            .annotate(
                has_unread=Exists(
                    unread_recipients,
                ),
                last_message_at=Subquery(
                    messages.filter(conversation_id=OuterRef("pk"))
                    .order_by("-created_at").values("created_at")[:1]
                ),
            )
            .filter(last_message_at__isnull=False)
            .prefetch_related(
                "projects",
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
        conversation_pk,
    ) -> CommunicationConversation | None:
        return (
            cls.get_conversations(
                user=user,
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
        user: User,
    ):
        return (
            conversation.messages
            .filter(
                is_active=True,
            )
            .filter(Q(author=user) | Q(recipients__user=user, recipients__channel=CommunicationMessageRecipient.Channel.INTERNAL))
            .annotate(personal_deleted=Exists(CommunicationMessageUserDeletion.objects.filter(user=user, message_id=OuterRef("pk"))))
            .distinct()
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
            )
            .exclude(message__user_deletions__user=user)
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
        ).exclude(message__user_deletions__user=user).update(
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
                recipients__user=user,
                recipients__channel=CommunicationMessageRecipient.Channel.INTERNAL,
            )
            .exclude(
                author=user,
            )
            .exclude(user_deletions__user=user)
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
