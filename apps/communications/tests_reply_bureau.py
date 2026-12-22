from django.test import TestCase, override_settings
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse

from apps.communications.services import CommunicationService
from apps.companies.models import Company
from apps.core.models import ClientEnvironment, ClientEnvironmentMembership
from apps.users.models import User


@override_settings(DEV_AUTO_LOGIN=False)
class BureauReplyTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        company = Company.objects.create(name="Client réponses Bureau")
        environment = ClientEnvironment.objects.create(company=company)
        cls.author = User.objects.create(company=company, email="author-bureau-reply@example.com")
        cls.reader = User.objects.create(company=company, email="reader-bureau-reply@example.com")
        cls.other = User.objects.create(company=company, email="other-bureau-reply@example.com")
        cls.outsider = User.objects.create(company=company, email="outsider-bureau-reply@example.com")
        for user in (cls.author, cls.reader, cls.other):
            ClientEnvironmentMembership.objects.create(client_environment=environment, user=user)
        cls.conversation = CommunicationService.create_conversation(author=cls.author, title="Message")
        cls.original = CommunicationService.send_message(conversation=cls.conversation, author=cls.author, body="Original", internal_recipients=[cls.reader, cls.other])

    def setUp(self):
        self.client.force_login(self.reader)
        self.url = reverse("communications:reply", kwargs={"message_pk": self.original.pk})

    def test_reply_page_uses_edf_components(self):
        response = self.client.get(self.url)
        self.assertContains(response, "ep-stack")
        self.assertContains(response, "ep-card")
        self.assertContains(response, "data-reply-fragment")

    def test_inbox_uses_edf_components(self):
        response = self.client.get(reverse("communications:inbox"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "ep-page-header")
        self.assertContains(response, "ep-inbox")
        self.assertContains(response, "data-communication-thread")

    def test_reply_all_marks_unavailable(self):
        ClientEnvironmentMembership.objects.filter(user=self.other).update(is_active=False)
        response = self.client.get(self.url, {"mode": "all"})
        self.assertContains(response, "accès indisponible")
        self.assertNotContains(response, 'name="recipients" value="' + str(self.other.pk) + '"')

    def test_selected_user_and_external_cc(self):
        response = self.client.post(self.url, {"body": "Réponse Bureau", "recipients": [str(self.author.pk)], "external_cc": "controle@example.com"})
        self.assertRedirects(response, reverse("communications:inbox"), fetch_redirect_response=False)
        reply = self.conversation.messages.order_by("-created_at").first()
        self.assertEqual(reply.body, "Réponse Bureau")
        self.assertEqual(reply.recipients.get(destination_email="controle@example.com").purpose, "INFORMATION")

    def test_unrelated_user_cannot_reply(self):
        self.client.force_login(self.outsider)
        self.assertEqual(self.client.get(self.url).status_code, 404)

    def test_forged_recipient_is_rejected(self):
        response = self.client.post(self.url, {"body": "Réponse", "recipients": [str(self.outsider.pk)]})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.conversation.messages.count(), 1)

    def test_external_attachment_requires_confirmation(self):
        response = self.client.post(self.url, {
            "body": "Réponse", "external_to": "controle@example.com",
            "attachments": SimpleUploadedFile("photo.png", b"test", content_type="image/png"),
        })
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Confirmez")
        self.assertEqual(self.conversation.messages.count(), 1)

    def test_ajax_reply_returns_confirmation_without_redirect(self):
        response = self.client.post(self.url, {"body": "Réponse dans le volet", "recipients": [str(self.author.pk)]}, HTTP_X_REQUESTED_WITH="XMLHttpRequest")
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json()["ok"])
        self.assertEqual(self.conversation.messages.count(), 2)

    def test_ajax_invalid_reply_returns_form_errors(self):
        response = self.client.post(self.url, {"body": "Réponse", "recipients": [str(self.outsider.pk)]}, HTTP_X_REQUESTED_WITH="XMLHttpRequest")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "data-reply-fragment")
        self.assertEqual(self.conversation.messages.count(), 1)
