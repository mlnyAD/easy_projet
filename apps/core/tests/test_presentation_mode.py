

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
        return ClientEnvironmentMembership.objects.create(
            client_environment=self.client_environment,
            user=self.user,
            is_active=True,
            preferred_presentation_mode=mode,
        )

    def test_default_mode_is_automatic(self):
        membership = self.create_membership(
            mode=(
                ClientEnvironmentMembership
                .PresentationMode.AUTO
            ),
        )

        self.assertEqual(
            membership.preferred_presentation_mode,
            (
                ClientEnvironmentMembership
                .PresentationMode.AUTO
            ),
        )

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