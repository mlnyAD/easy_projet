from django.test import Client, TestCase, override_settings
from django.urls import reverse

from apps.communications.models import CommunicationMessageUserDeletion
from apps.communications.services import CommunicationService
from apps.communications.trash_service import CommunicationTrashService
from apps.companies.models import Company
from apps.core.models import ClientEnvironment, ClientEnvironmentMembership
from apps.users.models import User


@override_settings(DEV_AUTO_LOGIN=False)
class CommunicationTrashEmptyTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        company = Company.objects.create(name="Client corbeille globale")
        environment = ClientEnvironment.objects.create(company=company)
        cls.author = User.objects.create(company=company, email="empty-author@example.com")
        cls.recipient = User.objects.create(company=company, email="empty-recipient@example.com")
        for user in (cls.author, cls.recipient):
            ClientEnvironmentMembership.objects.create(client_environment=environment, user=user)
        conversation = CommunicationService.create_conversation(author=cls.author, title="Test")
        cls.messages = [
            CommunicationService.send_message(
                conversation=conversation, author=cls.author, body=f"Message {number}",
                internal_recipients=[cls.recipient],
            )
            for number in range(21)
        ]

    def setUp(self):
        self.client.force_login(self.recipient)
        for message in self.messages:
            CommunicationTrashService.move_to_trash(user=self.recipient, message_id=message.pk)

    def test_confirmation_does_not_delete_and_covers_all_pages(self):
        response = self.client.post(reverse("communications:trash-empty"), {"source": "chantier"})
        self.assertContains(response, "21 message(s)")
        self.assertEqual(CommunicationTrashService.trash(user=self.recipient).count(), 21)
        self.assertEqual(self.client.get(reverse("communications:trash"), {"source": "chantier"}).context["paginator"].count, 21)

    def test_empty_is_permanent_and_private(self):
        CommunicationTrashService.move_to_trash(user=self.author, message_id=self.messages[0].pk)
        response = self.client.post(reverse("communications:trash-empty"), {"confirm": "yes", "source": "chantier"})
        self.assertRedirects(response, reverse("communications:trash") + "?source=chantier")
        self.assertEqual(CommunicationTrashService.trash(user=self.recipient).count(), 0)
        self.assertEqual(CommunicationMessageUserDeletion.objects.filter(user=self.recipient, permanently_deleted_at__isnull=False).count(), 21)
        self.assertEqual(CommunicationTrashService.trash(user=self.author).count(), 1)
        self.assertTrue(CommunicationTrashService.accessible_messages(user=self.author).filter(pk=self.messages[0].pk).exists())
        response = self.client.post(reverse("communications:trash-action", kwargs={"message_pk": self.messages[0].pk, "action": "restore"}))
        self.assertEqual(response.status_code, 404)

    def test_empty_requires_post_authentication_and_csrf(self):
        url = reverse("communications:trash-empty")
        self.assertEqual(self.client.get(url).status_code, 405)
        csrf_client = Client(enforce_csrf_checks=True)
        csrf_client.force_login(self.recipient)
        self.assertEqual(csrf_client.post(url, {"confirm": "yes"}).status_code, 403)
        self.client.logout()
        self.assertEqual(self.client.post(url, {"confirm": "yes"}).status_code, 302)
        self.assertEqual(CommunicationTrashService.trash(user=self.recipient).count(), 21)
