from django.core.exceptions import ValidationError
from django.test import TestCase, override_settings
from django.urls import reverse

from apps.catalogs.models import CatalogType, CatalogValue
from apps.communications.recipient_scope import CommunicationRecipientScope as Scope
from apps.companies.models import Company
from apps.core.models import ClientEnvironment, ClientEnvironmentMembership
from apps.projects.models import Project, ProjectMembership
from apps.users.models import User


@override_settings(DEV_AUTO_LOGIN=False)
class CommunicationRecipientScopeTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.company_a = Company.objects.create(name="Client A")
        cls.company_b = Company.objects.create(name="Client B")
        cls.env_a = ClientEnvironment.objects.create(company=cls.company_a)
        cls.env_b = ClientEnvironment.objects.create(company=cls.company_b)
        cls.sender = User.objects.create(company=cls.company_a, email="sender@example.com")
        cls.member = User.objects.create(company=cls.company_a, email="member@example.com")
        cls.other = User.objects.create(company=cls.company_b, email="other@example.com")
        cls.disabled = User.objects.create(company=cls.company_a, email="inactive@example.com", is_active=False)
        for user in (cls.sender, cls.member, cls.disabled):
            ClientEnvironmentMembership.objects.create(client_environment=cls.env_a, user=user)
        ClientEnvironmentMembership.objects.create(client_environment=cls.env_b, user=cls.other)

        status_type = CatalogType.objects.create(code="SCOPE_PRJ_STATUS", label="Statut")
        status = CatalogValue.objects.create(catalog_type=status_type, code="OPEN", label="Ouvert")
        role_type = CatalogType.objects.create(code="USER_PROJECT_ROLE", label="Rôle")
        role = CatalogValue.objects.create(catalog_type=role_type, code="USER", label="Utilisateur")
        access_type = CatalogType.objects.create(code="USER_LEVEL_ACCESS", label="Accès")
        access = CatalogValue.objects.create(catalog_type=access_type, code="STANDARD", label="Standard")
        cls.project = Project.objects.create(company=cls.company_a, reference="SCOPE-A", name="Projet A", status=status)
        cls.other_project = Project.objects.create(company=cls.company_b, reference="SCOPE-B", name="Projet B", status=status)
        for user in (cls.sender, cls.member):
            ProjectMembership.objects.create(project=cls.project, user=user, role=role, access_level=access)

    def test_one_environment_is_automatic_and_filters_members(self):
        self.assertEqual(list(Scope.recipients(user=self.sender)), [self.member])

    def test_several_environments_require_explicit_choice(self):
        ClientEnvironmentMembership.objects.create(client_environment=self.env_b, user=self.sender)
        with self.assertRaises(ValidationError):
            list(Scope.recipients(user=self.sender))
        self.assertEqual(list(Scope.recipients(user=self.sender, environment_id=self.env_b.pk)), [self.other])

    def test_unavailable_or_malformed_environment_is_rejected(self):
        for environment_id in (self.env_b.pk, "invalide"):
            with self.assertRaises(ValidationError):
                Scope.recipients(user=self.sender, environment_id=environment_id)

    def test_no_environment_returns_no_recipients(self):
        user = User.objects.create(company=self.company_a, email="none@example.com")
        self.assertFalse(Scope.recipients(user=user).exists())

    def test_project_members_and_access_are_checked(self):
        self.assertEqual(list(Scope.recipients(user=self.sender, project=self.project)), [self.member])
        with self.assertRaises(ValidationError):
            Scope.recipients(user=self.sender, project=self.other_project)
        with self.assertRaises(ValidationError):
            Scope.validate_recipients(user=self.sender, project=self.project, recipients=[self.other])

    def test_inactive_project_membership_is_excluded(self):
        ProjectMembership.objects.filter(project=self.project, user=self.member).update(is_active=False)
        self.assertFalse(Scope.recipients(user=self.sender, project=self.project).exists())

    def test_system_admin_must_choose_between_active_environments(self):
        self.sender.is_system_admin = True
        self.sender.save(update_fields=["is_system_admin"])
        with self.assertRaises(ValidationError):
            Scope.resolve_environment(user=self.sender)
        self.assertEqual(Scope.resolve_environment(user=self.sender, environment_id=self.env_b.pk), self.env_b)

    def test_inactive_sender_has_no_recipients(self):
        self.sender.is_active = False
        self.sender.save(update_fields=["is_active"])
        self.assertFalse(Scope.recipients(user=self.sender).exists())

    def test_endpoint_returns_only_selected_environment_users(self):
        ClientEnvironmentMembership.objects.create(client_environment=self.env_b, user=self.sender)
        self.client.force_login(self.sender)
        url = reverse("communications:recipients")
        self.assertEqual(self.client.get(url).status_code, 400)
        response = self.client.get(url, {"environment": str(self.env_b.pk)})
        self.assertEqual(response.status_code, 200)
        self.assertEqual([item["id"] for item in response.json()["recipients"]], [str(self.other.pk)])

    def test_endpoint_rejects_inaccessible_project(self):
        self.client.force_login(self.sender)
        response = self.client.get(reverse("communications:recipients"), {"project": str(self.other_project.pk)})
        self.assertEqual(response.status_code, 400)

    def test_bureau_rejects_recipient_from_wrong_environment(self):
        self.client.force_login(self.sender)
        response = self.client.post(reverse("communications:message-create"), {
            "body": "Bonjour", "environment": str(self.env_a.pk),
            "internal_recipients": [str(self.other.pk)],
        })
        self.assertEqual(response.status_code, 400)

    def test_bureau_rejects_multiple_projects(self):
        self.client.force_login(self.sender)
        response = self.client.post(reverse("communications:message-create"), {
            "body": "Bonjour", "internal_recipients": [str(self.member.pk)],
            "projects": [str(self.project.pk), str(self.other_project.pk)],
        })
        self.assertEqual(response.status_code, 400)

    def test_bureau_accepts_scoped_environment_recipient(self):
        self.client.force_login(self.sender)
        response = self.client.post(reverse("communications:message-create"), {
            "body": "Bonjour",
            "environment": str(self.env_a.pk),
            "internal_recipients": [str(self.member.pk)],
            "projects": "",
        })
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json()["ok"])

    def test_chantier_rejects_recipient_outside_environment(self):
        self.client.force_login(self.sender)
        response = self.client.post(reverse("chantier:message-create"), {
            "body": "Bonjour", "environment": str(self.env_a.pk),
            "recipients": [str(self.other.pk)],
        })
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.context["form"].errors)
