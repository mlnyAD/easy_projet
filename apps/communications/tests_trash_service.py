from django.http import Http404
from django.test import TestCase

from apps.communications.models import CommunicationMessage, CommunicationMessageUserDeletion
from apps.communications.services import CommunicationService
from apps.communications.trash_service import CommunicationTrashService
from apps.companies.models import Company
from apps.core.models import ClientEnvironment, ClientEnvironmentMembership
from apps.users.models import User


class CommunicationTrashServiceTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        company = Company.objects.create(name="Client corbeille")
        environment = ClientEnvironment.objects.create(company=company)
        cls.author = User.objects.create(company=company, email="trash-author@example.com")
        cls.recipient = User.objects.create(company=company, email="trash-recipient@example.com")
        cls.other = User.objects.create(company=company, email="trash-other@example.com")
        for user in (cls.author, cls.recipient, cls.other):
            ClientEnvironmentMembership.objects.create(user=user, client_environment=environment)
        conversation = CommunicationService.create_conversation(author=cls.author, title="Test")
        cls.message = CommunicationService.send_message(conversation=conversation, author=cls.author, body="Message", internal_recipients=[cls.recipient])
        cls.reply = CommunicationService.send_message(conversation=conversation, author=cls.recipient, body="Réponse", internal_recipients=[cls.author])

    def test_trash_is_personal_and_preserves_messages(self):
        state = CommunicationTrashService.move_to_trash(user=self.recipient, message_id=self.message.pk)
        self.assertEqual(list(CommunicationTrashService.trash(user=self.recipient)), [state])
        self.assertFalse(CommunicationTrashService.trash(user=self.author).exists())
        self.assertTrue(CommunicationMessage.objects.filter(pk=self.message.pk, is_active=True).exists())
        self.assertTrue(CommunicationMessage.objects.filter(pk=self.reply.pk, is_active=True).exists())

    def test_author_can_trash_sent_message(self):
        CommunicationTrashService.move_to_trash(user=self.author, message_id=self.message.pk)
        self.assertEqual(CommunicationTrashService.trash(user=self.author).count(), 1)

    def test_nonparticipant_cannot_modify_or_see_trash(self):
        for action in (CommunicationTrashService.move_to_trash, CommunicationTrashService.restore, CommunicationTrashService.delete_permanently):
            with self.subTest(action=action.__name__), self.assertRaises(Http404):
                action(user=self.other, message_id=self.message.pk)
        self.assertFalse(CommunicationTrashService.trash(user=self.other).exists())

    def test_restore_and_idempotent_move(self):
        first = CommunicationTrashService.move_to_trash(user=self.recipient, message_id=self.message.pk)
        second = CommunicationTrashService.move_to_trash(user=self.recipient, message_id=self.message.pk)
        self.assertEqual(first.pk, second.pk)
        CommunicationTrashService.restore(user=self.recipient, message_id=self.message.pk)
        self.assertFalse(CommunicationMessageUserDeletion.objects.filter(user=self.recipient, message=self.message).exists())
        self.assertTrue(CommunicationMessage.objects.filter(pk=self.message.pk).exists())

    def test_permanent_deletion_cannot_be_restored_and_remains_personal(self):
        CommunicationTrashService.move_to_trash(user=self.recipient, message_id=self.message.pk)
        CommunicationTrashService.delete_permanently(user=self.recipient, message_id=self.message.pk)
        self.assertFalse(CommunicationTrashService.trash(user=self.recipient).exists())
        with self.assertRaises(Http404):
            CommunicationTrashService.restore(user=self.recipient, message_id=self.message.pk)
        with self.assertRaises(Http404):
            CommunicationTrashService.move_to_trash(user=self.recipient, message_id=self.message.pk)
        self.assertTrue(CommunicationMessage.objects.filter(pk=self.message.pk, is_active=True).exists())
        self.assertFalse(CommunicationMessageUserDeletion.objects.filter(user=self.author, message=self.message).exists())

    def test_permanent_deletion_requires_trash(self):
        with self.assertRaises(Http404):
            CommunicationTrashService.delete_permanently(user=self.recipient, message_id=self.message.pk)
