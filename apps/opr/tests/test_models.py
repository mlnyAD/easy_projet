from django.core.exceptions import ValidationError
from django.test import TestCase
from django.utils import timezone

from apps.catalogs.models import CatalogType, CatalogValue
from apps.companies.models import Company
from apps.core.models import ClientEnvironment
from apps.opr.models import (
    Opr,
    OprReserve,
    OprReserveComment,
    OprReserveCompany,
)
from apps.projects.models import Project, ProjectCompany, ProjectMembership
from apps.users.models import User


class OprModelTests(TestCase):
    """Règles métier fondamentales des objets OPR."""

    @classmethod
    def setUpTestData(cls):
        cls.company = Company.objects.create(name="Société OPR")
        cls.external_company = Company.objects.create(
            name="Société extérieure OPR"
        )

        ClientEnvironment.objects.create(company=cls.company)

        cls.user = User.objects.create(
            company=cls.company,
            email="responsable-opr@example.com",
            first_name="Marine",
            last_name="Responsable",
        )
        cls.outsider = User.objects.create(
            company=cls.company,
            email="hors-projet-opr@example.com",
            first_name="Hugo",
            last_name="Externe",
        )

        project_status = cls.create_catalog_value(
            catalog_code="TEST_OPR_PROJECT_STATUS",
            value_code="IN_PROGRESS",
            label="En cours",
        )
        project_role = cls.create_catalog_value(
            catalog_code="USER_PROJECT_ROLE",
            value_code="USER",
            label="Utilisateur",
        )
        access_level = cls.create_catalog_value(
            catalog_code="USER_LEVEL_ACCESS",
            value_code="STANDARD",
            label="Standard",
        )

        cls.to_process = cls.create_catalog_value(
            catalog_code="OPR_RESERVE_STATUS",
            value_code="TO_PROCESS",
            label="À traiter",
        )
        cls.validated = cls.create_catalog_value(
            catalog_code="OPR_RESERVE_STATUS",
            value_code="VALIDATED",
            label="Validée",
        )

        cls.project = Project.objects.create(
            company=cls.company,
            reference="PRJ-OPR-MODEL",
            name="Projet OPR modèles",
            status=project_status,
        )
        ProjectMembership.objects.create(
            project=cls.project,
            user=cls.user,
            role=project_role,
            access_level=access_level,
        )
        ProjectCompany.objects.create(
            project=cls.project,
            company=cls.company,
        )

    @classmethod
    def create_catalog_value(
        cls,
        *,
        catalog_code,
        value_code,
        label,
    ):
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

    def create_opr(self, **kwargs):
        data = {
            "project": self.project,
            "held_at": timezone.now(),
            "responsible": self.user,
        }
        data.update(kwargs)
        return Opr.objects.create(**data)

    def create_reserve(self, **kwargs):
        data = {
            "opr": self.create_opr(),
            "title": "Réserve de test",
            "author": self.user,
            "status": self.to_process,
        }
        data.update(kwargs)
        return OprReserve.objects.create(**data)

    def test_opr_reference_is_generated(self):
        opr = self.create_opr()
        self.assertEqual(opr.reference, "OPR_001")

    def test_opr_reference_sequence_is_scoped_by_project(self):
        first = self.create_opr()
        second = self.create_opr()
        self.assertEqual(first.reference, "OPR_001")
        self.assertEqual(second.reference, "OPR_002")

    def test_reserve_reference_is_generated_per_opr(self):
        opr = self.create_opr()
        first = self.create_reserve(opr=opr, title="Première réserve")
        second = self.create_reserve(opr=opr, title="Seconde réserve")
        self.assertEqual(first.reference, "RSV_001")
        self.assertEqual(second.reference, "RSV_002")

    def test_validated_reserve_cannot_be_reopened(self):
        reserve = self.create_reserve(status=self.validated)
        reserve.status = self.to_process

        with self.assertRaises(ValidationError):
            reserve.full_clean()

    def test_comment_author_must_belong_to_project(self):
        comment = OprReserveComment(
            reserve=self.create_reserve(),
            author=self.outsider,
            body="Commentaire de suivi",
        )

        with self.assertRaises(ValidationError):
            comment.full_clean()

    def test_external_company_must_be_declared_explicitly(self):
        assignment = OprReserveCompany(
            reserve=self.create_reserve(),
            company=self.external_company,
        )

        with self.assertRaises(ValidationError):
            assignment.full_clean()

        assignment.is_external = True
        assignment.full_clean()
