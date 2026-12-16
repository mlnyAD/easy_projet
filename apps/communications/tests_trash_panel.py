from django.test import TestCase, override_settings
from django.urls import reverse

from apps.communications.services import CommunicationService
from apps.communications.trash_service import CommunicationTrashService
from apps.companies.models import Company
from apps.core.models import ClientEnvironment, ClientEnvironmentMembership
from apps.users.models import User


@override_settings(DEV_AUTO_LOGIN=False)
class CommunicationTrashPanelTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        company = Company.objects.create(name="Client volet corbeille")
        environment = ClientEnvironment.objects.create(company=company)
        cls.author = User.objects.create(company=company, email="panel-trash-author@example.com")
        cls.recipient = User.objects.create(company=company, email="panel-trash-recipient@example.com")
        for user in (cls.author, cls.recipient):
            ClientEnvironmentMembership.objects.create(client_environment=environment, user=user)
        conversation = CommunicationService.create_conversation(author=cls.author, title="Test")
        cls.message = CommunicationService.send_message(
            conversation=conversation, author=cls.author, body="Message à restaurer",
            internal_recipients=[cls.recipient],
        )

    def setUp(self):
        self.client.force_login(self.recipient)
        session = self.client.session
        session["presentation_mode_override"] = "BUREAU"
        session.save()
        CommunicationTrashService.move_to_trash(user=self.recipient, message_id=self.message.pk)

    def test_bureau_panel_has_trash_container_and_link(self):
        response = self.client.get(reverse("home"))
        self.assertContains(response, "data-communication-trash-panel")
        self.assertContains(response, "data-communication-open-trash")
        self.assertContains(response, "data-communication-trash-close")

    def test_list_and_confirmation_are_extractable(self):
        response = self.client.get(reverse("communications:trash"))
        self.assertContains(response, "data-trash-fragment")
        self.assertContains(response, "data-trash-page-back")
        action = reverse("communications:trash-action", kwargs={"message_pk": self.message.pk, "action": "delete"})
        self.assertContains(self.client.post(action), "data-trash-fragment")
        self.assertContains(self.client.post(reverse("communications:trash-empty")), "data-trash-fragment")

    def test_restore_redirects_to_extractable_trash_and_refreshes_home(self):
        action = reverse("communications:trash-action", kwargs={"message_pk": self.message.pk, "action": "restore"})
        response = self.client.post(action, follow=True)
        self.assertContains(response, "data-trash-fragment")
        self.assertContains(self.client.get(reverse("home")), "Message à restaurer")

    def test_chantier_keeps_its_page_and_back_link(self):
        response = self.client.get(reverse("communications:trash"), {"source": "chantier"})
        self.assertContains(response, reverse("chantier:message-list"))
        self.assertContains(response, "Retour aux messages")
