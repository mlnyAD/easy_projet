from django.test import TestCase, override_settings
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse

from apps.communications.models import CommunicationMessageRecipient
from apps.communications.services import CommunicationService
from apps.companies.models import Company
from apps.core.models import ClientEnvironment, ClientEnvironmentMembership
from apps.users.models import User


@override_settings(DEV_AUTO_LOGIN=False)
class ChantierMessageReplyTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        company = Company.objects.create(name="Client réponses chantier")
        environment = ClientEnvironment.objects.create(company=company)
        cls.author = User.objects.create(company=company, email="author-ui-reply@example.com")
        cls.reader = User.objects.create(company=company, email="reader-ui-reply@example.com")
        cls.other = User.objects.create(company=company, email="other-ui-reply@example.com")
        cls.outsider = User.objects.create(company=company, email="outside-ui-reply@example.com")
        for user in (cls.author, cls.reader, cls.other):
            ClientEnvironmentMembership.objects.create(client_environment=environment, user=user)
        cls.conversation = CommunicationService.create_conversation(author=cls.author, title="Message")
        cls.original = CommunicationService.send_message(conversation=cls.conversation, author=cls.author, body="Original", internal_recipients=[cls.reader, cls.other])

    def setUp(self):
        self.client.force_login(self.reader)
        self.url = reverse("chantier:message-reply", kwargs={"message_pk": self.original.pk})

    def test_reply_all_marks_unavailable_correspondent(self):
        ClientEnvironmentMembership.objects.filter(user=self.other).update(is_active=False)
        response = self.client.get(self.url, {"mode": "all"})
        self.assertContains(response, "accès indisponible")
        self.assertContains(response, "<s>" + str(self.other) + "</s>", html=True)
        self.assertNotContains(response, 'name="recipients" value="' + str(self.other.pk) + '"')

    def test_send_to_chosen_users_and_external_cc(self):
        response = self.client.post(self.url, {"body": "Réponse", "recipients": [str(self.author.pk)], "external_cc": "controle@example.com"})
        self.assertEqual(response.status_code, 302)
        reply = self.conversation.messages.order_by("-created_at").first()
        self.assertEqual(reply.body, "Réponse")
        self.assertEqual(reply.recipients.get(user=self.author).purpose, "ACTION")
        self.assertEqual(reply.recipients.get(destination_email="controle@example.com").purpose, "INFORMATION")

    def test_unrelated_user_cannot_open_reply(self):
        self.client.force_login(self.outsider)
        self.assertEqual(self.client.get(self.url).status_code, 404)

    def test_forged_recipient_is_rejected(self):
        response = self.client.post(self.url, {"body": "Réponse", "recipients": [str(self.outsider.pk)]})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.conversation.messages.count(), 1)

    def test_legacy_conversation_post_is_rejected(self):
        url = reverse("chantier:message-detail", kwargs={"conversation_pk": self.conversation.pk})
        self.assertEqual(self.client.post(url, {"body": "Réponse"}).status_code, 405)

    def test_external_attachment_requires_confirmation(self):
        response = self.client.post(self.url, {
            "body": "Réponse", "external_to": "controle@example.com",
            "attachments": SimpleUploadedFile("photo.png", b"test", content_type="image/png"),
        })
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Confirmez")
        self.assertEqual(self.conversation.messages.count(), 1)
