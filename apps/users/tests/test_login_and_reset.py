from __future__ import annotations

import re

from django.core import mail
from django.test import TestCase, override_settings
from django.urls import reverse

from apps.companies.models import Company
from apps.users.models import User


@override_settings(DEV_AUTO_LOGIN=False)
class LoginPageTests(TestCase):
    PASSWORD = "Z7!qP2#m-login"

    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create(
            company=Company.objects.create(name="Société login"),
            email="login.page@example.com",
            first_name="Login",
            last_name="Page",
        )
        cls.user.set_password(cls.PASSWORD)
        cls.user.save()

    def login(self, **extra):
        return self.client.post(
            reverse("users:login"),
            data={
                "username": self.user.email,
                "password": self.PASSWORD,
                **extra,
            },
        )

    def test_page_offers_password_toggle_and_forgotten_password(self):
        response = self.client.get(reverse("users:login"))

        self.assertContains(response, "data-password-toggle")
        self.assertContains(response, "Mot de passe oublié")
        self.assertContains(
            response, reverse("users:password-reset")
        )

    def test_login_page_has_no_application_choice_nor_cookie(self):
        response = self.client.get(reverse("users:login"))

        self.assertNotContains(response, "presentation_mode")
        self.assertEqual(
            [name for name in response.cookies if name != "csrftoken"],
            [],
        )

    def test_login_sets_no_application_cookie(self):
        response = self.login()

        self.assertEqual(response.status_code, 302)
        self.assertNotIn("ep_login_application", response.cookies)


class AccountPreferenceTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create(
            company=Company.objects.create(name="Société compte"),
            email="account.pref@example.com",
            first_name="Compte",
            last_name="Pref",
        )

    def test_account_page_offers_preferred_application(self):
        self.client.force_login(self.user)

        response = self.client.get(reverse("users:account"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Application privilégiée")

    def test_user_sets_own_preferred_application(self):
        self.client.force_login(self.user)

        response = self.client.post(
            reverse("users:account"),
            {
                "first_name": "Compte",
                "last_name": "Pref",
                "email": self.user.email,
                "preferred_application": "BUREAU",
            },
        )

        self.assertEqual(response.status_code, 302)
        self.user.refresh_from_db()
        self.assertEqual(self.user.preferred_application, "BUREAU")

    def test_contact_form_no_longer_shows_presentation(self):
        from apps.users.form_definition import USER_FORM_DEFINITION
        from apps.users.client_environment_membership_form import (
            ClientEnvironmentMembershipForm,
        )

        self.assertNotIn(
            "preferred_presentation_mode",
            ClientEnvironmentMembershipForm.base_fields,
        )
        self.assertNotIn(
            "preferred_presentation_mode",
            repr(USER_FORM_DEFINITION),
        )


@override_settings(DEV_AUTO_LOGIN=False)
class PasswordResetTests(TestCase):
    OLD_PASSWORD = "Ancien!pass-42"
    NEW_PASSWORD = "Nouveau#Pass-77x"

    @classmethod
    def setUpTestData(cls):
        company = Company.objects.create(name="Société reset")
        cls.user = User.objects.create(
            company=company,
            email="reset.user@example.com",
            first_name="Reset",
            last_name="User",
            must_change_password=True,
        )
        cls.user.set_password(cls.OLD_PASSWORD)
        cls.user.save()

        cls.inactive = User.objects.create(
            company=company,
            email="reset.inactive@example.com",
            first_name="Inactif",
            last_name="User",
            is_active=False,
        )
        cls.inactive.set_password(cls.OLD_PASSWORD)
        cls.inactive.save()

    def request_reset(self, email):
        return self.client.post(
            reverse("users:password-reset"), {"email": email}
        )

    def reset_link(self):
        body = mail.outbox[-1].body
        match = re.search(r"https?://[^/\s]+(/\S+)", body)
        self.assertIsNotNone(match, body)
        return match.group(1)

    def test_pages_are_reachable_without_login(self):
        for name in (
            "users:password-reset",
            "users:password-reset-done",
            "users:password-reset-complete",
        ):
            self.assertEqual(
                self.client.get(reverse(name)).status_code, 200, name
            )

    def test_full_flow_sets_new_password_and_clears_temporary_flag(self):
        response = self.request_reset(self.user.email)

        self.assertRedirects(
            response, reverse("users:password-reset-done")
        )
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, [self.user.email])
        self.assertIn("deux heures", mail.outbox[0].body)

        link = self.reset_link()
        # Django redirige vers une URL sans jeton, puis valide la session.
        page = self.client.get(link, follow=True)
        self.assertEqual(page.status_code, 200)
        self.assertContains(page, "data-password-toggle")

        post_url = page.redirect_chain[-1][0]
        response = self.client.post(
            post_url,
            {
                "new_password1": self.NEW_PASSWORD,
                "new_password2": self.NEW_PASSWORD,
            },
        )
        self.assertRedirects(
            response, reverse("users:password-reset-complete")
        )

        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password(self.NEW_PASSWORD))
        self.assertFalse(self.user.must_change_password)

        login = self.client.post(
            reverse("users:login"),
            {"username": self.user.email, "password": self.NEW_PASSWORD},
        )
        self.assertEqual(login.status_code, 302)
        self.assertEqual(login.url, reverse("home"))

    def test_link_cannot_be_reused(self):
        self.request_reset(self.user.email)
        link = self.reset_link()

        page = self.client.get(link, follow=True)
        post_url = page.redirect_chain[-1][0]
        self.client.post(
            post_url,
            {
                "new_password1": self.NEW_PASSWORD,
                "new_password2": self.NEW_PASSWORD,
            },
        )

        other = self.client_class()
        reused = other.get(link, follow=True)

        self.assertContains(reused, "Lien invalide ou expiré")

    def test_unknown_and_inactive_addresses_give_same_answer_without_mail(
        self,
    ):
        for email in ("inconnu@example.com", self.inactive.email):
            response = self.request_reset(email)

            self.assertRedirects(
                response, reverse("users:password-reset-done")
            )

        self.assertEqual(len(mail.outbox), 0)

    def test_weak_password_is_rejected(self):
        self.request_reset(self.user.email)
        page = self.client.get(self.reset_link(), follow=True)

        response = self.client.post(
            page.redirect_chain[-1][0],
            {"new_password1": "123", "new_password2": "123"},
        )

        self.assertEqual(response.status_code, 200)
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password(self.OLD_PASSWORD))

    def test_tampered_link_is_invalid(self):
        response = self.client.get(
            reverse(
                "users:password-reset-confirm",
                kwargs={"uidb64": "abc", "token": "xxx-yyy"},
            )
        )

        self.assertContains(response, "Lien invalide ou expiré")
