from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from apps.catalogs.models import CatalogType, CatalogValue
from apps.companies.models import Company
from apps.core.models import ClientEnvironment
from apps.opr.dashboard_service import ReserveDashboardService
from apps.opr.models import Opr, OprReserve
from apps.projects.models import Project, ProjectMembership
from apps.users.models import User


@override_settings(DEV_AUTO_LOGIN=False)
class ReserveDashboardTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        company = Company.objects.create(name="Société indicateur réserves")
        ClientEnvironment.objects.create(company=company)
        cls.user = User.objects.create(company=company, email="reserves-tableau@example.com", first_name="Jean", last_name="Test")
        cls.other = User.objects.create(company=company, email="reserves-autre@example.com", first_name="Alex", last_name="Test")

        def value(catalog, code):
            kind, _ = CatalogType.objects.get_or_create(code=catalog, defaults={"label": catalog})
            result, _ = CatalogValue.objects.get_or_create(catalog_type=kind, code=code, defaults={"label": code})
            return result

        progress = value("PROJECT_STATUS", "IN_PROGRESS")
        completed = value("PROJECT_STATUS", "COMPLETED")
        role = value("USER_PROJECT_ROLE", "USER")
        access = value("USER_LEVEL_ACCESS", "STANDARD")
        cls.todo = value("OPR_RESERVE_STATUS", "TO_PROCESS")
        cls.validated = value("OPR_RESERVE_STATUS", "VALIDATED")
        cls.project = Project.objects.create(company=company, reference="RES-TAB-01", name="Projet visible", status=progress)
        hidden = Project.objects.create(company=company, reference="RES-TAB-02", name="Projet hors périmètre", status=progress)
        finished = Project.objects.create(company=company, reference="RES-TAB-03", name="Projet terminé", status=completed)
        for project in (cls.project, finished):
            ProjectMembership.objects.create(project=project, user=cls.user, role=role, access_level=access)
        for project in (hidden,):
            ProjectMembership.objects.create(project=project, user=cls.other, role=role, access_level=access)
        def opr(project, user):
            return Opr.objects.create(project=project, held_at=timezone.now(), responsible=user)
        cls.opr = opr(cls.project, cls.user)
        cls.first = OprReserve.objects.create(opr=cls.opr, author=cls.user, title="Visible", status=cls.todo)
        OprReserve.objects.create(opr=cls.opr, author=cls.user, title="Validée", status=cls.validated)
        OprReserve.objects.create(opr=cls.opr, author=cls.user, title="Inactive", status=cls.todo, is_active=False)
        OprReserve.objects.create(opr=opr(hidden, cls.other), author=cls.other, title="Hors périmètre", status=cls.todo)
        OprReserve.objects.create(opr=opr(finished, cls.user), author=cls.user, title="Projet terminé", status=cls.todo)

    def test_detail_uses_standard_header_and_cards(self):
        self.client.force_login(self.user)
        response = self.client.get(reverse("opr:dashboard-reserves"))
        self.assertContains(response, "ep-page-header")
        self.assertContains(response, "Retour au tableau de bord")
        self.assertContains(response, "ep-card")

    def test_summary_counts_active_reserves_in_portfolio_including_validated(self):
        summary = ReserveDashboardService.summary(user=self.user)
        self.assertEqual(summary["total"], 2)
        self.assertEqual(sum(status["count"] for status in summary["statuses"]), 2)

    def test_detail_is_scoped_and_grouped(self):
        self.client.force_login(self.user)
        response = self.client.get(reverse("opr:dashboard-reserves"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            set(response.context["reserves"].values_list("title", flat=True)),
            {"Visible", "Validée"},
        )
        self.assertContains(response, "Projet visible")
        self.assertContains(response, "Visible")

    def test_detail_requires_authentication(self):
        self.assertEqual(self.client.get(reverse("opr:dashboard-reserves")).status_code, 302)

    def test_home_displays_reserve_summary(self):
        self.client.force_login(self.user)
        session = self.client.session
        session["presentation_mode_override"] = "BUREAU"
        session.save()
        response = self.client.get(reverse("home"))
        self.assertEqual(response.status_code, 200)
        entries = {
            entry.widget.code: entry.data
            for entry in response.context["dashboard_entries"]
        }
        self.assertEqual(entries["reserves"]["total"], 2)
        self.assertContains(response, "Réserves actives")
        self.assertContains(response, reverse("opr:dashboard-reserves"))

    def test_no_operational_role_gets_no_summary_and_404(self):
        user = User.objects.create(company=self.project.company, email="sans-role@example.com", first_name="Sans", last_name="Rôle", is_system_admin=True)
        self.assertIsNone(ReserveDashboardService.summary(user=user))
        self.client.force_login(user)
        self.assertEqual(self.client.get(reverse("opr:dashboard-reserves")).status_code, 404)
