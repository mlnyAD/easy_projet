from __future__ import annotations

from collections.abc import Iterable, Mapping
from uuid import UUID

from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.db import transaction
from django.db.models import Q
from apps.communications.models import (
    CommunicationConversation,
    CommunicationMessage,
    CommunicationMessageRecipient,
    CommunicationMessageAttachment,
)
from apps.projects.models import (
    Project,
    ProjectExternalParticipant,
    ProjectMembership,
)
from apps.users.models import User
from apps.documents.models import DocumentVersion
from apps.projects.services.access import ProjectAccessService


class CommunicationService:
    """Création des messages et de leurs distributions."""

    @classmethod
    @transaction.atomic
    def send_message(
        cls,
        *,
        conversation: CommunicationConversation,
        author: User,
        body: str,
        internal_recipients: Iterable[User] = (),
        external_recipients: Iterable[
            ProjectExternalParticipant
        ] = (),
        direct_email_recipients: Iterable[str] = (),
        subject: str = "",
        recipient_purposes: Mapping[str, str] | None = None,
        allow_cross_company_internal: bool = False,
        uploaded_files: Iterable = (),
        document_version_ids: Iterable[str] = (),
        confirm_external_files: bool = False,
    ) -> CommunicationMessage:
        internal = cls._unique_users(internal_recipients)
        external = cls._unique_external_participants(external_recipients)
        direct_emails = cls._unique_email_addresses(direct_email_recipients)
        uploaded_files = list(uploaded_files)
        document_version_ids = list(document_version_ids)
        if (external or direct_emails) and document_version_ids and not confirm_external_files:
            raise ValidationError("Confirmez l'envoi des pièces jointes à l'extérieur.")
        uploaded_size = sum(getattr(uploaded, "size", 0) or 0 for uploaded in uploaded_files)
        if (external or direct_emails) and uploaded_size > 20 * 1024 * 1024:
            raise ValidationError("Les pièces jointes envoyées par e-mail ne doivent pas dépasser 20 Mo au total.")
        cls._validate_recipients(
            internal=internal,
            external=external,
            direct_emails=direct_emails,
        )
        cls._validate_body(body)
        cls._validate_internal_recipients(
            author=author,
            recipients=internal,
            allow_cross_company=(
                allow_cross_company_internal
            ),
        )

        cls._validate_external_recipients(
            conversation=conversation,
            recipients=external,
        )

        message = CommunicationMessage(
            conversation=conversation,
            origin=CommunicationMessage.Origin.INTERNAL,
            author=author,
            subject=(subject or "").strip(),
            body=body.strip(),
        )
        message.full_clean()
        message.save()
        cls._create_internal_distributions(message, internal, recipient_purposes)
        cls._create_external_distributions(message, external, recipient_purposes)
        cls._create_direct_email_distributions(message, direct_emails, recipient_purposes)
        cls._create_document_attachments(
            message=message, author=author, recipients=internal,
            external=external, direct_emails=direct_emails,
            version_ids=document_version_ids,
            uploaded_size=uploaded_size,
        )
        cls._create_uploaded_attachments(
            message=message,
            author=author,
            uploaded_files=uploaded_files,
        )
        return message

    @staticmethod
    def _create_document_attachments(*, message, author, recipients, external, direct_emails, version_ids, uploaded_size):
        raw_ids = list(version_ids)
        if not raw_ids:
            return
        if len(raw_ids) > 20:
            raise ValidationError("Vous pouvez joindre au maximum 20 documents GED.")
        try:
            ids = {UUID(str(item)) for item in raw_ids}
        except (ValueError, TypeError, AttributeError):
            raise ValidationError("Une pièce jointe documentaire est invalide.")
        versions = list(DocumentVersion.objects.select_related("document", "document__project").filter(
            pk__in=ids,
            document__project__in=ProjectAccessService.get_accessible_projects(author),
            document__trashed_at__isnull=True,
            technical_type=DocumentVersion.TechnicalType.IMAGE,
        ).filter(document__project__in=message.conversation.projects.all()))
        if len(versions) != len(ids):
            raise ValidationError("Choisissez des photos accessibles appartenant à un projet lié au message.")
        if (external or direct_emails) and uploaded_size + sum(version.file_size for version in versions) > 20 * 1024 * 1024:
            raise ValidationError("Les pièces jointes envoyées par e-mail ne doivent pas dépasser 20 Mo au total.")
        for version in versions:
            if any(not ProjectAccessService.can_access_project(user=recipient, project=version.document.project) for recipient in recipients):
                raise ValidationError("Un destinataire n'a pas accès au projet de la photo sélectionnée.")
            attachment = CommunicationMessageAttachment(message=message, document_version=version, uploaded_by=author, original_filename=version.original_filename, mime_type=version.mime_type, file_size=version.file_size)
            attachment.full_clean()
            attachment.save()

    @classmethod
    @transaction.atomic
    def create_conversation(
        cls,
        *,
        author: User,
        title: str,
        projects: Iterable[Project] = (),
    ) -> CommunicationConversation:
        conversation = CommunicationConversation(
            title=(title or "").strip(),
            created_by=author,
        )
        conversation.full_clean()
        conversation.save()
        project_list = list({project.pk: project for project in projects}.values())
        if project_list:
            conversation.projects.add(*project_list)
        return conversation

    @classmethod
    def send_project_message(cls, **kwargs) -> CommunicationMessage:
        """Façade conservée pour les appels existants."""
        return cls.send_message(**kwargs)

    @staticmethod
    def _validate_body(body: str) -> None:
        if not isinstance(body, str) or not body.strip():
            raise ValidationError({"body": "Le message ne peut pas être vide."})

    @staticmethod
    def _validate_recipients(*, internal, external, direct_emails) -> None:
        if not internal and not external and not direct_emails:
            raise ValidationError({"recipients": "Au moins un destinataire doit être renseigné."})

    @staticmethod
    def _validate_internal_recipients(
        *,
        author: User,
        recipients: list[User],
        allow_cross_company: bool = False,
    ) -> None:
        invalid = [
            recipient
            for recipient in recipients
            if (
                not recipient.is_active
                or (
                    not allow_cross_company
                    and recipient.company_id
                    != author.company_id
                )
            )
        ]

        if invalid:
            raise ValidationError(
                {
                    "recipients": (
                        "Les destinataires internes doivent être "
                        "des utilisateurs actifs de la même société."
                    ),
                }
            )
            
    @staticmethod
    def _validate_external_recipients(*, conversation, recipients) -> None:
        project_ids = set(conversation.projects.values_list("pk", flat=True))
        for recipient in recipients:
            if not recipient.is_active or not recipient.email:
                raise ValidationError({"recipients": "Chaque intervenant externe doit être actif et avoir une adresse email."})
            if recipient.project_id not in project_ids:
                raise ValidationError({"recipients": "Un intervenant externe doit appartenir à un projet lié à la conversation."})

    @classmethod
    def _create_internal_distributions(cls, message, recipients, purposes) -> None:
        for recipient in recipients:
            distribution = CommunicationMessageRecipient(
                message=message,
                user=recipient,
                channel=CommunicationMessageRecipient.Channel.INTERNAL,
                purpose=cls._purpose_for(str(recipient.pk), purposes),
            )
            distribution.full_clean()
            distribution.save()

    @classmethod
    def _create_external_distributions(cls, message, recipients, purposes) -> None:
        for recipient in recipients:
            distribution = CommunicationMessageRecipient(
                message=message,
                external_participant=recipient,
                destination_email=recipient.email,
                channel=CommunicationMessageRecipient.Channel.EMAIL,
                purpose=cls._purpose_for(str(recipient.pk), purposes),
            )
            distribution.full_clean()
            distribution.save()

    @classmethod
    def _create_direct_email_distributions(cls, message, recipients, purposes) -> None:
        for recipient in recipients:
            distribution = CommunicationMessageRecipient(
                message=message,
                destination_email=recipient,
                channel=CommunicationMessageRecipient.Channel.EMAIL,
                purpose=cls._purpose_for(recipient, purposes),
            )
            distribution.full_clean()
            distribution.save()

    @staticmethod
    def _purpose_for(recipient_id: str, purposes: Mapping[str, str] | None) -> str:
        value = (purposes or {}).get(recipient_id, CommunicationMessageRecipient.Purpose.INFORMATION)
        if value not in CommunicationMessageRecipient.Purpose.values:
            raise ValidationError({"purpose": "Le type de diffusion est invalide."})
        return value

    @staticmethod
    def _unique_users(recipients: Iterable[User]) -> list[User]:
        return list({recipient.pk: recipient for recipient in recipients}.values())

    @staticmethod
    def _unique_external_participants(recipients: Iterable[ProjectExternalParticipant]) -> list[ProjectExternalParticipant]:
        return list({recipient.pk: recipient for recipient in recipients}.values())

    @staticmethod
    def _unique_email_addresses(recipients: Iterable[str]) -> list[str]:
        result = []
        seen = set()
        for value in recipients:
            email = (value or "").strip().lower()
            if not email:
                continue
            validate_email(email)
            if email not in seen:
                seen.add(email)
                result.append(email)
        return result
    
    @classmethod
    @transaction.atomic
    def send_internal_message(
        cls,
        *,
        conversation: CommunicationConversation,
        author: User,
        body: str,
        recipients: Iterable[User],
        subject: str = "",
        recipient_purposes: Mapping[str, str] | None = None,
    ) -> CommunicationMessage:
        return cls.send_project_message(
            conversation=conversation,
            author=author,
            subject=subject,
            body=body,
            internal_recipients=recipients,
            recipient_purposes=recipient_purposes,
        )

    @classmethod
    @transaction.atomic
    def send_email_message(
        cls,
        *,
        conversation: CommunicationConversation,
        author: User,
        body: str,
        recipients: Iterable[ProjectExternalParticipant],
        subject: str = "",
        recipient_purposes: Mapping[str, str] | None = None,
    ) -> CommunicationMessage:
        return cls.send_project_message(
            conversation=conversation,
            author=author,
            subject=subject,
            body=body,
            external_recipients=recipients,
            recipient_purposes=recipient_purposes,
        )    

    @classmethod
    @transaction.atomic
    def send_project_member_message(
        cls,
        *,
        project: Project,
        author: User,
        recipient: User,
        subject: str,
        body: str,
        conversation: CommunicationConversation | None = None,
    ) -> CommunicationMessage:
        """
        Envoie un message interne dans le contexte d'un projet.

        Une conversation existante est réutilisée pour préserver
        l'historique des échanges.
        """

        cls._validate_active_project_member(
            project=project,
            user=author,
            field_name="author",
        )

        cls._validate_active_project_member(
            project=project,
            user=recipient,
            field_name="recipients",
        )

        if conversation is None:
            conversation = cls.create_conversation(
                author=author,
                title=subject,
                projects=[project],
            )
        else:
            cls._validate_project_conversation(
                project=project,
                conversation=conversation,
                user=author,
            )

        return cls.send_message(
            conversation=conversation,
            author=author,
            subject=conversation.title or subject,
            body=body,
            internal_recipients=[recipient],
            recipient_purposes={
                str(recipient.pk): (
                    CommunicationMessageRecipient
                    .Purpose
                    .ACTION
                ),
            },
            allow_cross_company_internal=True,
        )
        
    @staticmethod
    def _validate_project_conversation(
        *,
        project: Project,
        conversation: CommunicationConversation,
        user: User,
    ) -> None:
        if (
            not conversation.is_active
            or not conversation.projects.filter(
                pk=project.pk,
            ).exists()
        ):
            raise ValidationError(
                {
                    "conversation": (
                        "La conversation doit être liée "
                        "au chantier courant."
                    ),
                }
            )

        is_participant = (
            conversation.messages
            .filter(
                Q(author=user)
                | Q(recipients__user=user),
            )
            .exists()
        )

        if not is_participant:
            raise ValidationError(
                {
                    "conversation": (
                        "L'utilisateur ne participe pas "
                        "à cette conversation."
                    ),
                }
            )
    
    @staticmethod
    def _validate_project_conversation(
        *,
        project: Project,
        conversation: CommunicationConversation,
        user: User,
    ) -> None:
        if (
            not conversation.is_active
            or not conversation.projects.filter(
                pk=project.pk,
            ).exists()
        ):
            raise ValidationError(
                {
                    "conversation": (
                        "La conversation doit être liée au "
                        "chantier courant."
                    ),
                }
            )

        is_participant = (
            conversation.messages
            .filter(
                Q(
                    author=user,
                )
                | Q(
                    recipients__user=user,
                )
            )
            .exists()
        )

        if not is_participant:
            raise ValidationError(
                {
                    "conversation": (
                        "L'utilisateur ne participe pas à cette "
                        "conversation."
                    ),
                }
            )
            
    @staticmethod
    def _validate_active_project_member(
        *,
        project: Project,
        user: User,
        field_name: str,
    ) -> None:
        is_project_member = (
            ProjectMembership.objects
            .filter(
                project=project,
                user=user,
                is_active=True,
                user__is_active=True,
            )
            .exists()
        )

        if not is_project_member:
            raise ValidationError(
                {
                    field_name: (
                        "L'utilisateur doit être un participant "
                        "actif du projet."
                    ),
                }
            )
            
    @staticmethod
    def _create_uploaded_attachments(
        *,
        message: CommunicationMessage,
        author: User,
        uploaded_files: Iterable,
    ) -> None:
        for uploaded_file in uploaded_files:
            attachment = CommunicationMessageAttachment(
                message=message,
                uploaded_file=uploaded_file,
                original_filename=uploaded_file.name,
                mime_type=(
                    uploaded_file.content_type
                    or ""
                ),
                file_size=uploaded_file.size,
                uploaded_by=author,
            )
            attachment.full_clean()
            attachment.save()
