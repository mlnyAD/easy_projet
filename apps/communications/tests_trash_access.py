from tempfile import TemporaryDirectory
from unittest.mock import patch

from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse

from apps.chantier.services.messages import ChantierMessageService
from apps.communications.models import CommunicationMessageAttachment, CommunicationMessageRecipient
from apps.communications.reply_service import CommunicationReplyService
from apps.communications.services import CommunicationService
from apps.communications.trash_service import CommunicationTrashService
from apps.companies.models import Company
from apps.core.models import ClientEnvironment, ClientEnvironmentMembership
from apps.users.models import User


@override_settings(DEV_AUTO_LOGIN=False)
class CommunicationTrashAccessTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        company = Company.objects.create(name="Client accès corbeille")
        env = ClientEnvironment.objects.create(company=company)
        cls.author = User.objects.create(company=company, email="access-trash-a@example.com")
        cls.recipient = User.objects.create(company=company, email="access-trash-b@example.com")
        for user in (cls.author, cls.recipient):
            ClientEnvironmentMembership.objects.create(client_environment=env, user=user)
        conversation = CommunicationService.create_conversation(author=cls.author, title="Test")
        cls.message = CommunicationService.send_message(conversation=conversation, author=cls.author, body="Bonjour", internal_recipients=[cls.recipient])

    def test_reply_access_is_personal_and_restored(self):
        CommunicationTrashService.move_to_trash(user=self.recipient, message_id=self.message.pk)
        with self.assertRaises(ValidationError):
            CommunicationReplyService.visible_message(user=self.recipient, message_id=self.message.pk)
        self.assertEqual(CommunicationReplyService.visible_message(user=self.author, message_id=self.message.pk).pk, self.message.pk)
        CommunicationTrashService.restore(user=self.recipient, message_id=self.message.pk)
        self.assertEqual(CommunicationReplyService.visible_message(user=self.recipient, message_id=self.message.pk).pk, self.message.pk)

    def test_deleted_message_disappears_from_unread_counts_without_marking_it_read(self):
        self.client.force_login(self.recipient)
        url = reverse("communications:unread-status")
        self.assertEqual(self.client.get(url).json()["count"], 1)
        CommunicationTrashService.move_to_trash(user=self.recipient, message_id=self.message.pk)
        self.assertEqual(self.client.get(url).json()["count"], 0)
        self.assertEqual(ChantierMessageService.get_unread_count(user=self.recipient), 0)
        self.client.post(reverse("communications:mark-read"))
        recipient = CommunicationMessageRecipient.objects.get(message=self.message, user=self.recipient, channel="INTERNAL")
        self.assertIsNone(recipient.read_at)
        CommunicationTrashService.restore(user=self.recipient, message_id=self.message.pk)
        self.assertEqual(self.client.get(url).json()["count"], 1)

    def test_download_is_blocked_only_for_user_who_trashed_message(self):
        with TemporaryDirectory() as directory, override_settings(MEDIA_ROOT=directory):
            attachment = CommunicationMessageAttachment.objects.create(message=self.message, uploaded_by=self.author, uploaded_file=SimpleUploadedFile("exemple.txt", b"message"))
            url = reverse("communications:attachment-download", kwargs={"pk": attachment.pk})
            CommunicationTrashService.move_to_trash(user=self.recipient, message_id=self.message.pk)
            self.client.force_login(self.recipient)
            self.assertEqual(self.client.get(url).status_code, 404)
            self.client.force_login(self.author)
            response = self.client.get(url)
            try:
                self.assertEqual(response.status_code, 200)
            finally:
                # Ferme les ressources du FileResponse sans déclencher le
                # signal qui ferme la connexion pendant le TestCase.
                with patch("django.core.signals.request_finished.send"):
                    response.close()
            CommunicationTrashService.restore(user=self.recipient, message_id=self.message.pk)
            self.client.force_login(self.recipient)
            response = self.client.get(url)
            try:
                self.assertEqual(response.status_code, 200)
            finally:
                with patch("django.core.signals.request_finished.send"):
                    response.close()
