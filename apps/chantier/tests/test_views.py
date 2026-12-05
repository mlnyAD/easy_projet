

from datetime import timedelta
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from apps.catalogs.models import CatalogType, CatalogValue
from apps.companies.models import Company
from apps.core.models import ClientEnvironment
from apps.projects.models import (
    Project,
    ProjectMembership,
)
from apps.tasks.models import Task, TaskAssignment
from apps.users.models import User
from apps.work.models import WorkPackage
from apps.communications.models import (
    CommunicationMessage,
    CommunicationMessageRecipient,
)
from apps.communications.services import (
    CommunicationService,
)

@override_settings(
    DEV_AUTO_LOGIN=False,
)
class ChantierViewTests(TestCase):
    @classmethod
    def setUpTestData(cls):         
        cls.today = timezone.localdate()

        cls.week_start = (
            cls.today
            - timedelta(days=cls.today.weekday())
        )

        cls.company = Company.objects.create(
            name="Société Chantier test",
        )

        cls.foreign_company = Company.objects.create(
            name="Société étrangère",
        )

        ClientEnvironment.objects.create(
            company=cls.company,
        )

        ClientEnvironment.objects.create(
            company=cls.foreign_company,
        )

        cls.user = User.objects.create(
            company=cls.company,
            email="chantier@example.com",
            first_name="Paul",
            last_name="Compagnon",
        )

        cls.other_user = User.objects.create(
            company=cls.company,
            email="other@example.com",
            first_name="Anne",
            last_name="Autre",
        )

        cls.project_manager = User.objects.create(
            company=cls.foreign_company,
            email="project-manager@example.com",
            first_name="Claire",
            last_name="Chef de projet",
        )
        
        cls.project_status = cls.create_catalog_value(
            catalog_code="TEST_CHANTIER_PROJECT_STATUS",
            value_code="IN_PROGRESS",
            label="En cours",
        )

        cls.work_package_status = cls.create_catalog_value(
            catalog_code="TEST_CHANTIER_WP_STATUS",
            value_code="IN_PROGRESS",
            label="En cours",
        )

        cls.task_status = cls.create_catalog_value(
            catalog_code="TEST_CHANTIER_TASK_STATUS",
            value_code="IN_PROGRESS",
            label="En cours",
        )

        cls.project_role = cls.create_catalog_value(
            catalog_code="USER_PROJECT_ROLE",
            value_code="USER",
            label="Utilisateur",
        )

        cls.project_manager_role = (
            cls.create_catalog_value(
                catalog_code="USER_PROJECT_ROLE",
                value_code="PROJECT_MANAGER",
                label="Chef de projet",
            )
        )
        
        cls.access_level = cls.create_catalog_value(
            catalog_code="USER_LEVEL_ACCESS",
            value_code="STANDARD",
            label="Standard",
        )

        cls.task_role = cls.create_catalog_value(
            catalog_code="TEST_CHANTIER_TASK_ROLE",
            value_code="WORKER",
            label="Intervenant",
        )

        cls.project_a = Project.objects.create(
            company=cls.company,
            reference="PRJ-CHANTIER-001",
            name="Chantier Alpha",
            status=cls.project_status,
        )

        cls.project_b = Project.objects.create(
            company=cls.company,
            reference="PRJ-CHANTIER-002",
            name="Chantier Bravo",
            status=cls.project_status,
        )

        cls.foreign_project = Project.objects.create(
            company=cls.foreign_company,
            reference="PRJ-CHANTIER-003",
            name="Chantier interdit",
            status=cls.project_status,
        )

        for project in (
            cls.project_a,
            cls.project_b,
        ):
            ProjectMembership.objects.create(
                project=project,
                user=cls.user,
                role=cls.project_role,
                access_level=cls.access_level,
            )

        ProjectMembership.objects.create(
            project=cls.project_a,
            user=cls.project_manager,
            role=cls.project_manager_role,
            access_level=cls.access_level,
            is_project_manager_responsible=True,
        )
        
        cls.work_package_a = WorkPackage.objects.create(
            project=cls.project_a,
            status=cls.work_package_status,
            name="Plomberie",
        )

        cls.work_package_b = WorkPackage.objects.create(
            project=cls.project_b,
            status=cls.work_package_status,
            name="Carrelage",
        )

        cls.assigned_task = Task.objects.create(
            work_package=cls.work_package_a,
            status=cls.task_status,
            name="Poser les alimentations",
            progress_percent=25,
            start_date=cls.today,
            end_date=cls.today,
        )

        cls.other_task = Task.objects.create(
            work_package=cls.work_package_a,
            status=cls.task_status,
            name="Tâche d'un autre intervenant",
        )

        cls.project_b_task = Task.objects.create(
            work_package=cls.work_package_b,
            status=cls.task_status,
            name="Préparer les supports",
            start_date=(
                cls.week_start
                + timedelta(days=2)
            ),
            end_date=(
                cls.week_start
                + timedelta(days=2)
            ),
        )

        TaskAssignment.objects.create(
            task=cls.assigned_task,
            user=cls.user,
            role=cls.task_role,
        )

        TaskAssignment.objects.create(
            task=cls.other_task,
            user=cls.other_user,
            role=cls.task_role,
        )

        TaskAssignment.objects.create(
            task=cls.project_b_task,
            user=cls.user,
            role=cls.task_role,
        )

    @classmethod
    def create_catalog_value(
        cls,
        *,
        catalog_code,
        value_code,
        label,
    ):
        catalog_type, _ = (
            CatalogType.objects.get_or_create(
                code=catalog_code,
                defaults={
                    "label": catalog_code,
                },
            )
        )

        return CatalogValue.objects.create(
            catalog_type=catalog_type,
            code=value_code,
            label=label,
            sort_order=10,
        )
        
    def setUp(self):
        self.client.force_login(
            self.user,
        )

    def test_home_displays_personal_tasks_without_project_selection(
        self,
    ):
        response = self.client.get(
            reverse("chantier:home"),
        )

        self.assertEqual(
            response.status_code,
            200,
        )

        self.assertContains(
            response,
            self.assigned_task.name,
        )

        self.assertContains(
            response,
            self.project_b_task.name,
        )

        self.assertNotContains(
            response,
            self.other_task.name,
        )
    
def test_home_contains_only_accessible_projects(
    self,
):
    response = self.client.get(
        reverse("chantier:home"),
    )

    self.assertEqual(
        response.status_code,
        200,
    )

    self.assertContains(
        response,
        self.project_a.name,
    )

    self.assertContains(
        response,
        self.project_b.name,
    )

    self.assertNotContains(
        response,
        self.foreign_project.name,
    )
    
    def test_selecting_project_displays_only_its_assigned_tasks(
        self,
    ):
        response = self.client.post(
            reverse(
                "chantier:project-select",
                kwargs={
                    "project_pk": self.project_a.pk,
                },
            ),
        )

        self.assertRedirects(
            response,
            reverse("chantier:home"),
            fetch_redirect_response=False,
        )

        response = self.client.get(
            reverse("chantier:task-list"),
        )

        self.assertEqual(
            response.status_code,
            200,
        )

        self.assertContains(
            response,
            self.assigned_task.name,
        )

        self.assertNotContains(
            response,
            self.other_task.name,
        )

        self.assertNotContains(
            response,
            self.project_b_task.name,
        )
        
    def test_task_list_uses_selected_project(
        self,
    ):
        self.client.post(
            reverse(
                "chantier:project-select",
                kwargs={
                    "project_pk": self.project_b.pk,
                },
            ),
        )

        response = self.client.get(
            reverse("chantier:task-list"),
        )

        self.assertEqual(
            response.status_code,
            200,
        )

        self.assertContains(
            response,
            self.project_b_task.name,
        )

        self.assertNotContains(
            response,
            self.assigned_task.name,
        )

    def test_foreign_project_cannot_be_selected(
        self,
    ):
        response = self.client.post(
            reverse(
                "chantier:project-select",
                kwargs={
                    "project_pk": self.foreign_project.pk,
                },
            ),
        )

        self.assertEqual(
            response.status_code,
            404,
        )
        
    def test_assigned_user_can_send_message_to_project_manager(
        self,
    ):
        self.client.post(
            reverse(
                "chantier:project-select",
                kwargs={
                    "project_pk": self.project_a.pk,
                },
            ),
        )

        response = self.client.post(
            reverse(
                "chantier:task-message",
                kwargs={
                    "task_pk": self.assigned_task.pk,
                },
            ),
            {
                "body": (
                    "L'alimentation principale doit être "
                    "déplacée avant intervention."
                ),
            },
        )

        if response.status_code != 302:
            self.fail(
                response.context["form"]
                .errors
                .as_text()
            )

        self.assertRedirects(
            response,
            reverse("chantier:task-list"),
            fetch_redirect_response=False,
        )
        
        message = CommunicationMessage.objects.get(
            author=self.user,
        )

        self.assertEqual(
            message.subject,
            (
                f"{self.project_a.reference} — "
                f"{self.assigned_task.name}"
            ),
        )

        self.assertEqual(
            message.body,
            (
                "L'alimentation principale doit être "
                "déplacée avant intervention."
            ),
        )

        self.assertTrue(
            message.conversation.projects.filter(
                pk=self.project_a.pk,
            ).exists()
        )

        self.assertTrue(
            CommunicationMessageRecipient.objects.filter(
                message=message,
                user=self.project_manager,
                channel=(
                    CommunicationMessageRecipient
                    .Channel
                    .INTERNAL
                ),
                purpose=(
                    CommunicationMessageRecipient
                    .Purpose
                    .ACTION
                ),
            ).exists()
        )

    def test_user_cannot_message_from_unassigned_task(
        self,
    ):
        self.client.post(
            reverse(
                "chantier:project-select",
                kwargs={
                    "project_pk": self.project_a.pk,
                },
            ),
        )

        response = self.client.get(
            reverse(
                "chantier:task-message",
                kwargs={
                    "task_pk": self.other_task.pk,
                },
            ),
        )

        self.assertEqual(
            response.status_code,
            404,
        )
        
    def create_project_manager_message(
        self,
        *,
        body="Consigne du chef de projet.",
        subject="Consigne chantier",
    ):
        project_manager = (
            ProjectMembership.objects
            .select_related("user")
            .get(
                project=self.project_a,
                is_active=True,
                is_project_manager_responsible=True,
            )
        )

        return (
            CommunicationService
            .send_project_member_message(
                project=self.project_a,
                author=project_manager.user,
                recipient=self.user,
                subject=subject,
                body=body,
            )
        )

    def select_project(
        self,
        project,
    ):
        return self.client.post(
            reverse(
                "chantier:project-select",
                kwargs={
                    "project_pk": project.pk,
                },
            ),
        )

    def test_message_list_displays_project_conversation(
        self,
    ):
        message = self.create_project_manager_message()

        self.select_project(self.project_a)

        response = self.client.get(
            reverse("chantier:message-list"),
        )

        self.assertEqual(
            response.status_code,
            200,
        )

        self.assertContains(
            response,
            message.conversation.title,
        )

        self.assertNotContains(
            response,
            message.body,
        )

        self.assertContains(response, str(message.author))
        self.assertContains(response, message.subject)

    def test_opening_conversation_marks_current_user_message_as_read(
        self,
    ):
        message = self.create_project_manager_message()

        recipient = (
            CommunicationMessageRecipient.objects
            .get(
                message=message,
                user=self.user,
            )
        )

        self.assertIsNone(
            recipient.read_at,
        )

        self.select_project(self.project_a)

        response = self.client.get(
            reverse(
                "chantier:message-detail",
                kwargs={
                    "conversation_pk": (
                        message.conversation.pk
                    ),
                },
            ),
        )

        self.assertEqual(
            response.status_code,
            200,
        )

        recipient.refresh_from_db()

        self.assertIsNotNone(
            recipient.read_at,
        )

    def test_reply_is_added_to_existing_conversation(
        self,
    ):
        first_message = self.create_project_manager_message(
            body="Pouvez-vous confirmer votre arrivée ?",
        )

        conversation = first_message.conversation

        self.select_project(self.project_a)

        response = self.client.post(
            reverse(
                "chantier:message-reply",
                kwargs={
                    "message_pk": first_message.pk,
                },
            ),
            {
                "body": "Oui, je suis sur place.",
                "recipients": [str(self.project_manager.pk)],
            },
        )

        self.assertRedirects(
            response,
            reverse(
                "chantier:message-detail",
                kwargs={
                    "conversation_pk": conversation.pk,
                },
            ),
            fetch_redirect_response=False,
        )

        self.assertEqual(
            conversation.messages.count(),
            2,
        )

        reply = (
            conversation.messages
            .order_by("-created_at")
            .first()
        )

        self.assertEqual(
            reply.author,
            self.user,
        )

        self.assertEqual(
            reply.body,
            "Oui, je suis sur place.",
        )

        self.assertEqual(
            reply.conversation,
            conversation,
        )

    def test_conversation_from_another_selected_project_is_not_accessible(
        self,
    ):
        message = self.create_project_manager_message()

        self.select_project(self.project_b)

        response = self.client.get(
            reverse(
                "chantier:message-detail",
                kwargs={
                    "conversation_pk": (
                        message.conversation.pk
                    ),
                },
            ),
        )

        self.assertEqual(
            response.status_code,
            404,
        )
