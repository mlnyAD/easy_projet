from django.test import TestCase, override_settings
from django.urls import reverse

from apps.communications.models import CommunicationMessageRecipient
from apps.communications.services import CommunicationService
from apps.companies.models import Company
from apps.users.models import User


@override_settings(DEV_AUTO_LOGIN=False)
class UnreadStatusTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        company = Company.objects.create(name="Client compteur messages")
        cls.author = User.objects.create(company=company, email="author-count@example.com")
        cls.reader = User.objects.create(company=company, email="reader-count@example.com")
        cls.other = User.objects.create(company=company, email="other-count@example.com")
        conversation = CommunicationService.create_conversation(author=cls.author, title="Compteur")
        cls.message = CommunicationService.send_message(conversation=conversation, author=cls.author, body="Bonjour", internal_recipients=[cls.reader])

    def test_requires_authentication_and_disables_cache(self):
        url = reverse("communications:unread-status")
        # Le middleware de connexion peut intercepter avant la vue.
        self.assertIn(self.client.get(url).status_code, (302, 401))
        self.client.force_login(self.reader)
        response = self.client.get(url)
        self.assertIn("no-store", response.headers["Cache-Control"])

    def test_counts_only_current_users_unread_messages(self):
        url = reverse("communications:unread-status")
        self.client.force_login(self.reader)
        response = self.client.get(url)
        self.assertEqual(response.json()["count"], 1)
        self.assertIsNotNone(response.json()["latest"])
        self.client.force_login(self.other)
        self.assertEqual(self.client.get(url).json()["count"], 0)

    def test_read_message_no_longer_counted(self):
        from django.utils import timezone
        CommunicationMessageRecipient.objects.filter(message=self.message, user=self.reader).update(read_at=timezone.now())
        self.client.force_login(self.reader)
        self.assertEqual(self.client.get(reverse("communications:unread-status")).json()["count"], 0)

    def test_inactive_message_no_longer_counted(self):
        self.message.is_active = False
        self.message.save(update_fields=["is_active"])
        self.client.force_login(self.reader)
        self.assertEqual(self.client.get(reverse("communications:unread-status")).json()["count"], 0)
