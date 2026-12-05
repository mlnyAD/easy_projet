from django.test import TestCase, override_settings
from django.urls import reverse

from apps.communications.models import CommunicationMessageRecipient
from apps.communications.services import CommunicationService
from apps.companies.models import Company
from apps.users.models import User


@override_settings(DEV_AUTO_LOGIN=False)
class MessageRecipientDisplayTests(TestCase):
    def test_visible_message_shows_action_and_cc_recipients(self):
        company = Company.objects.create(name="Société destinataires affichage")
        author = User.objects.create(company=company, email="author-display@example.com")
        reader = User.objects.create(company=company, email="reader-display@example.com")
        other = User.objects.create(company=company, email="other-display@example.com")
        conversation = CommunicationService.create_conversation(author=author, title="Essai")
        CommunicationService.send_message(
            conversation=conversation, author=author, body="Bonjour",
            internal_recipients=[reader, other],
            direct_email_recipients=["controle@example.com"],
            recipient_purposes={
                str(reader.pk): CommunicationMessageRecipient.Purpose.ACTION,
                str(other.pk): CommunicationMessageRecipient.Purpose.INFORMATION,
                "controle@example.com": CommunicationMessageRecipient.Purpose.INFORMATION,
            },
        )
        self.client.force_login(reader)
        response = self.client.get(reverse("chantier:message-detail", kwargs={"conversation_pk": conversation.pk}))
        self.assertContains(response, str(reader))
        self.assertContains(response, str(other))
        self.assertContains(response, "controle@example.com")
        self.assertContains(response, "À")
        self.assertContains(response, "CC")

