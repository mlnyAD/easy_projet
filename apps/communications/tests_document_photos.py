from io import BytesIO
from unittest.mock import patch
from uuid import uuid4

from django.core.exceptions import ValidationError
from django.test import TestCase, override_settings
from django.core import mail
from django.urls import reverse

from apps.catalogs.models import CatalogType, CatalogValue
from apps.companies.models import Company
from apps.core.models import ClientEnvironment
from apps.documents.models import Document, DocumentFolder, DocumentVersion
from apps.communications.models import CommunicationMessageAttachment, CommunicationMessageRecipient
from apps.communications.email_service import CommunicationEmailService
from apps.communications.services import CommunicationService
from apps.chantier.forms import ChantierNewMessageForm
from apps.projects.models import Project
from apps.users.models import User


@override_settings(DEV_AUTO_LOGIN=False)
class CommunicationDocumentPhotosTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        company = Company.objects.create(name="Société photos message")
        ClientEnvironment.objects.create(company=company)
        cls.author = User.objects.create(company=company, email="photo-author@example.com", is_system_admin=True)
        cls.recipient = User.objects.create(company=company, email="photo-recipient@example.com", is_system_admin=True)
        cls.outsider = User.objects.create(company=company, email="photo-outsider@example.com")
        project_catalog = CatalogType.objects.create(code="TEST_PHOTO_MSG_STATUS", label="Statut projet")
        status = CatalogValue.objects.create(catalog_type=project_catalog, code="OPEN", label="Ouvert", sort_order=1)
        lifecycle_catalog = CatalogType.objects.create(code="TEST_PHOTO_MSG_LIFECYCLE", label="Cycle")
        lifecycle = CatalogValue.objects.create(catalog_type=lifecycle_catalog, code="ACTIVE", label="Actif", sort_order=1)
        cls.project = Project.objects.create(company=company, reference="MSG-PHOTO", name="Projet photo", status=status)
        folder = DocumentFolder.objects.create(project=cls.project, name="Photos")
        document = Document.objects.create(project=cls.project, folder=folder, title="Photo annotée", lifecycle=lifecycle, created_by=cls.author)
        cls.version = DocumentVersion.objects.create(document=document, version_number=1, original_filename="photo.png", storage_key=str(uuid4()), mime_type="image/png", file_size=5, checksum="a" * 64, created_by=cls.author)
        document.current_version = cls.version
        document.save(update_fields=["current_version"])

    def conversation(self, projects=None):
        return CommunicationService.create_conversation(author=self.author, title="Photo", projects=projects or [])

    def send(self, conversation, recipient=None):
        return CommunicationService.send_message(conversation=conversation, author=self.author, body="Photo jointe", internal_recipients=[recipient or self.recipient], document_version_ids=[str(self.version.pk)])

    def test_attachment_uses_document_version(self):
        message = self.send(self.conversation([self.project]))
        attachment = message.attachments.get()
        self.assertEqual(attachment.document_version_id, self.version.pk)
        self.assertFalse(attachment.uploaded_file)

    def test_project_must_be_linked(self):
        with self.assertRaises(ValidationError):
            self.send(self.conversation())

    def test_recipient_without_project_access_is_rejected(self):
        with self.assertRaises(ValidationError):
            self.send(self.conversation([self.project]), self.outsider)

    def test_download_checks_project_access_at_download_time(self):
        message = self.send(self.conversation([self.project]))
        attachment = CommunicationMessageAttachment.objects.get(message=message)
        self.client.force_login(self.recipient)
        with patch("apps.communications.views.get_document_storage") as storage:
            stream = BytesIO(b"image")
            storage.return_value.open.return_value = stream
            response = self.client.get(reverse("communications:attachment-download", kwargs={"pk": attachment.pk}))
            self.assertEqual(response.status_code, 200)
            # Fermer le flux de test sans déclencher request_finished au
            # milieu de la transaction partagée par Django TestCase.
            stream.close()
        self.recipient.is_system_admin = False
        self.recipient.save(update_fields=["is_system_admin"])
        response = self.client.get(reverse("communications:attachment-download", kwargs={"pk": attachment.pk}))
        self.assertEqual(response.status_code, 404)

    def test_external_only_form_and_invalid_address(self):
        form = ChantierNewMessageForm(data={"body": "Bonjour", "external_emails": "controle@example.com"}, projects=Project.objects.none(), recipients=User.objects.none())
        self.assertTrue(form.is_valid(), form.errors)
        self.assertEqual(form.cleaned_data["external_emails"], ["controle@example.com"])
        invalid = ChantierNewMessageForm(data={"body": "Bonjour", "external_emails": "adresse invalide"}, projects=Project.objects.none(), recipients=User.objects.none())
        self.assertFalse(invalid.is_valid())

    def test_external_photo_requires_explicit_confirmation(self):
        conversation = self.conversation([self.project])
        with self.assertRaises(ValidationError):
            CommunicationService.send_message(conversation=conversation, author=self.author, body="Bonjour", direct_email_recipients=["controle@example.com"], document_version_ids=[str(self.version.pk)])
        self.assertFalse(conversation.messages.exists())

    @override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
    def test_external_email_includes_document_bytes(self):
        conversation = self.conversation([self.project])
        message = CommunicationService.send_message(conversation=conversation, author=self.author, body="Photo jointe", direct_email_recipients=["controle@example.com"], document_version_ids=[str(self.version.pk)], confirm_external_files=True)
        with patch("apps.communications.email_service.get_document_storage") as storage:
            storage.return_value.open.return_value = BytesIO(b"image")
            self.assertTrue(CommunicationEmailService.send_pending_message(message_id=message.pk))
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn("controle@example.com", mail.outbox[0].recipients())
        self.assertEqual(mail.outbox[0].attachments[0][0], "photo.png")
        self.assertEqual(mail.outbox[0].attachments[0][1], b"image")
        self.assertEqual(message.recipients.get(channel="EMAIL").status, CommunicationMessageRecipient.Status.SENT)

    @override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
    def test_missing_document_marks_email_failed(self):
        conversation = self.conversation([self.project])
        message = CommunicationService.send_message(conversation=conversation, author=self.author, body="Photo jointe", direct_email_recipients=["controle@example.com"], document_version_ids=[str(self.version.pk)], confirm_external_files=True)
        with patch("apps.communications.email_service.get_document_storage") as storage:
            storage.return_value.open.side_effect = FileNotFoundError("missing")
            self.assertFalse(CommunicationEmailService.send_pending_message(message_id=message.pk))
        self.assertEqual(len(mail.outbox), 0)
        self.assertEqual(message.recipients.get(channel="EMAIL").status, CommunicationMessageRecipient.Status.FAILED)

    @override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
    def test_external_email_without_project(self):
        message = CommunicationService.send_message(
            conversation=self.conversation(), author=self.author,
            subject="Demande", body="Bonjour",
            direct_email_recipients=["controle@example.com"],
        )
        self.assertTrue(CommunicationEmailService.send_pending_message(message_id=message.pk))
        self.assertEqual(mail.outbox[0].subject, "Demande")
        self.assertIn("controle@example.com", mail.outbox[0].recipients())

    @override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
    def test_revoked_author_access_prevents_sending_document(self):
        message = CommunicationService.send_message(
            conversation=self.conversation([self.project]), author=self.author,
            body="Photo jointe", direct_email_recipients=["controle@example.com"],
            document_version_ids=[str(self.version.pk)], confirm_external_files=True,
        )
        self.author.is_system_admin = False
        self.author.save(update_fields=["is_system_admin"])
        self.assertFalse(CommunicationEmailService.send_pending_message(message_id=message.pk))
        self.assertEqual(len(mail.outbox), 0)
        self.assertEqual(message.recipients.get(channel="EMAIL").status, CommunicationMessageRecipient.Status.FAILED)
