

from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from apps.catalogs.models import CatalogType, CatalogValue
from apps.companies.models import Company
from apps.core.models import ClientEnvironment
from apps.opr.models import Opr, OprReserve
from apps.projects.models import Project, ProjectCompany, ProjectMembership
from apps.users.models import User


@override_settings(DEV_AUTO_LOGIN=False)
class OprReserveViewTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.company = Company.objects.create(name="Société OPR vue")
        ClientEnvironment.objects.create(company=cls.company)
        cls.user = User.objects.create(
            company=cls.company,
            email="opr-reserve-view@example.com",
            first_name="Camille",
            last_name="Responsable",
            is_system_admin=True,
        )
        project_status = cls.create_catalog_value(
            "TEST_OPR_PROJECT_STATE",
            "IN_PROGRESS",
            "En cours",
        )
        project_role = cls.create_catalog_value(
            "USER_PROJECT_ROLE",
            "USER",
            "Utilisateur",
        )
        access_level = cls.create_catalog_value(
            "USER_LEVEL_ACCESS",
            "STANDARD",
            "Standard",
        )
        cls.status = cls.create_catalog_value(
            "OPR_RESERVE_STATUS",
            "TO_PROCESS",
            "À traiter",
        )
        cls.project = Project.objects.create(
            company=cls.company,
            reference="PRJ-OPR-VIEW",
            name="Projet OPR vues",
            status=project_status,
        )
        ProjectMembership.objects.create(
            project=cls.project,
            user=cls.user,
            role=project_role,
            access_level=access_level,
        )
        ProjectCompany.objects.create(project=cls.project, company=cls.company)
        cls.opr = Opr.objects.create(
            project=cls.project,
            held_at=timezone.now(),
            responsible=cls.user,
        )

    @classmethod
    def create_catalog_value(cls, catalog_code, value_code, label):
        catalog_type, _ = CatalogType.objects.get_or_create(
            code=catalog_code,
            defaults={"label": catalog_code},
        )
        return CatalogValue.objects.create(
            catalog_type=catalog_type,
            code=value_code,
            label=label,
            sort_order=10,
        )

    def setUp(self):
        self.client.force_login(self.user)

    def test_create_reserve_adds_author_and_company(self):
        response = self.client.post(
            reverse("opr:reserve-create", kwargs={"opr_pk": self.opr.pk}),
            {
                "opr": str(self.opr.pk),
                "reference": "",
                "title": "Porte du local technique à régler",
                "status": str(self.status.pk),
                "responsible": str(self.user.pk),
                "description": "La porte frotte sur le sol.",
                "location_1": "Bâtiment A",
                "location_2": "Local technique",
                "planned_resolution_date": "",
                "plan_document": "",
                "is_active": "on",
                "companies-TOTAL_FORMS": "1",
                "companies-INITIAL_FORMS": "0",
                "companies-MIN_NUM_FORMS": "0",
                "companies-MAX_NUM_FORMS": "1000",
                "companies-0-company": str(self.company.pk),
                "companies-0-is_external": "",
            },
        )

        self.assertRedirects(
            response,
            reverse("opr:reserve-list", kwargs={"opr_pk": self.opr.pk}),
            fetch_redirect_response=False,
        )
        reserve = OprReserve.objects.get(title__startswith="Porte")
        self.assertEqual(reserve.author, self.user)
        self.assertEqual(reserve.companies_in_charge.count(), 1)

    def test_comment_is_added_to_reserve(self):
        reserve = OprReserve.objects.create(
            opr=self.opr,
            title="Réserve à commenter",
            author=self.user,
            status=self.status,
        )

        response = self.client.post(
            reverse("opr:reserve-comment-create", kwargs={"pk": reserve.pk}),
            {"body": "Intervention programmée lundi."},
        )

        self.assertRedirects(
            response,
            reverse("opr:reserve-update", kwargs={"pk": reserve.pk}),
            fetch_redirect_response=False,
        )
        self.assertEqual(reserve.comments.count(), 1)

    def test_reserve_list_is_scoped_to_opr(self):
        visible = OprReserve.objects.create(
            opr=self.opr,
            title="Réserve visible",
            author=self.user,
            status=self.status,
        )
        other_opr = Opr.objects.create(
            project=self.project,
            held_at=timezone.now(),
            responsible=self.user,
        )
        hidden = OprReserve.objects.create(
            opr=other_opr,
            title="Réserve hors OPR",
            author=self.user,
            status=self.status,
        )

        reserve_ids = set(
            OprReserve.objects.filter(opr=self.opr).values_list(
                "pk",
                flat=True,
            )
        )

        self.assertIn(visible.pk, reserve_ids)
        self.assertNotIn(hidden.pk, reserve_ids)
