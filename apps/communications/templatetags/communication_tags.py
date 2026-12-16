



from __future__ import annotations

from django import template
from django.db.models import Exists, OuterRef, Q
from django.db.models import F
from apps.documents.models import DocumentVersion

from apps.communications.models import (
    CommunicationConversation,
    CommunicationMessage,
    CommunicationMessageRecipient,
    CommunicationMessageUserDeletion,
)
from apps.projects.services.access import ProjectAccessService
from apps.communications.recipient_scope import CommunicationRecipientScope
from apps.users.models import User

register = template.Library()


@register.inclusion_tag("communications/document_photo_picker.html", takes_context=True)
def communication_photo_picker(context, picker_id, conversation=None):
    request = context.get("request")
    if request is None or not request.user.is_authenticated:
        return {"photos": (), "picker_id": picker_id}
    photos = DocumentVersion.objects.filter(
        document__project__in=ProjectAccessService.get_accessible_projects(request.user),
        document__trashed_at__isnull=True,
        document__current_version_id=F("pk"),
        technical_type=DocumentVersion.TechnicalType.IMAGE,
    ).select_related("document", "document__project").order_by("document__project__reference", "document__title")
    if conversation is not None:
        photos = photos.filter(document__project__in=conversation.projects.all())
    return {"photos": photos, "picker_id": picker_id}


@register.simple_tag(
    takes_context=True,
)
def communication_unread_count(
    context,
) -> int:
    request = context.get("request")

    if (
        request is None
        or not request.user.is_authenticated
    ):
        return 0

    return (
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
        .count()
    )


@register.inclusion_tag(
    "communications/panel.html",
    takes_context=True,
)
def communication_panel(
    context,
    project=None,
):
    """
    Prépare le volet personnel de messagerie.

    Le paramètre ``project`` est conservé pour compatibilité
    avec l'appel existant dans layout/base.html ; il n'est plus
    utilisé pour limiter la messagerie.
    """

    request = context.get("request")

    if (
        request is None
        or not request.user.is_authenticated
    ):
        return {
            "communication_messages": (),
            "communication_conversations": (),
            "communication_internal_recipients": (),
            "communication_projects": (),
        }

    user = request.user

    conversations = (
        CommunicationConversation.objects
        .filter(
            is_active=True,
        )
        .filter(
            Q(messages__author=user)
            | Q(messages__recipients__user=user)
        )
        .select_related(
            "created_by",
        )
        .prefetch_related(
            "projects",
        )
        .distinct()
        .order_by(
            "-updated_at",
            "-created_at",
        )
    )

    messages = (
        user.communication_messages
        .filter(
            is_active=True,
            conversation__is_active=True,
        )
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
        .order_by(
            "created_at",
        )
    )

    received_messages = (
        user.received_communication_messages
        .filter(
            channel=(
                CommunicationMessageRecipient
                .Channel
                .INTERNAL
            ),
            message__is_active=True,
            message__conversation__is_active=True,
        )
        .select_related(
            "message",
            "message__author",
            "message__imported_by",
            "message__conversation",
        )
        .prefetch_related(
            "message__conversation__projects",
            "message__attachments",
            "message__recipients",
            "message__recipients__user",
            "message__recipients__external_participant",
        )
        .order_by(
            "message__created_at",
        )
    )

    visible_message_ids = set(
        messages.values_list(
            "pk",
            flat=True,
        )
    )
    visible_message_ids.update(
        received_messages.values_list(
            "message_id",
            flat=True,
        )
    )

    deletion = CommunicationMessageUserDeletion.objects.filter(user=user, message_id=OuterRef("pk"))
    other_visible = CommunicationMessage.objects.filter(
        conversation_id=OuterRef("conversation_id"), is_active=True,
    ).filter(
        Q(author=user) | Q(recipients__user=user, recipients__channel=CommunicationMessageRecipient.Channel.INTERNAL)
    ).exclude(user_deletions__user=user).exclude(pk=OuterRef("pk"))
    visible_messages = (
        messages.model.objects
        .filter(
            pk__in=visible_message_ids,
        )
        .annotate(personal_deleted=Exists(deletion), has_visible_sibling=Exists(other_visible))
        .filter(Q(personal_deleted=False) | Q(has_visible_sibling=True))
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
        .order_by(
            "created_at",
        )
    )

    internal_recipients = (
        User.objects
        .filter(
            company=user.company,
            is_active=True,
        )
        .exclude(
            pk=user.pk,
        )
        .order_by(
            "last_name",
            "first_name",
        )
    )

    return {
        "request": request,
        "communication_messages": visible_messages,
        "communication_conversations": conversations,
        "communication_internal_recipients": (
            internal_recipients
        ),
        "communication_projects": (
            CommunicationRecipientScope
            .projects(user=user)
            .order_by("reference")
        ),
        "communication_environments": CommunicationRecipientScope.environments(user=user),
        "communication_current_project": project if project and CommunicationRecipientScope.projects(user=user).filter(pk=project.pk).exists() else None,
    }
