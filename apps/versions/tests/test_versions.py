from datetime import date

from django.test import TestCase, override_settings
from django.urls import reverse

from apps.companies.models import Company
from apps.users.models import User
from apps.versions.models import CommercialVersion


@override_settings(DEV_AUTO_LOGIN=False)
class VersionsViewTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        company = Company.objects.create(name="Société versions")

        cls.admin = User.objects.create(
            company=company,
            email="versions-admin@example.com",
            first_name="Sys",
            last_name="Admin",
            is_system_admin=True,
        )
        cls.reader = User.objects.create(
            company=company,
            email="versions-reader@example.com",
            first_name="Lecteur",
            last_name="Simple",
        )
        CommercialVersion.objects.create(
            version="1.0",
            released_on=date(2026, 12, 1),
            changes="Première version\nSeconde ligne",
        )

    payload = {
        "version": "1.1",
        "released_on": "2026-12-22",
        "changes": "Listes unifiées",
    }

    def test_anonymous_is_redirected(self):
        response = self.client.get(reverse("versions:list"))

        self.assertEqual(response.status_code, 302)

    def test_reader_sees_versions_without_edit_controls(self):
        self.client.force_login(self.reader)

        response = self.client.get(reverse("versions:list"))

        self.assertContains(response, "Première version")
        self.assertContains(response, "Version logicielle")
        self.assertNotContains(response, 'id="version-dialog"')
        self.assertNotContains(response, "Nouvelle version commerciale")
        self.assertNotContains(response, "Corriger la version")

    def test_page_offers_back_to_home(self):
        self.client.force_login(self.reader)

        response = self.client.get(reverse("versions:list"))

        self.assertContains(response, "Retour à l’accueil")
        self.assertContains(response, 'href="%s"' % reverse("home"))

    def test_reader_cannot_create(self):
        self.client.force_login(self.reader)

        response = self.client.post(reverse("versions:create"), self.payload)

        self.assertEqual(response.status_code, 403)
        self.assertFalse(CommercialVersion.objects.filter(version="1.1").exists())

    def test_admin_sees_dialog_and_creates(self):
        self.client.force_login(self.admin)

        page = self.client.get(reverse("versions:list"))
        self.assertContains(page, "Nouvelle version commerciale")
        self.assertContains(page, "Corriger la version")
        self.assertNotContains(page, 'id="version-dialog"')

        dialog = self.client.get(reverse("versions:create"))
        self.assertContains(dialog, 'id="version-dialog"')

        response = self.client.post(reverse("versions:create"), self.payload)

        self.assertRedirects(response, reverse("versions:list"))
        created = CommercialVersion.objects.get(version="1.1")
        self.assertEqual(created.created_by, self.admin)

    def test_duplicate_version_reopens_dialog_with_error(self):
        self.client.force_login(self.admin)

        response = self.client.post(
            reverse("versions:create"),
            {**self.payload, "version": "1.0"},
        )

        self.assertEqual(response.status_code, 400)
        self.assertContains(response, 'id="version-dialog"', status_code=400)
        self.assertEqual(CommercialVersion.objects.count(), 1)

    def test_admin_can_correct_a_version(self):
        existing = CommercialVersion.objects.get(version="1.0")
        self.client.force_login(self.admin)

        dialog = self.client.get(reverse("versions:update", args=[existing.pk]))
        self.assertContains(dialog, "Modifier la version 1.0")

        response = self.client.post(
            reverse("versions:update", args=[existing.pk]),
            {**self.payload, "version": "1.0.1"},
        )

        self.assertRedirects(response, reverse("versions:list"))
        existing.refresh_from_db()
        self.assertEqual(existing.version, "1.0.1")
        self.assertIsNone(existing.created_by)

    def test_reader_cannot_correct(self):
        existing = CommercialVersion.objects.get(version="1.0")
        self.client.force_login(self.reader)

        url = reverse("versions:update", args=[existing.pk])

        self.assertEqual(self.client.get(url).status_code, 403)
        self.assertEqual(self.client.post(url, self.payload).status_code, 403)
        existing.refresh_from_db()
        self.assertEqual(existing.version, "1.0")
