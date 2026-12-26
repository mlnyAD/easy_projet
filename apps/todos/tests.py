from django.test import TestCase, override_settings
from django.urls import reverse

from apps.companies.models import Company
from apps.users.models import User


@override_settings(DEV_AUTO_LOGIN=False)
class TodoListColumnSelectionTests(TestCase):
    def test_todo_list_offers_column_selection(self):
        company = Company.objects.create(name="Société A")
        user = User.objects.create(
            company=company,
            email="todo-cols@example.com",
            first_name="Todo",
            last_name="Test",
        )
        self.client.force_login(user)

        response = self.client.get(reverse("todos:list"))

        self.assertContains(response, "ep-list-column-selector")
        self.assertContains(response, 'name="visible_columns"')


@override_settings(DEV_AUTO_LOGIN=False)
class TodoSharedActionRightsTests(TestCase):
    def setUp(self):
        from apps.todos.models import TodoAction, TodoActionRecipient

        company = Company.objects.create(name="Société A")
        self.owner = User.objects.create(
            company=company, email="o@example.com",
            first_name="O", last_name="Owner",
        )
        self.recipient = User.objects.create(
            company=company, email="r@example.com",
            first_name="R", last_name="Recipient",
        )
        self.other = User.objects.create(
            company=company, email="x@example.com",
            first_name="X", last_name="Other",
        )
        self.shared = TodoAction.objects.create(
            owner=self.owner, title="Partagée", origin="ASSIGNED",
        )
        TodoActionRecipient.objects.create(
            action=self.shared, user=self.recipient, role="ACTION",
        )
        self.personal = TodoAction.objects.create(
            owner=self.owner, title="Perso", origin="PERSONAL",
        )

    def test_personal_action_role_is_en_charge(self):
        self.client.force_login(self.owner)
        response = self.client.get(reverse("todos:list"))
        roles = {
            a.title: a.role_label
            for a in response.context["page_obj"].object_list
        }
        self.assertEqual(roles["Perso"], "En charge")
        # Assignée à une autre personne (le rédacteur n'est pas destinataire).
        self.assertEqual(roles["Partagée"], "Assignée")

    def test_recipient_sees_row_actions_and_can_open_edit(self):
        self.client.force_login(self.recipient)
        response = self.client.get(reverse("todos:list"))
        self.assertContains(response, reverse("todos:update", args=[self.shared.pk]))
        self.assertEqual(
            self.client.get(reverse("todos:update", args=[self.shared.pk])).status_code,
            200,
        )

    def test_recipient_edit_keeps_origin_owner_and_recipients(self):
        self.client.force_login(self.recipient)
        response = self.client.get(reverse("todos:update", args=[self.shared.pk]))
        self.assertEqual(response.status_code, 200)

        from apps.todos.views import TodoActionUpdateView

        view = TodoActionUpdateView()
        form = response.context["form"]
        view.request = response.wsgi_request
        action = view.save_as_recipient(form=form)
        action.refresh_from_db()

        self.assertEqual(action.owner_id, self.owner.pk)
        self.assertEqual(action.origin, "ASSIGNED")
        self.assertEqual(action.recipients.count(), 1)

    def test_recipient_can_delete_shared_action(self):
        from apps.todos.models import TodoAction

        self.client.force_login(self.recipient)
        response = self.client.post(reverse("todos:delete", args=[self.shared.pk]))
        self.assertEqual(response.status_code, 302)
        self.assertFalse(TodoAction.objects.filter(pk=self.shared.pk).exists())

    def test_unrelated_user_gets_404(self):
        self.client.force_login(self.other)
        self.assertEqual(
            self.client.get(reverse("todos:update", args=[self.shared.pk])).status_code,
            404,
        )
        self.assertEqual(
            self.client.post(reverse("todos:delete", args=[self.shared.pk])).status_code,
            404,
        )

    def test_recipient_post_updates_title_only(self):
        self.client.force_login(self.recipient)
        url = reverse("todos:update", args=[self.shared.pk])
        response = self.client.post(
            url,
            {
                "title": "Titre modifié",
                "details": "",
                "origin": "PERSONAL",
                "recipients-TOTAL_FORMS": 0,
                "recipients-INITIAL_FORMS": 0,
                "recipients-MIN_NUM_FORMS": 0,
                "recipients-MAX_NUM_FORMS": 1000,
            },
        )
        self.shared.refresh_from_db()

        self.assertEqual(response.status_code, 302)
        self.assertEqual(self.shared.title, "Titre modifié")
        self.assertEqual(self.shared.origin, "ASSIGNED")
        self.assertEqual(self.shared.owner_id, self.owner.pk)
        self.assertEqual(self.shared.recipients.count(), 1)

    def test_forms_offer_back_to_list_button(self):
        self.client.force_login(self.owner)

        for url in (
            reverse("todos:create"),
            reverse("todos:update", args=[self.personal.pk]),
        ):
            response = self.client.get(url)
            self.assertContains(response, "ep-form-header-actions")
            self.assertContains(response, "Retour à la liste")
