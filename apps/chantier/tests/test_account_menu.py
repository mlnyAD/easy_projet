from django.test import TestCase, override_settings
from django.urls import reverse

from apps.companies.models import Company
from apps.users.models import User


@override_settings(DEV_AUTO_LOGIN=False)
class ChantierAccountMenuTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        company = Company.objects.create(name="Client compte chantier")
        cls.user = User.objects.create_user(email="compte-chantier@example.com", password="Compte-chantier-981!", company=company, first_name="Alix", last_name="Martin")

    def test_account_requires_authentication(self):
        response = self.client.get(reverse("chantier:account"))
        self.assertEqual(response.status_code, 302)

    def test_account_uses_connected_user_and_chantier_navigation(self):
        self.client.force_login(self.user)
        response = self.client.get(reverse("chantier:account"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["object"], self.user)
        self.assertTemplateUsed(response, "chantier/account.html")
        self.assertContains(response, reverse("chantier:home"))
        self.assertContains(response, self.user.email)
