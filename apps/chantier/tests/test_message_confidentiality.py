from django.test import TestCase, override_settings
from django.urls import reverse

from apps.chantier.services.messages import ChantierMessageService
from apps.communications.services import CommunicationService
from apps.communications.models import CommunicationMessageAttachment
from apps.companies.models import Company
from apps.users.models import User


@override_settings(DEV_AUTO_LOGIN=False)
class MessageConfidentialityTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        company = Company.objects.create(name="Société confidentialité")
        cls.author = User.objects.create(company=company, email="author-conf@example.com")
        cls.reader = User.objects.create(company=company, email="reader-conf@example.com")
        cls.other = User.objects.create(company=company, email="other-conf@example.com")
        cls.conversation = CommunicationService.create_conversation(author=cls.author, title="Échange")
        cls.visible = CommunicationService.send_message(
            conversation=cls.conversation, author=cls.author,
            body="Message visible", internal_recipients=[cls.reader],
        )
        cls.hidden = CommunicationService.send_message(
            conversation=cls.conversation, author=cls.other,
            body="Message privé", internal_recipients=[cls.author],
        )

    def test_only_visible_messages_and_preview_are_returned(self):
        messages = ChantierMessageService.get_conversation_messages(conversation=self.conversation, user=self.reader)
        self.assertEqual(list(messages.values_list("pk", flat=True)), [self.visible.pk])
        item = ChantierMessageService.get_conversation(user=self.reader, conversation_pk=self.conversation.pk)
        self.assertEqual([message.pk for message in item.chantier_messages], [self.visible.pk])
        self.assertEqual(item.last_message_at, self.visible.created_at)

    def test_reply_recipient_excludes_private_messages(self):
        recipient = ChantierMessageService.get_reply_recipient(conversation=self.conversation, user=self.reader)
        self.assertEqual(recipient, self.author)

    def test_detail_does_not_display_private_message(self):
        self.client.force_login(self.reader)
        response = self.client.get(reverse("chantier:message-detail", kwargs={"conversation_pk": self.conversation.pk}))
        self.assertContains(response, "Message visible")
        self.assertNotContains(response, "Message privé")

    def test_unrelated_user_cannot_open_conversation(self):
        outsider = User.objects.create(company=self.reader.company, email="outsider-conf@example.com")
        self.client.force_login(outsider)
        response = self.client.get(reverse("chantier:message-detail", kwargs={"conversation_pk": self.conversation.pk}))
        self.assertEqual(response.status_code, 404)

    def test_attachment_of_private_message_is_not_accessible(self):
        attachment = CommunicationMessageAttachment.objects.create(
            message=self.hidden, uploaded_by=self.other,
            uploaded_file="test-private-file.txt", original_filename="test-private-file.txt", file_size=0,
        )
        self.client.force_login(self.reader)
        response = self.client.get(reverse("communications:attachment-download", kwargs={"pk": attachment.pk}))
        self.assertEqual(response.status_code, 404)

