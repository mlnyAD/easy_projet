from tempfile import TemporaryDirectory

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse

from apps.communications.models import CommunicationMessage
from apps.companies.models import Company
from apps.core.models import ClientEnvironment, ClientEnvironmentMembership
from apps.users.models import User


@override_settings(DEV_AUTO_LOGIN=False)
class BureauExternalComposeTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        company = Company.objects.create(name="Client envoi externe")
        cls.environment = ClientEnvironment.objects.create(company=company)
        cls.author = User.objects.create(company=company, email="author-ext-bureau@example.com")
        cls.recipient = User.objects.create(company=company, email="recipient-ext-bureau@example.com")
        for user in (cls.author, cls.recipient):
            ClientEnvironmentMembership.objects.create(client_environment=cls.environment, user=user)

    def setUp(self):
        self.client.force_login(self.author)
        self.url = reverse("communications:message-create")

    def test_external_only_no_project_and_purposes(self):
        response = self.client.post(self.url, {"projects": "", "body": "Bonjour", "external_to": "a@example.com", "external_cc": "b@example.com"})
        self.assertEqual(response.status_code, 200)
        message = CommunicationMessage.objects.get(author=self.author)
        self.assertEqual(message.recipients.get(destination_email="a@example.com").purpose, "ACTION")
        self.assertEqual(message.recipients.get(destination_email="b@example.com").purpose, "INFORMATION")
        self.assertFalse(message.conversation.projects.exists())

    def test_internal_and_external(self):
        response = self.client.post(self.url, {"body": "Bonjour", "environment": str(self.environment.pk), "internal_recipients": [str(self.recipient.pk)], "external_to": "a@example.com"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(CommunicationMessage.objects.get(author=self.author).recipients.count(), 2)

    def test_invalid_or_duplicate_purpose_address_is_rejected(self):
        for data in ({"external_to": "invalide"}, {"external_to": "a@example.com", "external_cc": "a@example.com"}):
            response = self.client.post(self.url, {"body": "Bonjour", **data})
            self.assertEqual(response.status_code, 400)
        self.assertFalse(CommunicationMessage.objects.filter(author=self.author).exists())

    def test_external_file_requires_confirmation(self):
        response = self.client.post(self.url, {"body": "Bonjour", "external_to": "a@example.com", "attachments": SimpleUploadedFile("photo.png", b"test", content_type="image/png")})
        self.assertEqual(response.status_code, 400)
        self.assertFalse(CommunicationMessage.objects.filter(author=self.author).exists())

    def test_no_recipients_is_rejected(self):
        response = self.client.post(self.url, {"body": "Bonjour"})
        self.assertEqual(response.status_code, 400)

    def test_external_file_can_be_queued_with_confirmation(self):
        with TemporaryDirectory() as temporary_directory, override_settings(MEDIA_ROOT=temporary_directory):
            response = self.client.post(self.url, {"body": "Bonjour", "external_to": "a@example.com", "confirm_external_files": "on", "attachments": SimpleUploadedFile("photo.png", b"test", content_type="image/png")})
            self.assertEqual(response.status_code, 200)
            message = CommunicationMessage.objects.get(author=self.author)
            self.assertEqual(message.attachments.count(), 1)
            self.assertEqual(message.recipients.get(destination_email="a@example.com").status, "PENDING")
