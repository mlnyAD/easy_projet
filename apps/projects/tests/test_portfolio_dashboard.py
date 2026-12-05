from django.test import TestCase, override_settings
from django.urls import reverse

from apps.catalogs.models import CatalogType, CatalogValue
from apps.companies.models import Company
from apps.core.models import ClientEnvironment, ClientEnvironmentMembership
from apps.projects.models import Project, ProjectMembership
from apps.projects.services.portfolio_dashboard import PortfolioDashboardService
from apps.users.models import User


@override_settings(DEV_AUTO_LOGIN=False)
class PortfolioDashboardTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.company = Company.objects.create(name="Entreprise tableau")
        cls.env = ClientEnvironment.objects.create(company=cls.company)
        cls.other_company = Company.objects.create(name="Autre entreprise")
        cls.other_env = ClientEnvironment.objects.create(company=cls.other_company)
        cls.user = User.objects.create(company=cls.company, email="tableau@example.com", first_name="Jean", last_name="Test")
        cls.system = User.objects.create(company=cls.company, email="systeme@example.com", first_name="Admin", last_name="Systeme", is_system_admin=True)
        def value(catalog, code):
            kind, _ = CatalogType.objects.get_or_create(code=catalog, defaults={"label": catalog})
            item, _ = CatalogValue.objects.get_or_create(catalog_type=kind, code=code, defaults={"label": code})
            return item
        cls.role_user = value("USER_PROJECT_ROLE", "USER")
        cls.role_manager = value("USER_PROJECT_ROLE", "PROJECT_MANAGER")
        cls.access = value("USER_LEVEL_ACCESS", "STANDARD")
        cls.in_progress = value("PROJECT_STATUS", "IN_PROGRESS")
        cls.in_validation = value("PROJECT_STATUS", "IN_VALIDATION")
        cls.completed = value("PROJECT_STATUS", "COMPLETED")
        cls.p1 = Project.objects.create(company=cls.company, reference="TAB-001", name="Visible", status=cls.in_progress, progress_percent=37)
        cls.p2 = Project.objects.create(company=cls.company, reference="TAB-002", name="Validation", status=cls.in_validation)
        cls.p3 = Project.objects.create(company=cls.company, reference="TAB-003", name="Termine", status=cls.completed)
        cls.p4 = Project.objects.create(company=cls.other_company, reference="TAB-004", name="Autre", status=cls.in_progress)

    def membership(self, project, role):
        return ProjectMembership.objects.create(project=project, user=self.user, role=role, access_level=self.access)

    def test_member_only_sees_assigned_projects_and_matching_statuses(self):
        self.membership(self.p1, self.role_user)
        self.membership(self.p3, self.role_user)
        role, projects = PortfolioDashboardService.projects(user=self.user)
        self.assertEqual(role, "member")
        self.assertEqual(list(projects), [self.p1])
        self.assertEqual(PortfolioDashboardService.summary(user=self.user)["total"], 1)

    def test_manager_overrides_member_and_excludes_transverse_projects(self):
        self.membership(self.p1, self.role_manager)
        self.membership(self.p2, self.role_user)
        role, projects = PortfolioDashboardService.projects(user=self.user)
        self.assertEqual(role, "project_manager")
        self.assertEqual(list(projects), [self.p1])

    def test_admin_overrides_manager_and_is_limited_to_administered_environment(self):
        self.membership(self.p4, self.role_manager)
        ClientEnvironmentMembership.objects.create(user=self.user, client_environment=self.env, is_client_admin=True)
        role, projects = PortfolioDashboardService.projects(user=self.user)
        self.assertEqual(role, "client_admin")
        self.assertEqual(set(projects), {self.p1, self.p2})
        self.assertEqual(PortfolioDashboardService.summary(user=self.user)["in_validation"], 1)

    def test_system_admin_without_operational_role_has_no_dashboard(self):
        self.assertIsNone(PortfolioDashboardService.summary(user=self.system))
        self.client.force_login(self.system)
        self.assertEqual(self.client.get(reverse("projects:portfolio-projects")).status_code, 404)

    def test_detail_is_scoped_and_shows_progress(self):
        self.membership(self.p1, self.role_user)
        self.client.force_login(self.user)
        response = self.client.get(reverse("projects:portfolio-projects"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Visible")
        self.assertContains(response, "37 %")
        self.assertNotContains(response, "Validation")

    def test_detail_requires_login(self):
        self.assertEqual(self.client.get(reverse("projects:portfolio-projects")).status_code, 302)
