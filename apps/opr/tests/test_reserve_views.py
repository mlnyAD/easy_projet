



from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from apps.catalogs.models import CatalogType, CatalogValue
from apps.companies.models import Company
from apps.core.models import ClientEnvironment
from apps.opr.models import Opr, OprReserve
from apps.projects.models import Project, ProjectCompany, ProjectMembership
from apps.users.models import User
from apps.documents.models import Document, DocumentFolder, DocumentVersion
from apps.opr.models import OprReservePhoto
from django.core.exceptions import ValidationError
from uuid import uuid4
from unittest.mock import patch
from apps.opr.annotation_service import AnnotationConflict
from apps.documents.storage import FileSystemDocumentStorage
from django.core.files.uploadedfile import SimpleUploadedFile
from tempfile import TemporaryDirectory
from io import BytesIO
from PIL import Image
import json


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

    def create_photo(self, project=None, filename="photo.jpg"):
        project = project or self.project
        lifecycle = self.create_catalog_value("TEST_OPR_PHOTO_LIFECYCLE", "ACTIVE", "Actif")
        folder = DocumentFolder.objects.create(project=project, name="Photos")
        document = Document.objects.create(project=project, folder=folder, title="Photo", lifecycle=lifecycle, created_by=self.user)
        version = DocumentVersion.objects.create(document=document, version_number=1, original_filename=filename, storage_key=str(uuid4()), mime_type="image/jpeg" if filename.endswith("jpg") else "application/pdf", file_size=10, checksum="a" * 64, created_by=self.user)
        document.current_version = version
        document.save(update_fields=["current_version"])
        return version

    def test_existing_photo_association_and_removal_preserve_document(self):
        reserve = OprReserve.objects.create(opr=self.opr, title="Photo", author=self.user, status=self.status)
        version = self.create_photo()
        response = self.client.post(reverse("opr:reserve-photo-add", kwargs={"pk": reserve.pk}), {"version": str(version.pk)})
        self.assertEqual(response.status_code, 302)
        photo = OprReservePhoto.objects.get(reserve=reserve, version=version)
        response = self.client.post(reverse("opr:reserve-photo-remove", kwargs={"pk": reserve.pk, "photo_pk": photo.pk}))
        self.assertEqual(response.status_code, 302)
        self.assertFalse(OprReservePhoto.objects.filter(pk=photo.pk).exists())
        self.assertTrue(DocumentVersion.objects.filter(pk=version.pk).exists())

    def test_non_image_cannot_be_associated(self):
        reserve = OprReserve.objects.create(opr=self.opr, title="Photo", author=self.user, status=self.status)
        version = self.create_photo(filename="plan.pdf")
        photo = OprReservePhoto(reserve=reserve, version=version, added_by=self.user)
        with self.assertRaises(ValidationError):
            photo.full_clean()
        response = self.client.post(reverse("opr:reserve-photo-add", kwargs={"pk": reserve.pk}), {"version": str(version.pk)})
        self.assertEqual(response.status_code, 404)

    def test_anonymous_user_cannot_modify_photos(self):
        reserve = OprReserve.objects.create(opr=self.opr, title="Photo", author=self.user, status=self.status)
        self.client.logout()
        response = self.client.post(reverse("opr:reserve-photo-add", kwargs={"pk": reserve.pk}), {"version": str(uuid4())})
        self.assertEqual(response.status_code, 302)
        self.assertFalse(OprReservePhoto.objects.filter(reserve=reserve).exists())

    def test_photo_annotation_editor_requires_login(self):
        reserve = OprReserve.objects.create(opr=self.opr, title="Photo", author=self.user, status=self.status)
        version = self.create_photo()
        photo = OprReservePhoto.objects.create(reserve=reserve, version=version, added_by=self.user)
        url = reverse("opr:reserve-photo-annotate", kwargs={"pk": reserve.pk, "photo_pk": photo.pk})
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.client.logout()
        response = self.client.get(url)
        self.assertEqual(response.status_code, 302)

    def test_photo_annotation_rejects_wrong_reserve(self):
        first = OprReserve.objects.create(opr=self.opr, title="Un", author=self.user, status=self.status)
        second = OprReserve.objects.create(opr=self.opr, title="Deux", author=self.user, status=self.status)
        photo = OprReservePhoto.objects.create(reserve=first, version=self.create_photo(), added_by=self.user)
        response = self.client.get(reverse("opr:reserve-photo-annotate", kwargs={"pk": second.pk, "photo_pk": photo.pk}))
        self.assertEqual(response.status_code, 404)

    @patch("apps.opr.photo_views.save_annotations", side_effect=AnnotationConflict)
    def test_photo_save_reports_concurrent_change(self, save):
        reserve = OprReserve.objects.create(opr=self.opr, title="Photo", author=self.user, status=self.status)
        photo = OprReservePhoto.objects.create(reserve=reserve, version=self.create_photo(), added_by=self.user)
        url = reverse("opr:reserve-photo-annotate", kwargs={"pk": reserve.pk, "photo_pk": photo.pk})
        response = self.client.post(url, {"revision": "0", "annotations": "{}"})
        self.assertEqual(response.status_code, 409)
        save.assert_called_once()

    @patch("apps.opr.photo_views.save_annotations")
    def test_photo_save_forbidden_without_login(self, save):
        reserve = OprReserve.objects.create(opr=self.opr, title="Photo", author=self.user, status=self.status)
        photo = OprReservePhoto.objects.create(reserve=reserve, version=self.create_photo(), added_by=self.user)
        self.client.logout()
        url = reverse("opr:reserve-photo-annotate", kwargs={"pk": reserve.pk, "photo_pk": photo.pk})
        self.assertEqual(self.client.post(url, {"revision": "0"}).status_code, 302)
        save.assert_not_called()

    @patch("apps.opr.photo_views.save_annotations")
    @patch("apps.opr.photo_views.ProjectAuthorizationService.can_work_on_project", return_value=False)
    def test_photo_save_forbidden_to_read_only_user(self, permission, save):
        reserve = OprReserve.objects.create(opr=self.opr, title="Photo", author=self.user, status=self.status)
        photo = OprReservePhoto.objects.create(reserve=reserve, version=self.create_photo(), added_by=self.user)
        url = reverse("opr:reserve-photo-annotate", kwargs={"pk": reserve.pk, "photo_pk": photo.pk})
        self.assertEqual(self.client.post(url, {"revision": "0"}).status_code, 403)
        save.assert_not_called()

    def test_photo_save_creates_and_versions_annotated_document(self):
        reserve = OprReserve.objects.create(opr=self.opr, title="Photo", author=self.user, status=self.status)
        version = self.create_photo()
        photo = OprReservePhoto.objects.create(reserve=reserve, version=version, added_by=self.user)
        catalog, _ = CatalogType.objects.get_or_create(code="DOCUMENT_LIFECYCLE", defaults={"label": "Cycle documentaire"})
        CatalogValue.objects.get_or_create(catalog_type=catalog, code="ACTIVE", defaults={"label": "Actif", "sort_order": 10})
        url = reverse("opr:reserve-photo-annotate", kwargs={"pk": reserve.pk, "photo_pk": photo.pk})
        annotations = json.dumps({"width": 600, "layer": {"className": "Layer", "children": []}})

        def image_file():
            output = BytesIO()
            Image.new("RGB", (5, 5), "white").save(output, format="PNG")
            return SimpleUploadedFile("rendu.png", output.getvalue(), content_type="image/png")

        with TemporaryDirectory() as directory:
            storage = FileSystemDocumentStorage(directory)
            with patch("apps.opr.annotation_service.get_document_storage", return_value=storage):
                response = self.client.post(url, {"revision": "0", "annotations": annotations, "image": image_file()})
                self.assertEqual(response.status_code, 200, response.content)
                photo.refresh_from_db()
                self.assertEqual(photo.annotation_revision, 1)
                self.assertEqual(photo.version_id, version.pk)
                document_id = photo.annotated_document_id
                self.assertIsNotNone(document_id)
                response = self.client.post(url, {"revision": "1", "annotations": annotations, "image": image_file()})
                self.assertEqual(response.status_code, 200, response.content)
                photo.refresh_from_db()
                self.assertEqual(photo.annotation_revision, 2)
                self.assertEqual(photo.annotated_document_id, document_id)
                self.assertEqual(photo.annotated_document.versions.count(), 2)
                response = self.client.post(url, {"revision": "1", "annotations": annotations, "image": image_file()})
                self.assertEqual(response.status_code, 409)
                self.assertEqual(photo.annotated_document.versions.count(), 2)
