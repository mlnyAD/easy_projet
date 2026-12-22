

from django.test import TestCase, override_settings
from django.urls import reverse

from apps.catalogs.models import CatalogType, CatalogValue
from apps.companies.models import Company
from apps.documents.models import DocumentFolder
from apps.licenses.models import ClientEnvironment
from apps.projects.models import (
    Project,
    ProjectMembership,
)
from apps.users.models import User


@override_settings(
    DEV_AUTO_LOGIN=False,
)
class DocumentPagesRenderingTests(TestCase):

    @classmethod
    def setUpTestData(cls):
        cls.company = Company.objects.create(
            name="Société test rendu pages GED",
        )

        cls.client_environment = (
            ClientEnvironment.objects.create(
                company=cls.company,
            )
        )

        cls.access_level_type = (
            CatalogType.objects.create(
                code="USER_LEVEL_ACCESS",
                label="Niveau accès utilisateur",
            )
        )

        cls.access_level = CatalogValue.objects.create(
            catalog_type=cls.access_level_type,
            code="STANDARD",
            label="Standard",
            sort_order=10,
        )

        cls.user = User.objects.create(
            company=cls.company,
            email="render-pages@example.com",
            first_name="Jean",
            last_name="Dossier",
        )

        cls.project_status_type = (
            CatalogType.objects.create(
                code="TEST_RENDER_PROJECT",
                label="Statut projet test",
            )
        )

        cls.project_status = (
            CatalogValue.objects.create(
                catalog_type=cls.project_status_type,
                code="IN_PROGRESS",
                label="En cours",
                sort_order=10,
            )
        )

        cls.project_role_type = (
            CatalogType.objects.create(
                code="USER_PROJECT_ROLE",
                label="Rôle sur projet",
            )
        )

        cls.project_role = (
            CatalogValue.objects.create(
                catalog_type=cls.project_role_type,
                code="USER",
                label="Utilisateur",
                sort_order=10,
            )
        )

        cls.project = Project.objects.create(
            company=cls.company,
            reference="PRJ-GED-RENDER-001",
            name="Projet rendu pages GED",
            status=cls.project_status,
        )

        ProjectMembership.objects.create(
            project=cls.project,
            user=cls.user,
            role=cls.project_role,
            access_level=cls.access_level,
        )

    def setUp(self):
        self.client.force_login(
            self.user
        )

    def test_explorer_uses_edf_components(self):
        response = self.client.get(
            reverse("documents:explorer", kwargs={"project_id": self.project.pk})
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "ep-page-header")
        self.assertContains(response, "ep-explorer")
        self.assertContains(response, "ep-explorer-content")
        self.assertContains(response, "ep-context-menu")
        self.assertContains(response, 'id="document-items"')

    def test_trash_uses_standard_page_header(self):
        response = self.client.get(
            reverse("documents:trash", kwargs={"project_id": self.project.pk})
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "ep-page-header")
        self.assertContains(response, "Corbeille")
        self.assertContains(response, "Documentation")

    def test_favorites_and_photo_album_render(self):
        favorites = self.client.get(reverse("documents:favorites"))
        album = self.client.get(
            reverse("documents:photo-album", kwargs={"project_id": self.project.pk})
        )

        self.assertEqual(favorites.status_code, 200)
        self.assertContains(favorites, "ep-doc-list-frame")
        self.assertEqual(album.status_code, 200)
        self.assertContains(album, "ep-empty-state")

    def test_doe_generate_form_uses_standard_header(self):
        response = self.client.get(
            reverse("documents:doe-generate", kwargs={"project_id": self.project.pk})
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "ep-page-header")
        self.assertContains(response, "Générer le DOE")
