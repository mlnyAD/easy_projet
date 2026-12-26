from django.test import TestCase, override_settings
from django.urls import reverse

from apps.catalogs.models import CatalogType, CatalogValue
from apps.companies.models import Company
from apps.core.models import ClientEnvironment
from apps.dashboard.models import UserDashboardPreference
from apps.dashboard.registry import DEFAULT_CODES
from apps.dashboard.services import DashboardService
from apps.projects.models import Project, ProjectMembership
from apps.users.models import User


@override_settings(DEV_AUTO_LOGIN=False)
class DashboardTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        company = Company.objects.create(name="Société accueil")
        ClientEnvironment.objects.create(company=company)

        def value(catalog, code):
            kind, _ = CatalogType.objects.get_or_create(
                code=catalog, defaults={"label": catalog}
            )
            result, _ = CatalogValue.objects.get_or_create(
                catalog_type=kind, code=code, defaults={"label": code}
            )
            return result

        progress = value("PROJECT_STATUS", "IN_PROGRESS")
        role = value("USER_PROJECT_ROLE", "USER")
        access = value("USER_LEVEL_ACCESS", "STANDARD")

        cls.user = User.objects.create(
            company=company, email="accueil-a@example.com",
            first_name="A", last_name="A",
        )
        cls.other = User.objects.create(
            company=company, email="accueil-b@example.com",
            first_name="B", last_name="B",
        )
        cls.nobody = User.objects.create(
            company=company, email="accueil-c@example.com",
            first_name="C", last_name="C",
        )

        cls.mine = Project.objects.create(
            company=company, reference="ACC-1", name="Projet de A",
            status=progress, progress_percent=40,
        )
        cls.theirs = Project.objects.create(
            company=company, reference="ACC-2", name="Projet de B",
            status=progress, progress_percent=90,
        )
        ProjectMembership.objects.create(
            project=cls.mine, user=cls.user, role=role, access_level=access
        )
        ProjectMembership.objects.create(
            project=cls.theirs, user=cls.other, role=role, access_level=access
        )

    def home(self, user):
        self.client.force_login(user)
        session = self.client.session
        session["presentation_mode_override"] = "BUREAU"
        session.save()
        return self.client.get(reverse("home"))

    def codes(self, response):
        return [e.widget.code for e in response.context["dashboard_entries"]]

    def test_default_home_shows_default_widgets_with_data(self):
        response = self.home(self.user)

        self.assertEqual(response.status_code, 200)
        self.assertIn("portfolio_projects", self.codes(response))
        self.assertNotIn("project_progress", self.codes(response))

    def test_library_offers_progress_chart(self):
        response = self.home(self.user)

        library = [e.widget.code for e in response.context["dashboard_library"]]
        self.assertIn("project_progress", library)
        self.assertContains(response, "dashboard-dialog")

    def test_user_choice_is_saved_and_ordered(self):
        self.client.force_login(self.user)

        response = self.client.post(
            reverse("dashboard:save"),
            {"widget": ["project_progress", "portfolio_projects"]},
        )
        self.assertEqual(response.status_code, 302)

        self.assertEqual(
            DashboardService.get_selected_codes(self.user),
            ["project_progress", "portfolio_projects"],
        )
        response = self.home(self.user)
        self.assertEqual(
            self.codes(response), ["project_progress", "portfolio_projects"]
        )

    def test_chart_only_contains_the_users_projects(self):
        UserDashboardPreference.objects.create(
            user=self.user, widget_codes=["project_progress"]
        )

        response = self.home(self.user)

        self.assertContains(response, "Projet de A")
        self.assertNotContains(response, "Projet de B")

    def test_user_without_projects_cannot_pick_or_see_project_widgets(self):
        self.client.force_login(self.nobody)
        self.client.post(
            reverse("dashboard:save"),
            {"widget": ["project_progress", "unknown", "risks"]},
        )

        self.assertEqual(
            DashboardService.get_selected_codes(self.nobody), []
        )

        # Même une préférence forgée en base n'affiche rien.
        UserDashboardPreference.objects.filter(user=self.nobody).update(
            widget_codes=["project_progress"]
        )
        response = self.home(self.nobody)
        self.assertEqual(self.codes(response), [])
        self.assertNotContains(response, "Projet de A")

    def test_reset_restores_default(self):
        UserDashboardPreference.objects.create(
            user=self.user, widget_codes=["project_progress"]
        )
        self.client.force_login(self.user)

        self.client.post(reverse("dashboard:save"), {"action": "reset"})

        self.assertEqual(
            DashboardService.get_selected_codes(self.user), list(DEFAULT_CODES)
        )

    def test_anonymous_cannot_save(self):
        response = self.client.post(reverse("dashboard:save"), {"widget": ["risks"]})

        self.assertEqual(response.status_code, 302)
        self.assertFalse(UserDashboardPreference.objects.exists())
