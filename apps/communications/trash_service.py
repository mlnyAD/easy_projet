from django.db import transaction
from django.db.models import Q
from django.http import Http404
from django.utils import timezone

from apps.communications.models import CommunicationMessage, CommunicationMessageRecipient, CommunicationMessageUserDeletion


class CommunicationTrashService:
    """Gestion privée de l'état de suppression d'un message."""

    @staticmethod
    def accessible_messages(*, user):
        if not user.is_authenticated or not user.is_active:
            return CommunicationMessage.objects.none()
        return CommunicationMessage.objects.filter(
            Q(author=user) | Q(recipients__user=user, recipients__channel=CommunicationMessageRecipient.Channel.INTERNAL),
            is_active=True,
            conversation__is_active=True,
        ).distinct()

    @classmethod
    def trash(cls, *, user):
        if not user.is_authenticated or not user.is_active:
            return CommunicationMessageUserDeletion.objects.none()
        accessible_ids = cls.accessible_messages(user=user).values("pk")
        return CommunicationMessageUserDeletion.objects.filter(
            user=user, permanently_deleted_at__isnull=True, message_id__in=accessible_ids,
        ).select_related("message", "message__author", "message__conversation").order_by("-trashed_at", "pk")

    @classmethod
    @transaction.atomic
    def move_to_trash(cls, *, user, message_id):
        cls._lock_accessible_message(user=user, message_id=message_id)
        state = CommunicationMessageUserDeletion.objects.filter(message_id=message_id, user=user).first()
        if state is not None:
            if state.permanently_deleted_at is not None:
                raise Http404
            return state
        return CommunicationMessageUserDeletion.objects.create(message_id=message_id, user=user, trashed_at=timezone.now())

    @classmethod
    @transaction.atomic
    def restore(cls, *, user, message_id):
        cls._lock_accessible_message(user=user, message_id=message_id)
        state = CommunicationMessageUserDeletion.objects.filter(message_id=message_id, user=user, permanently_deleted_at__isnull=True).first()
        if state is None:
            raise Http404
        state.delete()

    @classmethod
    @transaction.atomic
    def delete_permanently(cls, *, user, message_id):
        cls._lock_accessible_message(user=user, message_id=message_id)
        state = CommunicationMessageUserDeletion.objects.filter(message_id=message_id, user=user, permanently_deleted_at__isnull=True).first()
        if state is None:
            raise Http404
        state.permanently_deleted_at = timezone.now()
        state.save(update_fields=["permanently_deleted_at"])

    @classmethod
    @transaction.atomic
    def empty_trash(cls, *, user):
        """Masque définitivement les messages de la corbeille personnelle.

        Le périmètre est celui de la liste de corbeille, toutes pages confondues.
        Les messages et les états des autres utilisateurs restent inchangés.
        """
        ids = cls.trash(user=user).values("pk")
        return CommunicationMessageUserDeletion.objects.filter(
            pk__in=ids, user=user, permanently_deleted_at__isnull=True,
        ).update(permanently_deleted_at=timezone.now())

    @classmethod
    def _lock_accessible_message(cls, *, user, message_id):
        # PostgreSQL ne permet pas FOR UPDATE sur DISTINCT ; verrouillage ciblé ensuite.
        if not cls.accessible_messages(user=user).filter(pk=message_id).exists():
            raise Http404
        message = CommunicationMessage.objects.select_for_update(of=("self",)).filter(pk=message_id, is_active=True, conversation__is_active=True).first()
        if message is None:
            raise Http404
        return message
