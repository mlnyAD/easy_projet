from uuid import uuid4

from django.test import TestCase, override_settings
from django.urls import reverse

from apps.catalogs.models import CatalogType, CatalogValue
from apps.companies.models import Company
from apps.communications.models import CommunicationMessage
from apps.core.models import ClientEnvironment
from apps.projects.models import Project, ProjectMembership
from apps.users.models import User


@override_settings(DEV_AUTO_LOGIN=False)
class ChantierMessageRecipientsTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        company = Company.objects.create(name="Société test destinataires")
        ClientEnvironment.objects.create(company=company)
        cls.user = User.objects.create(company=company, email="writer-recipients@example.com")
        cls.recipient_a = User.objects.create(company=company, email="recipient-a@example.com")
        cls.recipient_b = User.objects.create(company=company, email="recipient-b@example.com")

        def catalog_value(catalog_code, code, label):
            catalog, _ = CatalogType.objects.get_or_create(code=catalog_code, defaults={"label": catalog_code})
            value, _ = CatalogValue.objects.get_or_create(catalog_type=catalog, code=code, defaults={"label": label, "sort_order": 10})
            return value

        status = catalog_value("TEST_MSG_PROJECT_STATE", "OPEN", "Ouvert")
        role = catalog_value("USER_PROJECT_ROLE", "USER", "Utilisateur")
        level = catalog_value("USER_LEVEL_ACCESS", "STANDARD", "Standard")
        cls.project_a = Project.objects.create(company=company, reference="MSG-RECIP-A", name="Projet A", status=status)
        cls.project_b = Project.objects.create(company=company, reference="MSG-RECIP-B", name="Projet B", status=status)
        cls.other_project = Project.objects.create(company=company, reference="MSG-RECIP-C", name="Projet C", status=status)
        for project, user in ((cls.project_a, cls.user), (cls.project_b, cls.user), (cls.project_a, cls.recipient_a), (cls.project_b, cls.recipient_b)):
            ProjectMembership.objects.create(project=project, user=user, role=role, access_level=level)

    def setUp(self):
        self.client.force_login(self.user)

    def recipient_ids(self, project=None):
        query = {"project": str(project.pk)} if project else {}
        response = self.client.get(reverse("chantier:message-recipients"), query)
        self.assertEqual(response.status_code, 200)
        self.assertIn("no-store", response["Cache-Control"])
        return {entry["id"] for entry in response.json()["recipients"]}

    def test_selected_project_limits_recipients(self):
        self.assertEqual(self.recipient_ids(self.project_a), {str(self.recipient_a.pk)})
        self.assertEqual(self.recipient_ids(self.project_b), {str(self.recipient_b.pk)})

    def test_without_project_shows_shared_project_participants(self):
        self.assertEqual(self.recipient_ids(), {str(self.recipient_a.pk), str(self.recipient_b.pk)})

    def test_project_not_accessible_is_rejected(self):
        url = reverse("chantier:message-recipients")
        self.assertEqual(self.client.get(url, {"project": str(self.other_project.pk)}).status_code, 404)
        self.assertEqual(self.client.get(url, {"project": "invalide"}).status_code, 400)
        self.assertEqual(self.client.get(url, {"project": str(uuid4())}).status_code, 404)

    def test_inactive_participant_is_excluded(self):
        ProjectMembership.objects.filter(project=self.project_a, user=self.recipient_a).update(is_active=False)
        self.assertEqual(self.recipient_ids(self.project_a), set())

    def test_forged_recipient_is_rejected_on_send(self):
        response = self.client.post(reverse("chantier:message-create"), {"project": str(self.project_a.pk), "recipients": [str(self.recipient_b.pk)], "subject": "Test", "body": "Bonjour"})
        self.assertEqual(response.status_code, 200)
        self.assertIn("Chaque destinataire doit participer au projet sélectionné.", response.context["form"].non_field_errors())
        self.assertFalse(CommunicationMessage.objects.filter(author=self.user).exists())

    def test_login_required(self):
        self.client.logout()
        self.assertEqual(self.client.get(reverse("chantier:message-recipients")).status_code, 302)
