from django.core.exceptions import ValidationError
from django.test import TestCase

from apps.communications.reply_service import CommunicationReplyService
from apps.communications.services import CommunicationService
from apps.companies.models import Company
from apps.core.models import ClientEnvironment, ClientEnvironmentMembership
from apps.users.models import User


class CommunicationReplyServiceTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        company = Company.objects.create(name="Client réponses")
        environment = ClientEnvironment.objects.create(company=company)
        cls.author = User.objects.create(company=company, email="author-reply@example.com")
        cls.reader = User.objects.create(company=company, email="reader-reply@example.com")
        cls.outsider = User.objects.create(company=company, email="outsider-reply@example.com")
        for user in (cls.author, cls.reader):
            ClientEnvironmentMembership.objects.create(client_environment=environment, user=user)
        cls.conversation = CommunicationService.create_conversation(author=cls.author, title="Essai")
        cls.original = CommunicationService.send_message(conversation=cls.conversation, author=cls.author, body="Bonjour", internal_recipients=[cls.reader])

    def test_reply_targets_only_selected_recipients(self):
        reply = CommunicationReplyService.send(user=self.reader, message_id=self.original.pk, body="Réponse", internal_recipients=[self.author])
        self.assertEqual(list(reply.recipients.values_list("user_id", flat=True)), [self.author.pk])
        self.assertEqual(reply.conversation_id, self.conversation.pk)

    def test_unrelated_user_cannot_reply(self):
        with self.assertRaises(ValidationError):
            CommunicationReplyService.send(user=self.outsider, message_id=self.original.pk, body="Réponse", internal_recipients=[self.author])

    def test_recipient_outside_environment_is_rejected(self):
        with self.assertRaises(ValidationError):
            CommunicationReplyService.send(user=self.reader, message_id=self.original.pk, body="Réponse", internal_recipients=[self.outsider])

    def test_external_recipient_can_receive_response(self):
        reply = CommunicationReplyService.send(user=self.reader, message_id=self.original.pk, body="Réponse", direct_email_recipients=["controle@example.com"], recipient_purposes={"controle@example.com": "ACTION"})
        self.assertEqual(reply.recipients.get().purpose, "ACTION")

    def test_external_attachment_requires_confirmation(self):
        with self.assertRaises(ValidationError):
            CommunicationReplyService.send(user=self.reader, message_id=self.original.pk, body="Réponse", direct_email_recipients=["controle@example.com"], document_version_ids=["invalid"])

    def test_inaccessible_original_correspondent_is_reported_as_unavailable(self):
        ClientEnvironmentMembership.objects.filter(user=self.author).update(is_active=False)
        correspondents = CommunicationReplyService.original_internal_recipients(
            user=self.reader, message_id=self.original.pk,
        )
        self.assertEqual(len(correspondents), 1)
        self.assertEqual(correspondents[0]["user"], self.author)
        self.assertFalse(correspondents[0]["available"])
