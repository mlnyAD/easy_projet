

from django.test import (
    TestCase,
    override_settings,
)
from django.urls import reverse

from apps.companies.models import Company
from apps.core.models import (
    ClientEnvironment,
    ClientEnvironmentMembership,
)
from apps.core.services.presentation_mode import (
    PresentationModeService,
)
from apps.users.models import User


@override_settings(
    DEV_AUTO_LOGIN=False,
)
class PresentationModeTests(
    TestCase,
):
    @classmethod
    def setUpTestData(cls):
        cls.company = Company.objects.create(
            name="Société Chantier",
        )

        cls.client_environment = (
            ClientEnvironment.objects.create(
                company=cls.company,
            )
        )

        cls.user = User.objects.create(
            company=cls.company,
            email="chantier@example.com",
            first_name="Camille",
            last_name="Compagnon",
        )

    def setUp(self):
        self.client.force_login(
            self.user,
        )

    def create_membership(
        self,
        *,
        mode,
    ):
        """
        Règle l'« Application privilégiée » du compte (Mon compte).
        """

        self.user.preferred_application = mode
        self.user.save(
            update_fields=["preferred_application", "updated_at"]
        )

    def test_no_preference_asks_the_user_to_choose(self):
        response = self.client.get(reverse("home"))

        self.assertRedirects(
            response,
            reverse("application-choice"),
            fetch_redirect_response=False,
        )

    def test_choice_is_saved_in_the_account_and_not_asked_again(self):
        response = self.client.post(
            reverse("application-choice"),
            {"application": "CHANTIER"},
        )

        self.assertRedirects(
            response,
            reverse("chantier:home"),
            fetch_redirect_response=False,
        )

        self.user.refresh_from_db()
        self.assertEqual(self.user.preferred_application, "CHANTIER")

        response = self.client.get(reverse("home"))

        self.assertRedirects(
            response,
            reverse("chantier:home"),
            fetch_redirect_response=False,
        )

    def test_invalid_choice_is_rejected(self):
        response = self.client.post(
            reverse("application-choice"),
            {"application": "AUTRE"},
        )

        self.assertEqual(response.status_code, 404)
        self.user.refresh_from_db()
        self.assertEqual(self.user.preferred_application, "")

    def test_session_choice_prevents_the_question(self):
        self.client.post(
            reverse(
                "presentation-mode-switch",
                kwargs={"mode": "BUREAU"},
            ),
            {"next": reverse("home")},
        )

        response = self.client.get(reverse("home"))

        self.assertEqual(response.status_code, 200)

    def test_choice_page_requires_login(self):
        self.client.logout()

        response = self.client.get(reverse("application-choice"))

        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("users:login"), response.url)

    def test_chantier_preference_redirects_home_to_chantier(
        self,
    ):
        self.create_membership(
            mode=(
                ClientEnvironmentMembership
                .PresentationMode.CHANTIER
            ),
        )

        response = self.client.get(
            reverse("home"),
        )

        self.assertRedirects(
            response,
            reverse("chantier:home"),
            fetch_redirect_response=False,
        )

    def test_auto_mode_renders_device_selection_page(
        self,
    ):
        self.create_membership(
            mode=(
                ClientEnvironmentMembership
                .PresentationMode.AUTO
            ),
        )

        response = self.client.get(
            reverse("home"),
        )

        self.assertEqual(
            response.status_code,
            200,
        )

        self.assertTemplateUsed(
            response,
            "core/presentation_auto_redirect.html",
        )

    def test_explicit_session_choice_overrides_preference(
        self,
    ):
        self.create_membership(
            mode=(
                ClientEnvironmentMembership
                .PresentationMode.BUREAU
            ),
        )

        response = self.client.post(
            reverse(
                "presentation-mode-switch",
                kwargs={
                    "mode": (
                        ClientEnvironmentMembership
                        .PresentationMode.CHANTIER
                    ),
                },
            ),
            {
                "next": reverse("home"),
            },
        )

        self.assertRedirects(
            response,
            reverse("home"),
            fetch_redirect_response=False,
        )

        self.assertEqual(
            self.client.session[
                PresentationModeService.SESSION_KEY
            ],
            (
                ClientEnvironmentMembership
                .PresentationMode.CHANTIER
            ),
        )

        response = self.client.get(
            reverse("home"),
        )

        self.assertRedirects(
            response,
            reverse("chantier:home"),
            fetch_redirect_response=False,
        )

    def test_chantier_home_is_available_to_authenticated_user(
        self,
    ):
        response = self.client.get(
            reverse("chantier:home"),
        )

        self.assertEqual(
            response.status_code,
            200,
        )

        self.assertTemplateUsed(
            response,
            "chantier/home.html",
        )