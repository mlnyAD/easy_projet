from django.test import Client, TestCase, override_settings
from django.urls import reverse

from apps.chantier.services.messages import ChantierMessageService
from apps.communications.models import CommunicationMessageUserDeletion
from apps.communications.services import CommunicationService
from apps.companies.models import Company
from apps.core.models import ClientEnvironment, ClientEnvironmentMembership
from apps.users.models import User


@override_settings(DEV_AUTO_LOGIN=False)
class CommunicationTrashUiTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        company = Company.objects.create(name="Client corbeille interface")
        env = ClientEnvironment.objects.create(company=company)
        cls.author = User.objects.create(company=company, email="ui-trash-author@example.com")
        cls.recipient = User.objects.create(company=company, email="ui-trash-recipient@example.com")
        cls.other = User.objects.create(company=company, email="ui-trash-outsider@example.com")
        for user in (cls.author, cls.recipient, cls.other):
            ClientEnvironmentMembership.objects.create(client_environment=env, user=user)
        cls.conversation = CommunicationService.create_conversation(author=cls.author, title="Conversation")
        cls.original = CommunicationService.send_message(conversation=cls.conversation, author=cls.author, body="Contenu original confidentiel", internal_recipients=[cls.recipient])
        cls.reply = CommunicationService.send_message(conversation=cls.conversation, author=cls.recipient, body="Réponse conservée", internal_recipients=[cls.author])

    def action(self, message, action):
        return reverse("communications:trash-action", kwargs={"message_pk": message.pk, "action": action})

    def test_move_restore_and_permanent_are_personal(self):
        self.client.force_login(self.recipient)
        self.assertEqual(self.client.post(self.action(self.original, "trash")).status_code, 302)
        self.assertEqual(self.client.get(reverse("communications:trash")).context["deleted_messages"].count(), 1)
        self.client.force_login(self.author)
        self.assertEqual(self.client.get(reverse("communications:trash")).context["deleted_messages"].count(), 0)
        self.client.force_login(self.recipient)
        self.assertEqual(self.client.post(self.action(self.original, "restore")).status_code, 302)
        self.assertFalse(CommunicationMessageUserDeletion.objects.filter(user=self.recipient, message=self.original).exists())
        self.client.post(self.action(self.original, "trash"))
        confirmation = self.client.post(self.action(self.original, "delete"))
        self.assertEqual(confirmation.status_code, 200)
        self.assertTrue(CommunicationMessageUserDeletion.objects.filter(user=self.recipient, message=self.original, permanently_deleted_at__isnull=True).exists())
        self.client.post(self.action(self.original, "delete"), {"confirm": "yes"})
        self.assertEqual(self.client.post(self.action(self.original, "restore")).status_code, 404)
        self.assertEqual(self.client.get(reverse("communications:trash")).context["deleted_messages"].count(), 0)

    def test_outsider_cannot_delete_or_restore_message(self):
        self.client.force_login(self.other)
        for action in ("trash", "restore", "delete"):
            with self.subTest(action=action):
                self.assertEqual(self.client.post(self.action(self.original, action)).status_code, 404)

    def test_deletion_is_post_only_and_csrf_protected(self):
        self.client.force_login(self.recipient)
        self.assertEqual(self.client.get(self.action(self.original, "trash")).status_code, 405)
        csrf_client = Client(enforce_csrf_checks=True)
        csrf_client.force_login(self.recipient)
        self.assertEqual(csrf_client.post(self.action(self.original, "trash")).status_code, 403)

    def test_chantier_conversation_masks_trashed_message_but_retains_reply(self):
        self.client.force_login(self.recipient)
        self.client.post(self.action(self.original, "trash"), {"source": "chantier"})
        response = self.client.get(reverse("chantier:message-detail", kwargs={"conversation_pk": self.conversation.pk}))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Message placé dans la corbeille")
        self.assertContains(response, "Réponse conservée")
        self.assertNotContains(response, "Contenu original confidentiel")

    def test_fully_trashed_conversation_no_longer_in_chantier_list(self):
        self.client.force_login(self.recipient)
        self.client.post(self.action(self.original, "trash"))
        self.client.post(self.action(self.reply, "trash"))
        self.assertFalse(ChantierMessageService.get_conversations(user=self.recipient).filter(pk=self.conversation.pk).exists())

    def test_trash_page_supports_chantier_layout(self):
        self.client.force_login(self.recipient)
        self.client.post(self.action(self.original, "trash"))
        response = self.client.get(reverse("communications:trash"), {"source": "chantier"})
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Corbeille des messages")

    def test_bureau_hides_deleted_body_and_preserves_reply(self):
        self.client.force_login(self.recipient)
        session = self.client.session
        session["presentation_mode_override"] = "BUREAU"
        session.save()
        self.client.post(self.action(self.original, "trash"), HTTP_X_REQUESTED_WITH="XMLHttpRequest")
        response = self.client.get(reverse("home"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Réponse conservée")
        self.assertContains(response, "Message placé dans la corbeille")
        self.assertNotContains(response, "Contenu original confidentiel")

    def test_ajax_trash_returns_json_and_is_personal(self):
        self.client.force_login(self.recipient)
        response = self.client.post(self.action(self.original, "trash"), HTTP_X_REQUESTED_WITH="XMLHttpRequest")
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json()["ok"])
        self.assertFalse(CommunicationMessageUserDeletion.objects.filter(user=self.author, message=self.original).exists())
        self.client.force_login(self.author)
        session = self.client.session
        session["presentation_mode_override"] = "BUREAU"
        session.save()
        self.assertContains(self.client.get(reverse("home")), "Contenu original confidentiel")

    def test_trash_requires_login(self):
        self.assertEqual(self.client.get(reverse("communications:trash")).status_code, 302)
        self.assertEqual(self.client.post(self.action(self.original, "trash")).status_code, 302)

    def test_bureau_exposes_trash_link_and_right_aligned_action(self):
        self.client.force_login(self.recipient)
        session = self.client.session
        session["presentation_mode_override"] = "BUREAU"
        session.save()
        response = self.client.get(reverse("home"))
        self.assertContains(response, "Voir la corbeille")
        self.assertContains(response, reverse("communications:trash"))
        self.assertContains(response, "ep-communication-trash-action")

    def test_chantier_exposes_trash_link_and_separate_message_action(self):
        self.client.force_login(self.recipient)
        response = self.client.get(reverse("chantier:message-list"))
        self.assertContains(response, "Voir la corbeille")
        self.assertContains(response, reverse("communications:trash") + "?source=chantier")
        self.assertContains(response, "ep-chantier-message-trash")
        self.assertContains(response, "Placer le dernier message dans la corbeille")
