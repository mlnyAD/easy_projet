from decimal import Decimal

from django.test import TestCase, override_settings
from django.urls import reverse

from apps.catalogs.models import CatalogType, CatalogValue
from apps.companies.models import Company
from apps.core.models import ClientEnvironment, ClientEnvironmentMembership
from apps.projects.models import Project, ProjectMembership
from apps.risks.dashboard_service import RiskDashboardService
from apps.risks.models import Risk
from apps.users.models import User


@override_settings(DEV_AUTO_LOGIN=False)
class RiskDashboardTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        company = Company.objects.create(name="Société risques indicateur")
        environment = ClientEnvironment.objects.create(company=company)
        cls.admin = User.objects.create(company=company, email="risque-admin@example.com", first_name="Alice", last_name="Admin")
        cls.manager = User.objects.create(company=company, email="risque-chef@example.com", first_name="Camille", last_name="Chef")
        cls.member = User.objects.create(company=company, email="risque-membre@example.com", first_name="Emile", last_name="Membre")
        cls.system = User.objects.create(company=company, email="risque-systeme@example.com", first_name="Sys", last_name="Admin", is_system_admin=True)
        ClientEnvironmentMembership.objects.create(user=cls.admin, client_environment=environment, is_client_admin=True)

        def value(catalog, code):
            kind, _ = CatalogType.objects.get_or_create(code=catalog, defaults={"label": catalog})
            item, _ = CatalogValue.objects.get_or_create(catalog_type=kind, code=code, defaults={"label": code})
            return item

        project_status = value("PROJECT_STATUS", "IN_PROGRESS")
        role = value("USER_PROJECT_ROLE", "PROJECT_MANAGER")
        member_role = value("USER_PROJECT_ROLE", "USER")
        access = value("USER_LEVEL_ACCESS", "STANDARD")
        cls.project = Project.objects.create(company=company, reference="RISK-TAB-01", name="Projet pilote", status=project_status)
        other = Project.objects.create(company=company, reference="RISK-TAB-02", name="Autre projet", status=project_status)
        ProjectMembership.objects.create(project=cls.project, user=cls.manager, role=role, access_level=access)
        ProjectMembership.objects.create(project=cls.project, user=cls.member, role=member_role, access_level=access)
        cls.risk_type = value("RISK_TYPE", "RISK")
        cls.opportunity = value("RISK_TYPE", "OPPORTUNITY")
        cls.fields = {
            "origin": value("RISK_ORIGIN", "INTERNAL"),
            "risk_type": cls.risk_type,
            "risk_class": value("RISK_CLASS", "TECHNICAL"),
            "impact": value("RISK_IMPACT", "COST"),
            "severity": value("RISK_GRAVITY", "MEDIUM"),
            "probability": value("RISK_PROBABILITY", "MEDIUM"),
            "status": value("RISK_STATE", "ACTIVE"),
            "criticality": value("RISK_CRITICALITY", "HIGH"),
        }
        cls.make_risk(project=cls.project, title="Chiffré", estimated_cost=Decimal("120.00"))
        cls.make_risk(project=cls.project, title="Non chiffré", estimated_cost=None)
        cls.make_risk(project=other, title="Autre projet", estimated_cost=Decimal("30.00"))
        cls.make_risk(project=cls.project, title="Inactif", is_active=False, estimated_cost=Decimal("90.00"))
        fields = dict(cls.fields, risk_type=cls.opportunity)
        Risk.objects.create(project=cls.project, title="Opportunité", estimated_cost=Decimal("500.00"), **fields)

    @classmethod
    def make_risk(cls, **kwargs):
        return Risk.objects.create(**cls.fields, **kwargs)

    def test_manager_summary_excludes_other_project_inactive_and_opportunity(self):
        summary = RiskDashboardService.summary(user=self.manager)
        self.assertEqual(summary["total"], 2)
        self.assertEqual(summary["estimated_cost"], Decimal("120.00"))
        self.assertEqual(summary["uncosted"], 1)
        self.assertEqual(sum(row["count"] for row in summary["levels"]), 2)

    def test_admin_summary_covers_administered_projects(self):
        summary = RiskDashboardService.summary(user=self.admin)
        self.assertEqual(summary["total"], 3)
        self.assertEqual(summary["estimated_cost"], Decimal("150.00"))

    def test_member_and_system_only_do_not_get_financial_indicator(self):
        self.assertIsNone(RiskDashboardService.summary(user=self.member))
        self.assertIsNone(RiskDashboardService.summary(user=self.system))

    def test_home_displays_risk_indicator_for_manager(self):
        self.client.force_login(self.manager)
        session = self.client.session
        session["presentation_mode_override"] = "BUREAU"
        session.save()
        response = self.client.get(reverse("home"))
        self.assertEqual(response.status_code, 200)
        entries = {
            entry.widget.code: entry.data
            for entry in response.context["dashboard_entries"]
        }
        self.assertEqual(entries["risks"]["total"], 2)
        self.assertContains(response, "Risques actifs")
